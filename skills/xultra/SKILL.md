---
name: xultra
description: >
  Lean Cognitive Strategy & Quality Layer atop Tier 0–4 engines (CLI/xlaya, Main-Thread, invoke_subagent, run_workflow, active /swarm):
  N × K × C × T sizing, orthogonal priors, Shared Seam Header, and scoped Maker ≠ Checker (/xultra, /ultra).
  Use when running /xultra or /ultra standalone or chained. Do NOT use for trivial 1-line edits or local triage (/xlaya).
---

# XUltra Cognitive Strategy & Quality Layer (`/xultra`)

When `/xultra` (or `/ultra`) is invoked standalone or chained, operate as the **Cognitive Strategy & Quality Layer** atop Antigravity 2.0's **Tier 0–4 Compute Ladder**. XUltra governs how work splits, how priors stay orthogonal, where seams lock before fan-out, and when independent verification (`Maker ≠ Checker`) gates completion—without duplicating runtime plumbing.

---

## 1. Antigravity 2.0 Tier 0–4 Compute Ladder

Route every step to the lowest tier that delivers full intelligence without cold-start overhead or context bloat:

```mermaid
flowchart TD
    Req["Task + Active Skills"] --> T0["Tier 0: Law 1 CLI & /xlaya (0 LLM Tokens)"]
    T0 --> Strat["XUltra Strategy (N × K × C × T + Shared Seam Header)"]
    Strat --> Route{"Active Engine?"}
    Route -->|"Active /swarm"| T4["Tier 4: Native /swarm (workspace:share, fork, #seq handoffs)"]
    Route -->|"Code DAG / Loops / JSON Schema / Ratchet"| T3["Tier 3: run_workflow (fault-isolated parallel, stateful agent)"]
    Route -->|"One-Shot Scouts / Browser / Single Critic"| T2["Tier 2: invoke_subagent (TypeName=research|self|browser)"]
    Route -->|"1-Seam, 0 Ambiguity + CLI Proof"| T1["Tier 1: Direct Main-Thread + CLI Proof"]
    T4 & T3 & T2 & T1 --> Gate["Scoped Maker ≠ Checker → Wave 2.5 Ratchet"]
```

* **Tier 0 — Law 1 CLI & [`/xlaya`](../xlaya/SKILL.md) System 1**: Always run first (`0` LLM tokens, ms latency): `run_command`, `rg`, `python`, `sqlite3`, `verify_evidence.py`, `audit_engine.py`, `audit_workspace_docs.py`, `ocr_runner.py`, `xlaya_*` MCP. Prefer fast CLI/API probes (`gh`, `git`, `urllib`, `curl`) before any `/browser` scout.
* **Tier 1 — Direct Main-Thread + Deterministic Proof**: User's full-power model with 100% warm context. Use for localized 1-seam edits with `0` design ambiguity backed by an executed Tier 0 CLI/test check.
  * **Dual-Phase Planner → Executor Harness**: Inside a split read-only Planner → write-capable Executor loop, the **Planner IS the Architect**—lock the `Shared Seam Header` directly and spawn `TypeName="research"` scouts *only* for multi-subsystem read breadth or genuine Law 2 `K`-paradigm ambiguity (never redundant single-path architect clones); the **Executor** runs Builders + Wave 2 Scoped `Maker ≠ Checker` Blind Critics.
* **Tier 2 — `invoke_subagent`**: One-shot isolated workers using exact PascalCase args (`Prompt`, `Role`, `TypeName="research"|"self"|"browser"`, `Model="inherit"|"flash"`, `Workspace="inherit"|"branch"`). Use for independent scouts, bounded `< 30s` browser probes (`TypeName="browser", Model="flash"`), or a single Blind Critic. Default `Model="inherit"`; never ask read-only `TypeName="research"` to write files.
* **Tier 3 — `run_workflow`**: Python DAG orchestration when control flow is code: list fan-out + aggregation, staged `phase()`/`pipeline()`, typed JSON `schema` + `finish`, stateful multi-turn `a = agent(...)`, `trajectory()` step mining, or `T`-generation ratchets (`workspace="inherit"|"share"|"branch"`).
  * **Model Policy**: Default `model="inherit"` for reasoning, research, architecture, coding, and critics; reserve `model="flash"` strictly for mechanical bulk extraction.
  * **Mandatory Fault-Isolation Guardrail**: Raw `parallel()` cancels all siblings if 1 agent raises or exits without calling `finish`. Always wrap per-item work in `async def` + `try/except`:
    ```python
    async def safe_run(x):
        try:
            return await agent(f"Task for {x}", schema=SCHEMA, role=f"Shard {x}", model="inherit")
        except Exception as e:
            return {"item": x, "error": str(e)}

    results = await parallel(items, safe_run)
    ```
