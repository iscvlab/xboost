"""Behavioral unit tests for skills/xcontext/scripts/check_context.py (stdlib + pytest only).

Covers Vector B+ decoupled 2-axis health rubric, Safe-WAL read-only URI mode,
SQLite+JSONL canonical fusion, Stack-Rewind deduplication, Antigravity/Claude Code/Codex
adapters, PAT-AGENT-03 tri-state semantics, and UL-01..UL-08 invariants.
"""

import sys

sys.dont_write_bytecode = True

import importlib.util  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
from pathlib import Path  # noqa: E402
import sqlite3  # noqa: E402
import subprocess  # noqa: E402
import time  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = ROOT / "skills" / "xcontext" / "scripts" / "check_context.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("check_context_mod", str(SCRIPT_PATH))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CC = _load_module()


# ---------------------------------------------------------------------------
# Protobuf Wire Helpers for Synthetic SQLite step metadata
# ---------------------------------------------------------------------------
def _encode_varint(val):
    out = bytearray()
    v = int(val)
    while True:
        b = v & 0x7F
        v >>= 7
        if v:
            out.append(b | 0x80)
        else:
            out.append(b)
            break
    return bytes(out)


def _pb_varint(field_num, val):
    return _encode_varint((field_num << 3) | 0) + _encode_varint(val)


def _pb_bytes(field_num, data):
    return _encode_varint((field_num << 3) | 2) + _encode_varint(len(data)) + data


def _make_step_meta(
    in_tok=0,
    out_tok=0,
    cache_tok=0,
    think_tok=0,
    resp_tok=None,
    model_enum=None,
    model_bytes=None,
    ts_sec=1_797_000_000,
):
    """Build a valid Antigravity SQLite steps.metadata protobuf blob."""
    parts = []
    if ts_sec:
        ts_msg = _pb_varint(1, ts_sec)
        parts.append(_pb_bytes(1, ts_msg))
    if any([in_tok, out_tok, cache_tok, think_tok, model_enum, model_bytes]):
        if resp_tok is None:
            resp_tok = max(0, out_tok - think_tok)
        tok_parts = []
        if model_enum is not None:
            tok_parts.append(_pb_varint(1, model_enum))
        elif model_bytes is not None:
            tok_parts.append(_pb_bytes(1, model_bytes))
        if in_tok:
            tok_parts.append(_pb_varint(2, in_tok))
        if out_tok:
            tok_parts.append(_pb_varint(3, out_tok))
        if cache_tok:
            tok_parts.append(_pb_varint(5, cache_tok))
        if think_tok:
            tok_parts.append(_pb_varint(9, think_tok))
        if resp_tok:
            tok_parts.append(_pb_varint(10, resp_tok))
        parts.append(_pb_bytes(9, b"".join(tok_parts)))
    return b"".join(parts)


def _create_ag_env(tmp_path, conv_id, db_rows=None, jsonl_records=None, wal_mode=True):
    """Create an isolated Antigravity root with brain/<id>/... and conversations/<id>.db."""
    root = tmp_path / "antigravity"
    logs_dir = root / "brain" / conv_id / ".system_generated" / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    conv_dir = root / "conversations"
    conv_dir.mkdir(parents=True, exist_ok=True)

    tr_path = logs_dir / "transcript.jsonl"
    if jsonl_records is not None:
        with open(tr_path, "w", encoding="utf-8", newline="\n") as f:
            for rec in jsonl_records:
                f.write(json.dumps(rec) + "\n")

    db_path = conv_dir / f"{conv_id}.db"
    if db_rows is not None:
        conn = sqlite3.connect(str(db_path))
        if wal_mode:
            conn.execute("PRAGMA journal_mode=WAL")
        conn.execute(
            "CREATE TABLE steps (idx INTEGER PRIMARY KEY, step_type INTEGER NOT NULL DEFAULT 0, metadata BLOB)"
        )
        conn.executemany("INSERT INTO steps (idx, step_type, metadata) VALUES (?, ?, ?)", db_rows)
        conn.commit()
        if wal_mode:
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        conn.close()
        for suffix in ("-wal", "-shm"):
            side = Path(str(db_path) + suffix)
            if side.exists():
                side.unlink()
    return root, root / "brain" / conv_id, tr_path, db_path


def _write_jsonl(path, records):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for rec in records:
            f.write(json.dumps(rec) + "\n")


# ---------------------------------------------------------------------------
# 1. Backward-Compatible JSON Schema + Additive Vector B+ Keys
# ---------------------------------------------------------------------------
def test_backward_compatible_json_schema_and_additive_keys(tmp_path):
    conv_id = "11111111-2222-3333-4444-555555555555"
    jsonl_recs = [
        {"step_index": 0, "type": "USER_INPUT", "source": "USER_EXPLICIT", "content": "hi"},
        {
            "step_index": 1,
            "type": "PLANNER_RESPONSE",
            "model": "model-alpha",
            "input_tokens": 1000,
            "cache_read_tokens": 9000,
            "output_tokens": 500,
            "thinking": "chain of thought",
        },
    ]
    db_rows = [
        (0, 1, _make_step_meta()),
        (1, 2, _make_step_meta(in_tok=1000, out_tok=500, cache_tok=9000, think_tok=200, model_enum=1535)),
    ]
    _, conv_dir, _, _ = _create_ag_env(tmp_path, conv_id, db_rows=db_rows, jsonl_records=jsonl_recs)

    m = CC.analyze_transcript(str(conv_dir))
    legacy_required = {
        "conv_id", "model", "models", "compaction_round", "checkpoint_steps",
        "total_steps", "user_inputs", "direct_subagents", "swarm_workers_added",
        "workflows_run", "subagents_spawned", "steps_since_compaction", "window_fill_pct",
        "latest_step_prompt_tokens", "peak_step_prompt_tokens", "input_tokens",
        "cache_read_tokens", "output_tokens", "thinking_chars", "cache_hit_pct",
        "health", "level_icon", "risk_desc", "recommendation", "action",
    }
    additive_required = {
        "dialect", "active_model", "primary_model", "drift_level", "pressure_level",
        "pressure_source", "window_ceiling_tokens", "active_prompt_tokens",
        "active_turns_since_compaction", "transport_bytes", "transport_level",
        "trigger_reasons", "data_sources",
    }
    assert legacy_required.issubset(m.keys())
    assert additive_required.issubset(m.keys())
    assert m["thinking_tokens"] == 200
    assert m["thinking_chars"] == len("chain of thought")
    assert m["active_model"] == "model-alpha"
    assert m["model"] == "model-alpha"


