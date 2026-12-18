#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Context Compaction & Token Telemetry Diagnostic Helper (check_context.py)
Analyzes active AI agent conversation transcripts (Antigravity, Claude Code, Codex,
or generic JSONL) and companion SQLite step databases via safe read-only WAL URI
mode to report a decoupled 2-Axis Memory Health Scorecard (Cumulative Compaction
Drift x Active Window Pressure [Token-First]), Axis-3 Transport Hygiene, and
cross-platform token telemetry (--tokens, --days N, --all-time).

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
from pathlib import Path  # noqa: E402
import re  # noqa: E402
import sqlite3  # noqa: E402
import time  # noqa: E402

TRANSPORT_ELEVATED_BYTES = 10 * 1024 * 1024  # 10 MiB advisory threshold
TRANSPORT_HEAVY_BYTES = 50 * 1024 * 1024     # 50 MiB advisory threshold

PRESSURE_MODERATE_PCT = 60.0
PRESSURE_HIGH_PCT = 75.0
PRESSURE_IMMINENT_PCT = 90.0


def _is_valid_model_name(model_str):
    """Return True if model_str is a genuine model identifier (not empty/unknown/<synthetic>)."""
    if not isinstance(model_str, str):
        return False
    cleaned = model_str.strip()
    if not cleaned:
        return False
    if cleaned.lower() == "unknown":
        return False
    if cleaned.startswith("<") and cleaned.endswith(">"):
        return False
    return True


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
# Safe Read-Only SQLite Conditional WAL URI Opener
# ---------------------------------------------------------------------------
def _open_sqlite_readonly(db_path):
    """Open SQLite strictly read-only without creating WAL/SHM sidecars on archived DBs.

    - Resolves symlinks once so URI and ``-wal`` paths always agree.
    - When a companion ``.db-wal`` exists with size > 0 bytes (active live session),
      opens with ``?mode=ro`` and runs an eager read probe so uncheckpointed live rows
      are visible while read-only dirs or corrupt WALs cleanly fall back to
      ``?mode=ro&immutable=1``.
    - When ``.db-wal`` is absent or 0 bytes (archived DB), opens strictly with
      ``?mode=ro&immutable=1`` so zero sidecar files or mtime bumps occur.
    """
    resolved = Path(db_path).resolve()
    uri_base = resolved.as_uri()
    wal_path = str(resolved) + "-wal"
    try:
        has_live_wal = os.path.isfile(wal_path) and os.path.getsize(wal_path) > 0
    except OSError:
        has_live_wal = False

    if has_live_wal:
        conn = None
        try:
            conn = sqlite3.connect(f"{uri_base}?mode=ro", uri=True, timeout=1.5)
            conn.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone()
            return conn, "ro_live_wal"
        except (sqlite3.OperationalError, sqlite3.DatabaseError):
            if conn is not None:
                try:
                    conn.close()
                except sqlite3.Error:
                    pass
            conn = sqlite3.connect(f"{uri_base}?mode=ro&immutable=1", uri=True, timeout=1.5)
            return conn, "ro_immutable_fallback"

    conn = sqlite3.connect(f"{uri_base}?mode=ro&immutable=1", uri=True, timeout=1.5)
    return conn, "ro_immutable"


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
    """Extract canonical token, compaction, and model-enum telemetry from conversations/<id>.db."""
    stats = {
        "steps": 0,
        "max_idx": -1,
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_read_tokens": 0,
        "thinking_tokens": 0,
        "response_tokens": 0,
        "latest_step_prompt_tokens": 0,
        "active_prompt_tokens": None,
        "peak_step_prompt_tokens": 0,
        "active_turns_since_compaction": 0,
        "checkpoint_steps": [],
        "pre_compaction_peaks": [],
        "first_ts": 0,
        "last_ts": 0,
        "models": collections.Counter(),
        "enum_tokens": collections.Counter(),
        "idx_to_enum": {},
        "latest_model_enum": None,
        "latest_model_str": None,
        "open_mode": None,
        "has_full_schema": False,
    }
    if not os.path.isfile(db_path):
        return stats

    conn = None
    try:
        conn, open_mode = _open_sqlite_readonly(db_path)
        stats["open_mode"] = open_mode
        cur = conn.cursor()
        has_full_schema = True
        try:
            cur.execute("SELECT idx, step_type, metadata FROM steps ORDER BY idx")
            rows = cur.fetchall()
        except sqlite3.OperationalError:
            has_full_schema = False
            cur.execute("SELECT metadata FROM steps WHERE metadata IS NOT NULL")
            rows = [(i, 0, meta) for i, (meta,) in enumerate(cur.fetchall())]
        stats["has_full_schema"] = has_full_schema

        prev_non_ckpt_prompt = 0
        prev_non_ckpt_enum = None
        prev_non_ckpt_model_str = None
        fallback_ckpt_peak = 0

        for row_pos, (idx, step_type, meta) in enumerate(rows):
            stats["steps"] += 1
            step_idx = idx if (has_full_schema and isinstance(idx, int)) else row_pos
            if step_idx > stats["max_idx"]:
                stats["max_idx"] = step_idx

            in_tok = out_tok = cache_tok = think_tok = resp_tok = 0
            model_enum = None
            model_str = None

            if isinstance(meta, (bytes, bytearray)):
                top = _parse_proto(meta)
                if 1 in top and isinstance(top[1][0], (bytes, bytearray)):
                    ts_msg = _parse_proto(top[1][0])
                    sec = ts_msg.get(1, [0])[0]
                    if sec > 1_500_000_000:
                        if stats["first_ts"] == 0 or sec < stats["first_ts"]:
                            stats["first_ts"] = sec
                        if sec > stats["last_ts"]:
                            stats["last_ts"] = sec
                if 9 in top and isinstance(top[9][0], (bytes, bytearray)):
                    tok_msg = _parse_proto(top[9][0])
                    in_tok = int(tok_msg.get(2, [0])[0] or 0)
                    out_tok = int(tok_msg.get(3, [0])[0] or 0)
                    cache_tok = int(tok_msg.get(5, [0])[0] or 0)
                    think_tok = int(tok_msg.get(9, [0])[0] or 0)
                    resp_tok = int(tok_msg.get(10, [0])[0] or 0)
                    raw_m1 = tok_msg.get(1, [None])[0]
                    if isinstance(raw_m1, (bytes, bytearray)):
                        decoded = raw_m1.decode("utf-8", errors="ignore").strip()
                        if _is_valid_model_name(decoded):
                            model_str = decoded
                    elif isinstance(raw_m1, int) and not isinstance(raw_m1, bool) and raw_m1 > 0:
                        model_enum = raw_m1

            stats["input_tokens"] += in_tok
            stats["output_tokens"] += out_tok
            stats["cache_read_tokens"] += cache_tok
            stats["thinking_tokens"] += think_tok
            stats["response_tokens"] += resp_tok

            if model_str:
                stats["models"][model_str] += in_tok + out_tok
            if model_enum is not None:
                stats["idx_to_enum"][step_idx] = model_enum
                stats["enum_tokens"][model_enum] += in_tok + out_tok

            step_prompt = in_tok + cache_tok
            # Exact 100% bijection: step_type==23 with prompt_tokens>0 is a real compaction;
            # step_type==23 with prompt_tokens==0 is a Browser Session Checkpoint.
            if has_full_schema and step_type == 23:
                if step_prompt > 0:
                    stats["checkpoint_steps"].append(step_idx + 1)
                    peak_val = prev_non_ckpt_prompt if prev_non_ckpt_prompt > 0 else step_prompt
                    stats["pre_compaction_peaks"].append(
                        (prev_non_ckpt_enum, prev_non_ckpt_model_str, peak_val)
                    )
                    if step_prompt > fallback_ckpt_peak:
                        fallback_ckpt_peak = step_prompt
                    stats["active_prompt_tokens"] = None
                    stats["active_turns_since_compaction"] = 0
                continue

            if step_prompt > 0:
                stats["active_prompt_tokens"] = step_prompt
                stats["latest_step_prompt_tokens"] = step_prompt
                stats["active_turns_since_compaction"] += 1
                prev_non_ckpt_prompt = step_prompt
                if model_enum is not None:
                    prev_non_ckpt_enum = model_enum
                    stats["latest_model_enum"] = model_enum
                if model_str:
                    prev_non_ckpt_model_str = model_str
                    stats["latest_model_str"] = model_str
                if step_prompt > stats["peak_step_prompt_tokens"]:
                    stats["peak_step_prompt_tokens"] = step_prompt

        if stats["peak_step_prompt_tokens"] == 0 and fallback_ckpt_peak > 0:
            stats["peak_step_prompt_tokens"] = fallback_ckpt_peak
        if stats["active_prompt_tokens"] is None:
            stats["latest_step_prompt_tokens"] = 0
    except Exception:
        return stats
    finally:
        if conn is not None:
            try:
                conn.close()
            except sqlite3.Error:
                pass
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
        if name in ("invoke_subagent", "Task", "Agent"):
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

    if conv_id is not None:
        cid = str(conv_id).strip()
        if not cid or cid in (".", "..") or "/" in cid or "\\" in cid or ".." in cid:
            return None
        # Exact match across all platform brain directories first
        for bdir in brain_dirs:
            target = os.path.join(bdir, cid)
            if os.path.isdir(target):
                return target
        # Deterministic sorted prefix match across all platform brain directories
        for bdir in brain_dirs:
            try:
                names = sorted(os.listdir(bdir))
            except OSError:
                continue
            for d in names:
                if not d.startswith(".") and d.startswith(cid):
                    candidate = os.path.join(bdir, d)
                    if os.path.isdir(candidate):
                        return candidate
        return None

    # Fast-path: rank recent conversation IDs via flat scandir on conversations/*.db(nonzero .db-wal) + brain/*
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
                            try:
                                st = entry.stat()
                            except OSError:
                                continue
                            # Ignore 0-byte WAL sidecar artifacts so archived DBs never hijack live rank
                            if st.st_size == 0:
                                continue
                            cid = name[:-7]
                            mt = st.st_mtime
                        elif name.endswith(".db"):
                            try:
                                mt = entry.stat().st_mtime
                            except OSError:
                                continue
                            cid = name[:-3]
                        else:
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


