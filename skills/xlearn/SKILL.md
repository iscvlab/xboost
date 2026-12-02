---
name: xlearn
description: >
  Compound learning ratchet, Elastic Recursive Playbook Cascade (Tier 0–3), and Tier B 5-Gate falsification/Blind Critic engine (/xlearn, /learn).
  Use when ratcheting Playbooks or vetting Tier B global skill upgrades after debugging, PRs, or research.
  Do NOT use for Mode A/B skill authoring, standalone audits, or landing approved edits (/xcreate-skill) or releases (/xpublish).
---

# XLearn Compound Learning & Universal Law Ratchet (`/xlearn`)

Post-session compound learning engine (`/xlearn`, alias `/learn`) distilling debugging root causes, AST/grep signatures, benchmark speedups, falsification guardrails (`FALS-*`), and governance patterns (`GOV-*`) into the **Elastic Recursive Playbook Cascade** (`Tier A` autonomous ratchet with built-in [`/xsync`](../xsync/SKILL.md) `--federated` closure) or **5-Gate Universal Law Evolution** (`Tier B` consent-gated global skill vetting—handed off to [`/xcreate-skill`](../xcreate-skill/SKILL.md) `Mode C` to land once approved).

Red failure modes prevented:
1. Letting verified bug root causes, speedups, or review-bot lessons evaporate at session end.
2. Leaving `COMPOUND_LEARNING_PLAYBOOK.md` and its `docs/` mirror out of sync.
3. **Session Hangover / Recency Bias**: Polluting global `/x*` skills with project-specific equations or scripts (`∃ valid_paradigm : breaks`).
4. Bloating Playbooks past the `46,080`-byte read ceiling instead of compact 5-column tables and `< 35 KB` LF shards (`Tier 1 L2` / optional `Tier 3` sub-shards).

---

## 1. Elastic Recursive Cascade (`Tier 0 → Tier 1 L1+L2 → Tier 2 → Optional Tier 3 Sub-Shards`)

```mermaid
%%{init: {'theme': 'neutral'}}%%
flowchart TD
    subgraph Canvas [" "]
        In["Post-Session Findings (/xlearn)"] --> Sieve{"/xlaya + 5-Gate Falsification Sieve"}
        Sieve -->|"100% Domain-Agnostic Agent Law (+ Blind Critic)"| T0["Tier 0 (Tier B Consent Gate): Global /x* Skills & UL-01..UL-08"]
        Sieve -->|"Cross-Workspace Code / Vision / CAD / FALS-* Pattern"| T1["Tier 1 (Tier A Autonomous): COMPOUND_LEARNING_PLAYBOOK.md (L1 + L2 < 35 KB LF)"]
        Sieve -->|"Specialized Domain Pattern"| T2["Tier 2 (Tier A Autonomous): Domain Playbooks (< 35 KB LF)"]
        T1 --> T2
        T2 -->|"Domain Playbook Nearing 35 KB Ceiling"| T3["Optional Tier 3 (Tier A Autonomous): Domain Sub-Shards (< 35 KB LF)"]
        T1 --> Sync["Auto-Closure: audit_workspace_docs.py --federated + SHA-256 Mirror"]
        T2 --> Sync
        T3 --> Sync
    end
    classDef default fill:#ffffff,stroke:#475569,color:#0f172a,stroke-width:1px
    style Canvas fill:#ffffff,stroke:#cbd5e1,stroke-width:1.5px,color:#0f172a
```