# ---------------------------------------------------------------------------
# 2. Safe-WAL Conditional URI Mode & Zero-Touch Proof (H-S2-01 / D-05)
# ---------------------------------------------------------------------------
def test_safe_wal_zero_touch_special_chars_and_live_wal_read(tmp_path):
    special_dir = tmp_path / "wal #test dir"
    special_dir.mkdir()
    db_p = special_dir / "sample #1%.db"
    wconn = sqlite3.connect(str(db_p))
    wconn.execute("PRAGMA journal_mode=WAL")
    wconn.execute("CREATE TABLE steps (idx INTEGER PRIMARY KEY, step_type INTEGER, metadata BLOB)")
    wconn.executemany(
        "INSERT INTO steps VALUES (?, ?, ?)",
        [(i, 2, _make_step_meta(in_tok=100, cache_tok=900, out_tok=50)) for i in range(5)],
    )
    wconn.commit()
    wconn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    wconn.close()
    for suf in ("-wal", "-shm"):
        p = Path(str(db_p) + suf)
        if p.exists():
            p.unlink()

    # Case A: Archived DB with absent WAL -> immutable=1, zero sidecar creation, mtime unchanged
    old_t = time.time() - 3600
    os.utime(db_p, (old_t, old_t))
    mt0 = db_p.stat().st_mtime_ns
    st_a = CC.extract_db_step_telemetry(str(db_p))
    assert st_a["steps"] == 5
    assert st_a["open_mode"] == "ro_immutable"
    assert sorted(p.name for p in special_dir.iterdir()) == ["sample #1%.db"]
    assert db_p.stat().st_mtime_ns == mt0

    # Case B: Archived DB with 0-byte WAL -> immutable=1, zero -shm creation, mtimes unchanged
    wal_p = Path(str(db_p) + "-wal")
    wal_p.write_bytes(b"")
    os.utime(wal_p, (old_t, old_t))
    wmt0 = wal_p.stat().st_mtime_ns
    st_b = CC.extract_db_step_telemetry(str(db_p))
    assert st_b["steps"] == 5
    assert st_b["open_mode"] == "ro_immutable"
    assert sorted(p.name for p in special_dir.iterdir()) == ["sample #1%.db", "sample #1%.db-wal"]
    assert wal_p.stat().st_mtime_ns == wmt0

    # Case C: Live open writer with uncheckpointed WAL rows -> mode=ro reads 100% of live rows
    wconn = sqlite3.connect(str(db_p))
    wconn.execute("PRAGMA wal_autocheckpoint=0")
    wconn.executemany(
        "INSERT INTO steps VALUES (?, ?, ?)",
        [(i, 2, _make_step_meta(in_tok=200, cache_tok=1800, out_tok=50)) for i in range(5, 12)],
    )
    wconn.commit()
    try:
        assert wal_p.stat().st_size > 0
        st_c = CC.extract_db_step_telemetry(str(db_p))
        assert st_c["open_mode"] == "ro_live_wal"
        assert st_c["steps"] == 12
        assert st_c["active_prompt_tokens"] == 2000
    finally:
        wconn.close()


def test_find_active_ignores_zero_byte_wal_poisoning(tmp_path, monkeypatch):
    root = tmp_path / "antigravity"
    # Create 60 stale convs with fresh 0-byte WALs, plus 1 genuinely active conv with older .db
    active_cid = "aaaaaaaa-0000-0000-0000-000000000001"
    _, _, act_tr, act_db = _create_ag_env(
        tmp_path,
        active_cid,
        db_rows=[(0, 1, _make_step_meta())],
        jsonl_records=[{"step_index": 0, "type": "USER_INPUT", "source": "USER_EXPLICIT", "content": "active"}],
    )
    now = time.time()
    os.utime(act_tr, (now, now))
    os.utime(act_db, (now - 10, now - 10))
    # Give active conv a live non-zero WAL
    Path(str(act_db) + "-wal").write_bytes(b"x" * 128)
    os.utime(str(act_db) + "-wal", (now, now))

    for i in range(55):
        stale_cid = f"bbbbbbbb-0000-0000-0000-{i:012d}"
        _, st_dir, st_tr, st_db = _create_ag_env(
            tmp_path,
            stale_cid,
            db_rows=[(0, 1, _make_step_meta())],
            jsonl_records=[{"step_index": 0, "type": "USER_INPUT", "source": "USER_EXPLICIT", "content": "old"}],
        )
        old = now - 86400
        os.utime(st_tr, (old, old))
        os.utime(st_db, (old, old))
        os.utime(st_dir, (old, old))
        # Poisoned 0-byte WAL with brand new mtime (later than active_cid!)
        zwal = Path(str(st_db) + "-wal")
        zwal.write_bytes(b"")
        os.utime(zwal, (now + 100, now + 100))

    monkeypatch.setattr(CC, "get_platform_roots", lambda: [("TestAG", str(root))])
    found = CC.find_active_conversation_dir()
    assert Path(found).name == active_cid


# ---------------------------------------------------------------------------
# 3. SQLite+JSONL Fusion, Reopen Truncation, Browser Bijection & Stack-Rewind
# ---------------------------------------------------------------------------
def test_reopen_truncation_and_browser_checkpoint_bijection(tmp_path):
    # Fixture 1: Truncated JSONL (only last 4 steps) + DB with 37 real compactions + 10 browser checkpoints
    cid1 = "f3123dd3-0000-0000-0000-000000000001"
    db_rows = []
    idx = 0
    for c in range(37):
        db_rows.append((idx, 2, _make_step_meta(in_tok=5000, cache_tok=250_000, out_tok=100, model_enum=1525)))
        idx += 1
        db_rows.append((idx, 23, _make_step_meta(in_tok=8000, cache_tok=255_000, out_tok=500, model_enum=1525)))
        idx += 1
    for _ in range(10):
        # Browser session checkpoints: step_type==23 with prompt_tokens==0
        db_rows.append((idx, 23, _make_step_meta(in_tok=0, cache_tok=0, out_tok=0)))
        idx += 1
    db_rows.append((idx, 2, _make_step_meta(in_tok=3000, cache_tok=225_000, out_tok=200, model_enum=1525)))

    tr_recs = [
        {"step_index": idx, "type": "PLANNER_RESPONSE", "input_tokens": 3000, "cache_read_tokens": 225_000}
    ]
    _, conv_dir1, _, _ = _create_ag_env(tmp_path, cid1, db_rows=db_rows, jsonl_records=tr_recs)
    m1 = CC.analyze_transcript(str(conv_dir1))
    assert m1["compaction_round"] == 37
    assert m1["drift_level"] == "HIGH"
    assert m1["window_ceiling_tokens"] == 255_000  # prev_non_ckpt_prompt (not 263K summarizer!)
    assert m1["window_fill_pct"] == round(228_000 / 255_000 * 100, 1)
    assert m1["health"] == "CRITICAL"
    assert m1["action"] == "START_NEW_CHAT"
    assert m1["data_sources"] == ["sqlite", "jsonl"]

    # Fixture 2: 89 Browser Session Checkpoints (0 real compactions)
    cid2 = "27173843-0000-0000-0000-000000000002"
    db_rows2 = [(0, 2, _make_step_meta(in_tok=1000, cache_tok=97_000, out_tok=100, think_tok=500))]
    tr_recs2 = [{"step_index": 0, "type": "PLANNER_RESPONSE", "input_tokens": 1000, "cache_read_tokens": 97_000}]
    for i in range(1, 90):
        db_rows2.append((i, 23, _make_step_meta(in_tok=0, cache_tok=0)))
        tr_recs2.append({
            "step_index": i,
            "type": "CHECKPOINT",
            "source": "SYSTEM",
            "content": "# Browser Session Checkpoint\n\n# Parent Agent Messages",
        })
    _, conv_dir2, _, _ = _create_ag_env(tmp_path, cid2, db_rows=db_rows2, jsonl_records=tr_recs2)
    m2 = CC.analyze_transcript(str(conv_dir2))
    assert m2["compaction_round"] == 0
    assert m2["health"] == "HEALTHY"
    assert m2["pressure_source"] == "uncalibrated_tokens"
    assert m2["window_fill_pct"] is None
    assert m2["thinking_tokens"] == 500