# ---------------------------------------------------------------------------
# Multi-Agent Dialect Detection & Normalized Adapters
# ---------------------------------------------------------------------------
_CODEX_TYPES = frozenset({
    "session_meta", "turn_context", "response_item", "event_msg", "compacted", "world_state",
})
_CLAUDE_TYPES = frozenset({
    "assistant", "user", "system", "queue-operation", "file-history-snapshot",
    "file-history-delta", "ai-title", "last-prompt", "attachment", "summary",
})
_AG_TYPES = frozenset({
    "USER_INPUT", "PLANNER_RESPONSE", "GENERIC", "CHECKPOINT", "SYSTEM_MESSAGE", "ERROR_MESSAGE",
})


def _detect_transcript_dialect(transcript_path):
    """Detect whether transcript_path is antigravity, claude_code, codex, or generic JSONL."""
    ag_hits = claude_hits = codex_hits = 0
    seen = 0
    try:
        with open(transcript_path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                if not isinstance(obj, dict):
                    continue
                seen += 1
                mtype = obj.get("type", "")
                if mtype in _CODEX_TYPES and (
                    isinstance(obj.get("payload"), dict) or mtype == "compacted"
                ):
                    codex_hits += 1
                elif mtype in _AG_TYPES or "step_index" in obj:
                    ag_hits += 1
                elif (
                    mtype in _CLAUDE_TYPES
                    and (
                        isinstance(obj.get("message"), dict)
                        or "sessionId" in obj
                        or "requestId" in obj
                        or obj.get("subtype") == "compact_boundary"
                        or mtype in ("queue-operation", "file-history-snapshot", "ai-title", "attachment")
                    )
                ):
                    claude_hits += 1
                if seen >= 40 and max(ag_hits, claude_hits, codex_hits) >= 2:
                    break
    except OSError:
        return "generic"

    if codex_hits > 0 and codex_hits >= claude_hits and codex_hits >= ag_hits:
        return "codex"
    if claude_hits > 0 and claude_hits >= ag_hits:
        return "claude_code"
    if ag_hits > 0:
        return "antigravity"
    return "generic"


def _is_antigravity_compaction(data, step_prompt):
    """Return True strictly for genuine compaction checkpoints (never Browser Session Checkpoints)."""
    msg_type = data.get("type", "")
    source = data.get("source", "")
    content = str(data.get("content", ""))
    lstrip_content = content.lstrip()
    if lstrip_content.startswith("# Browser Session Checkpoint"):
        return False
    if msg_type == "compaction":
        return True
    if msg_type == "CHECKPOINT":
        if lstrip_content.startswith("# Resuming from a compaction"):
            return True
        if step_prompt > 0 and not lstrip_content.startswith("# Browser"):
            return True
        return False
    if (
        source == "SYSTEM"
        and msg_type != "SYSTEM_MESSAGE"
        and lstrip_content.startswith("# Resuming from a compaction")
    ):
        return True
    return False


def _parse_antigravity_or_generic_jsonl(transcript_path, dialect):
    """Parse Antigravity or generic JSONL with compact Stack-Rewind deduplication."""
    # Compact stack tuple avoids buffering multi-MB tool outputs in RAM:
    # (si, msg_type, step_in, step_out, step_cache, think_tok, think_chars,
    #  is_ckpt, is_user_input, model_cand, d_sub, s_wrk, wf)
    stack = []
    raw_lines = 0
    had_rewinds = False
    first_sidx = None
    seen_sidx = set()

    with open(transcript_path, "r", encoding="utf-8", errors="replace") as f:
        for line_num, line in enumerate(f, 1):
            raw_lines = line_num
            try:
                data = json.loads(line)
            except Exception:
                continue
            if not isinstance(data, dict):
                continue

            msg_type = data.get("type", "")
            source = data.get("source", "")
            step_in = int(data.get("input_tokens", 0) or 0)
            step_out = int(data.get("output_tokens", 0) or 0)
            step_cache = int(data.get("cache_read_tokens", 0) or 0)
            step_prompt = step_in + step_cache

            raw_think_tok = data.get("thinking_tokens")
            think_tok = (
                raw_think_tok
                if isinstance(raw_think_tok, int) and not isinstance(raw_think_tok, bool)
                else None
            )
            raw_thinking = data.get("thinking")
            think_chars = len(raw_thinking) if isinstance(raw_thinking, str) and raw_thinking else 0
            is_ckpt = _is_antigravity_compaction(data, step_prompt)
            is_user_input = (
                (msg_type == "USER_INPUT" and source == "USER_EXPLICIT")
                or (msg_type == "user" and not data.get("isSidechain"))
            )
            model_cand = None
            if msg_type == "PLANNER_RESPONSE" or (dialect == "generic" and data.get("model")):
                cand = str(data.get("model") or "").strip()
                if _is_valid_model_name(cand):
                    model_cand = cand
            if msg_type == "PLANNER_RESPONSE":
                d_sub, s_wrk, wf = _count_orchestration_calls(data.get("tool_calls"))
            else:
                d_sub = s_wrk = wf = 0

            si = data.get("step_index")
            if isinstance(si, int) and not isinstance(si, bool):
                if first_sidx is None:
                    first_sidx = si
                if si in seen_sidx:
                    had_rewinds = True
                seen_sidx.add(si)
                while stack and stack[-1][0] is not None and stack[-1][0] >= si:
                    stack.pop()
                    had_rewinds = True
                rec_si = si
            else:
                rec_si = None

            stack.append((
                rec_si, msg_type, step_in, step_out, step_cache, think_tok, think_chars,
                is_ckpt, is_user_input, model_cand, d_sub, s_wrk, wf,
            ))

    if stack and stack[-1][0] is not None:
        total_steps = max(len(stack), stack[-1][0] + 1)
    else:
        total_steps = len(stack) if stack else raw_lines
    user_inputs = 0
    direct_subagents = 0
    swarm_workers_added = 0
    workflows_run = 0
    compaction_checkpoints = []
    pre_compaction_peaks = []
    input_tokens = 0
    output_tokens = 0
    cache_read_tokens = 0
    thinking_tokens = 0
    has_thinking_tokens = False
    thinking_chars = 0
    active_prompt_tokens = None
    peak_step_prompt_tokens = 0
    active_turns_since_compaction = 0
    models = collections.Counter()
    active_model = None
    sidx_to_model = {}
    prev_non_ckpt_prompt = 0
    prev_non_ckpt_model = None
    fallback_ckpt_peak = 0
    post_idx_events = []

    for pos, item in enumerate(stack, 1):
        (
            si, msg_type, step_in, step_out, step_cache, think_tok, think_c,
            is_ckpt, is_user_input, model_str, d_sub, s_wrk, wf,
        ) = item
        input_tokens += step_in
        output_tokens += step_out
        cache_read_tokens += step_cache
        step_prompt = step_in + step_cache

        if think_tok is not None:
            thinking_tokens += think_tok
            has_thinking_tokens = True
        thinking_chars += think_c

        if is_user_input:
            user_inputs += 1

        step_id_1based = (si + 1) if si is not None else pos

        if is_ckpt:
            compaction_checkpoints.append(step_id_1based)
            peak_val = prev_non_ckpt_prompt if prev_non_ckpt_prompt > 0 else step_prompt
            if peak_val > 0:
                pre_compaction_peaks.append((prev_non_ckpt_model, peak_val))
            if step_prompt > fallback_ckpt_peak:
                fallback_ckpt_peak = step_prompt
            active_prompt_tokens = None
            active_turns_since_compaction = 0
            if si is not None:
                post_idx_events.append((si, True, step_in, step_out, step_cache, think_tok, None))
            continue

        if model_str:
            models[model_str] += step_in + step_out
            active_model = model_str
            if si is not None:
                sidx_to_model[si] = model_str

        direct_subagents += d_sub
        swarm_workers_added += s_wrk
        workflows_run += wf

        is_llm_turn = (
            msg_type == "PLANNER_RESPONSE"
            or (dialect == "generic" and msg_type == "assistant")
            or step_prompt > 0
            or step_out > 0
        )
        if is_llm_turn:
            active_turns_since_compaction += 1
            if step_prompt > 0:
                active_prompt_tokens = step_prompt
                prev_non_ckpt_prompt = step_prompt
                if model_str:
                    prev_non_ckpt_model = model_str
                if step_prompt > peak_step_prompt_tokens:
                    peak_step_prompt_tokens = step_prompt
            if si is not None:
                post_idx_events.append((si, False, step_in, step_out, step_cache, think_tok, model_str))

    if peak_step_prompt_tokens == 0 and fallback_ckpt_peak > 0:
        peak_step_prompt_tokens = fallback_ckpt_peak

    return {
        "conv_id": None,
        "dialect": dialect,
        "total_steps": total_steps,
        "user_inputs": user_inputs,
        "direct_subagents": direct_subagents,
        "swarm_workers_added": swarm_workers_added,
        "workflows_run": workflows_run,
        "checkpoint_steps": compaction_checkpoints,
        "pre_compaction_peaks": pre_compaction_peaks,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "cache_read_tokens": cache_read_tokens,
        "thinking_tokens": thinking_tokens,
        "has_thinking_tokens": has_thinking_tokens,
        "thinking_chars": thinking_chars,
        "active_prompt_tokens": active_prompt_tokens,
        "peak_step_prompt_tokens": peak_step_prompt_tokens,
        "active_turns_since_compaction": active_turns_since_compaction,
        "models": models,
        "active_model": active_model,
        "sidx_to_model": sidx_to_model,
        "first_sidx": first_sidx,
        "had_rewinds": had_rewinds,
        "post_idx_events": post_idx_events,
        "native_window_tokens": None,
    }


def _is_claude_tool_result_frame(data):
    """Return True if a Claude Code type=='user' record carries tool_result frames rather than human input."""
    msg = data.get("message")
    if not isinstance(msg, dict):
        return False
    content = msg.get("content")
    if isinstance(content, list):
        return any(isinstance(blk, dict) and blk.get("type") == "tool_result" for blk in content)
    return False


def _parse_claude_code_jsonl(transcript_path):
    """Parse Claude Code JSONL with message.id streaming dedup, Agent/Task counting, and UL-04 conservation."""
    total_steps = 0
    conv_id = None
    user_inputs = 0
    direct_subagents = 0
    workflows_run = 0
    thinking_chars = 0
    ckpt_lines = []
    seen_tool_ids = set()
    msg_map = {}

    with open(transcript_path, "r", encoding="utf-8", errors="replace") as f:
        for line_num, line in enumerate(f, 1):
            total_steps = line_num
            try:
                data = json.loads(line)
            except Exception:
                continue
            if not isinstance(data, dict):
                continue

            if conv_id is None and isinstance(data.get("sessionId"), str) and data["sessionId"].strip():
                conv_id = data["sessionId"].strip()

            mtype = data.get("type", "")
            subtype = data.get("subtype", "")

            if subtype == "compact_boundary":
                ckpt_lines.append(line_num)
                continue

            if mtype == "user" and not data.get("isSidechain"):
                if not _is_claude_tool_result_frame(data):
                    user_inputs += 1
                continue

            if mtype == "assistant":
                msg = data.get("message")
                if not isinstance(msg, dict):
                    continue
                msg_id = msg.get("id") or data.get("requestId") or f"__line_{line_num}"
                raw_model = str(msg.get("model") or "").strip()
                model_str = raw_model if _is_valid_model_name(raw_model) else None

                usage = msg.get("usage")
                if isinstance(usage, dict):
                    u_in = int(usage.get("input_tokens", 0) or 0)
                    u_cc = int(usage.get("cache_creation_input_tokens", 0) or 0)
                    u_cr = int(usage.get("cache_read_input_tokens", 0) or 0)
                    u_out = int(usage.get("output_tokens", 0) or 0)
                else:
                    u_in = u_cc = u_cr = u_out = 0

                step_in = u_in + u_cc
                step_prompt = step_in + u_cr
                is_sidechain = bool(data.get("isSidechain"))

                prev = msg_map.get(msg_id)
                if prev is None:
                    msg_map[msg_id] = {
                        "line": line_num,
                        "step_in": step_in,
                        "step_cache": u_cr,
                        "step_out": u_out,
                        "step_prompt": step_prompt,
                        "model": model_str,
                        "is_sidechain": is_sidechain,
                    }
                else:
                    # Preserve per-field max across streaming chunks so partial final chunks never zero inputs
                    prev["step_in"] = max(prev["step_in"], step_in)
                    prev["step_cache"] = max(prev["step_cache"], u_cr)
                    prev["step_out"] = max(prev["step_out"], u_out)
                    prev["step_prompt"] = prev["step_in"] + prev["step_cache"]
                    if not is_sidechain:
                        prev["is_sidechain"] = False
                    if model_str and not prev["model"]:
                        prev["model"] = model_str

                content = msg.get("content")
                if isinstance(content, list):
                    for blk_idx, blk in enumerate(content):
                        if not isinstance(blk, dict):
                            continue
                        btype = blk.get("type")
                        if btype == "thinking":
                            th_txt = blk.get("thinking")
                            if isinstance(th_txt, str) and th_txt:
                                thinking_chars += len(th_txt)
                        elif btype == "tool_use":
                            tid = blk.get("id") or f"{msg_id}:{blk_idx}"
                            if tid in seen_tool_ids:
                                continue
                            seen_tool_ids.add(tid)
                            tname = blk.get("name", "")
                            if tname in ("Task", "Agent", "invoke_subagent"):
                                direct_subagents += 1
                            elif tname == "run_workflow":
                                workflows_run += 1

    # Replay deduplicated messages and compact_boundary lines in exact chronological order
    events = [(ln, 0, None) for ln in ckpt_lines]
    for rec in msg_map.values():
        events.append((rec["line"], 1, rec))
    events.sort(key=lambda x: (x[0], x[1]))

    input_tokens = 0
    output_tokens = 0
    cache_read_tokens = 0
    active_prompt_tokens = None
    peak_step_prompt_tokens = 0
    active_turns_since_compaction = 0
    compaction_checkpoints = []
    pre_compaction_peaks = []
    models = collections.Counter()
    active_model = None
    prev_prompt = 0
    prev_model = None

    has_main_frames = any(not rec["is_sidechain"] for rec in msg_map.values())

    for ln, kind, rec in events:
        if kind == 0:
            compaction_checkpoints.append(ln)
            if prev_prompt > 0:
                pre_compaction_peaks.append((prev_model, prev_prompt))
            active_prompt_tokens = None
            active_turns_since_compaction = 0
            continue

        s_in = rec["step_in"]
        s_cr = rec["step_cache"]
        s_out = rec["step_out"]
        s_prompt = rec["step_prompt"]
        m_str = rec["model"]
        is_sc = rec["is_sidechain"]

        input_tokens += s_in
        cache_read_tokens += s_cr
        output_tokens += s_out
        if m_str:
            models[m_str] += s_in + s_out

        # Isolate sidechain subagent frames from main-thread active window occupancy when main frames exist
        if has_main_frames and is_sc:
            continue

        if m_str:
            active_model = m_str

        # Skip pure synthetic 0-token frames when tracking active prompt occupancy
        if s_prompt > 0 or s_out > 0 or m_str is not None:
            active_turns_since_compaction += 1
            if s_prompt > 0:
                active_prompt_tokens = s_prompt
                prev_prompt = s_prompt
                if m_str:
                    prev_model = m_str
                if s_prompt > peak_step_prompt_tokens:
                    peak_step_prompt_tokens = s_prompt

    if conv_id is None:
        conv_id = Path(transcript_path).stem

    return {
        "conv_id": conv_id,
        "dialect": "claude_code",
        "total_steps": total_steps,
        "user_inputs": user_inputs,
        "direct_subagents": direct_subagents,
        "swarm_workers_added": 0,
        "workflows_run": workflows_run,
        "checkpoint_steps": compaction_checkpoints,
        "pre_compaction_peaks": pre_compaction_peaks,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "cache_read_tokens": cache_read_tokens,
        "thinking_tokens": 0,
        "has_thinking_tokens": False,
        "thinking_chars": thinking_chars,
        "active_prompt_tokens": active_prompt_tokens,
        "peak_step_prompt_tokens": peak_step_prompt_tokens,
        "active_turns_since_compaction": active_turns_since_compaction,
        "models": models,
        "active_model": active_model,
        "sidx_to_model": {},
        "first_sidx": 0,
        "had_rewinds": False,
        "post_idx_events": [],
        "native_window_tokens": None,
    }


def _parse_codex_jsonl(transcript_path):
    """Parse Codex rollout JSONL with inclusive input_tokens normalization and native mcw."""
    total_steps = 0
    conv_id = None
    user_inputs = 0
    direct_subagents = 0
    native_window_tokens = None
    current_model = None
    active_model = None
    models = collections.Counter()
    turn_model_counts = collections.Counter()

    compacted_lines = []
    ctx_compacted_lines = []
    events = []  # (line_num, kind, data)

    # Segment-safe cumulative total_token_usage accumulation (handles zero-reset and resumed resets)
    seg_in_incl = seg_cached = seg_out = seg_reason = seg_total = 0
    acc_in_incl = acc_cached = acc_out = acc_reason = 0
    has_ttu = False

    with open(transcript_path, "r", encoding="utf-8", errors="replace") as f:
        for line_num, line in enumerate(f, 1):
            total_steps = line_num
            try:
                data = json.loads(line)
            except Exception:
                continue
            if not isinstance(data, dict):
                continue

            mtype = data.get("type", "")
            payload = data.get("payload") if isinstance(data.get("payload"), dict) else {}

            if mtype == "session_meta":
                sid = payload.get("id")
                if conv_id is None and isinstance(sid, str) and sid.strip():
                    conv_id = sid.strip()
            elif mtype == "turn_context":
                m_raw = str(payload.get("model") or "").strip()
                if _is_valid_model_name(m_raw):
                    current_model = m_raw
                    active_model = m_raw
                    turn_model_counts[m_raw] += 1
            elif mtype == "compacted":
                compacted_lines.append(line_num)
                events.append((line_num, "compacted", current_model))
            elif mtype == "event_msg":
                ev_type = payload.get("type", "")
                if ev_type == "user_message":
                    user_inputs += 1
                elif ev_type == "agent_message":
                    events.append((line_num, "agent_message", None))
                elif ev_type == "context_compacted":
                    ctx_compacted_lines.append(line_num)
                    events.append((line_num, "context_compacted", current_model))
                elif ev_type == "token_count":
                    info = payload.get("info")
                    if not isinstance(info, dict):
                        continue
                    mcw = info.get("model_context_window")
                    if isinstance(mcw, int) and not isinstance(mcw, bool) and mcw > 0:
                        native_window_tokens = mcw

                    ltu = info.get("last_token_usage")
                    ttu = info.get("total_token_usage")

                    is_new_turn = False
                    delta_weight = 0
                    if isinstance(ttu, dict):
                        has_ttu = True
                        t_in = int(ttu.get("input_tokens", 0) or 0)
                        t_ca = int(ttu.get("cached_input_tokens", 0) or 0)
                        t_out = int(ttu.get("output_tokens", 0) or 0)
                        t_rs = int(ttu.get("reasoning_output_tokens", 0) or 0)
                        t_tot = int(ttu.get("total_tokens", 0) or (t_in + t_out))
                        if t_tot < seg_total:
                            # Resumed counter reset: bank prior segment before starting new segment
                            acc_in_incl += seg_in_incl
                            acc_cached += seg_cached
                            acc_out += seg_out
                            acc_reason += seg_reason
                            seg_in_incl = seg_cached = seg_out = seg_reason = seg_total = 0
                        if t_tot > seg_total:
                            is_new_turn = True
                            prev_unc = max(0, seg_in_incl - seg_cached)
                            cur_unc = max(0, t_in - t_ca)
                            delta_weight = max(0, cur_unc - prev_unc) + max(0, t_out - seg_out)
                            if current_model and delta_weight > 0:
                                models[current_model] += delta_weight
                            seg_in_incl = t_in
                            seg_cached = t_ca
                            seg_out = t_out
                            seg_reason = t_rs
                            seg_total = t_tot
                    elif isinstance(ltu, dict):
                        is_new_turn = True

                    if isinstance(ltu, dict) and is_new_turn:
                        # Codex last_token_usage.input_tokens is INCLUSIVE of cached_input_tokens
                        last_prompt = int(ltu.get("input_tokens", 0) or 0)
                        l_ca = int(ltu.get("cached_input_tokens", 0) or 0)
                        l_out = int(ltu.get("output_tokens", 0) or 0)
                        l_rs = int(ltu.get("reasoning_output_tokens", 0) or 0)
                        if last_prompt > 0 or l_out > 0:
                            events.append((line_num, "turn", (last_prompt, l_ca, l_out, l_rs, current_model)))

    total_in_incl = acc_in_incl + seg_in_incl
    total_cached = acc_cached + seg_cached
    total_out = acc_out + seg_out
    total_reason = acc_reason + seg_reason

    # Fallback if a minimal Codex log only provided last_token_usage without total_token_usage
    if not has_ttu:
        for _ln, kind, payload_val in events:
            if kind == "turn":
                l_in, l_ca, l_out, l_rs, m_str = payload_val
                total_in_incl += l_in
                total_cached += l_ca
                total_out += l_out
                total_reason += l_rs
                if m_str:
                    models[m_str] += max(0, l_in - l_ca) + l_out

    # Normalize Codex inclusive input_tokens into Antigravity-compatible exclusive input_tokens
    # so input_tokens + cache_read_tokens == total_in_incl and cache_hit_pct is exact (UL-04).
    uncached_input = max(0, total_in_incl - total_cached)
    if not models and turn_model_counts:
        models.update(turn_model_counts)

    compaction_checkpoints = []
    pre_compaction_peaks = []
    active_prompt_tokens = None
    peak_step_prompt_tokens = 0
    active_turns_since_compaction = 0
    prev_prompt = 0
    prev_model = None
    paired_suppress = None

    has_turn_tokens = any(kind == "turn" for _, kind, _ in events)
    for ln, kind, val in events:
        if kind in ("compacted", "context_compacted"):
            # Per-boundary dedup: Codex emits compacted + context_compacted in 1-to-1 pairs
            # with 0 intervening turns, while still honoring any unpaired event of either type.
            if paired_suppress == kind:
                paired_suppress = None
                continue
            paired_suppress = "context_compacted" if kind == "compacted" else "compacted"
            compaction_checkpoints.append(ln)
            if prev_prompt > 0:
                pre_compaction_peaks.append((prev_model, prev_prompt))
            active_prompt_tokens = None
            active_turns_since_compaction = 0
        elif kind == "turn":
            paired_suppress = None
            step_prompt, _l_ca, _l_out, _l_rs, m_str = val
            active_turns_since_compaction += 1
            if step_prompt > 0:
                active_prompt_tokens = step_prompt
                prev_prompt = step_prompt
                if m_str:
                    prev_model = m_str
                if step_prompt > peak_step_prompt_tokens:
                    peak_step_prompt_tokens = step_prompt
        elif kind == "agent_message" and not has_turn_tokens:
            paired_suppress = None
            active_turns_since_compaction += 1

    if conv_id is None:
        conv_id = Path(transcript_path).stem

    return {
        "conv_id": conv_id,
        "dialect": "codex",
        "total_steps": total_steps,
        "user_inputs": user_inputs,
        "direct_subagents": direct_subagents,
        "swarm_workers_added": 0,
        "workflows_run": 0,
        "checkpoint_steps": compaction_checkpoints,
        "pre_compaction_peaks": pre_compaction_peaks,
        "input_tokens": uncached_input,
        "output_tokens": total_out,
        "cache_read_tokens": total_cached,
        "thinking_tokens": total_reason,
        "has_thinking_tokens": total_reason > 0,
        "thinking_chars": 0,
        "active_prompt_tokens": active_prompt_tokens,
        "peak_step_prompt_tokens": peak_step_prompt_tokens,
        "active_turns_since_compaction": active_turns_since_compaction,
        "models": models,
        "active_model": active_model,
        "sidx_to_model": {},
        "first_sidx": 0,
        "had_rewinds": False,
        "post_idx_events": [],
        "native_window_tokens": native_window_tokens,
    }


# ---------------------------------------------------------------------------
# Vector B+ Decoupled 2-Axis Health Rubric & Calibration
# ---------------------------------------------------------------------------
def _calibrate_window_ceiling(
    compaction_round,
    active_model,
    pre_compaction_peaks,
    window_tokens_override=None,
    native_window_tokens=None,
):
    """Resolve (window_ceiling_tokens, calibration_source) along the Vector B+ priority ladder."""
    if window_tokens_override is not None and window_tokens_override > 0:
        return int(window_tokens_override), "cli_override"
    if native_window_tokens is not None and native_window_tokens > 0:
        return int(native_window_tokens), "native_window"
    if compaction_round >= 1 and pre_compaction_peaks:
        if active_model:
            model_peaks = [p for m, p in pre_compaction_peaks if m == active_model and p > 0]
            if model_peaks:
                return int(max(model_peaks)), "in_session_peak"
        all_peaks = [p for _, p in pre_compaction_peaks if p > 0]
        if all_peaks:
            # Disclose session-max fallback whenever active_model is known but no peak matched it
            if active_model:
                return int(max(all_peaks)), "in_session_peak_session_fallback"
            return int(max(all_peaks)), "in_session_peak"
    return None, None


def _evaluate_vector_b_plus(
    compaction_round,
    active_prompt_tokens,
    active_turns_since_compaction,
    peak_step_prompt_tokens,
    input_tokens,
    cache_read_tokens,
    window_ceiling_tokens,
    calibration_source,
    transport_bytes,
):
    """Evaluate Axis-1 Drift, Axis-2 Token-First Active Pressure, and Axis-3 Transport Hygiene."""
    # Axis 1: Cumulative Compaction Drift
    if compaction_round == 0:
        drift_level = "NONE"
    elif compaction_round == 1:
        drift_level = "LOW"
    elif compaction_round == 2:
        drift_level = "MODERATE"
    else:
        drift_level = "HIGH"

    # Axis 2: Active Window Pressure (PAT-AGENT-03 tri-state)
    has_any_tokens = (
        (active_prompt_tokens is not None and active_prompt_tokens > 0)
        or peak_step_prompt_tokens > 0
        or input_tokens > 0
        or cache_read_tokens > 0
    )

    if compaction_round >= 1 and active_prompt_tokens is None and active_turns_since_compaction == 0:
        pressure_source = "post_compaction_reset"
        window_fill_pct = None
        pressure_level = "LOW"
    elif (
        active_prompt_tokens is not None
        and active_prompt_tokens > 0
        and window_ceiling_tokens is not None
        and window_ceiling_tokens > 0
    ):
        pressure_source = calibration_source
        window_fill_pct = round((active_prompt_tokens / float(window_ceiling_tokens)) * 100.0, 1)
        if window_fill_pct >= PRESSURE_IMMINENT_PCT:
            pressure_level = "IMMINENT"
        elif window_fill_pct >= PRESSURE_HIGH_PCT:
            pressure_level = "HIGH"
        elif window_fill_pct >= PRESSURE_MODERATE_PCT:
            pressure_level = "MODERATE"
        else:
            pressure_level = "LOW"
    elif active_prompt_tokens is not None and active_prompt_tokens > 0:
        pressure_source = "uncalibrated_tokens"
        window_fill_pct = None
        pressure_level = "UNCALIBRATED"
    elif active_prompt_tokens is None and active_turns_since_compaction > 0:
        pressure_source = "llm_turns_fallback"
        window_fill_pct = None
        pressure_level = "UNCALIBRATED"
    elif not has_any_tokens:
        pressure_source = "llm_turns_fallback"
        window_fill_pct = None
        pressure_level = "UNCALIBRATED"
    else:
        pressure_source = "uncalibrated_tokens"
        window_fill_pct = None
        pressure_level = "UNCALIBRATED"

    # Axis 3: Transport Hygiene (advisory-only; never escalates memory health)
    if transport_bytes >= TRANSPORT_HEAVY_BYTES:
        transport_level = "HEAVY"
    elif transport_bytes >= TRANSPORT_ELEVATED_BYTES:
        transport_level = "ELEVATED"
    else:
        transport_level = "OK"

    # Combined 4-Tier Health x Action Matrix
    trigger_reasons = []
    if compaction_round >= 3:
        trigger_reasons.append(f"compaction_round={compaction_round} (>=3 multi-pass compaction cliff)")
    elif compaction_round == 2:
        trigger_reasons.append("compaction_round=2 (summary-of-a-summary drift)")
    elif compaction_round == 1:
        trigger_reasons.append("compaction_round=1 (1st-pass summary active; unpinned verbal rules may be compressed)")

    if window_fill_pct is not None:
        if pressure_level == "IMMINENT":
            trigger_reasons.append(f"active_window_fill={window_fill_pct}% (>=90% imminent compaction)")
        elif pressure_level == "HIGH":
            trigger_reasons.append(f"active_window_fill={window_fill_pct}% (75-89.9% high active fill)")
        elif pressure_level == "MODERATE":
            trigger_reasons.append(f"active_window_fill={window_fill_pct}% (60-74.9% moderate active fill)")

    if compaction_round >= 3 or (compaction_round == 2 and pressure_level in ("HIGH", "IMMINENT")):
        health = "CRITICAL"
        level_icon = "🔴"
        action = "START_NEW_CHAT"
        if compaction_round >= 3:
            risk_desc = (
                f"Multi-pass compaction cliff active (Round {compaction_round}). "
                "High risk of early constraint loss and silent drift."
            )
        else:
            risk_desc = (
                f"Round 2 summary-of-a-summary combined with {pressure_level.lower()} active window fill "
                f"({window_fill_pct}% of {_fmt_tok(window_ceiling_tokens)}). Compaction #3 is approaching."
            )
        recommendation = (
            "Strongly recommend starting a fresh conversation now. "
            "Run `/xkickoff` to verify doc sync and generate the prompt for the next session."
        )
    elif compaction_round == 2 or (compaction_round == 1 and pressure_level in ("HIGH", "IMMINENT")):
        health = "CAUTION"
        level_icon = "🟠"
        action = "PREPARE_TRANSITION"
        if compaction_round == 2:
            risk_desc = (
                "Round 2 cumulative compaction active (summary-of-a-summary). "
                "Early constraints not pinned to disk may erode."
            )
        else:
            risk_desc = (
                f"Round 1 session approaching Compaction #2 ({window_fill_pct}% active fill "
                f"of {_fmt_tok(window_ceiling_tokens)})."
            )
        recommendation = (
            "Safe to finish the current task, then wrap up the milestone and run `/xkickoff` "
            "before starting a new major phase."
        )
    elif compaction_round == 0 and pressure_level == "IMMINENT":
        health = "CAUTION"
        level_icon = "🟠"
        action = "PIN_BEFORE_COMPACT"
        risk_desc = (
            f"Round 0 active window is nearly full ({window_fill_pct}% of "
            f"{_fmt_tok(window_ceiling_tokens)}); Compaction #1 is imminent."
        )
        recommendation = (
            "Pin any unrecorded verbal rules, invariants, or decisions to disk/artifacts now "
            "so Compaction #1 preserves them cleanly."
        )
    elif compaction_round == 1 or (compaction_round == 0 and pressure_level in ("MODERATE", "HIGH")):
        health = "NOMINAL"
        level_icon = "🟡"
        action = "CONTINUE"
        if compaction_round == 1:
            if pressure_source == "post_compaction_reset":
                risk_desc = (
                    "Round 1 freshly compacted (0 post-compaction LLM turns). "
                    "Disk-pinned files remain intact; verify any unpinned verbal rules."
                )
            elif window_fill_pct is not None:
                risk_desc = (
                    f"Round 1 healthy active headroom ({window_fill_pct}% of "
                    f"{_fmt_tok(window_ceiling_tokens)}). Disk-pinned rules persist; "
                    "unpinned verbal rules may have been compressed."
                )
            else:
                risk_desc = (
                    f"Round 1 active ({active_turns_since_compaction} LLM turns since compaction). "
                    "Disk-pinned rules persist; verify any unpinned verbal rules."
                )
        else:
            risk_desc = (
                f"Round 0 verbatim context intact with {pressure_level.lower()} active window fill "
                f"({window_fill_pct}% of {_fmt_tok(window_ceiling_tokens)})."
            )
        recommendation = "Safe for continued execution. Keep edits focused and pin durable decisions to disk."
    else:
        health = "HEALTHY"
        level_icon = "🟢"
        action = "CONTINUE"
        if window_fill_pct is not None:
            risk_desc = (
                f"Optimal verbatim context (Round 0, {window_fill_pct}% of "
                f"{_fmt_tok(window_ceiling_tokens)} active window fill)."
            )
        elif pressure_source == "uncalibrated_tokens" and active_prompt_tokens:
            risk_desc = (
                f"Optimal verbatim context (Round 0, {_fmt_tok(active_prompt_tokens)} latest prompt tokens; "
                "pass `--window-tokens <N>` for calibrated %)."
            )
        else:
            risk_desc = (
                f"Optimal verbatim context (Round 0, {active_turns_since_compaction} LLM turns; "
                "no token telemetry in log)."
            )
        recommendation = "Safe to continue in the current conversation."

    return {
        "drift_level": drift_level,
        "pressure_level": pressure_level,
        "pressure_source": pressure_source,
        "window_fill_pct": window_fill_pct,
        "transport_level": transport_level,
        "health": health,
        "level_icon": level_icon,
        "risk_desc": risk_desc,
        "recommendation": recommendation,
        "action": action,
        "trigger_reasons": trigger_reasons,
    }


def analyze_transcript(conv_dir_or_file, window_tokens=None):
    """Parse transcript JSONL (+ companion SQLite .db for Antigravity) into a Vector B+ scorecard."""
    is_explicit_file = os.path.isfile(conv_dir_or_file)
    if is_explicit_file:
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

    try:
        transport_bytes = os.path.getsize(transcript_path)
    except OSError:
        transport_bytes = 0

    dialect = _detect_transcript_dialect(transcript_path)
    if dialect == "claude_code":
        parsed = _parse_claude_code_jsonl(transcript_path)
    elif dialect == "codex":
        parsed = _parse_codex_jsonl(transcript_path)
    else:
        parsed = _parse_antigravity_or_generic_jsonl(transcript_path, dialect)

    conv_id = parsed["conv_id"]
    if not conv_id:
        if is_explicit_file and dialect in ("claude_code", "codex", "generic"):
            conv_id = Path(transcript_path).stem
        else:
            conv_id = os.path.basename(conv_dir)

    total_steps = parsed["total_steps"]
    user_inputs = parsed["user_inputs"]
    direct_subagents = parsed["direct_subagents"]
    swarm_workers_added = parsed["swarm_workers_added"]
    workflows_run = parsed["workflows_run"]
    compaction_checkpoints = list(parsed["checkpoint_steps"])
    pre_compaction_peaks = list(parsed["pre_compaction_peaks"])
    input_tokens = parsed["input_tokens"]
    output_tokens = parsed["output_tokens"]
    cache_read_tokens = parsed["cache_read_tokens"]
    thinking_tokens = parsed["thinking_tokens"]
    has_thinking_tokens = parsed["has_thinking_tokens"]
    thinking_chars = parsed["thinking_chars"]
    active_prompt_tokens = parsed["active_prompt_tokens"]
    peak_step_prompt_tokens = parsed["peak_step_prompt_tokens"]
    active_turns_since_compaction = parsed["active_turns_since_compaction"]
    models = collections.Counter(parsed["models"])
    active_model = parsed["active_model"]
    active_model_calib_key = None
    native_window_tokens = parsed["native_window_tokens"]
    data_sources = ["jsonl"]

    # Canonical SQLite fusion for Antigravity conversations/<id>.db
    if dialect in ("antigravity", "generic"):
        platform_root = os.path.dirname(os.path.dirname(conv_dir))
        db_path = os.path.join(platform_root, "conversations", f"{conv_id}.db")
        if os.path.isfile(db_path):
            db_stats = extract_db_step_telemetry(db_path)
            if db_stats["steps"] > 0:
                data_sources = ["sqlite", "jsonl"]

                # Dynamic in-session (idx, m91_enum) <-> (step_index, model_str) correlation
                enum_to_model = {}
                for sidx, m_str in parsed["sidx_to_model"].items():
                    ev = db_stats["idx_to_enum"].get(sidx)
                    if ev is not None and _is_valid_model_name(m_str):
                        enum_to_model[ev] = m_str
                if not enum_to_model and len(db_stats["enum_tokens"]) == 1 and len(models) == 1:
                    only_enum = next(iter(db_stats["enum_tokens"]))
                    only_model = next(iter(models))
                    enum_to_model[only_enum] = only_model

                # Reconstruct lifetime model shares from canonical DB enums where mapped (zero "unknown")
                if enum_to_model:
                    mapped_models = collections.Counter()
                    for ev, tok_w in db_stats["enum_tokens"].items():
                        m_name = enum_to_model.get(ev)
                        if m_name:
                            mapped_models[m_name] += tok_w
                    if mapped_models:
                        models = mapped_models
                elif not models and db_stats["models"]:
                    models.update(db_stats["models"])

                # Resolve active_model chronologically (preserving unmapped enum identity internally)
                db_active_model = (
                    enum_to_model.get(db_stats["latest_model_enum"])
                    or db_stats["latest_model_str"]
                )
                latest_tr_sidx = max(parsed["sidx_to_model"], default=-1)
                if db_active_model and (not active_model or db_stats["max_idx"] >= latest_tr_sidx):
                    active_model = db_active_model
                if not active_model and db_stats["latest_model_enum"] is not None:
                    active_model_calib_key = f"__enum:{db_stats['latest_model_enum']}"

                # Canonical DB compaction history & step counts (only overwrite checkpoints on full schema)
                total_steps = max(total_steps, db_stats["steps"], db_stats["max_idx"] + 1)
                tail_in = tail_out = tail_cache = tail_think = tail_peak = 0
                if db_stats["has_full_schema"]:
                    compaction_checkpoints = list(db_stats["checkpoint_steps"])
                    active_prompt_tokens = db_stats["active_prompt_tokens"]
                    active_turns_since_compaction = db_stats["active_turns_since_compaction"]
                    pre_compaction_peaks = [
                        (
                            enum_to_model.get(ev)
                            or m_s
                            or (f"__enum:{ev}" if ev is not None else None),
                            pk,
                        )
                        for ev, m_s, pk in db_stats["pre_compaction_peaks"]
                        if pk > 0
                    ]

                    # Append any freshest JSONL steps strictly beyond DB max_idx (e.g., immutable fallback lag)
                    db_max = db_stats["max_idx"]
                    prev_tail_prompt = active_prompt_tokens or 0
                    prev_tail_model = active_model or active_model_calib_key
                    for si, is_ck, t_in, t_out, t_ca, t_th, m_s in parsed["post_idx_events"]:
                        if si <= db_max:
                            continue
                        sp = t_in + t_ca
                        tail_in += t_in
                        tail_out += t_out
                        tail_cache += t_ca
                        if t_th is not None:
                            tail_think += t_th
                        total_steps = max(total_steps, si + 1)
                        if is_ck:
                            compaction_checkpoints.append(si + 1)
                            pk_v = prev_tail_prompt if prev_tail_prompt > 0 else sp
                            if pk_v > 0:
                                pre_compaction_peaks.append((prev_tail_model, pk_v))
                            active_prompt_tokens = None
                            active_turns_since_compaction = 0
                        else:
                            active_turns_since_compaction += 1
                            if sp > 0:
                                active_prompt_tokens = sp
                                prev_tail_prompt = sp
                                if sp > tail_peak:
                                    tail_peak = sp
                                if sp > peak_step_prompt_tokens:
                                    peak_step_prompt_tokens = sp
                            if m_s:
                                models[m_s] += t_in + t_out
                                active_model = m_s
                                active_model_calib_key = None
                                prev_tail_model = m_s

                # Canonical DB token totals (+ any post-DB JSONL tail; fixes truncation & rewind inflation)
                jsonl_truncated = parsed["first_sidx"] is not None and parsed["first_sidx"] > 0
                db_has_tok = db_stats["input_tokens"] > 0 or db_stats["cache_read_tokens"] > 0
                if db_has_tok and (
                    jsonl_truncated
                    or parsed["had_rewinds"]
                    or (db_stats["input_tokens"] + tail_in) >= input_tokens
                ):
                    input_tokens = db_stats["input_tokens"] + tail_in
                    output_tokens = db_stats["output_tokens"] + tail_out
                    cache_read_tokens = db_stats["cache_read_tokens"] + tail_cache

                if db_stats["peak_step_prompt_tokens"] > peak_step_prompt_tokens or parsed["had_rewinds"]:
                    if db_stats["peak_step_prompt_tokens"] > 0:
                        peak_step_prompt_tokens = max(
                            db_stats["peak_step_prompt_tokens"],
                            tail_peak,
                            active_prompt_tokens or 0,
                        )

                # Decoupled exact thinking_tokens copy (never gated on db_in > tr_in!)
                db_think_total = db_stats["thinking_tokens"] + tail_think
                if db_think_total > 0 and (
                    not has_thinking_tokens or db_think_total > thinking_tokens
                ):
                    thinking_tokens = db_think_total
                    has_thinking_tokens = True

    subagents_spawned = direct_subagents + swarm_workers_added
    primary_model = models.most_common(1)[0][0] if models else None
    resolved_active_model = active_model or primary_model
    calib_model_key = resolved_active_model or active_model_calib_key

    total_prompt = input_tokens + cache_read_tokens
    cache_hit_pct = (
        round((cache_read_tokens / float(total_prompt)) * 100.0, 1) if total_prompt > 0 else 0.0
    )

    compaction_round = len(compaction_checkpoints)
    last_compaction_step = compaction_checkpoints[-1] if compaction_checkpoints else 0
    steps_since_compaction = (
        max(0, total_steps - last_compaction_step) if compaction_checkpoints else total_steps
    )

    window_ceiling_tokens, calibration_source = _calibrate_window_ceiling(
        compaction_round=compaction_round,
        active_model=calib_model_key,
        pre_compaction_peaks=pre_compaction_peaks,
        window_tokens_override=window_tokens,
        native_window_tokens=native_window_tokens,
    )

    rubric = _evaluate_vector_b_plus(
        compaction_round=compaction_round,
        active_prompt_tokens=active_prompt_tokens,
        active_turns_since_compaction=active_turns_since_compaction,
        peak_step_prompt_tokens=peak_step_prompt_tokens,
        input_tokens=input_tokens,
        cache_read_tokens=cache_read_tokens,
        window_ceiling_tokens=window_ceiling_tokens,
        calibration_source=calibration_source,
        transport_bytes=transport_bytes,
    )

    latest_step_prompt_tokens = int(active_prompt_tokens) if active_prompt_tokens is not None else 0

    out = {
        # Preserved top-level JSON contract (25 required keys)
        "conv_id": conv_id,
        "model": resolved_active_model,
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
        "window_fill_pct": rubric["window_fill_pct"],
        "latest_step_prompt_tokens": latest_step_prompt_tokens,
        "peak_step_prompt_tokens": peak_step_prompt_tokens,
        "input_tokens": input_tokens,
        "cache_read_tokens": cache_read_tokens,
        "output_tokens": output_tokens,
        "thinking_chars": thinking_chars,
        "cache_hit_pct": cache_hit_pct,
        "health": rubric["health"],
        "level_icon": rubric["level_icon"],
        "risk_desc": rubric["risk_desc"],
        "recommendation": rubric["recommendation"],
        "action": rubric["action"],
        # Additive Vector B+ keys
        "dialect": dialect,
        "active_model": resolved_active_model,
        "primary_model": primary_model,
        "drift_level": rubric["drift_level"],
        "pressure_level": rubric["pressure_level"],
        "pressure_source": rubric["pressure_source"],
        "window_ceiling_tokens": window_ceiling_tokens,
        "active_prompt_tokens": active_prompt_tokens,
        "active_turns_since_compaction": active_turns_since_compaction,
        "transport_bytes": transport_bytes,
        "transport_level": rubric["transport_level"],
        "trigger_reasons": rubric["trigger_reasons"],
        "data_sources": data_sources,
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
        "sidx_to_model": {},
        "last_ts": 0,
        "is_user": False,
        "had_rewinds": False,
        "first_sidx": None,
    }
    try:
        mtime = os.path.getmtime(transcript_path)
        if cutoff_ts > 0 and mtime < cutoff_ts:
            return stats
        stats["last_ts"] = int(mtime)
        has_user_l1 = False
        is_forked_worker = False
        # Compact tuple: (si, step_in, step_out, step_cache, think_tok, think_chars, model_str, d_sub, s_wrk, wf)
        stack = []
        seen_sidx = set()
        line_count = 0

        with open(transcript_path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                line_count += 1
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                if not isinstance(obj, dict):
                    continue
                if line_count == 1:
                    has_user_l1 = (
                        obj.get("source") == "USER_EXPLICIT"
                        or obj.get("type") == "USER_INPUT"
                    )
                elif has_user_l1 and not is_forked_worker and _is_swarm_worker_system_msg(obj):
                    is_forked_worker = True

                step_in = int(obj.get("input_tokens", 0) or 0)
                step_out = int(obj.get("output_tokens", 0) or 0)
                step_cache = int(obj.get("cache_read_tokens", 0) or 0)
                raw_think_tok = obj.get("thinking_tokens")
                think_tok = (
                    raw_think_tok
                    if isinstance(raw_think_tok, int) and not isinstance(raw_think_tok, bool)
                    else 0
                )
                raw_thinking = obj.get("thinking")
                think_c = len(raw_thinking) if isinstance(raw_thinking, str) and raw_thinking else 0
                model_str = None
                d_sub = s_wrk = wf = 0
                if obj.get("type") == "PLANNER_RESPONSE":
                    cand = str(obj.get("model") or "").strip()
                    if _is_valid_model_name(cand):
                        model_str = cand
                    d_sub, s_wrk, wf = _count_orchestration_calls(obj.get("tool_calls"))

                si = obj.get("step_index")
                if isinstance(si, int) and not isinstance(si, bool):
                    if stats["first_sidx"] is None:
                        stats["first_sidx"] = si
                    if si in seen_sidx:
                        stats["had_rewinds"] = True
                    seen_sidx.add(si)
                    while stack and stack[-1][0] is not None and stack[-1][0] >= si:
                        stack.pop()
                        stats["had_rewinds"] = True
                    rec_si = si
                else:
                    rec_si = None
                stack.append((
                    rec_si, step_in, step_out, step_cache, think_tok, think_c, model_str, d_sub, s_wrk, wf,
                ))

        stats["steps"] = len(stack) if stack else line_count
        for si, step_in, step_out, step_cache, think_tok, think_c, model_str, d_sub, s_wrk, wf in stack:
            stats["input_tokens"] += step_in
            stats["output_tokens"] += step_out
            stats["cache_read_tokens"] += step_cache
            stats["thinking_tokens"] += think_tok
            stats["thinking_chars"] += think_c
            if model_str:
                stats["models"][model_str] += step_in + step_out
                if si is not None:
                    stats["sidx_to_model"][si] = model_str
            stats["direct_subagents"] += d_sub
            stats["swarm_workers_added"] += s_wrk
            stats["workflows_run"] += wf
            stats["subagents"] += d_sub + s_wrk
        stats["is_user"] = has_user_l1 and not is_forked_worker
    except Exception:
        return stats
    return stats


def aggregate_cross_platform_telemetry(days=None, all_time=False):
    """Aggregate token telemetry across all installed Antigravity platforms using safe read-only SQLite."""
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

        # 1. Scan SQLite conversations/*.db (strict read-only conditional WAL URI)
        conv_db_dir = os.path.join(root, "conversations")
        if os.path.isdir(conv_db_dir):
            for fname in os.listdir(conv_db_dir):
                if not fname.endswith(".db"):
                    continue
                cid = fname[:-3]
                db_p = os.path.join(conv_db_dir, fname)
                try:
                    mtime = os.path.getmtime(db_p)
                except OSError:
                    continue
                wal_p = db_p + "-wal"
                try:
                    if os.path.isfile(wal_p) and os.path.getsize(wal_p) > 0:
                        mtime = max(mtime, os.path.getmtime(wal_p))
                except OSError:
                    pass
                if cutoff_ts > 0 and mtime < cutoff_ts:
                    continue
                db_st = extract_db_step_telemetry(db_p)
                if db_st["steps"] == 0:
                    continue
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
                    "db_idx_to_enum": db_st["idx_to_enum"],
                    "db_enum_tokens": db_st["enum_tokens"],
                    "is_user": True,
                    "ts": ts_ref,
                }

        # 2. Scan brain/*/.system_generated/logs/transcript.jsonl (Antigravity 2.0 + subagents)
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
                # If cid already passed DB/WAL freshness, bypass transcript mtime cutoff to preserve metadata
                tr_st = _scan_transcript_tokens(tp, cutoff_ts=0 if cid in conv_map else cutoff_ts)
                if tr_st["steps"] == 0:
                    continue
                user_conv = tr_st["is_user"]
                if cid in conv_map:
                    entry = conv_map[cid]
                    entry["is_user"] = user_conv
                    entry["subagents"] = max(entry["subagents"], tr_st["subagents"])
                    entry["swarm_workers"] = max(entry["swarm_workers"], tr_st["swarm_workers_added"])
                    entry["workflows"] = max(entry["workflows"], tr_st["workflows_run"])
                    entry["think_chars"] = max(entry["think_chars"], tr_st["thinking_chars"])
                    entry["think"] = max(entry["think"], tr_st["thinking_tokens"])
                    if tr_st["input_tokens"] > entry["in"] and not tr_st["had_rewinds"]:
                        entry["in"] = tr_st["input_tokens"]
                        entry["cache"] = tr_st["cache_read_tokens"]
                        entry["out"] = tr_st["output_tokens"]
                        entry["steps"] = max(entry["steps"], tr_st["steps"])
                    # Correlate canonical DB enum_tokens with JSONL model names (recovers truncated shares)
                    enum_to_model = {}
                    db_idx_to_enum = entry.get("db_idx_to_enum") or {}
                    db_enum_tokens = entry.get("db_enum_tokens") or {}
                    for sidx, m_str in tr_st["sidx_to_model"].items():
                        ev = db_idx_to_enum.get(sidx)
                        if ev is not None and _is_valid_model_name(m_str):
                            enum_to_model[ev] = m_str
                    if not enum_to_model and len(db_enum_tokens) == 1 and len(tr_st["models"]) == 1:
                        enum_to_model[next(iter(db_enum_tokens))] = next(iter(tr_st["models"]))
                    mapped_models = collections.Counter()
                    for ev, tok_w in db_enum_tokens.items():
                        m_name = enum_to_model.get(ev)
                        if m_name:
                            mapped_models[m_name] += tok_w
                    if sum(mapped_models.values()) > sum(tr_st["models"].values()):
                        best_models = mapped_models
                    else:
                        best_models = tr_st["models"]
                    if best_models:
                        if not entry["models"] or sum(best_models.values()) >= sum(entry["models"].values()):
                            entry["models"] = collections.Counter(best_models)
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
                if _is_valid_model_name(m_id):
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
        "window": "All-Time" if (all_time or days is None) else f"Last {days} Days",
        "platforms": platforms_out,
        "monthly": dict(sorted(monthly_buckets.items())),
        "models": dict(global_models.most_common(10)),
    }


