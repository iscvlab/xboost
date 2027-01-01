---
name: xcontext
description: >
  Inspect agent transcripts (Antigravity, Claude Code, Codex, JSONL) and SQLite step logs for decoupled compaction drift, token-first window pressure, transport hygiene, and token telemetry (/xcontext, /context).
  Use when checking compaction round, window fill, memory drift, or token usage (--window-tokens, --tokens, --days N).
  Do NOT use for doc sync (/xsync) or kickoff (/xkickoff).
---

# `/xcontext` (Context, Compaction & Token Telemetry Diagnostic)

Inspect the active AI agent conversation transcript (`transcript.jsonl` or `--transcript <path>`) and companion SQLite step databases (`conversations/*.db` via strict read-only conditional WAL URI mode) to report a **Decoupled 2-Axis Memory Health Scorecard** (**Axis 1: Cumulative Compaction Drift** × **Axis 2: Active Window Pressure [Token-First]**), **Axis 3: Transport Hygiene** (transcript byte size), and **Cross-Platform Token Telemetry**.

Portable across any AI coding agent (Antigravity, Claude Code, Codex, or generic JSONL) on Windows, macOS, and Linux. Zero external dependencies (Python standard library only).

Red failure modes prevented:
1. Pushing long sessions past Round 2+ where multi-pass summarization silently erodes early constraints.
2. False alarms right after Compaction #1 caused by raw step counters or non-LLM tool/swarm log inflation.
3. Undercounting compactions after reopen transcript truncation, overcounting Browser Session Checkpoints or rewind duplicates, or mutating archived `.db-wal` files during read-only inspection.

---

## When Not to Use

Kickoff prompt → [`/xkickoff`](../xkickoff/SKILL.md) • Doc sync → [`/xsync`](../xsync/SKILL.md) • Planning → [`/xplan`](../xplan/SKILL.md) • Deep research → [`/xdeep-research`](../xdeep-research/SKILL.md) • Skill authoring → [`/xcreate-skill`](../xcreate-skill/SKILL.md) • Playbook ratchet → [`/xlearn`](../xlearn/SKILL.md) • Implementation/debug → [`/xboost`](../xboost/SKILL.md) • Doc briefing → [`/xbrief`](../xbrief/SKILL.md) • Local triage → [`/xsieve`](../xsieve/SKILL.md) • Parallel/swarm offloading → [`/xultra`](../xultra/SKILL.md) • Two-stage relay → [`/xrelay`](../xrelay/SKILL.md).

---

## Standard Operating Procedure (Every Run)

### Step 1: Execute the Diagnostic Script

Run the deterministic analyzer ([`scripts/check_context.py`](scripts/check_context.py)) relative to this skill's directory (`<SKILL_DIR>`):

* **Windows / macOS / Linux** *(pass `--conv-id <conversation-id>` when known for exact targeting across concurrent tabs or `/swarm` runs; pass `--window-tokens <N>` on Round 0 if you want calibrated `%` against a known model ceiling)*:
  ```bash
  python -B "<SKILL_DIR>/scripts/check_context.py" --conv-id <conversation-id>
  ```