def test_stack_rewind_different_step_index_and_shorter_tail(tmp_path):
    # JSONL-only rewind: old branch compacted at step 60 & ran to step 80;
    # rewound to step 58 (new compaction at 58) and stopped at step 65 (shorter than 80!).
    tr_p = tmp_path / "rewind.jsonl"
    recs = [
        {"step_index": 0, "type": "USER_INPUT", "source": "USER_EXPLICIT", "content": "start"},
        {
            "step_index": 57, "type": "PLANNER_RESPONSE", "model": "m1",
            "input_tokens": 10_000, "cache_read_tokens": 490_000,
        },
        # Old discarded branch:
        {
            "step_index": 60, "type": "CHECKPOINT", "input_tokens": 5000, "cache_read_tokens": 505_000,
            "content": "# Resuming from a compaction\nOld discarded summary",
        },
        {
            "step_index": 80, "type": "PLANNER_RESPONSE", "model": "m1",
            "input_tokens": 50_000, "cache_read_tokens": 300_000,
        },
        # Rewind back to step 58:
        {
            "step_index": 58, "type": "CHECKPOINT", "input_tokens": 6000, "cache_read_tokens": 506_000,
            "content": "# Resuming from a compaction\nNew canonical summary",
        },
        {
            "step_index": 65, "type": "PLANNER_RESPONSE", "model": "m1",
            "input_tokens": 2000, "cache_read_tokens": 48_000,
        },
    ]
    _write_jsonl(tr_p, recs)
    m = CC.analyze_transcript(str(tr_p))
    assert m["compaction_round"] == 1
    assert m["checkpoint_steps"] == [59]
    assert m["total_steps"] == 66
    assert m["steps_since_compaction"] == 7
    assert m["active_prompt_tokens"] == 50_000
    assert m["window_ceiling_tokens"] == 500_000  # prev_tok at step 57, not 512K summarizer
    assert m["window_fill_pct"] == 10.0
    assert m["input_tokens"] == 18_000  # 10K + 6K + 2K (discarded 5K + 50K dropped!)
    assert m["health"] == "NOMINAL"


def test_truncated_dbless_jsonl_steps_since_compaction(tmp_path):
    tr_p = tmp_path / "trunc_only.jsonl"
    recs = [
        {
            "step_index": 100, "type": "PLANNER_RESPONSE", "model": "m1",
            "input_tokens": 10_000, "cache_read_tokens": 490_000,
        },
        {
            "step_index": 120, "type": "CHECKPOINT", "input_tokens": 5000, "cache_read_tokens": 505_000,
            "content": "# Resuming from a compaction",
        },
        {
            "step_index": 150, "type": "PLANNER_RESPONSE", "model": "m1",
            "input_tokens": 5000, "cache_read_tokens": 45_000,
        },
    ]
    _write_jsonl(tr_p, recs)
    m = CC.analyze_transcript(str(tr_p))
    assert m["total_steps"] == 151
    assert m["checkpoint_steps"] == [121]
    assert m["steps_since_compaction"] == 30


# ---------------------------------------------------------------------------
# 4. CHECKPOINT Exclusion, Post-Compaction Reset & Vector B+ Counter-Anchors
# ---------------------------------------------------------------------------
def test_post_compaction_reset_tristate_and_checkpoint_token_exclusion(tmp_path):
    tr_p = tmp_path / "post_reset.jsonl"
    recs = [
        {"step_index": 0, "type": "USER_INPUT", "source": "USER_EXPLICIT", "content": "go"},
        {
            "step_index": 1, "type": "PLANNER_RESPONSE", "model": "neon",
            "input_tokens": 9000, "cache_read_tokens": 500_000,
        },
        {
            "step_index": 2, "type": "CHECKPOINT", "input_tokens": 12_000, "cache_read_tokens": 510_000,
            "content": "# Resuming from a compaction\nSummary",
        },
    ]
    _write_jsonl(tr_p, recs)
    m = CC.analyze_transcript(str(tr_p))
    assert m["compaction_round"] == 1
    assert m["active_prompt_tokens"] is None
    assert m["latest_step_prompt_tokens"] == 0  # legacy numeric compat
    assert m["window_fill_pct"] is None  # PAT-AGENT-03 honest tri-state
    assert m["pressure_source"] == "post_compaction_reset"
    assert m["pressure_level"] == "LOW"
    assert m["window_ceiling_tokens"] == 509_000  # prev_tok, not 522K summarizer
    assert m["health"] == "NOMINAL"
    assert m["action"] == "CONTINUE"


def test_vector_b_plus_counter_anchors_and_active_regime_sensitivity(tmp_path):
    # A_pos (Archetype A): Round 0 at 91.8% fill -> CAUTION + PIN_BEFORE_COMPACT (not PREPARE_TRANSITION!)
    tr_heavy = tmp_path / "r0_heavy.jsonl"
    _write_jsonl(tr_heavy, [
        {"step_index": 0, "type": "USER_INPUT", "source": "USER_EXPLICIT", "content": "code"},
        {
            "step_index": 1, "type": "PLANNER_RESPONSE", "model": "neon",
            "input_tokens": 20_000, "cache_read_tokens": 450_000,
        },
    ])
    m_pos = CC.analyze_transcript(str(tr_heavy), window_tokens=512_000)
    assert m_pos["compaction_round"] == 0
    assert m_pos["pressure_source"] == "cli_override"
    assert m_pos["window_fill_pct"] == 91.8
    assert m_pos["pressure_level"] == "IMMINENT"
    assert m_pos["health"] == "CAUTION"
    assert m_pos["action"] == "PIN_BEFORE_COMPACT"

    # Uncapped overshoot (>100% never clamped by min(100))
    m_over = CC.analyze_transcript(str(tr_heavy), window_tokens=400_000)
    assert m_over["window_fill_pct"] == 117.5

    # UL-08 Active-regime perturbation sensitivity: d(health)/d(tok) != 0
    levels = []
    for tok in (100_000, 330_000, 410_000, 470_000):
        tp = tmp_path / f"pert_{tok}.jsonl"
        _write_jsonl(tp, [
            {"step_index": 0, "type": "PLANNER_RESPONSE", "model": "neon", "input_tokens": tok, "cache_read_tokens": 0}
        ])
        res = CC.analyze_transcript(str(tp), window_tokens=512_000)
        levels.append((res["pressure_level"], res["health"], res["action"]))
    assert levels == [
        ("LOW", "HEALTHY", "CONTINUE"),
        ("MODERATE", "NOMINAL", "CONTINUE"),
        ("HIGH", "NOMINAL", "CONTINUE"),
        ("IMMINENT", "CAUTION", "PIN_BEFORE_COMPACT"),
    ]

    # A_neg (Archetype B): 480 raw GENERIC/SYSTEM_MESSAGE steps in Round 1 at 16.5% fill -> NOMINAL (0 false alarms!)
    tr_swarm = tmp_path / "r1_swarm.jsonl"
    swarm_recs = [{"step_index": 0, "type": "USER_INPUT", "source": "USER_EXPLICIT", "content": "swarm"}]
    for i in range(1, 309):
        swarm_recs.append({"step_index": i, "type": "GENERIC", "content": "tool out"})
    swarm_recs.append({"step_index": 309, "type": "PLANNER_RESPONSE", "model": "neon",
                       "input_tokens": 10_000, "cache_read_tokens": 500_000})
    swarm_recs.append({"step_index": 310, "type": "CHECKPOINT", "input_tokens": 5000, "cache_read_tokens": 510_000,
                       "content": "# Resuming from a compaction"})
    for i in range(311, 479):
        swarm_recs.append({"step_index": i, "type": "SYSTEM_MESSAGE", "source": "SYSTEM", "content": "board msg"})
    swarm_recs.append({"step_index": 479, "type": "PLANNER_RESPONSE", "model": "neon",
                       "input_tokens": 4000, "cache_read_tokens": 80_000})
    _write_jsonl(tr_swarm, swarm_recs)
    m_neg = CC.analyze_transcript(str(tr_swarm))
    assert m_neg["total_steps"] == 480
    assert m_neg["compaction_round"] == 1
    assert m_neg["window_fill_pct"] == 16.5
    assert m_neg["pressure_level"] == "LOW"
    assert m_neg["health"] == "NOMINAL"
    assert m_neg["action"] == "CONTINUE"


