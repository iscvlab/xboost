---
name: xlaya
description: >-
  5-profile System 1 → System 1.5 semantic triage & AST code-graph sieve (/xlaya, /laya) via MCP xlaya_* & CLI.
  Use when running standalone or chained (/xsync, /xbrief, /xdeep-research, /xpublish) for choice/score/noul,
  --profile auto|nano|edge|workstation|max, --agent-tier e4b-sniper|31b-deep, or --vega.
  Do NOT use for prose/code authoring (/xboost) or exact regex search.
---

# XLaya Semantic Decision, Code-Graph Sieve & Conformal Sidecar (`/xlaya` v2.5)

Local, non-autoregressive **5-profile System 1 → System 1.5 decision, AST + brace-code sieve, tool-schema gate, and conformal triage sidecar** (`/xlaya`, `/laya`) via warm [`scripts/xlaya_mcp_server.py`](scripts/xlaya_mcp_server.py) (`6` tools, `~20–50 ms`) and CLI [`scripts/laya_triage.py`](scripts/laya_triage.py) (`v2.5.0`, [`resources/sieve_genomes.json`](resources/sieve_genomes.json)). Runs on CUDA, Apple MPS, CPU, and `0 ms` pure-Python fallback.

> [!IMPORTANT]
> **Question Schema Required (No `/goal` Loop)**: Deterministic encoder forward pass (`output_tokens: 0`) — always pass `--query`, `--ssot`, `--labels`, or `questions={...}`. Internal simplex/Platt calibration math, sequence-room limits, and Python `laya` SDK examples live in [`references/architecture.md`](references/architecture.md).

---

## 1. Cascade, Profiles & Runtime Guardrails

**Cascade**: `Docs / Code / Media` → **Stage 0** (AST/Brace Sieve + BM25) → **Stage 1** (`Laya` `en`/`typed`/`ensemble`/`multi`, `0` output tok) → *explicit `vega=True` / `--vega` (`views=3` auto-triggers on `max + vega`)* → **Stage 2** (`vega-U` + Views `1..3` + Policy) → **System 2** (`read_file` / `edit_file` on flagged `#L<start>-L<end>` spans).

- **5 Profiles (`--profile`) & Tiers (`--agent-tier`)**:
  - `auto`: Adaptive hardware resolution (`max` → `workstation` → `edge` → `nano` lexical fallback when `laya` is absent, emitting `meta.engine="lexical_fallback"`, `meta.degraded=true`, `meta.resolved_profile`).
  - `nano`: Zero-torch pure-Python AST + brace-code + 2-hop sieve (`ΔRSS ≤ 25 MB`, `~4 ms` warm). **Stage 0 only (`shortlist`/`tool_gate`)** — explicit `nano` + `mode="rubric"` fails closed; `contradiction`/`classify` degrades explicitly (`meta.degraded=true`, no Stage 1 NLI).
  - `edge`: Single CPU encoder (`typed`/`en`, `< 400 MB` RAM, no `vega`); `workstation`: `16 GB+` GPU (`en+typed` + `vega 0.8b`); `max`: `40 GB+` / multi-GPU (`views=3` + `4b`/`27b`).
  - Tiers: `e4b-sniper` (`K=3`, precision-first) vs. `31b-deep` (`K=8` = `3` anchors + `5` residual halo).
- **ROI Floor (Skip Redundant Triage)**: When pinned target files already fit within direct single-read windows (Bucket 1: `46,080 B` `read_file` cap; Bucket 2: `/xbrief` `8`-file Pass-B cap), read them directly rather than paying triage round-trip overhead; reserve `/xlaya` for multi-file/large corpora or semantic NLI contradiction sweeps, and reuse `#L<start>-L<end>` spans across chained stages instead of re-triaging.
- **Head-Language Guard**: Non-English script (Thai, CJK, etc.) in query/SSOT/labels/`questions` routes `100%` of chunks to `multilingual` (`mmBERT`).
- **Joint NLI Contradiction (`mode="contradiction"`)**: **Requires `--profile auto|edge|workstation|max` (NOT `nano`)**; computes `P_eff = P(rel) × P(contra) × (1 − P(consist))` to catch semantic/numeric SSOT drift without agreement false positives.
- **Thorough, Tournament & Conformal Gates**: `--thorough` raises `max_chunks=4096`, disables `lexical_prefilter`, runs 4-facet rubrics (`--rubric-preset default|architecture|code_audit|doc_sync|research`) + `file_summaries`, and defaults `top_k=20` on non-`classify` modes (emitting `meta.results_truncated_from`; pass explicit `--top-k 0` for all chunks); Stage 2 escalation requires explicit `vega=True` / `--vega` (`views=3` auto-triggers on `max + vega`); `views=2|3` cancels order/phrasing bias; `> 20` choices use `predict_tournament` (never `embed_fn_from_agent`); gate strictly on `prediction_set`, `abstain`, `outbound`, `view_agreement`, and `route` (never `action.act_probability`/`unbound`).

---

## 2. Resident MCP (Preferred) & Standalone CLI

### Tier 1 — Resident `xlaya` MCP Server (`6` Tools)
Prefer `xlaya_*` MCP tools over cold CLI calls (idle TTL `LAYA_IDLE_TTL_SEC=1800`s); full parameter lists live in MCP `inputSchema`:

| MCP Tool | When to Call | Key Flags & Notes |
| :--- | :--- | :--- |
| **`xlaya_triage`** | File/dir/AST/brace-code triage (`#L<start>-L<end>` & `file_summaries`) | `paths`, `mode` (`shortlist\|contradiction\|rubric\|classify`), `query`/`ssot`, `profile`, `agent_tier`, `lang`, `thorough`, `vega`, `views`, `policy_path` |
| **`xlaya_predict`** | In-memory `choice`/`score`/`noul`, tool gate (`tools`+`query`), or local `image`/`audio`/`video` | `questions` (or `tools`+`query`), `state`/`states`, `model`, `profile`, `vega`, `views`, `policy_path`, `image`/`audio`/`video` |
| **`xlaya_fit`** | Fit/save `TTTHead` + split-conformal policy from labeled rows | `rows`, `questions`, `policy_path`, `vega_model`, `folds`, `target_precision` — **intentionally consent-gated (`destructiveHint: True`)** (writes policy artifacts to disk) |
| **`xlaya_status`** | Inspect warm models, active profile/tier, RAM/VRAM, idle TTL | `profile`, `agent_tier`, `probe_hardware` |
| **`xlaya_preload`** | Pre-warm encoder and/or `vega-U` weights before sweeps | `models`, `vega`, `vega_model`, `device` |
| **`xlaya_unload`** | Cancel watchdog and release warm checkpoints | *(none)* |

### Tier 2 — Standalone CLI ([`scripts/laya_triage.py`](scripts/laya_triage.py))
```bash
# Zero-torch AST/code localization (nano) & tool gate
python "<SKILL_DIR>/scripts/laya_triage.py" <repo> --mode shortlist --query "<issue>" --profile nano --agent-tier e4b-sniper --sieve-weights "<SKILL_DIR>/resources/sieve_genomes.json"
python "<SKILL_DIR>/scripts/laya_triage.py" --mode tool_gate --tools-file tools.json --query "<prompt>" --json

# Thorough rubric & Joint NLI contradiction sweep (NOT nano!)
python "<SKILL_DIR>/scripts/laya_triage.py" <path> --mode rubric --thorough --rubric-preset architecture --top-k 10
python "<SKILL_DIR>/scripts/laya_triage.py" <path> --mode contradiction --ssot "<truth>" --profile auto --lang ensemble --threshold 0.60

# Multi-view Stage 2, policy fit, multimodal & self-test
python "<SKILL_DIR>/scripts/laya_triage.py" <path> --mode rubric --ssot "<truth>" --vega --vega-model auto --views 3
python "<SKILL_DIR>/scripts/laya_triage.py" --fit-rows labeled.jsonl --questions-file q.json --policy-path ./policies/v1
python "<SKILL_DIR>/scripts/laya_triage.py" --image diagram.png --questions-file vision_q.json --vega-model 4b
python "<SKILL_DIR>/scripts/laya_triage.py" --self-test

# v2.5 Tier 0 (stdlib, 0 tokens): doc-vs-code drift (skips CHANGELOG/HISTORY by default; exit 1 on --strict drift, 2 on I/O error) & spec-readiness
python "<SKILL_DIR>/scripts/doc_drift.py" <repo> --mode doc_drift --strict
python "<SKILL_DIR>/scripts/doc_drift.py" <plan_or_dir> --mode spec_readiness --json
```

**Action Protocol**: Skip clean chunks (`P_eff < 0.30` or `score < 2.0`, `disagreement < 0.15`); `read_file`/`edit_file` only flagged `#L<start>-L<end>` spans (`P_eff ≥ 0.60`, `route == "review"`, `disagreement ≥ 0.15`, `outbound`, `weakest_section`). Without `laya`, `lexical_fallback` / `xlaya-nano-sieve` exits `0`.

---

## 3. High-Signal Workflow Combos & Boundaries

| Combo / Need | Invocation & Role |
| :--- | :--- |
| **`/xsync /xlaya`** | `mode="contradiction"` (`--profile auto`, `lang="ensemble"`) catches semantic/numeric SSOT drift before `/xsync` edits; [`doc_drift.py`](scripts/doc_drift.py) first verifies backticked paths, script flags, and `symbol()` claims deterministically, escalating only `unresolved` spans. |
| **`/xbrief /xlaya`**, **`/xplan /xlaya`** | `mode="shortlist"` (`--profile nano`) localizes `subdir/file#Lstart-Lend` spans for Pass B `read_file`. |
| **`/xdeep-research /xlaya`** | `mode="rubric"` (`rubric_preset="research"`, optional `--vega --views 3`) prunes stubs before Wave 3 audits. |
| **`/xpublish /xlaya`** | `mode="contradiction"` (`--profile auto`) checks public README/release claims (`LIVE`/`REGISTERED`/`PREPARED`) vs. receipts. |
| **`/xlaya /xultra`** *(+ `run_workflow` / `/swarm`)* | **Tier 0 zero-token pre-filter** before `/xultra` subagents, `run_workflow` fan-outs, or `/swarm` workers—targeting only high-signal or `route == "review"` items. |
| **`/xlearn /xlaya`**, **`/xocr /xlaya`** | `--mode shortlist --profile nano` on Playbooks/OCR; `--mode contradiction --profile auto` for cross-shard drift. |
| **Authoring prose/code or exact regex** | **Do NOT use `/xlaya`** — use `/xboost` for authoring or `rg`/grep for exact symbol/regex search. |

---

## 4. Typography & Standalone Link Hygiene

Use native Unicode (`→`, `←`, `×`, `≈`, `≤`, `≥`, `•`, `✓`, `±`; zero raw LaTeX macros), POSIX relative links only to local files ([`scripts/xlaya_mcp_server.py`](scripts/xlaya_mcp_server.py), [`scripts/laya_triage.py`](scripts/laya_triage.py), [`resources/sieve_genomes.json`](resources/sieve_genomes.json), [`references/architecture.md`](references/architecture.md)), and inline code (`` `/xsync` ``) for sibling skills so standalone clones resolve `100%` of links cleanly.