- **`Tier 0` (Consent-Gated Global Skills — Tier B)**: Canonical owners are `UL-01..UL-08` in [`deep_audit_protocol.md`](../xboost/references/deep_audit_protocol.md) and `<GLOBAL_SKILLS_ROOT>/*/SKILL.md`. Only 100% domain-agnostic agent-process laws passing the 5-Step Sieve + Blind Critic may be proposed (report-first; explicit user approval required before landing via [`/xcreate-skill`](../xcreate-skill/SKILL.md) `Mode C`).
- **`Tier 1` (Autonomous Elastic `L1` Hub + `L2` Shards — Tier A)**: Keep `COMPOUND_LEARNING_PLAYBOOK.md` (`== docs/COMPOUND_LEARNING_PLAYBOOK.md`) single-file while `< 35 KB`; approaching `35 KB`, split into an **`L1` Router Hub** (`≤ 15 KB`, `≤ 200` lines) + **`L2` Domain Shards** (`playbooks/*.md` == `docs/playbooks/*.md`, each `< 35 KB` LF):
  - `Tier 1A`: Code, Vectorization, GPU, Graph, Memory, Concurrency & MOO (`PAT-*`, `OPT-*`).
  - `Tier 1B`: Spatial, Vision, Raster, OCR & SWE Agent ([`/xocr`](../xocr/SKILL.md), [`/xlaya`](../xlaya/SKILL.md)).
  - `Tier 1C`: CAD/GIS, PBR, Non-Intrusive GUI ([`/xmouse`](../xmouse/SKILL.md)), Web, Edge IoT & Quant.
  - `Tier 1D`: Falsification Guardrails (`FALS-*`), Maintainer Governance (`GOV-*`) & Contribution Rollups.
  - **Pointer-Over-Paste & 5-Column Schema**: Store full rows only in the owning `L2` shard (never duplicated in `L1`):
    `| Pattern ID & Category | Where to Look (Grep / AST Signature) | Bug / Optimization Opportunity | Risk / Trap (FALS-*) & Safe Fix Recipe | Compact Proof Receipts |`
- **`Tier 2` (Autonomous Domain Playbooks — Tier A)**: Indexed from `L1` (`*PROTOCOL*.md` / `*PLAYBOOK*.md`, each `< 35 KB` LF). Format sibling repo paths outside the mirrored subgraph as inline code spans or verified URLs so `docs/` mirrors resolve `100%` of relative links.
- **`Optional Tier 3` (Autonomous Domain Sub-Shards — Tier A)**: Whenever any Tier 2 domain playbook approaches the `35 KB` ceiling (`46,080 B` read-tool cap), keep the Tier 2 file as a compact domain router hub (`≤ 15–20 KB`) and split subsystem details into `< 35 KB` LF **Tier 3 sub-shards** (e.g., `docs/<domain>/PLAYBOOK_3A..3C_*.md`), indexed from Tier 2 with zero Pointer-Over-Paste duplication.

### When NOT to Use
Mode A/B skill authoring, standalone audits, or landing approved Tier B edits → [`/xcreate-skill`](../xcreate-skill/SKILL.md) • Standalone doc/deck sync → [`/xsync`](../xsync/SKILL.md) • Pre-flight audit / QGIS zip / PR → [`/xpublish`](../xpublish/SKILL.md) • Direct implementation/debugging → [`/xboost`](../xboost/SKILL.md) • Primary-source research → [`/xdeep-research`](../xdeep-research/SKILL.md) • Workspace briefing / handoff → [`/xbrief`](../xbrief/SKILL.md) / [`/xkickoff`](../xkickoff/SKILL.md).

---

## 2. Two-Tier Execution Protocol (`Tier A` vs. `Tier B`)