def test_round0_option_a_uncalibrated_and_llm_turns_fallback(tmp_path):
    # Option A across 32K, 200K, 512K, 1M without --window-tokens: zero fake %
    for tok in (28_000, 180_000, 490_000, 950_000):
        tp = tmp_path / f"uncal_{tok}.jsonl"
        _write_jsonl(tp, [
            {"step_index": 0, "type": "PLANNER_RESPONSE", "model": "unknown-future-model",
             "input_tokens": tok, "cache_read_tokens": 0}
        ])
        m = CC.analyze_transcript(str(tp))
        assert m["pressure_source"] == "uncalibrated_tokens"
        assert m["window_fill_pct"] is None
        assert m["pressure_level"] == "UNCALIBRATED"
        assert m["health"] == "HEALTHY"
        assert m["active_prompt_tokens"] == tok

    # Zero-token transcript -> disclosed llm_turns_fallback
    tp_notok = tmp_path / "notok.jsonl"
    _write_jsonl(tp_notok, [
        {"step_index": 0, "type": "USER_INPUT", "source": "USER_EXPLICIT", "content": "hi"},
        {"step_index": 1, "type": "PLANNER_RESPONSE", "model": "local-llm"},
        {"step_index": 2, "type": "GENERIC", "content": "tool"},
        {"step_index": 3, "type": "PLANNER_RESPONSE", "model": "local-llm"},
    ])
    m_fb = CC.analyze_transcript(str(tp_notok))
    assert m_fb["pressure_source"] == "llm_turns_fallback"
    assert m_fb["window_fill_pct"] is None
    assert m_fb["active_turns_since_compaction"] == 2
    assert m_fb["health"] == "HEALTHY"


def test_full_2axis_matrix_reachability_ul06():
    """Verify every declared (round, pressure) cell resolves to its exact (health, action, drift, pressure) tuple."""
    cases = [
        (0, 100_000, 512_000, "cli_override", ("HEALTHY", "CONTINUE", "NONE", "LOW")),
        (0, 350_000, 512_000, "cli_override", ("NOMINAL", "CONTINUE", "NONE", "MODERATE")),
        (0, 420_000, 512_000, "cli_override", ("NOMINAL", "CONTINUE", "NONE", "HIGH")),
        (0, 470_000, 512_000, "cli_override", ("CAUTION", "PIN_BEFORE_COMPACT", "NONE", "IMMINENT")),
        (0, 100_000, None, None, ("HEALTHY", "CONTINUE", "NONE", "UNCALIBRATED")),
        (1, None, 512_000, "in_session_peak", ("NOMINAL", "CONTINUE", "LOW", "LOW")),
        (1, 350_000, 512_000, "in_session_peak", ("NOMINAL", "CONTINUE", "LOW", "MODERATE")),
        (1, 420_000, 512_000, "in_session_peak", ("CAUTION", "PREPARE_TRANSITION", "LOW", "HIGH")),
        (1, 470_000, 512_000, "in_session_peak", ("CAUTION", "PREPARE_TRANSITION", "LOW", "IMMINENT")),
        (2, 100_000, 512_000, "in_session_peak", ("CAUTION", "PREPARE_TRANSITION", "MODERATE", "LOW")),
        (2, 350_000, 512_000, "in_session_peak", ("CAUTION", "PREPARE_TRANSITION", "MODERATE", "MODERATE")),
        (2, 420_000, 512_000, "in_session_peak", ("CRITICAL", "START_NEW_CHAT", "MODERATE", "HIGH")),
        (2, 470_000, 512_000, "in_session_peak", ("CRITICAL", "START_NEW_CHAT", "MODERATE", "IMMINENT")),
        (3, 40_000, 512_000, "in_session_peak", ("CRITICAL", "START_NEW_CHAT", "HIGH", "LOW")),
    ]
    seen_health = set()
    seen_action = set()
    seen_drift = set()
    seen_pressure = set()
    for r, act, ceil, csrc, expected in cases:
        res = CC._evaluate_vector_b_plus(
            compaction_round=r,
            active_prompt_tokens=act,
            active_turns_since_compaction=1 if act else 0,
            peak_step_prompt_tokens=act or 0,
            input_tokens=act or 0,
            cache_read_tokens=0,
            window_ceiling_tokens=ceil,
            calibration_source=csrc,
            transport_bytes=1024,
        )
        got = (res["health"], res["action"], res["drift_level"], res["pressure_level"])
        assert got == expected, f"Mismatch for r={r}, act={act}: got {got}, expected {expected}"
        seen_health.add(res["health"])
        seen_action.add(res["action"])
        seen_drift.add(res["drift_level"])
        seen_pressure.add(res["pressure_level"])

    assert seen_health == {"HEALTHY", "NOMINAL", "CAUTION", "CRITICAL"}
    assert seen_action == {"CONTINUE", "PIN_BEFORE_COMPACT", "PREPARE_TRANSITION", "START_NEW_CHAT"}
    assert seen_drift == {"NONE", "LOW", "MODERATE", "HIGH"}
    assert seen_pressure == {"LOW", "MODERATE", "HIGH", "IMMINENT", "UNCALIBRATED"}