Optional flags:
- `--conv-id <id_or_prefix>`: Target a specific main session or `/swarm` worker UUID/prefix deterministically.
- `--transcript <path>`: Inspect any Antigravity, Claude Code, Codex, or generic `.jsonl` transcript directly (auto-detects dialect, deduplicates streaming usage, normalizes inclusive/exclusive cache accounting, and extracts native `model_context_window` when reported).
- `--window-tokens <N>`: Explicit positive context-window ceiling in tokens (Priority #1 calibration; enables calibrated `%` even at Round 0).
- `--tokens` / `--days <N>` / `--all-time`: Aggregate cross-platform token and orchestration telemetry (`input_tokens`, `cache_read_tokens`, `output_tokens`, exact `thinking_tokens`, `models`, `subagents_spawned`, `swarm_workers_added`, `workflows_run`, `user_conversations` vs `worker_conversations`) using safe read-only SQLite opens (`0` archived `.db-wal` mutations, `0` synthetic `"unknown"` model pollution).
- `--json`: Output structured JSON preserving all legacy top-level keys (`window_fill_pct` is `float | null` under tri-state calibration) plus additive dual-axis fields (`drift_level`, `pressure_level`, `pressure_source`, `window_ceiling_tokens`, `active_prompt_tokens`, `active_turns_since_compaction`, `active_model`, `primary_model`, `transport_bytes`, `transport_level`, `trigger_reasons`, `dialect`, `data_sources`) and exact `thinking_tokens` only when reported by the backend.

In bare mode without `--conv-id`, `check_context.py` scans `conversations/*.db` (ignoring `0 B` `.db-wal` artifacts) and `brain/*` mtimes, filtering out isolated subagents and forked `/swarm` workers to target the latest main user session.

### Step 2: Evaluate the Decoupled 2-Axis Health Rubric

`check_context.py` fuses canonical SQLite `steps` (gating compactions strictly on real compaction boundaries and excluding Browser Session Checkpoints) with Stack-Rewind deduplicated JSONL transcripts, then scores **Axis 1** and **Axis 2** independently (with **Axis 3: Transport Hygiene** reported as an advisory byte-size indicator that never fabricates memory pruning):

**Axis 2 Window Calibration Priority** (zero hardcoded step quotas or volatile model-codename window tables):
1. `--window-tokens <N>` (`cli_override`)
2. Transcript-reported native `model_context_window` (`native_window`, e.g., Codex)
3. `Round ≥ 1` in-session `max(pre_compaction_prompt_tokens)` scoped to `active_model` (`in_session_peak`, or disclosed `in_session_peak_session_fallback` after a mid-session model switch)
4. `Round 0` without override or native window → transparent raw prompt tokens (`uncalibrated_tokens`, `window_fill_pct: null`, zero fabricated `%`)
5. Zero token telemetry anywhere → disclosed LLM turn count (`llm_turns_fallback`, `window_fill_pct: null`)
- Immediately after compaction with `0` subsequent LLM turns → `post_compaction_reset` (`pressure_level: LOW`, `window_fill_pct: null`).
- Calibrated pressure tiers (uncapped `%`): `LOW` (`< 60%`), `MODERATE` (`60–74.9%`), `HIGH` (`75–89.9%`), `IMMINENT` (`≥ 90%`).

| Axis 1: Compaction Round (`drift_level`) | Axis 2: Active Window Pressure (`pressure_level`) | Overall Health | Action | Recommended Guidance |
| :---: | :--- | :--- | :--- | :--- |
| **Round 0** (`NONE`) | `LOW` (`< 60%`) or `UNCALIBRATED` | 🟢 **HEALTHY** | `CONTINUE` | Full verbatim context; continue normally. |
| **Round 0** (`NONE`) | `MODERATE` (`60–74.9%`) or `HIGH` (`75–89.9%`) | 🟡 **NOMINAL** | `CONTINUE` | Verbatim context intact; monitor fill and pin key decisions. |
| **Round 0** (`NONE`) | `IMMINENT` (`≥ 90%`) | 🟠 **CAUTION** | `PIN_BEFORE_COMPACT` | Compaction #1 imminent; pin verbal rules/invariants to disk before compaction fires. |
| **Round 1** (`LOW`) | `LOW` / `post_compaction_reset` / `MODERATE` / `UNCALIBRATED` | 🟡 **NOMINAL** | `CONTINUE` | Disk-pinned rules persist; verify any unpinned verbal constraints, keep edits focused. |
| **Round 1** (`LOW`) | `HIGH` (`75–89.9%`) or `IMMINENT` (`≥ 90%`) | 🟠 **CAUTION** | `PREPARE_TRANSITION` | Approaching Compaction #2; finish current task, then run [`/xkickoff`](../xkickoff/SKILL.md). |
| **Round 2** (`MODERATE`) | `LOW` / `MODERATE` / `UNCALIBRATED` | 🟠 **CAUTION** | `PREPARE_TRANSITION` | Summary-of-a-summary active; wrap up milestone and run [`/xkickoff`](../xkickoff/SKILL.md). |
| **Round 2** (`MODERATE`) | `HIGH` (`75–89.9%`) or `IMMINENT` (`≥ 90%`) | 🔴 **CRITICAL** | `START_NEW_CHAT` | Approaching Compaction #3; start a fresh chat via [`/xkickoff`](../xkickoff/SKILL.md). |
| **Round 3+** (`HIGH`) | Any pressure tier | 🔴 **CRITICAL** | `START_NEW_CHAT` | Multi-pass Compaction Cliff; start a fresh chat immediately via [`/xkickoff`](../xkickoff/SKILL.md). |

### Step 3: Present Scorecard & Route Next Action

1. Output the decoupled markdown scorecard generated by `check_context.py` (showing independent status badges on Axis 1, Axis 2, and Axis 3 plus explicit `Triggers`).
2. Route strictly by `action`:
   - `PIN_BEFORE_COMPACT`: Alert the user that Compaction #1 is imminent (`≥ 90%`) and recommend pinning any unrecorded verbal rules or invariants to disk/artifacts rather than abandoning a Round-0 chat.
   - `PREPARE_TRANSITION` or `START_NEW_CHAT`: Alert the user with the exact trigger reasons and advise running [`/xkickoff`](../xkickoff/SKILL.md) to verify document sync, review next-phase options, and generate a clean handoff prompt.
   - `CONTINUE`: Confirm context is healthy/nominal (noting unpinned verbal rules on Round 1) and proceed with normal work.

---

## Exit Gate

- [ ] `check_context.py` ran cleanly via strict read-only WAL URI mode (`--conv-id` passed when active UUID known; subagents & forked `/swarm` workers excluded from default scan).
- [ ] Decoupled scorecard delivered with independent Axis 1 (Cumulative Drift), Axis 2 (Token-First Active Pressure — calibrated `%` or transparent uncalibrated raw tokens with zero fabricated `%`), Axis 3 (Transport Hygiene), `active_model`, orchestration counts, exact backend `thinking_tokens` (zero fabrication), and action-matched guidance.