* **Tier 4 — Active `/swarm` Binding**: When a `/swarm` is active, map XUltra onto native board tools (swarm workers never call `invoke_subagent`):
  1. **Strict Invocation & Model Rules**: **NEVER** start `/swarm` unless the user explicitly invoked `/swarm` or a swarm is active (`disable-model-invocation: true`). Leave `model` unset on `swarm{action:"add"}` unless the user asks or quota/capacity runs out (`swarm{action:"model"}` + say why).
  2. **Workspaces & `fork`**: Give parallel authors `workspace:"share"` (`inherit` for readers/verifiers; land/merge changes before permanent `kill`). Use `fork:"<member>"` when warm context reuse prevents redundant re-reads.
  3. **Peer `#seq` Handoffs & Host Plumbing Deferral**: Route verification peer-to-peer (`@author ↔ @verifier` referencing `#seq`; verifier reports, author fixes) without copy-pasting reports or CC'ing `@coordinator`. Defer all board UI, overview files, channel routing, monitor, narrator, and helper lifecycle mechanics strictly to the active host swarm protocol (`native_swarm` / active host swarm docs) without duplicating runtime plumbing.
  4. **Creation & `/goal` Exit**: Add all initial workers and end the creation turn (board tools arrive 1 turn later). Before emitting `<!-- GOAL_COMPLETE -->` on `/goal` + `/swarm`, land workspaces and post an unaddressed `[done] <summary>` (no `@`) per the host monitor protocol.

*Single-Agent Fallback*: Without multi-agent tools, run a Sequential Multi-Persona Tournament (`_vA.._vK` files → Blind Critic Persona + Tier 0 probes).

---

## 2. Cognitive Primitives (`N × K × C × T` — Zero Bucket 3 Quotas)

Derive topology structurally—never hardcode arbitrary headcount or word quotas (see [`/xcreate-skill`](../xcreate-skill/SKILL.md) for 3-Bucket rules):

1. **Law 1 (Deterministic Pre-Gate)**: Run Tier 0 scripts/APIs before System 2 agents; confine `/browser` to `< 30s` authenticated/JS-SPA/DOM checks.
2. **Law 2 (Forced Orthogonal Priors — `K` Vectors)**: Spawn competing `K` builders only under real paradigm ambiguity (*Vector A*: minimal stdlib/editorial baseline; *Vector B*: Deep Module/high-throughput/interactive; *Vector C*: alternative data structure, parallel kernel, or contrasting layout)—never cosmetic prompt paraphrases.
3. **Law 3 (Cognitive-Density Shards `N`, `C` & Pre-Locked Shared Seam Header)**: Give each heavy target its own worker for 100% attention density; cluster lightweight items coherently. Lock a **Pre-Locked Shared Seam Header** (function signatures, types, CSS tokens, JSON schemas, link matrices) in every brief before fan-out so outputs merge cleanly.
4. **Law 4 (Two-Stage Unlock `Stage A → Stage B` & `T`-Gen Ratchet)**: On optimization/solver/dataset work, run **Stage A** (zero-retrain seam/wiring check on existing state → lock `Floor_StageA ≥ Floor_0`), then **Stage B** (`T` warm-start generations: Generate → Tier 0 Benchmark + Blind Critic → Cull losers & mutate Pareto winners under `Pass_Set(t+1) ⊇ Pass_Set(StageA)`).

**Pre-Flight Contract** *(merge into 1 unified contract box when chained with [`/xboost`](../xboost/SKILL.md))*:
> **⚡ XUltra Contract** — `[K-Vector | N-Shard | Multi-Stage DAG | T-Gen Ratchet]` (`Tier 1|2|3|4`, `N × K × C × T`)
> • **Tier 0 Pre-Gate & Stages**: `<CLI / /xlaya check + causal stage order>`
> • **Wave 1 Generators**: `<Roles, priors/shards, Shared Seam Header, disjoint paths/workspaces>`
> • **Wave 2 Verification (`Maker ≠ Checker`)**: `<Inline CLI proof OR Wave 2A Critic shards → Wave 2B Main Checker>`

---

## 3. Scoped `Maker ≠ Checker`, Pointer-Not-Payload & Concurrency Locks

* **Scoped `Maker ≠ Checker` Policy**:
  * *Inline Shortcut Allowed ONLY For*: Localized 1-seam edits with `0` design ambiguity backed by executed Tier 0 CLI/test proof.
  * *Independent Blind Critic Strictly Mandatory For*: Multi-file/architectural builds, 4-Axis Forensic Audits ([`deep_audit_protocol.md`](../xboost/references/deep_audit_protocol.md)), multi-record [`/xdeep-research`](../xdeep-research/SKILL.md) harvests/audits, [`/xpublish`](../xpublish/SKILL.md) releases/PRs, [`/xlearn`](../xlearn/SKILL.md) Tier B global skill evolution, and explicit adversarial review requests.
  * *Zero "Draft-Only" Exemption*: Deferring external dispatch (`"don't push/commit/post yet"`, `"draft a reply"`, `"suggest only"`) gates external side effects, **never** Blind Critic verification before Draft 1.
  * *Wave 2A → Wave 2B → Wave 2.5*: Wave 2A Critic shards run isolated non-mutating runtime probes (`Invariant | Probe | Observed | Verdict`; linter `0 warnings` never suffices). Wave 2B Main Checker runs global build/tests once, arbitrates (`Truth/Conservation` overrides `Performance`), verifies cross-stage parity, and routes defects to Wave 2.5 Coordinate-Wise Remediation (`author fixes, verifier re-checks`).