# ---------------------------------------------------------------------------
# 5. Claude Code & Codex Adapters (H-S2-04 / D-09, D-10, UL-04)
# ---------------------------------------------------------------------------
def test_claude_code_adapter_dedup_agent_synthetic_and_conservation(tmp_path):
    cc_path = tmp_path / "3ef6ad33-test.jsonl"
    recs = [
        {"type": "summary", "summary": "Session Title (NOT a compaction!)"},
        {"type": "user", "sessionId": "cc-sess-001", "message": {"role": "user", "content": "Build X"}},
        # Streaming multi-block assistant message sharing msg_id (should NOT double-count tokens!)
        {
            "type": "assistant",
            "sessionId": "cc-sess-001",
            "message": {
                "id": "msg_01",
                "model": "claude-opus-5",
                "usage": {
                    "input_tokens": 100,
                    "cache_creation_input_tokens": 20_000,
                    "cache_read_input_tokens": 80_000,
                    "output_tokens": 50,
                },
                "content": [{"type": "thinking", "thinking": "plan steps"}],
            },
        },
        {
            "type": "assistant",
            "sessionId": "cc-sess-001",
            "message": {
                "id": "msg_01",
                "model": "claude-opus-5",
                "usage": {
                    "input_tokens": 100,
                    "cache_creation_input_tokens": 20_000,
                    "cache_read_input_tokens": 80_000,
                    "output_tokens": 250,
                },
                "content": [
                    {"type": "tool_use", "id": "tu_1", "name": "Task", "input": {}},
                    {"type": "tool_use", "id": "tu_2", "name": "Agent", "input": {}},
                ],
            },
        },
        # Tool result user frame (MUST NOT count as human prompt!)
        {
            "type": "user",
            "sessionId": "cc-sess-001",
            "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "tu_1", "content": "ok"}]},
        },
        # Synthetic 0-token assistant frame (MUST NOT pollute model!)
        {
            "type": "assistant",
            "sessionId": "cc-sess-001",
            "message": {"id": "msg_syn", "model": "<synthetic>", "usage": {"input_tokens": 0, "output_tokens": 0}},
        },
        # Real compaction boundary
        {"type": "system", "subtype": "compact_boundary", "sessionId": "cc-sess-001"},
        # Post-compaction human turn + assistant reply
        {"type": "user", "sessionId": "cc-sess-001", "message": {"role": "user", "content": "Next"}},
        {
            "type": "assistant",
            "sessionId": "cc-sess-001",
            "message": {
                "id": "msg_02",
                "model": "claude-opus-5",
                "usage": {
                    "input_tokens": 50,
                    "cache_creation_input_tokens": 950,
                    "cache_read_input_tokens": 19_000,
                    "output_tokens": 100,
                },
                "content": [{"type": "text", "text": "Done"}],
            },
        },
    ]
    _write_jsonl(cc_path, recs)
    m = CC.analyze_transcript(str(cc_path))
    assert m["dialect"] == "claude_code"
    assert m["conv_id"] == "cc-sess-001"
    assert m["compaction_round"] == 1  # summary ignored, compact_boundary counted!
    assert m["user_inputs"] == 2       # tool_result frame excluded!
    assert m["direct_subagents"] == 2  # Task + Agent both counted!
    assert m["active_model"] == "claude-opus-5"
    assert "<synthetic>" not in m["models"]
    # UL-04 exact conservation: msg_01 (100+20000+80000=100100) + msg_02 (50+950+19000=20000) = 120100
    assert m["input_tokens"] == 21_100
    assert m["cache_read_tokens"] == 99_000
    assert m["input_tokens"] + m["cache_read_tokens"] == 120_100
    assert m["output_tokens"] == 350   # 250 + 100 (streaming dedup kept max output=250)
    assert m["cache_hit_pct"] == round(99_000 / 120_100 * 100, 1)
    assert m["window_ceiling_tokens"] == 100_100
    assert m["active_prompt_tokens"] == 20_000
    assert m["window_fill_pct"] == 20.0
    assert m["thinking_chars"] == len("plan steps")
    assert "thinking_tokens" not in m


def test_codex_adapter_inclusive_input_mcw_reasoning_and_paired_compaction(tmp_path):
    cx_path = tmp_path / "rollout-2026-08-01-test.jsonl"
    recs = [
        {"type": "session_meta", "payload": {"id": "019fa75a-clean-uuid"}},
        {"type": "turn_context", "payload": {"model": "gpt-5.6-luna"}},
        {"type": "event_msg", "payload": {"type": "user_message", "message": "hello"}},
        {
            "type": "event_msg",
            "payload": {
                "type": "token_count",
                "info": {
                    "model_context_window": 258_400,
                    "last_token_usage": {
                        "input_tokens": 220_000, "cached_input_tokens": 200_000, "output_tokens": 1000,
                    },
                    "total_token_usage": {
                        "input_tokens": 220_000,
                        "cached_input_tokens": 200_000,
                        "output_tokens": 1000,
                        "reasoning_output_tokens": 400,
                        "total_tokens": 221_000,
                    },
                },
            },
        },
        # Duplicate status poll (same total_tokens) must NOT increment turn count
        {
            "type": "event_msg",
            "payload": {
                "type": "token_count",
                "info": {
                    "model_context_window": 258_400,
                    "last_token_usage": {
                        "input_tokens": 220_000, "cached_input_tokens": 200_000, "output_tokens": 1000,
                    },
                    "total_token_usage": {
                        "input_tokens": 220_000,
                        "cached_input_tokens": 200_000,
                        "output_tokens": 1000,
                        "reasoning_output_tokens": 400,
                        "total_tokens": 221_000,
                    },
                },
            },
        },
        # Paired compacted + context_compacted (MUST count as 1, NOT 2!)
        {"type": "compacted", "payload": {}},
        {"type": "event_msg", "payload": {"type": "context_compacted"}},
        {"type": "turn_context", "payload": {"model": "gpt-5.6-sol"}},
        {
            "type": "event_msg",
            "payload": {
                "type": "token_count",
                "info": {
                    "model_context_window": 258_400,
                    "last_token_usage": {"input_tokens": 50_000, "cached_input_tokens": 45_000, "output_tokens": 500},
                    "total_token_usage": {
                        "input_tokens": 270_000,
                        "cached_input_tokens": 245_000,
                        "output_tokens": 1500,
                        "reasoning_output_tokens": 650,
                        "total_tokens": 271_500,
                    },
                },
            },
        },
    ]
    _write_jsonl(cx_path, recs)
    m = CC.analyze_transcript(str(cx_path))
    assert m["dialect"] == "codex"
    assert m["conv_id"] == "019fa75a-clean-uuid"
    assert m["compaction_round"] == 1
    assert m["user_inputs"] == 1
    assert m["active_model"] == "gpt-5.6-sol"
    assert set(m["models"].keys()) == {"gpt-5.6-luna", "gpt-5.6-sol"}
    assert m["window_ceiling_tokens"] == 258_400
    assert m["pressure_source"] == "native_window"
    # Active fill = 50,000 / 258,400 = 19.3% (NOT double-counted 95,000!)
    assert m["active_prompt_tokens"] == 50_000
    assert m["window_fill_pct"] == round(50_000 / 258_400 * 100, 1)
    assert m["active_turns_since_compaction"] == 1
    # UL-04 exact conservation: uncached_in = 270K - 245K = 25K; cache = 245K; hit = 245/270 = 90.7%
    assert m["input_tokens"] == 25_000
    assert m["cache_read_tokens"] == 245_000
    assert m["cache_hit_pct"] == round(245_000 / 270_000 * 100, 1)
    assert m["output_tokens"] == 1500
    assert m["thinking_tokens"] == 650
    assert m["health"] == "NOMINAL"
    assert m["action"] == "CONTINUE"