### Tier A: Autonomous Playbook Ratchet + Built-In `/xsync --federated` Closure
1. **Step 1 — Cross-Shard Triage ([`/xlaya`](../xlaya/SKILL.md) Pre-Filter)**: Extract `Where to Look`, `Opportunity`, `Risk / Trap (FALS-*) & Safe Fix`, and `Compact Proof Receipts` (`Before → After`). When `/xlaya` is available, run [`../xlaya/scripts/laya_triage.py`](../xlaya/scripts/laya_triage.py) (or `xlaya_triage` MCP) across `L1` + `L2` shards: use **`--mode shortlist --profile nano`** (fast pure-Python) to merge into existing `PAT-*/OPT-*/FALS-*/GOV-*` rows, and **`--mode contradiction --profile auto`** (never `nano`, which disables Stage 1 ModernBERT NLI) to catch stale or conflicting metrics.
2. **Step 2 — Update Owning `L2` Shard / `L1` Hub & Tier 2–3 Playbooks**: Apply surgical `edit_file` updates, keeping `L1` quick-trigger rows/counts synced, splitting any Tier 2 playbook nearing `35 KB` into optional Tier 3 sub-shards, every file `< 35 KB` UTF-8 LF (`0` CRLF), and root ↔ `docs/` byte-identical.
3. **Step 3 — Strict Opt-In [`/xobsidian`](../xobsidian/SKILL.md) Ratchet**: Without `/xobsidian`, never touch any vault. With `/xobsidian`, mint/update `#tier/method`, `#tier/asset`, or `#tier/package` notes + `Hub - *.md` tables (`≥ 2` Hub/Peer links + `≥ 2` Cross-Domain Bridges; `BROKEN=0`, `ORPHANS=0`, `DUP_NEIGHBOR_GROUPS=0`).
4. **Step 4 — Built-In [`/xsync`](../xsync/SKILL.md) `--federated` Closure**: Run [`../xsync/scripts/audit_workspace_docs.py`](../xsync/scripts/audit_workspace_docs.py) `--federated` to verify `0` broken links, `0` raw LaTeX macros, and `100%` SHA-256 mirror parity.

### Tier B: Report-First Global Skill Evolution (Mandatory 5-Step Pre-Proposal Sieve)
Every candidate global-skill rule must pass **all 5 steps BEFORE presenting any suggestion in chat (even on *"suggest-only"* prompts)**:

1. **Agent-Process Law vs. Domain-Equation Inversion**: Global `/x*` skills govern how the agent investigates, plans, verifies, and orchestrates — never domain equations or solver textbooks. Ask what agent-process flaw allowed the bug and whether an existing `UL-01..UL-08` probe already catches it.
2. **Global CLI Script Ban**: Never add domain scripts into `<GLOBAL_SKILLS_ROOT>/<skill>/scripts/*.py`; global scripts operate strictly on universal primitives (`.md`, `.json`, `.pdf`, `git`, Python AST, transcripts).
3. **Anti-Confirmation-Bias Counter-Paradigm Stress Test (`∀` Non-Breakage vs. `∃` Happy-Path Trap)**: If *any* legitimate paradigm breaks (`∃ valid_paradigm : breaks`), **prune to Tier 1–3 Playbooks**. Every candidate must survive all **5 Counter-Paradigm Stress Checks** in the canonical SSOT [`universal_law_gates.md`](../xcreate-skill/references/universal_law_gates.md) (`§2`, covering regularization/Pareto, solver differentiability, lazy DAGs/lossy serialization, `O(1)` prefix/tree aggregates, and transient readiness / `UL-01..UL-08` non-duplication).
4. **Mandatory Pre-Proposal Blind Critic Gate (`Maker ≠ Checker` BEFORE Chat Suggestion) & Zero-Upgrade Outcome**:
   - Whenever subagents or swarm peers are available — **even on *"suggest only, don't edit yet"* prompts** — dispatch an independent **Blind Counter-Domain Critic** via `invoke_subagent` (`TypeName="research"`, [`/xultra`](../xultra/SKILL.md)) or peer **`@verifier`** when running inside an active `/swarm`, **BEFORE** presenting suggestions to the user.
   - Treat **`"0 Global Skill Upgrades Needed — Current Universal Laws Are Already Complete (Ratcheted to Tier 1–3 Playbooks Only)"`** as a first-class outcome.
5. **Mandatory Pruned Ledger, 3-Domain Proof & Consent Boundary**:
   - Present the **`PRUNED FROM GLOBAL SKILLS — Routed to Tier 1–3 Playbooks or Covered by Existing UL`** ledger **first** in chat (exact counter-domain failure reason + target Playbook section).
   - For survivors passing the Critic with `0` conflicts, show a 3-column `Archetypes A × B × C` proof table (Continuous Solvers | Discrete Web/API | Non-Code Research/Docs) and wait for explicit user approval before handing off to [`/xcreate-skill`](../xcreate-skill/SKILL.md) `Mode C` (Tier B execution) to land edits under `<GLOBAL_SKILLS_ROOT>/**` and verify via [`../xpublish/scripts/audit_engine.py`](../xpublish/scripts/audit_engine.py) `--platform skill`.