def _fmt_tok(val):
    if val is None:
        return "n/a"
    if val >= 1_000_000_000:
        return f"{val / 1_000_000_000:.2f}B"
    if val >= 1_000_000:
        return f"{val / 1_000_000:.2f}M"
    if val >= 1_000:
        return f"{val / 1_000:.1f}K"
    return str(val)


def _fmt_bytes(num_bytes):
    if num_bytes >= 1024 * 1024 * 1024:
        return f"{num_bytes / (1024.0 ** 3):.2f} GiB"
    if num_bytes >= 1024 * 1024:
        return f"{num_bytes / (1024.0 ** 2):.2f} MiB"
    if num_bytes >= 1024:
        return f"{num_bytes / 1024.0:.1f} KiB"
    return f"{num_bytes} B"


def _source_label(pressure_source):
    labels = {
        "cli_override": "CLI `--window-tokens`",
        "native_window": "native window",
        "in_session_peak": "in-session peak",
        "in_session_peak_session_fallback": "session-max fallback",
        "post_compaction_reset": "post-compaction reset",
        "uncalibrated_tokens": "uncalibrated",
        "llm_turns_fallback": "LLM-turns fallback",
    }
    return labels.get(pressure_source, pressure_source)


def format_scorecard(metrics):
    """Render the decoupled 2-Axis + Transport Hygiene Markdown scorecard."""
    ckpts = metrics["checkpoint_steps"]
    if len(ckpts) <= 6:
        ckpt_list = ", ".join(f"step {s}" for s in ckpts) if ckpts else "none"
    else:
        head = ", ".join(f"step {s}" for s in ckpts[:3])
        tail = ", ".join(f"step {s}" for s in ckpts[-2:])
        ckpt_list = f"{head}, ..., {tail}"
    round_str = f"Round {metrics['compaction_round']} ({ckpt_list})"
    status_str = f"{metrics['level_icon']} {metrics['health']}"

    p_src = metrics["pressure_source"]
    p_lvl = metrics["pressure_level"]
    fill_pct = metrics["window_fill_pct"]
    ceil_tok = metrics["window_ceiling_tokens"]
    act_tok = metrics["active_prompt_tokens"]
    turns = metrics["active_turns_since_compaction"]
    raw_ssc = metrics["steps_since_compaction"]

    if p_src == "post_compaction_reset":
        ceil_note = f"; ceiling `{_fmt_tok(ceil_tok)}`" if ceil_tok else ""
        pressure_str = f"Post-compaction reset (`0` LLM turns since compaction{ceil_note})"
    elif fill_pct is not None and ceil_tok:
        pressure_str = (
            f"`{_fmt_tok(act_tok)}` / `{_fmt_tok(ceil_tok)}` (**{fill_pct}%**, {_source_label(p_src)}) • "
            f"{turns} LLM turns ({raw_ssc} raw steps)"
        )
    elif p_src == "uncalibrated_tokens" and act_tok:
        pressure_str = (
            f"`{_fmt_tok(act_tok)}` prompt tokens (uncalibrated — pass `--window-tokens <N>` for `%`) • "
            f"{turns} LLM turns ({raw_ssc} raw steps)"
        )
    else:
        pressure_str = f"{turns} LLM turns ({raw_ssc} raw steps; no token telemetry)"

    transport_str = (
        f"`{_fmt_bytes(metrics['transport_bytes'])}` transcript ({metrics['total_steps']:,} total steps)"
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
    src_tag = "+".join(metrics.get("data_sources") or ["jsonl"])
    cid_short = f"{metrics['conv_id'][:8]}..." if len(metrics["conv_id"]) > 8 else metrics["conv_id"]

    lines = [
        "\n### Context & Compaction Scorecard\n",
        "| Metric | Value | Status |",
        "|:---|:---|:---:|",
        f"| **Overall Health** | {status_str} (`{metrics['action']}`) | {status_str} |",
        f"| **Axis 1 — Cumulative Drift** | {round_str} | {metrics['drift_level']} |",
        f"| **Axis 2 — Active Window Pressure** | {pressure_str} | {p_lvl} |",
        f"| **Axis 3 — Transport Hygiene** | {transport_str} | {metrics['transport_level']} |",
        f"| **Step Prompt Fill (Latest / Peak)** | {step_fill_str} | — |",
        f"| **User Prompts / Workers** | {sub_str} | — |",
        f"| **Session Tokens (In / Cache / Out)** | {tok_str} | — |",
    ]
    if metrics.get("active_model"):
        m_val = f"`{metrics['active_model']}`"
        if metrics.get("primary_model") and metrics["primary_model"] != metrics["active_model"]:
            m_val += f" (lifetime leader: `{metrics['primary_model']}`)"
        lines.append(f"| **Active Model** | {m_val} | — |")
    if "thinking_tokens" in metrics:
        lines.append(f"| **Thinking Telemetry** | `{_fmt_tok(metrics['thinking_tokens'])}` tokens | — |")
    elif metrics.get("thinking_chars", 0) > 0:
        lines.append(f"| **Thinking Telemetry** | `{_fmt_tok(metrics['thinking_chars'])}` chars (JSONL text) | — |")
    lines.append(f"| **Conversation ID** | `{cid_short}` (`{metrics['dialect']}`, `{src_tag}`) | — |\n")

    if metrics.get("trigger_reasons"):
        lines.append(f"**Triggers**: {'; '.join(metrics['trigger_reasons'])}\n")
    lines.append(f"**Diagnostic Assessment**: {metrics['risk_desc']}\n")
    lines.append(f"**Recommendation**: {metrics['recommendation']}\n")
    return "\n".join(lines)


def print_telemetry_report(report):
    """Render Markdown tables for cross-platform token telemetry."""
    print(f"\n### Cross-Platform Token Telemetry ({report['window']})\n")
    print(
        "| Platform | Convs (User/Worker) | Steps | Input Tokens | Cache Read | "
        "Output Tokens | Workers / Workflows |"
    )
    print("|:---|---:|---:|---:|---:|---:|---:|")
    tot_u = tot_w = tot_s = tot_in = tot_ca = tot_out = tot_th = tot_sub = tot_sw = tot_wf = 0
    for p in report["platforms"]:
        u_c = p.get("user_conversations", p["conversations"])
        w_c = p.get("worker_conversations", 0)
        wf_c = p.get("workflows_run", 0)
        sw_c = p.get("swarm_workers_added", 0)
        th_c = p.get("thinking_tokens", 0)
        tot_u += u_c
        tot_w += w_c
        tot_s += p["steps"]
        tot_in += p["input_tokens"]
        tot_ca += p["cache_read_tokens"]
        tot_out += p["output_tokens"]
        tot_th += th_c
        tot_sub += p["subagents_spawned"]
        tot_sw += sw_c
        tot_wf += wf_c
        print(
            f"| **{p['platform']}** | {u_c:,} / {w_c:,} | {p['steps']:,} | "
            f"`{_fmt_tok(p['input_tokens'])}` | `{_fmt_tok(p['cache_read_tokens'])}` | "
            f"`{_fmt_tok(p['output_tokens'])}` | {p['subagents_spawned']:,} ({sw_c:,} swarm) / {wf_c:,} |"
        )
    tot_prompt = tot_in + tot_ca
    hit_pct = round((tot_ca / float(tot_prompt)) * 100, 1) if tot_prompt > 0 else 0.0
    print(
        f"| **TOTAL** | **{tot_u:,} / {tot_w:,}** | **{tot_s:,}** | **`{_fmt_tok(tot_in)}`** | "
        f"**`{_fmt_tok(tot_ca)}` ({hit_pct}%)** | **`{_fmt_tok(tot_out)}`** | "
        f"**{tot_sub:,} ({tot_sw:,} swarm) / {tot_wf:,}** |\n"
    )
    if tot_th > 0:
        print(f"*Exact backend thinking tokens across window: `{_fmt_tok(tot_th)}`*\n")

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


def _positive_int(val):
    ival = int(val)
    if ival <= 0:
        raise argparse.ArgumentTypeError("value must be a positive integer")
    return ival


def main():
    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if sys.stderr and hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(
        description="Analyze agent context compaction, active window pressure & cross-session token telemetry"
    )
    parser.add_argument(
        "--conv-id", type=str, default=None, help="Target conversation ID (full UUID or prefix)"
    )
    parser.add_argument(
        "--transcript", type=str, default=None, help="Explicit path to any agent JSONL transcript file"
    )
    parser.add_argument(
        "--window-tokens",
        type=_positive_int,
        default=None,
        help="Explicit context-window ceiling in tokens (Priority #1 calibration, enables Round-0 %%)",
    )
    parser.add_argument("--json", action="store_true", help="Output raw JSON instead of markdown")
    parser.add_argument(
        "--tokens", action="store_true", help="Include cross-platform token telemetry summary"
    )
    parser.add_argument(
        "--days", type=_positive_int, default=None, help="Aggregate cross-platform token telemetry over last N days"
    )
    parser.add_argument(
        "--all-time", action="store_true", help="Aggregate all-time cross-platform token telemetry"
    )
    args = parser.parse_args()

    conv_dir = args.transcript if args.transcript else find_active_conversation_dir(args.conv_id)
    if not conv_dir:
        print("Error: Could not locate active conversation directory or transcript.", file=sys.stderr)
        sys.exit(1)

    metrics = analyze_transcript(conv_dir, window_tokens=args.window_tokens)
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

    print(format_scorecard(metrics))

    if telemetry:
        print_telemetry_report(telemetry)

    if metrics["action"] == "PIN_BEFORE_COMPACT":
        print(
            "📌 **Next Step**: Compaction #1 is imminent (`≥90%` fill). Pin any unrecorded verbal rules, "
            "invariants, or decisions to disk/artifacts before compaction summarizes this thread.\n"
        )
    elif metrics["action"] in ("PREPARE_TRANSITION", "START_NEW_CHAT"):
        print(
            "👉 **Next Step**: Run `/xkickoff` to verify document synchronization, "
            "review next-phase options, and generate a pristine prompt for your fresh conversation.\n"
        )


if __name__ == "__main__":
    main()