# ---------------------------------------------------------------------------
# 6. Model Hygiene, Thinking Decoupling & Mid-Session Switch (H-S2-05)
# ---------------------------------------------------------------------------
def test_mid_session_model_switch_thinking_tie_and_telemetry_no_unknown(tmp_path, monkeypatch):
    cid = "eeeeeeee-0000-0000-0000-000000000005"
    # Model A (enum 1528) compacts at 256K; then user switches to Model B (enum 1535) at 100K
    db_rows = [
        (0, 1, _make_step_meta()),
        (1, 2, _make_step_meta(in_tok=6000, cache_tok=250_000, out_tok=500, think_tok=300, model_enum=1528)),
        (2, 23, _make_step_meta(in_tok=5000, cache_tok=255_000, out_tok=400, think_tok=100, model_enum=1528)),
        (3, 2, _make_step_meta(in_tok=2000, cache_tok=98_000, out_tok=200, think_tok=150, model_enum=1535)),
    ]
    # Exact token tie between JSONL and DB (old L479 dropped thinking_tokens on exact tie!)
    tr_recs = [
        {"step_index": 0, "type": "USER_INPUT", "source": "USER_EXPLICIT", "content": "start"},
        {"step_index": 1, "type": "PLANNER_RESPONSE", "model": "model-A",
         "input_tokens": 6000, "cache_read_tokens": 250_000, "output_tokens": 500},
        {"step_index": 2, "type": "CHECKPOINT", "input_tokens": 5000, "cache_read_tokens": 255_000,
         "output_tokens": 400, "content": "# Resuming from a compaction"},
        {"step_index": 3, "type": "PLANNER_RESPONSE", "model": "model-B",
         "input_tokens": 2000, "cache_read_tokens": 98_000, "output_tokens": 200},
    ]
    root, conv_dir, _, _ = _create_ag_env(tmp_path, cid, db_rows=db_rows, jsonl_records=tr_recs)
    m = CC.analyze_transcript(str(conv_dir))
    assert m["active_model"] == "model-B"
    assert m["model"] == "model-B"
    assert m["primary_model"] == "model-A"
    assert "unknown" not in m["models"]
    assert m["thinking_tokens"] == 550  # preserved despite exact db_in == tr_in tie!
    assert m["pressure_source"] == "in_session_peak_session_fallback"
    assert m["window_ceiling_tokens"] == 256_000
    assert m["window_fill_pct"] == round(100_000 / 256_000 * 100, 1)

    # Cross-platform --tokens aggregation: zero "unknown" lock-out!
    monkeypatch.setattr(CC, "get_platform_roots", lambda: [("TestAG", str(root))])
    tel = CC.aggregate_cross_platform_telemetry(days=30)
    assert "unknown" not in tel["models"]
    assert set(tel["models"].keys()) == {"model-A", "model-B"}
    assert tel["platforms"][0]["thinking_tokens"] == 550