---

## 3. 5-Gate Falsification & 9-Point Math Boundary SSOT

The canonical **5-Gate Universal Law Falsification Protocol** (Domain-Jargon Strip → 3-Domain Stress Test → 9-Point Math Audit → YAGNI/No-Op Filter → SSOT Pointer-Over-Paste) and **Gate 3 9-Point Mathematical & Regime Boundary Table** live in one shared SSOT: **[`universal_law_gates.md`](../xcreate-skill/references/universal_law_gates.md)**. Load on demand during Tier B evaluations (runtime `UL-01..UL-08` probes live in [`deep_audit_protocol.md`](../xboost/references/deep_audit_protocol.md)).

---

## 4. Composable Ecosystem Combos (`/xlearn × /x*`)

| Chained Command | Execution Synergy |
| :--- | :--- |
| **`/xboost /xlearn`** | Run [`/xboost`](../xboost/SKILL.md) Phases 1–4, then distill verified root causes, AST/grep signatures, and `Before → After` receipts into Playbooks with built-in `--federated` sync. |
| **`/xlearn /xultra`** | Dispatch Playbook/Skill Distillers + Blind Counter-Domain Critic (`invoke_subagent` `TypeName="research"` or peer `@verifier` inside an active `/swarm`) across `Archetypes A × B × C`, verifying `< 35 KB` budgets & SHA-256 mirrors. |
| **`/xdeep-research /xlearn`** | Harvest upstream PR/governance (`GOV-*`) or domain precedents via [`/xdeep-research`](../xdeep-research/SKILL.md) and ratchet verified rows into Playbooks. |
| **`/xlearn /xlaya`** | Run [`/xlaya`](../xlaya/SKILL.md) across `L1`/`L2` and Tier 2–3 Playbooks: **`--mode shortlist --profile nano`** (zero-torch duplicate scan) and **`--mode contradiction --profile auto`** (Stage 1 ModernBERT NLI drift check; never `nano`). |
| **`/xlearn /xobsidian`** *(Strict Opt-In)* | Pair Playbook updates with [`/xobsidian`](../xobsidian/SKILL.md) atomic notes and 1-line Graph Integrity Gate (`BROKEN=0`, `ORPHANS=0`, `DUP_NEIGHBOR_GROUPS=0`). |
| **`/xlearn /xcreate-skill`**, **`/xlearn /xpublish`** | Apply user-approved Tier B edits via [`/xcreate-skill`](../xcreate-skill/SKILL.md) (`Mode C`) and validate via [`/xpublish`](../xpublish/SKILL.md) (`audit_engine.py --platform skill`). |
| **`/xbrief /xlearn`**, **`/xplan /xlearn`**, **`/xocr /xlearn`**, **`/xmouse /xlearn`** | Ground briefing/planning in Playbooks, or ratchet OCR (`Tier 1B`) and GUI (`Tier 1C`) discoveries at session end. |
| **`/xcontext /xlearn /xkickoff`** | Check context health ([`/xcontext`](../xcontext/SKILL.md)), ratchet learnings, and emit a clean handoff prompt ([`/xkickoff`](../xkickoff/SKILL.md)). |

---

## 5. Completion Rubric

- [ ] **Elastic Cascade Routing**: Classified into `Tier 0` (Consent-Gated Global), `Tier 1` (`L1`+`L2` shards), `Tier 2` (Domain Playbooks), and/or `Optional Tier 3` (Domain Sub-Shards).
- [ ] **5-Column Schema & `< 35 KB` LF**: Full rows only in owning `L2`/`Tier 3` shard (no hub prose duplication); each file `< 35 KB` UTF-8 LF.
- [ ] **Built-In `/xsync --federated`**: Root ↔ `docs/` SHA-256 parity verified and `audit_workspace_docs.py --federated` exits `0`.
- [ ] **Tier B 5-Step Sieve & Blind Critic**: Ran Blind Counter-Domain Critic *before* chat suggestions and presented Pruned Ledger first.