* **Pointer-Not-Payload & Winner Promotion**: Write-capable workers save to disk and return Compact Pointer Receipts (`Saved Path`, `Metrics & Proof`, `Deltas`) or `#seq` refs. Read-only scouts (`TypeName="research"`) return schema-complete Telegraphic Evidence Tables / JSON with deep links, `#L<start>-L<end>` ranges, and verbatim snippets. Auto-promote objective winners (cleaning `_vA.._vK`); preserve aesthetic/UI variants side-by-side with the Visual QA Scorecard.
* **Build-Lock & Single-Writer GUI Lock**:
  * *Build & Git Locks*: On shared trees (`inherit`), parallel authors write disjoint files only—serialize compilers, installers, and `git` index ops in Wave 2 (or use `workspace:"share"` / `"branch"`).
  * *Single-Writer GUI Lock*: Single-threaded desktop GUI/CAD/GIS/Design apps and Obsidian Hub tables allow parallel offline authoring (`Parallel Brains`) but serialize live UI/document writes in Wave 2 (or isolate slots/instances per each domain skill: `/rhino`, `/grasshopper`, `/qgis`, `/illustrator`, `/cad`, `/cua-driver`, [`/xobsidian`](../xobsidian/SKILL.md)).

---

## 4. Canonical Stage DAG & Core Combo Pointers

Sort chained slash commands into strict causal order regardless of prompt order:

```mermaid
flowchart LR
    S1["Stage 1: Context (/xbrief + /xobsidian + /xlaya)"] --> S2["Stage 2: Research (/xdeep-research + /xlaya)"]
    S2 --> S3["Stage 3: Plan & Build (/xplan -> /xboost)"]
    S3 --> S4["Stage 4: Sync & Ship (/xsync + /xlearn + /xpublish)"]
```

| Chained Skill(s) | Wave 1 Strategy | Wave 2 Verification Gate |
| :--- | :--- | :--- |
| **[`/xbrief`](../xbrief/SKILL.md) / [`/xplan`](../xplan/SKILL.md)** | Subsystem scouts (`fork`/`#seq` in `/swarm`) + `K` architect scouts *only* on true Law 2 ambiguity (in split Planner → Executor harnesses, Planner IS the Architect) | Boundary/contradiction check + Seam & SSOT Critic (Executor runs Builders + Wave 2 Blind Critics) |
| **[`/xboost`](../xboost/SKILL.md)** | `K`-vector tournament, `N` shards, 4-Axis Audit, or `T`-gen ratchet | Wave 2A `UL-01..UL-08` probes → Wave 2B build/test → Wave 2.5 |
| **[`/xdeep-research`](../xdeep-research/SKILL.md)** | Fault-isolated `run_workflow` (`model="inherit"`) or `/swarm` harvesters | `verify_evidence.py` + Blind Auditor(s) → Wave 3.5 replacement |
| **[`/xsync`](../xsync/SKILL.md) / [`/xlearn`](../xlearn/SKILL.md) / [`/xpublish`](../xpublish/SKILL.md)** | Locked Delta Header shards, Playbook ratchets, or audit scouts | `audit_workspace_docs.py` / Counter-Domain Critic / `audit_engine.py` |
| **[`/xlaya`](../xlaya/SKILL.md) / [`/xocr`](../xocr/SKILL.md) / [`/xobsidian`](../xobsidian/SKILL.md)** | Tier 0 shortlist, `--pages` OCR splits, or Bridge Matrix (opt-in) | Exact `#L` focus, `garble_ratio == 0.0`, `BROKEN=0 / ORPHANS=0` |

---

## 5. Completion Rubric

- [ ] **Right Tier**: Tier 0 ran first; Tier 1–4 matched workload (`parallel()` fault-isolated; active `/swarm` rules respected; never auto-started `/swarm`).
- [ ] **Structural `N × K × C × T`**: Orthogonal priors for `K`, Shared Seam Header for `N`, zero Bucket 3 quotas.
- [ ] **Locks Safe**: Disjoint files or `workspace:"share"`; builds and single-threaded GUI/Hub writes serialized.
- [ ] **Scoped `Maker ≠ Checker`**: 1-seam inline edits backed by CLI proof; multi-file/audit/research/release/Tier B verified by Blind Critic (`0` draft-only exemptions).
- [ ] **Pointer-Not-Payload**: Disk persistence + Compact Pointer Receipts / `#seq`; scouts returned Telegraphic Tables.