# ---------------------------------------------------------------------------
# 7. CLI Entrypoint, --window-tokens & Markdown Scorecard Output
# ---------------------------------------------------------------------------
def test_cli_window_tokens_markdown_and_invalid_flag(tmp_path):
    tr_p = tmp_path / "cli_r0.jsonl"
    _write_jsonl(tr_p, [
        {"step_index": 0, "type": "USER_INPUT", "source": "USER_EXPLICIT", "content": "hi"},
        {"step_index": 1, "type": "PLANNER_RESPONSE", "model": "neon",
         "input_tokens": 20_000, "cache_read_tokens": 450_000, "output_tokens": 300},
    ])

    r_md = subprocess.run(
        [sys.executable, "-B", str(SCRIPT_PATH), "--transcript", str(tr_p), "--window-tokens", "512000"],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert r_md.returncode == 0, r_md.stderr
    assert "Axis 1 — Cumulative Drift" in r_md.stdout
    assert "Axis 2 — Active Window Pressure" in r_md.stdout
    assert "Axis 3 — Transport Hygiene" in r_md.stdout
    assert "PIN_BEFORE_COMPACT" in r_md.stdout
    assert "91.8%" in r_md.stdout

    r_bad = subprocess.run(
        [sys.executable, "-B", str(SCRIPT_PATH), "--transcript", str(tr_p), "--window-tokens", "0"],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert r_bad.returncode != 0


def test_codex_fallback_compaction_and_tokenless_turns(tmp_path):
    cx_path = tmp_path / "codex_fallback.jsonl"
    _write_jsonl(cx_path, [
        {"type": "session_meta", "payload": {"id": "codex-min-01"}},
        {"type": "event_msg", "payload": {"type": "user_message", "message": "go"}},
        {"type": "event_msg", "payload": {"type": "agent_message", "message": "reply 1"}},
        {"type": "event_msg", "payload": {"type": "context_compacted"}},
        {"type": "event_msg", "payload": {"type": "agent_message", "message": "reply 2"}},
    ])
    m = CC.analyze_transcript(str(cx_path))
    assert m["dialect"] == "codex"
    assert m["compaction_round"] == 1
    assert m["active_turns_since_compaction"] == 1
    # BC-03: turns > 0 without tokens must route to llm_turns_fallback (NOT post_compaction_reset!)
    assert m["pressure_source"] == "llm_turns_fallback"
    assert m["pressure_level"] == "UNCALIBRATED"
    assert m["window_fill_pct"] is None
    assert m["health"] == "NOMINAL"
    assert "0 post-compaction LLM turns" not in m["risk_desc"]


def test_aggregate_telemetry_honors_live_wal_mtime_and_transport_hygiene_decoupled(tmp_path, monkeypatch):
    cid = "cccccccc-0000-0000-0000-000000000099"
    root, _, tr_p, db_p = _create_ag_env(
        tmp_path,
        cid,
        db_rows=[(0, 2, _make_step_meta(in_tok=1000, out_tok=500, cache_tok=4000, think_tok=250))],
        jsonl_records=[
            {"step_index": 0, "type": "PLANNER_RESPONSE", "model": "live-model",
             "input_tokens": 1000, "cache_read_tokens": 4000, "output_tokens": 500}
        ],
    )
    # Age base .db and transcript past 30-day cutoff, but keep live non-zero WAL fresh!
    old_t = time.time() - (60 * 86400)
    os.utime(db_p, (old_t, old_t))
    os.utime(tr_p, (old_t, old_t))
    wal_p = Path(str(db_p) + "-wal")
    wal_p.write_bytes(b"")  # will open via immutable fallback if non-SQLite, so use real WAL!
    wconn = sqlite3.connect(str(db_p))
    wconn.execute("PRAGMA wal_autocheckpoint=0")
    wconn.execute(
        "INSERT INTO steps VALUES (?, ?, ?)",
        (1, 2, _make_step_meta(in_tok=2000, out_tok=300, cache_tok=8000, think_tok=100)),
    )
    wconn.commit()
    try:
        os.utime(db_p, (old_t, old_t))
        now = time.time()
        os.utime(wal_p, (now, now))
        monkeypatch.setattr(CC, "get_platform_roots", lambda: [("TestAG", str(root))])
        tel = CC.aggregate_cross_platform_telemetry(days=7)
        assert tel["platforms"][0]["conversations"] == 1
        assert tel["platforms"][0]["input_tokens"] == 3000
        assert tel["platforms"][0]["thinking_tokens"] == 350
        # BC-05b: aged transcript metadata (model + worker classification) still merges into WAL-fresh conv!
        assert "live-model" in tel["models"]
    finally:
        wconn.close()

    # Axis-3 Transport Hygiene: HEAVY bytes on Round 0 must NOT elevate memory health
    res = CC._evaluate_vector_b_plus(
        compaction_round=0,
        active_prompt_tokens=50_000,
        active_turns_since_compaction=5,
        peak_step_prompt_tokens=50_000,
        input_tokens=50_000,
        cache_read_tokens=0,
        window_ceiling_tokens=512_000,
        calibration_source="cli_override",
        transport_bytes=60 * 1024 * 1024,
    )
    assert res["transport_level"] == "HEAVY"
    assert res["health"] == "HEALTHY"
    assert "pruning" not in res["risk_desc"].lower()


# ---------------------------------------------------------------------------
# 8. Stage-3 Blind-Critic Regressions (BC-01..BC-08)
# ---------------------------------------------------------------------------
def test_bc01_conv_id_miss_path_traversal_and_exact_over_prefix(tmp_path, monkeypatch):
    r1 = tmp_path / "root1"
    r2 = tmp_path / "root2"
    (r1 / "brain" / "abc-prefix-long").mkdir(parents=True)
    (r2 / "brain" / "abc").mkdir(parents=True)
    monkeypatch.setattr(CC, "get_platform_roots", lambda: [("R1", str(r1)), ("R2", str(r2))])

    # Exact match across roots beats prefix match in earlier root
    assert Path(CC.find_active_conversation_dir("abc")) == r2 / "brain" / "abc"
    # Nonexistent ID returns None (never falls through to unrelated active session!)
    assert CC.find_active_conversation_dir("99999999-nonexistent") is None
    # Reject path traversal / dot dirs
    assert CC.find_active_conversation_dir(".") is None
    assert CC.find_active_conversation_dir("..") is None
    assert CC.find_active_conversation_dir("../brain") is None


def test_bc02_eager_probe_triggers_ro_immutable_fallback_on_readonly_wal(tmp_path, monkeypatch):
    db_p = tmp_path / "ro_wal.db"
    conn = sqlite3.connect(str(db_p))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("CREATE TABLE steps (idx INTEGER PRIMARY KEY, step_type INTEGER, metadata BLOB)")
    conn.execute("INSERT INTO steps VALUES (?, ?, ?)", (0, 2, _make_step_meta(in_tok=500, cache_tok=4500)))
    conn.commit()
    conn.close()
    # Non-zero WAL triggers the ?mode=ro branch; simulate SQLite's lazy-connect OperationalError on execute()
    Path(str(db_p) + "-wal").write_bytes(b"\x00" * 64)
    real_connect = sqlite3.connect

    class _LazyFailConn:
        def __init__(self):
            self.closed = False

        def execute(self, *_args, **_kwargs):
            raise sqlite3.OperationalError("attempt to write a readonly database")

        def close(self):
            self.closed = True

    calls = []

    def _fake_connect(database, *args, **kwargs):
        calls.append(database)
        if "immutable=1" not in str(database):
            return _LazyFailConn()
        return real_connect(database, *args, **kwargs)

    monkeypatch.setattr(CC.sqlite3, "connect", _fake_connect)
    st = CC.extract_db_step_telemetry(str(db_p))
    assert len(calls) == 2
    assert "immutable=1" not in calls[0]
    assert "immutable=1" in calls[1]
    assert st["open_mode"] == "ro_immutable_fallback"
    assert st["steps"] == 1
    assert st["input_tokens"] == 500
    assert st["cache_read_tokens"] == 4500


def test_bc04_truncated_reopen_unmapped_enum_model_switch_fallback(tmp_path):
    cid = "bc040000-0000-0000-0000-000000000004"
    # DB has compaction under enum 1528 (not present in reopened JSONL), active under enum 1535 -> model-B
    db_rows = [
        (0, 14, _make_step_meta()),
        (1, 15, _make_step_meta(in_tok=10_000, cache_tok=890_000, out_tok=500, model_enum=1528)),
        (2, 23, _make_step_meta(in_tok=10_000, cache_tok=895_000, out_tok=500, model_enum=1528)),
        (3, 15, _make_step_meta(in_tok=5_000, cache_tok=95_000, out_tok=200, model_enum=1535)),
    ]
    tr_recs = [
        {"step_index": 3, "type": "PLANNER_RESPONSE", "model": "model-B",
         "input_tokens": 5_000, "cache_read_tokens": 95_000, "output_tokens": 200},
    ]
    _, conv_dir, _, _ = _create_ag_env(tmp_path, cid, db_rows=db_rows, jsonl_records=tr_recs)
    m = CC.analyze_transcript(str(conv_dir))
    assert m["active_model"] == "model-B"
    assert m["window_ceiling_tokens"] == 900_000
    assert m["pressure_source"] == "in_session_peak_session_fallback"
    # Direct helper check with unnamed peak + named active_model
    ceil, src = CC._calibrate_window_ceiling(1, "model-B", [(None, 900_000)])
    assert (ceil, src) == (900_000, "in_session_peak_session_fallback")


def test_bc05_empty_db_skipped_and_days_zero_rejected(tmp_path, monkeypatch):
    root = tmp_path / "ag_empty"
    (root / "conversations").mkdir(parents=True)
    (root / "brain").mkdir(parents=True)
    # Empty 0-row DB should not inflate user_conversations
    empty_db = root / "conversations" / "empty000.db"
    conn = sqlite3.connect(str(empty_db))
    conn.execute("CREATE TABLE steps (idx INTEGER PRIMARY KEY, step_type INTEGER, metadata BLOB)")
    conn.commit()
    conn.close()
    monkeypatch.setattr(CC, "get_platform_roots", lambda: [("TestAG", str(root))])
    tel = CC.aggregate_cross_platform_telemetry(days=None, all_time=False)
    assert tel["window"] == "All-Time"
    assert tel["platforms"][0]["conversations"] == 0

    r_bad_days = subprocess.run(
        [sys.executable, "-B", str(SCRIPT_PATH), "--days", "0"],
        capture_output=True, text=True, encoding="utf-8",
    )
    assert r_bad_days.returncode != 0


def test_bc06_legacy_db_and_post_idx_tail_fusion(tmp_path):
    # Legacy DB (metadata-only table) must not erase JSONL compaction checkpoints
    cid = "bc060000-0000-0000-0000-000000000006"
    root = tmp_path / "ag_leg"
    conv_dir = root / "brain" / cid
    tr_p = conv_dir / ".system_generated" / "logs" / "transcript.jsonl"
    tr_p.parent.mkdir(parents=True, exist_ok=True)
    _write_jsonl(tr_p, [
        {"step_index": 0, "type": "PLANNER_RESPONSE", "model": "m1", "input_tokens": 1000, "cache_read_tokens": 99_000},
        {"step_index": 1, "type": "CHECKPOINT", "input_tokens": 1000, "cache_read_tokens": 100_000,
         "content": "# Resuming from a compaction"},
        {"step_index": 2, "type": "PLANNER_RESPONSE", "model": "m1", "input_tokens": 500, "cache_read_tokens": 19_500},
    ])
    db_p = root / "conversations" / f"{cid}.db"
    db_p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_p))
    conn.execute("CREATE TABLE steps (metadata BLOB)")
    conn.execute("INSERT INTO steps VALUES (?)", (_make_step_meta(in_tok=1000, cache_tok=99_000),))
    conn.commit()
    conn.close()
    m_leg = CC.analyze_transcript(str(conv_dir))
    assert m_leg["compaction_round"] == 1

    # Full-schema DB with newer JSONL tail (si > db_max) must carry tail tokens, models & peak
    cid2 = "bc060001-0000-0000-0000-000000000006"
    db_rows = [(0, 15, _make_step_meta(in_tok=1000, cache_tok=49_000, out_tok=100, think_tok=50, model_enum=1535))]
    tr_recs = [
        {"step_index": 0, "type": "PLANNER_RESPONSE", "model": "m1",
         "input_tokens": 1000, "cache_read_tokens": 49_000, "output_tokens": 100},
        {"step_index": 1, "type": "PLANNER_RESPONSE", "model": "m2",
         "input_tokens": 2000, "cache_read_tokens": 198_000, "output_tokens": 200, "thinking_tokens": 80},
        {"step_index": 2, "type": "CHECKPOINT", "input_tokens": 1000, "cache_read_tokens": 200_000,
         "content": "# Resuming from a compaction"},
    ]
    _, conv_dir2, _, _ = _create_ag_env(tmp_path / "tail", cid2, db_rows=db_rows, jsonl_records=tr_recs)
    m_tail = CC.analyze_transcript(str(conv_dir2))
    assert m_tail["compaction_round"] == 1
    assert m_tail["peak_step_prompt_tokens"] == 200_000
    assert m_tail["input_tokens"] == 4000
    assert m_tail["thinking_tokens"] == 130
    assert "m2" in m_tail["models"]


