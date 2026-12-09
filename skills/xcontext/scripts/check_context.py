#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Context Compaction & Token Telemetry Diagnostic Helper (check_context.py)
Analyzes active AI agent conversation transcripts (JSONL) and SQLite step databases
to determine the current compaction round, active window pressure, step metrics,
memory drift risk, and cross-agent token consumption (--tokens, --days N, --all-time).

Part of the /xcontext skill. Cross-platform (Windows, macOS, Linux).
Zero external dependencies (Python stdlib only).
"""

import sys
sys.dont_write_bytecode = True

import argparse  # noqa: E402
import collections  # noqa: E402
import datetime  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
import sqlite3  # noqa: E402
import time  # noqa: E402

ESTIMATED_STEPS_PER_COMPACTION = 170


def get_platform_roots():
    """Resolve all installed Antigravity platform roots across Windows, macOS, and Linux."""
    candidates = [
        ("Antigravity 2.0", os.path.expanduser("~/.gemini/antigravity")),
        ("Antigravity IDE", os.path.expanduser("~/.gemini/antigravity-ide")),
        ("Antigravity CLI", os.path.expanduser("~/.gemini/antigravity-cli")),
        ("Antigravity macOS", os.path.expanduser("~/Library/Application Support/antigravity")),
        ("Antigravity IDE macOS", os.path.expanduser("~/Library/Application Support/antigravity-ide")),
    ]
    roots = []
    seen = set()
    for label, path in candidates:
        if os.path.isdir(path):
            real_p = os.path.realpath(path)
            if real_p not in seen:
                seen.add(real_p)
                roots.append((label, path))
    return roots


def get_brain_dirs():
    """Resolve the platform-appropriate brain directories for Antigravity installations."""
    dirs = []
    for _, root in get_platform_roots():
        bdir = os.path.join(root, "brain")
        if os.path.isdir(bdir):
            dirs.append(bdir)
    return dirs


# ---------------------------------------------------------------------------
# Pure-Stdlib Protobuf Wire Decoder for Antigravity SQLite step metadata
# ---------------------------------------------------------------------------
def _read_varint(buf, pos):
    val = 0
    shift = 0
    size = len(buf)
    while pos < size:
        b = buf[pos]
        pos += 1
        val |= (b & 0x7F) << shift
        if not (b & 0x80):
            return val, pos
        shift += 7
    return val, pos


def _parse_proto(buf):
    pos = 0
    out = {}
    size = len(buf)
    while pos < size:
        tag, pos = _read_varint(buf, pos)
        field_num = tag >> 3
        wire_type = tag & 0x07
        if wire_type == 0:
            val, pos = _read_varint(buf, pos)
            out.setdefault(field_num, []).append(val)
        elif wire_type == 2:
            length, pos = _read_varint(buf, pos)
            sub = buf[pos: pos + length]
            pos += length
            out.setdefault(field_num, []).append(sub)
        elif wire_type == 1:
            pos += 8
        elif wire_type == 5:
            pos += 4
        else:
            break
    return out


def extract_db_step_telemetry(db_path):
    """Extract token telemetry and timestamps from a SQLite conversations/<id>.db file."""
    stats = {
        "steps": 0,
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_read_tokens": 0,
        "thinking_tokens": 0,
        "response_tokens": 0,
        "latest_step_prompt_tokens": 0,
        "peak_step_prompt_tokens": 0,
        "first_ts": 0,
        "last_ts": 0,
        "models": collections.Counter(),
    }
    if not os.path.isfile(db_path):
        return stats

    try:
        conn = sqlite3.connect(db_path, timeout=1.5)
        cur = conn.cursor()
        cur.execute("SELECT metadata FROM steps WHERE metadata IS NOT NULL")
        for (meta,) in cur.fetchall():
            stats["steps"] += 1
            if not isinstance(meta, (bytes, bytearray)):
                continue
            top = _parse_proto(meta)
            if 1 in top and isinstance(top[1][0], (bytes, bytearray)):
                ts_msg = _parse_proto(top[1][0])
                sec = ts_msg.get(1, [0])[0]
                if sec > 1500000000:
                    if stats["first_ts"] == 0 or sec < stats["first_ts"]:
                        stats["first_ts"] = sec
                    if sec > stats["last_ts"]:
                        stats["last_ts"] = sec
            if 9 in top and isinstance(top[9][0], (bytes, bytearray)):
                tok_msg = _parse_proto(top[9][0])
                in_tok = tok_msg.get(2, [0])[0]
                out_tok = tok_msg.get(3, [0])[0]
                cache_tok = tok_msg.get(5, [0])[0]
                think_tok = tok_msg.get(9, [0])[0]
                resp_tok = tok_msg.get(10, [0])[0]
                model_bytes = tok_msg.get(1, [b""])[0]
                model_str = (
                    model_bytes.decode("utf-8", errors="ignore")
                    if isinstance(model_bytes, (bytes, bytearray))
                    else "unknown"
                )
                stats["input_tokens"] += in_tok
                stats["output_tokens"] += out_tok
                stats["cache_read_tokens"] += cache_tok
                stats["thinking_tokens"] += think_tok
                stats["response_tokens"] += resp_tok
                step_prompt = in_tok + cache_tok
                if step_prompt > 0:
                    stats["latest_step_prompt_tokens"] = step_prompt
                    if step_prompt > stats["peak_step_prompt_tokens"]:
                        stats["peak_step_prompt_tokens"] = step_prompt
                if model_str:
                    stats["models"][model_str] += in_tok + out_tok
        conn.close()
    except Exception:
        return stats
    return stats


def _decode_arg_val(val):
    """Decode possibly JSON-encoded string values inside Antigravity 2.0 transcript tool_calls args."""
    if isinstance(val, str):
        stripped = val.strip()
        if not stripped:
            return val
        try:
            return json.loads(stripped)
        except Exception:
            return val
    return val


def _parse_tool_args(raw_args):
    """Safely parse tc['args'], supporting both dict and JSON-stringified payloads."""
    if isinstance(raw_args, str):
        try:
            raw_args = json.loads(raw_args)
        except Exception:
            return {}
    if not isinstance(raw_args, dict):
        return {}
    return {k: _decode_arg_val(v) for k, v in raw_args.items()}


def _count_orchestration_calls(tool_calls):
    """Count direct subagents, swarm workers added (tasks/n aware), and run_workflow calls."""
    direct_subagents = 0
    swarm_workers = 0
    workflows = 0
    for tc in tool_calls or []:
        if not isinstance(tc, dict):
            continue
        name = tc.get("name", "")
        if name in ("invoke_subagent", "Task"):
            direct_subagents += 1
        elif name == "run_workflow":
            workflows += 1
        elif name == "swarm":
            args = _parse_tool_args(tc.get("args"))
            if args.get("action") == "add":
                tasks = args.get("tasks")
                n_val = args.get("n")
                if isinstance(tasks, list) and len(tasks) > 0:
                    swarm_workers += len(tasks)
                elif isinstance(n_val, int) and not isinstance(n_val, bool) and n_val > 0:
                    swarm_workers += n_val
                elif isinstance(n_val, str) and n_val.strip().isdigit() and int(n_val.strip()) > 0:
                    swarm_workers += int(n_val.strip())
                else:
                    swarm_workers += 1
    return direct_subagents, swarm_workers, workflows


_SWARM_WORKER_CONTENT_RE = re.compile(
    r"\bcontent=(?:You have just started\. Your assignment|Your assignment \(recorded on the board as #)"
)


def _is_swarm_worker_system_msg(obj):
    """Return True if a parsed transcript entry is a host swarm-worker startup SYSTEM_MESSAGE."""
    if obj.get("type") != "SYSTEM_MESSAGE" or obj.get("source") != "SYSTEM":
        return False
    content = str(obj.get("content", ""))
    return bool(_SWARM_WORKER_CONTENT_RE.search(content))


def is_user_conversation(transcript_path):
    """Return True if transcript belongs to a main user chat rather than an isolated or forked swarm worker."""
    try:
        with open(transcript_path, "r", encoding="utf-8", errors="replace") as f:
            first_line = f.readline()
            if not first_line:
                return False
            first_obj = json.loads(first_line)
            if not (
                first_obj.get("source") == "USER_EXPLICIT"
                or first_obj.get("type") == "USER_INPUT"
            ):
                return False
            # Exclude fork:"coordinator" swarm workers whose L1 copies USER_INPUT before a worker SYSTEM_MESSAGE
            for line in f:
                if "SYSTEM_MESSAGE" in line and "Your assignment" in line:
                    try:
                        if _is_swarm_worker_system_msg(json.loads(line)):
                            return False
                    except Exception:
                        continue
            return True
    except Exception:
        return False


def _resolve_transcript_with_mtime(conv_dir):
    """Return (mtime, transcript_path) for conv_dir if a transcript exists, else None."""
    logs_dir = os.path.join(conv_dir, ".system_generated", "logs")
    for fname in ("transcript.jsonl", "transcript_full.jsonl"):
        tp = os.path.join(logs_dir, fname)
        try:
            return os.path.getmtime(tp), tp
        except OSError:
            continue
    return None


def find_active_conversation_dir(conv_id=None):
    """Find conversation directory by ID or by latest main user conversation modification time."""
    platform_roots = get_platform_roots()
    brain_dirs = [
        os.path.join(root, "brain")
        for _, root in platform_roots
        if os.path.isdir(os.path.join(root, "brain"))
    ]
    if not brain_dirs:
        return None

    if conv_id:
        for bdir in brain_dirs:
            target = os.path.join(bdir, conv_id)
            if os.path.isdir(target):
                return target
            for d in os.listdir(bdir):
                if d.startswith(conv_id):
                    candidate = os.path.join(bdir, d)
                    if os.path.isdir(candidate):
                        return candidate

    # Fast-path: rank recent conversation IDs via flat scandir on conversations/*.db(.db-wal) + brain/* mtimes
    # to avoid thousands of deep nested NTFS stats on cold discovery.
    recent_hints = {}
    for _, root in platform_roots:
        bdir = os.path.join(root, "brain")
        if not os.path.isdir(bdir):
            continue
        cdir = os.path.join(root, "conversations")
        if os.path.isdir(cdir):
            try:
                with os.scandir(cdir) as it:
                    for entry in it:
                        name = entry.name
                        if name.endswith(".db-wal"):
                            cid = name[:-7]
                        elif name.endswith(".db"):
                            cid = name[:-3]
                        else:
                            continue
                        try:
                            mt = entry.stat().st_mtime
                        except OSError:
                            continue
                        full_p = os.path.join(bdir, cid)
                        if mt > recent_hints.get(full_p, 0.0):
                            recent_hints[full_p] = mt
            except OSError:
                pass
        try:
            with os.scandir(bdir) as it:
                for entry in it:
                    if entry.name.startswith(".") or not entry.is_dir():
                        continue
                    try:
                        mt = entry.stat().st_mtime
                    except OSError:
                        continue
                    if mt > recent_hints.get(entry.path, 0.0):
                        recent_hints[entry.path] = mt
        except OSError:
            pass

    if recent_hints:
        top_dirs = sorted(recent_hints.items(), key=lambda x: x[1], reverse=True)[:48]
        fast_candidates = []
        for full_p, _ in top_dirs:
            res = _resolve_transcript_with_mtime(full_p)
            if res is not None:
                fast_candidates.append((res[0], full_p, res[1]))
        fast_candidates.sort(key=lambda x: x[0], reverse=True)
        for _, full_p, transcript_p in fast_candidates:
            if is_user_conversation(transcript_p):
                return full_p

    # Fallback: full lazy mtime-sorted scan across all brain directories
    candidates = []
    for bdir in brain_dirs:
        try:
            with os.scandir(bdir) as it:
                for entry in it:
                    if entry.name.startswith(".") or not entry.is_dir():
                        continue
                    res = _resolve_transcript_with_mtime(entry.path)
                    if res is not None:
                        candidates.append((res[0], entry.path, res[1]))
        except OSError:
            continue

    if not candidates:
        return None

    candidates.sort(key=lambda x: x[0], reverse=True)
    for _, full_p, transcript_p in candidates:
        if is_user_conversation(transcript_p):
            return full_p
    return candidates[0][1]


def analyze_transcript(conv_dir_or_file):
    """Parse transcript.jsonl (or any agent JSONL session log + companion SQLite .db) for context & token metrics."""
    if os.path.isfile(conv_dir_or_file):
        transcript_path = conv_dir_or_file
        conv_dir = os.path.dirname(os.path.abspath(conv_dir_or_file))
        if (
            os.path.basename(conv_dir) == "logs"
            and os.path.basename(os.path.dirname(conv_dir)) == ".system_generated"
        ):
            conv_dir = os.path.dirname(os.path.dirname(conv_dir))
    else:
        conv_dir = os.path.abspath(conv_dir_or_file)
        if (
            os.path.basename(conv_dir) == "logs"
            and os.path.basename(os.path.dirname(conv_dir)) == ".system_generated"
        ):
            conv_dir = os.path.dirname(os.path.dirname(conv_dir))
        elif os.path.basename(conv_dir) == ".system_generated":
            conv_dir = os.path.dirname(conv_dir)
        transcript_path = os.path.join(conv_dir, ".system_generated", "logs", "transcript.jsonl")
        if not os.path.isfile(transcript_path):
            full_candidate = os.path.join(conv_dir, ".system_generated", "logs", "transcript_full.jsonl")
            if os.path.isfile(full_candidate):
                transcript_path = full_candidate
    if not os.path.isfile(transcript_path):
        return None

    total_steps = 0
    user_inputs = 0
    direct_subagents = 0
    swarm_workers_added = 0
    workflows_run = 0
    compaction_checkpoints = []
    input_tokens = 0
    output_tokens = 0
    cache_read_tokens = 0
    thinking_tokens = 0
    has_thinking_tokens = False
    thinking_chars = 0
    latest_step_prompt_tokens = 0
    peak_step_prompt_tokens = 0
    models = collections.Counter()

    with open(transcript_path, "r", encoding="utf-8", errors="replace") as f:
        for step_num, line in enumerate(f, 1):
            total_steps = step_num
            try:
                data = json.loads(line)
            except Exception as exc:
                _ = exc
                continue

            msg_type = data.get("type", "")
            source = data.get("source", "")
            content = str(data.get("content", ""))

            step_in = int(data.get("input_tokens", 0) or 0)
            step_out = int(data.get("output_tokens", 0) or 0)
            step_cache = int(data.get("cache_read_tokens", 0) or 0)
            input_tokens += step_in
            output_tokens += step_out
            cache_read_tokens += step_cache

            step_prompt = step_in + step_cache
            if step_prompt > 0:
                latest_step_prompt_tokens = step_prompt
                if step_prompt > peak_step_prompt_tokens:
                    peak_step_prompt_tokens = step_prompt

            raw_think_tok = data.get("thinking_tokens")
            if isinstance(raw_think_tok, int) and not isinstance(raw_think_tok, bool):
                thinking_tokens += raw_think_tok
                has_thinking_tokens = True

            raw_thinking = data.get("thinking")
            if isinstance(raw_thinking, str) and raw_thinking:
                thinking_chars += len(raw_thinking)

            if msg_type == "USER_INPUT" and source == "USER_EXPLICIT":
                user_inputs += 1
            elif msg_type == "user" and not data.get("isSidechain"):
                user_inputs += 1

            is_checkpoint = msg_type in ("CHECKPOINT", "summary", "compaction") or (
                source == "SYSTEM"
                and msg_type != "SYSTEM_MESSAGE"
                and content.lstrip().startswith("# Resuming from a compaction")
            )
            if is_checkpoint:
                compaction_checkpoints.append(step_num)

            if msg_type == "PLANNER_RESPONSE":
                model_str = str(data.get("model") or "").strip()
                if model_str:
                    models[model_str] += step_in + step_out
                d_sub, s_wrk, wf = _count_orchestration_calls(data.get("tool_calls"))
                direct_subagents += d_sub
                swarm_workers_added += s_wrk
                workflows_run += wf

    subagents_spawned = direct_subagents + swarm_workers_added

    # Fallback to companion SQLite conversations/<id>.db if transcript omits token fields (Antigravity IDE)
    conv_id = os.path.basename(conv_dir)
    platform_root = os.path.dirname(os.path.dirname(conv_dir))
    db_path = os.path.join(platform_root, "conversations", f"{conv_id}.db")
    if os.path.isfile(db_path):
        db_stats = extract_db_step_telemetry(db_path)
        if db_stats["input_tokens"] > input_tokens:
            input_tokens = db_stats["input_tokens"]
            output_tokens = db_stats["output_tokens"]
            cache_read_tokens = db_stats["cache_read_tokens"]
            if db_stats["thinking_tokens"] > 0:
                thinking_tokens = db_stats["thinking_tokens"]
                has_thinking_tokens = True
            if db_stats["peak_step_prompt_tokens"] > peak_step_prompt_tokens:
                peak_step_prompt_tokens = db_stats["peak_step_prompt_tokens"]
                latest_step_prompt_tokens = db_stats["latest_step_prompt_tokens"]
        if not models and db_stats["models"]:
            models.update(db_stats["models"])

    primary_model = models.most_common(1)[0][0] if models else None

    total_prompt = input_tokens + cache_read_tokens
    cache_hit_pct = (
        round((cache_read_tokens / float(total_prompt)) * 100, 1) if total_prompt > 0 else 0.0
    )

    compaction_round = len(compaction_checkpoints)
    last_compaction_step = compaction_checkpoints[-1] if compaction_checkpoints else 0
    steps_since_compaction = (
        (total_steps - last_compaction_step) if compaction_checkpoints else total_steps
    )
    window_fill_pct = min(
        100, int(round((steps_since_compaction / float(ESTIMATED_STEPS_PER_COMPACTION)) * 100))
    )

    # 4-Tier Health Rubric (combining Cumulative Compaction Round + Active Window Pressure)
    if (
        compaction_round >= 3
        or (compaction_round == 2 and steps_since_compaction >= 120)
        or total_steps >= 450
    ):
        health = "CRITICAL"
        level_icon = "🔴"
        risk_desc = (
            f"Heavy cumulative compaction (Round {compaction_round}, {total_steps} total steps). "
            "High risk of early constraint drift and session timeouts."
        )
        recommendation = (
            "Strongly recommend starting a fresh conversation now. "
            "Run `/xkickoff` to verify doc sync and generate the prompt for the next session."
        )
        action = "START_NEW_CHAT"
    elif (
        compaction_round == 2
        or (compaction_round == 1 and steps_since_compaction >= 130)
        or total_steps >= 250
    ):
        health = "CAUTION"
        level_icon = "🟠"
        risk_desc = (
            f"Moderate memory pruning active (Round {compaction_round}, "
            f"{steps_since_compaction} steps since last compaction / ~{window_fill_pct}% active window load)."
        )
        recommendation = (
            "Safe to finish the current task, then wrap up the milestone and run `/xkickoff` "
            "before starting a new major phase."
        )
        action = "PREPARE_TRANSITION"
    elif compaction_round == 1 or steps_since_compaction >= 100 or total_steps >= 120:
        health = "NOMINAL"
        level_icon = "🟡"
        risk_desc = (
            f"Good context retention (Round {compaction_round}, "
            f"{steps_since_compaction} steps in active window / ~{window_fill_pct}% load)."
        )
        recommendation = "Safe for continued execution. Keep edits focused."
        action = "CONTINUE"
    else:
        health = "HEALTHY"
        level_icon = "🟢"
        risk_desc = (
            f"Optimal context capacity (Round 0, {steps_since_compaction} steps / "
            f"~{window_fill_pct}% active window load)."
        )
        recommendation = "Safe to continue in the current conversation."
        action = "CONTINUE"

    out = {
        "conv_id": conv_id,
        "model": primary_model,
        "models": dict(models.most_common(10)),
        "compaction_round": compaction_round,
        "checkpoint_steps": compaction_checkpoints,
        "total_steps": total_steps,
        "user_inputs": user_inputs,
        "direct_subagents": direct_subagents,
        "swarm_workers_added": swarm_workers_added,
        "workflows_run": workflows_run,
        "subagents_spawned": subagents_spawned,
        "steps_since_compaction": steps_since_compaction,
        "window_fill_pct": window_fill_pct,
        "latest_step_prompt_tokens": latest_step_prompt_tokens,
        "peak_step_prompt_tokens": peak_step_prompt_tokens,
        "input_tokens": input_tokens,
        "cache_read_tokens": cache_read_tokens,
        "output_tokens": output_tokens,
        "thinking_chars": thinking_chars,
        "cache_hit_pct": cache_hit_pct,
        "health": health,
        "level_icon": level_icon,
        "risk_desc": risk_desc,
        "recommendation": recommendation,
        "action": action,
    }
    if has_thinking_tokens:
        out["thinking_tokens"] = thinking_tokens
    return out


def _scan_transcript_tokens(transcript_path, cutoff_ts=0):
    """Scan a transcript.jsonl file for token counts, models, orchestration spawns, and timestamps."""
    stats = {
        "steps": 0,
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_read_tokens": 0,
        "thinking_tokens": 0,
        "thinking_chars": 0,
        "direct_subagents": 0,
        "swarm_workers_added": 0,
        "workflows_run": 0,
        "subagents": 0,
        "models": collections.Counter(),
        "last_ts": 0,
        "is_user": False,
    }
    try:
        mtime = os.path.getmtime(transcript_path)
        if cutoff_ts > 0 and mtime < cutoff_ts:
            return stats
        stats["last_ts"] = int(mtime)
        has_user_l1 = False
        is_forked_worker = False
        with open(transcript_path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                stats["steps"] += 1
                try:
                    obj = json.loads(line)
                except Exception as exc:
                    _ = exc
                    continue
                if stats["steps"] == 1:
                    has_user_l1 = (
                        obj.get("source") == "USER_EXPLICIT"
                        or obj.get("type") == "USER_INPUT"
                    )
                elif has_user_l1 and not is_forked_worker and _is_swarm_worker_system_msg(obj):
                    is_forked_worker = True
                step_in = int(obj.get("input_tokens", 0) or 0)
                step_out = int(obj.get("output_tokens", 0) or 0)
                stats["input_tokens"] += step_in
                stats["output_tokens"] += step_out
                stats["cache_read_tokens"] += int(obj.get("cache_read_tokens", 0) or 0)
                raw_think_tok = obj.get("thinking_tokens")
                if isinstance(raw_think_tok, int) and not isinstance(raw_think_tok, bool):
                    stats["thinking_tokens"] += raw_think_tok
                raw_thinking = obj.get("thinking")
                if isinstance(raw_thinking, str) and raw_thinking:
                    stats["thinking_chars"] += len(raw_thinking)
                if obj.get("type") == "PLANNER_RESPONSE":
                    model_str = str(obj.get("model") or "").strip()
                    if model_str:
                        stats["models"][model_str] += step_in + step_out
                    d_sub, s_wrk, wf = _count_orchestration_calls(obj.get("tool_calls"))
                    stats["direct_subagents"] += d_sub
                    stats["swarm_workers_added"] += s_wrk
                    stats["workflows_run"] += wf
                    stats["subagents"] += d_sub + s_wrk
        stats["is_user"] = has_user_l1 and not is_forked_worker
    except Exception:
        return stats
    return stats


def aggregate_cross_platform_telemetry(days=None, all_time=False):
    """Aggregate token telemetry across all installed Antigravity platforms."""
    cutoff_ts = 0
    if days is not None and not all_time:
        cutoff_ts = time.time() - (float(days) * 86400.0)

    platforms_out = []
    global_models = collections.Counter()
    monthly_buckets = collections.defaultdict(
        lambda: {"convs": 0, "steps": 0, "in": 0, "cache": 0, "out": 0}
    )

    for label, root in get_platform_roots():
        conv_map = {}

        # 1. Scan SQLite conversations/*.db (primary store for Antigravity IDE & CLI)
        conv_db_dir = os.path.join(root, "conversations")
        if os.path.isdir(conv_db_dir):
            for fname in os.listdir(conv_db_dir):
                if not fname.endswith(".db"):
                    continue
                cid = fname[:-3]
                db_p = os.path.join(conv_db_dir, fname)
                try:
                    mtime = os.path.getmtime(db_p)
                except Exception as exc:
                    _ = exc
                    continue
                if cutoff_ts > 0 and mtime < cutoff_ts:
                    continue
                db_st = extract_db_step_telemetry(db_p)
                ts_ref = db_st["last_ts"] or int(mtime)
                conv_map[cid] = {
                    "steps": db_st["steps"],
                    "in": db_st["input_tokens"],
                    "cache": db_st["cache_read_tokens"],
                    "out": db_st["output_tokens"],
                    "think": db_st["thinking_tokens"],
                    "think_chars": 0,
                    "subagents": 0,
                    "swarm_workers": 0,
                    "workflows": 0,
                    "models": collections.Counter(db_st["models"]),
                    "is_user": True,
                    "ts": ts_ref,
                }

        # 2. Scan brain/*/.system_generated/logs/transcript.jsonl (primary store for Antigravity 2.0 + subagents)
        brain_dir = os.path.join(root, "brain")
        if os.path.isdir(brain_dir):
            for cid in os.listdir(brain_dir):
                if cid.startswith("."):
                    continue
                tp = os.path.join(brain_dir, cid, ".system_generated", "logs", "transcript.jsonl")
                if not os.path.isfile(tp):
                    tp = os.path.join(brain_dir, cid, ".system_generated", "logs", "transcript_full.jsonl")
                if not os.path.isfile(tp):
                    continue
                tr_st = _scan_transcript_tokens(tp, cutoff_ts=cutoff_ts)
                if tr_st["steps"] == 0:
                    continue
                user_conv = tr_st["is_user"]
                if cid in conv_map:
                    conv_map[cid]["is_user"] = user_conv
                    conv_map[cid]["subagents"] = max(conv_map[cid]["subagents"], tr_st["subagents"])
                    conv_map[cid]["swarm_workers"] = max(
                        conv_map[cid]["swarm_workers"], tr_st["swarm_workers_added"]
                    )
                    conv_map[cid]["workflows"] = max(conv_map[cid]["workflows"], tr_st["workflows_run"])
                    conv_map[cid]["think_chars"] = max(conv_map[cid]["think_chars"], tr_st["thinking_chars"])
                    if tr_st["input_tokens"] > conv_map[cid]["in"]:
                        conv_map[cid]["in"] = tr_st["input_tokens"]
                        conv_map[cid]["cache"] = tr_st["cache_read_tokens"]
                        conv_map[cid]["out"] = tr_st["output_tokens"]
                        conv_map[cid]["steps"] = max(conv_map[cid]["steps"], tr_st["steps"])
                        if tr_st["models"]:
                            conv_map[cid]["models"] = collections.Counter(tr_st["models"])
                    elif not conv_map[cid]["models"] and tr_st["models"]:
                        conv_map[cid]["models"] = collections.Counter(tr_st["models"])
                else:
                    conv_map[cid] = {
                        "steps": tr_st["steps"],
                        "in": tr_st["input_tokens"],
                        "cache": tr_st["cache_read_tokens"],
                        "out": tr_st["output_tokens"],
                        "think": tr_st["thinking_tokens"],
                        "think_chars": tr_st["thinking_chars"],
                        "subagents": tr_st["subagents"],
                        "swarm_workers": tr_st["swarm_workers_added"],
                        "workflows": tr_st["workflows_run"],
                        "models": collections.Counter(tr_st["models"]),
                        "is_user": user_conv,
                        "ts": tr_st["last_ts"],
                    }

        p_convs = len(conv_map)
        p_user_convs = sum(1 for v in conv_map.values() if v.get("is_user", True))
        p_worker_convs = p_convs - p_user_convs
        p_steps = sum(v["steps"] for v in conv_map.values())
        p_in = sum(v["in"] for v in conv_map.values())
        p_cache = sum(v["cache"] for v in conv_map.values())
        p_out = sum(v["out"] for v in conv_map.values())
        p_think = sum(v["think"] for v in conv_map.values())
        p_think_chars = sum(v["think_chars"] for v in conv_map.values())
        p_sub = sum(v["subagents"] for v in conv_map.values())
        p_swarm = sum(v["swarm_workers"] for v in conv_map.values())
        p_wf = sum(v["workflows"] for v in conv_map.values())

        for v in conv_map.values():
            for m_id, tok_sum in v["models"].items():
                global_models[m_id] += tok_sum
            if v["ts"] > 0:
                ym = datetime.datetime.fromtimestamp(v["ts"]).strftime("%Y-%m")
                monthly_buckets[ym]["convs"] += 1
                monthly_buckets[ym]["steps"] += v["steps"]
                monthly_buckets[ym]["in"] += v["in"]
                monthly_buckets[ym]["cache"] += v["cache"]
                monthly_buckets[ym]["out"] += v["out"]

        platforms_out.append({
            "platform": label,
            "conversations": p_convs,
            "user_conversations": p_user_convs,
            "worker_conversations": p_worker_convs,
            "steps": p_steps,
            "input_tokens": p_in,
            "cache_read_tokens": p_cache,
            "output_tokens": p_out,
            "thinking_tokens": p_think,
            "thinking_chars": p_think_chars,
            "subagents_spawned": p_sub,
            "swarm_workers_added": p_swarm,
            "workflows_run": p_wf,
        })

    return {
        "window": "All-Time" if all_time else f"Last {days} Days",
        "platforms": platforms_out,
        "monthly": dict(sorted(monthly_buckets.items())),
        "models": dict(global_models.most_common(10)),
    }


def _fmt_tok(val):
    if val >= 1_000_000_000:
        return f"{val / 1_000_000_000:.2f}B"
    if val >= 1_000_000:
        return f"{val / 1_000_000:.2f}M"
    if val >= 1_000:
        return f"{val / 1_000:.1f}K"
    return str(val)


def print_telemetry_report(report):
    """Render Markdown tables for cross-platform token telemetry."""
    print(f"\n### Cross-Platform Token Telemetry ({report['window']})\n")
    print(
        "| Platform | Convs (User/Worker) | Steps | Input Tokens | Cache Read | "
        "Output Tokens | Workers / Workflows |"
    )
    print("|:---|---:|---:|---:|---:|---:|---:|")
    tot_u = tot_w = tot_s = tot_in = tot_ca = tot_out = tot_sub = tot_wf = 0
    for p in report["platforms"]:
        u_c = p.get("user_conversations", p["conversations"])
        w_c = p.get("worker_conversations", 0)
        wf_c = p.get("workflows_run", 0)
        tot_u += u_c
        tot_w += w_c
        tot_s += p["steps"]
        tot_in += p["input_tokens"]
        tot_ca += p["cache_read_tokens"]
        tot_out += p["output_tokens"]
        tot_sub += p["subagents_spawned"]
        tot_wf += wf_c
        print(
            f"| **{p['platform']}** | {u_c:,} / {w_c:,} | {p['steps']:,} | "
            f"`{_fmt_tok(p['input_tokens'])}` | `{_fmt_tok(p['cache_read_tokens'])}` | "
            f"`{_fmt_tok(p['output_tokens'])}` | {p['subagents_spawned']:,} / {wf_c:,} |"
        )
    tot_prompt = tot_in + tot_ca
    hit_pct = round((tot_ca / float(tot_prompt)) * 100, 1) if tot_prompt > 0 else 0.0
    print(
        f"| **TOTAL** | **{tot_u:,} / {tot_w:,}** | **{tot_s:,}** | **`{_fmt_tok(tot_in)}`** | "
        f"**`{_fmt_tok(tot_ca)}` ({hit_pct}%)** | **`{_fmt_tok(tot_out)}`** | "
        f"**{tot_sub:,} / {tot_wf:,}** |\n"
    )

    if report.get("models"):
        print("#### Top Models\n")
        print("| Model | Tokens (In + Out) |")
        print("|:---|---:|")
        for m_name, m_tok in report["models"].items():
            print(f"| `{m_name}` | `{_fmt_tok(m_tok)}` |")
        print()

    if report["monthly"]:
        print("#### Monthly Breakdown\n")
        print("| Month | Convs | Steps | Input Tokens | Cache Read | Output Tokens |")
        print("|:---|---:|---:|---:|---:|---:|")
        for ym, mb in report["monthly"].items():
            print(
                f"| `{ym}` | {mb['convs']:,} | {mb['steps']:,} | `{_fmt_tok(mb['in'])}` | "
                f"`{_fmt_tok(mb['cache'])}` | `{_fmt_tok(mb['out'])}` |"
            )
        print()


def main():
    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if sys.stderr and hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(
        description="Analyze agent context compaction & cross-session token telemetry"
    )
    parser.add_argument(
        "--conv-id", type=str, default=None, help="Target conversation ID (full UUID or prefix)"
    )
    parser.add_argument(
        "--transcript", type=str, default=None, help="Explicit path to any agent JSONL transcript file"
    )
    parser.add_argument("--json", action="store_true", help="Output raw JSON instead of markdown")
    parser.add_argument(
        "--tokens", action="store_true", help="Include cross-platform token telemetry summary"
    )
    parser.add_argument(
        "--days", type=int, default=None, help="Aggregate cross-platform token telemetry over last N days"
    )
    parser.add_argument(
        "--all-time", action="store_true", help="Aggregate all-time cross-platform token telemetry"
    )
    args = parser.parse_args()

    conv_dir = args.transcript if args.transcript else find_active_conversation_dir(args.conv_id)
    if not conv_dir:
        print("Error: Could not locate active conversation directory or transcript.", file=sys.stderr)
        sys.exit(1)

    metrics = analyze_transcript(conv_dir)
    if not metrics:
        print(f"Error: Could not read transcript logs in {conv_dir}", file=sys.stderr)
        sys.exit(1)

    telemetry = None
    if args.tokens or args.days is not None or args.all_time:
        telemetry = aggregate_cross_platform_telemetry(
            days=args.days if args.days is not None else 30,
            all_time=args.all_time,
        )
        metrics["cross_platform_telemetry"] = telemetry

    if args.json:
        print(json.dumps(metrics, indent=2))
        return

    ckpt_list = (
        ", ".join(f"step {s}" for s in metrics["checkpoint_steps"])
        if metrics["checkpoint_steps"]
        else "none"
    )
    round_str = f"Round {metrics['compaction_round']} ({ckpt_list})"
    status_str = f"{metrics['level_icon']} {metrics['health']}"
    window_str = (
        f"{metrics['steps_since_compaction']} steps "
        f"(~{metrics['window_fill_pct']}% of ~{ESTIMATED_STEPS_PER_COMPACTION}-step window)"
    )
    tok_str = (
        f"`{_fmt_tok(metrics['input_tokens'])}` in • "
        f"`{_fmt_tok(metrics['cache_read_tokens'])}` cache ({metrics['cache_hit_pct']}%) • "
        f"`{_fmt_tok(metrics['output_tokens'])}` out"
    )
    step_fill_str = (
        f"`{_fmt_tok(metrics['latest_step_prompt_tokens'])}` latest • "
        f"`{_fmt_tok(metrics['peak_step_prompt_tokens'])}` peak"
    )
    sub_str = (
        f"{metrics['user_inputs']} prompts • {metrics['subagents_spawned']} workers "
        f"({metrics['direct_subagents']} subagents, {metrics['swarm_workers_added']} swarm) • "
        f"{metrics['workflows_run']} workflows"
    )

    print("\n### Context & Compaction Scorecard\n")
    print("| Metric | Value | Status |")
    print("|:---|:---|:---:|")
    print(f"| **Compaction Round** | {round_str} | {status_str} |")
    print(f"| **Steps Since Last Compaction** | {window_str} | — |")
    print(f"| **Step Prompt Fill (Latest / Peak)** | {step_fill_str} | — |")
    print(f"| **Total Session Steps** | {metrics['total_steps']} steps | — |")
    print(f"| **User Prompts / Workers** | {sub_str} | — |")
    print(f"| **Session Tokens (In / Cache / Out)** | {tok_str} | — |")
    if metrics.get("model"):
        print(f"| **Active Model** | `{metrics['model']}` | — |")
    if "thinking_tokens" in metrics:
        print(f"| **Thinking Telemetry** | `{_fmt_tok(metrics['thinking_tokens'])}` tokens | — |")
    elif metrics.get("thinking_chars", 0) > 0:
        print(f"| **Thinking Telemetry** | `{_fmt_tok(metrics['thinking_chars'])}` chars (JSONL text) | — |")
    print(f"| **Conversation ID** | `{metrics['conv_id'][:8]}...` | — |\n")
    print(f"**Diagnostic Assessment**: {metrics['risk_desc']}\n")
    print(f"**Recommendation**: {metrics['recommendation']}\n")

    if telemetry:
        print_telemetry_report(telemetry)

    if metrics["action"] in ("PREPARE_TRANSITION", "START_NEW_CHAT"):
        print(
            "👉 **Next Step**: Run `/xkickoff` to verify document synchronization, "
            "review next-phase options, and generate a pristine prompt for your fresh conversation.\n"
        )


if __name__ == "__main__":
    main()