def test_bc07_codex_segment_reset_ltu_only_and_mixed_compactions(tmp_path):
    # Segment reset + mixed paired and unpaired compactions
    cx1 = tmp_path / "codex_reset.jsonl"
    _write_jsonl(cx1, [
        {"type": "session_meta", "payload": {"id": "cx-reset-1"}},
        {"type": "turn_context", "payload": {"model": "gpt-5.6-sol"}},
        {"type": "event_msg", "payload": {"type": "token_count", "info": {
            "model_context_window": 200_000,
            "last_token_usage": {"input_tokens": 100_000, "cached_input_tokens": 80_000, "output_tokens": 500},
            "total_token_usage": {
                "input_tokens": 100_000, "cached_input_tokens": 80_000,
                "output_tokens": 500, "reasoning_output_tokens": 200, "total_tokens": 100_500,
            },
        }}},
        {"type": "compacted", "payload": {}},
        {"type": "event_msg", "payload": {"type": "context_compacted"}},
        # Resumed segment counter drops from 100,500 -> 40,200
        {"type": "event_msg", "payload": {"type": "token_count", "info": {
            "model_context_window": 200_000,
            "last_token_usage": {"input_tokens": 40_000, "cached_input_tokens": 30_000, "output_tokens": 200},
            "total_token_usage": {
                "input_tokens": 40_000, "cached_input_tokens": 30_000,
                "output_tokens": 200, "reasoning_output_tokens": 50, "total_tokens": 40_200,
            },
        }}},
        # Unpaired context_compacted after intervening turn MUST count as Round 2!
        {"type": "event_msg", "payload": {"type": "context_compacted"}},
    ])
    m1 = CC.analyze_transcript(str(cx1))
    assert m1["compaction_round"] == 2
    assert m1["input_tokens"] == 30_000       # (100K-80K) + (40K-30K)
    assert m1["cache_read_tokens"] == 110_000  # 80K + 30K
    assert m1["thinking_tokens"] == 250

    # ltu-only fallback preserves cached, output, reasoning & model weights
    cx2 = tmp_path / "codex_ltu_only.jsonl"
    _write_jsonl(cx2, [
        {"type": "session_meta", "payload": {"id": "cx-ltu-1"}},
        {"type": "turn_context", "payload": {"model": "gpt-5.6-sol"}},
        {"type": "event_msg", "payload": {"type": "token_count", "info": {
            "model_context_window": 200_000,
            "last_token_usage": {
                "input_tokens": 80_000, "cached_input_tokens": 60_000,
                "output_tokens": 400, "reasoning_output_tokens": 120,
            },
        }}},
    ])
    m2 = CC.analyze_transcript(str(cx2))
    assert m2["input_tokens"] == 20_000
    assert m2["cache_read_tokens"] == 60_000
    assert m2["output_tokens"] == 400
    assert m2["thinking_tokens"] == 120
    assert m2["models"]["gpt-5.6-sol"] == 20_400


def test_bc08_generic_jsonl_malformed_claude_sidechain_and_forked_swarm(tmp_path):
    # 0-byte & malformed JSONL survive cleanly
    empty_p = tmp_path / "empty.jsonl"
    empty_p.write_text("", encoding="utf-8")
    m_emp = CC.analyze_transcript(str(empty_p))
    assert m_emp["total_steps"] == 0
    assert m_emp["health"] == "HEALTHY"

    # Generic JSONL with type="assistant" increments turns
    gen_p = tmp_path / "generic.jsonl"
    _write_jsonl(gen_p, [
        {"type": "user", "content": "hi"},
        {"type": "assistant", "model": "local-7b", "content": "hello"},
    ])
    m_gen = CC.analyze_transcript(str(gen_p))
    assert m_gen["dialect"] == "generic"
    assert m_gen["active_turns_since_compaction"] == 1
    assert m_gen["active_model"] == "local-7b"

    # Claude Code sidechain isolation + per-field streaming max
    cc_p = tmp_path / "cc_sc.jsonl"
    _write_jsonl(cc_p, [
        {"type": "user", "sessionId": "sc-1", "message": {"role": "user", "content": "go"}},
        {"type": "assistant", "sessionId": "sc-1", "message": {
            "id": "m1", "model": "claude-opus-5",
            "usage": {"input_tokens": 1000, "cache_read_input_tokens": 99_000, "output_tokens": 10},
        }},
        # Partial final chunk with higher output but 0 input must preserve max(1000, 99000)
        {"type": "assistant", "sessionId": "sc-1", "message": {
            "id": "m1", "model": "claude-opus-5",
            "usage": {"input_tokens": 0, "cache_read_input_tokens": 0, "output_tokens": 200},
        }},
        # Sidechain subagent frame with smaller prompt must NOT overwrite main active_prompt_tokens
        {"type": "assistant", "isSidechain": True, "sessionId": "sc-1", "message": {
            "id": "m_sc", "model": "claude-haiku-5",
            "usage": {"input_tokens": 500, "cache_read_input_tokens": 1500, "output_tokens": 50},
        }},
    ])
    m_cc = CC.analyze_transcript(str(cc_p))
    assert m_cc["active_prompt_tokens"] == 100_000
    assert m_cc["active_model"] == "claude-opus-5"
    assert m_cc["output_tokens"] == 250

    # Forked /swarm worker with USER_INPUT L1 followed by worker SYSTEM_MESSAGE is excluded
    fk_p = tmp_path / "forked_worker.jsonl"
    _write_jsonl(fk_p, [
        {"type": "USER_INPUT", "source": "USER_EXPLICIT", "content": "main prompt"},
        {"type": "SYSTEM_MESSAGE", "source": "SYSTEM",
         "content": "[msg] content=Your assignment (recorded on the board as #2): do work"},
    ])
    assert CC.is_user_conversation(str(fk_p)) is False
