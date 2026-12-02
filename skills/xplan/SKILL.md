---
name: xplan
description: >
  XPlan contract-over-code architectural planner (/xplan; pairs with host /plan mode).
  Use when running /xplan or /plan to specify seams, Mermaid diagrams, and Red → Green gates while discussing open questions naturally in chat (no ask_question pop-ups).
  Do NOT use for direct code execution (/xboost) or doc sync (/xsync).
---

# XPlan Architectural & Implementation Planner (`/xplan`)

When `/xplan` is invoked standalone—or paired with a host's built-in `/plan` read-only Plan Mode—enter the **XPlan Protocol**. `/xplan` defines the **contract-over-code plan schema** (Ponytail × Deep Module seam contracts, Mermaid architecture diagrams, file/line change targets, falsifiable Red → Green CLI gates, `Re-plan if:` triggers, and an Open / Locked Decision Log), while deferring host tool-gating/approval mechanics to built-in `/plan` when active and keeping **all clarifying questions natural in chat** (with **zero `ask_question` pop-up modals**).

Portable across any AI coding agent (cloud, IDE, CLI, or local LLM) across Windows, macOS, and Linux.

Red failure modes to prevent:
1. **Pop-Up & Context-Free Question Anti-Pattern**: Triggering `ask_question` pop-up widgets, or dumping bare `Decision 1 / Decision 2` IDs in chat without explaining background context, concrete questions, and options with trade-offs.
2. **Speculative Over-Engineering**: Proposing bloated wrapper classes, unnecessary dependencies, or multi-file abstractions without passing the Ponytail × Deep Module filter.
3. **Unfalsifiable Verification Plans**: Writing vague manual checks (*"run the app and verify it works"*) instead of exact Red → Green CLI commands, boundary checks, or 1D analytical toy benchmarks.
4. **SSOT & Deferred-Zone Amnesia**: Proposing edits that violate locked workspace cardinalities or touch sections marked `[FROZEN]` / `[DEFERRED]` / `[RESEARCH FIRST]`.

---

## 1. When Not to Use

| Need | Use Instead |
| :--- | :--- |
| Execute code changes, fix bugs, or run Red → Green loops directly | [`/xboost`](../xboost/SKILL.md) |
| Read workspace docs and execute a non-planning task immediately | [`/xbrief`](../xbrief/SKILL.md) |
| Primary-source API/SDK/DB lookup or 5-wave precedent harvesting | [`/xdeep-research`](../xdeep-research/SKILL.md) |
| Synchronize documentation and metrics after an implementation | [`/xsync`](../xsync/SKILL.md) |
| Ratchet post-session bug/optimization patterns into Playbooks or evolve universal laws | [`/xlearn`](../xlearn/SKILL.md) |
| Author or distill a new global agent skill | [`/xcreate-skill`](../xcreate-skill/SKILL.md) |
| Pre-flight security/AST audit, QGIS packaging, or upstream PR shipping | [`/xpublish`](../xpublish/SKILL.md) |
| Generate an end-of-session handoff prompt for a fresh chat | [`/xkickoff`](../xkickoff/SKILL.md) |

---

## 2. The 4-Phase XPlan Lifecycle

```mermaid
graph TD
    P1["Phase 1: SILENT PRE-FLIGHT & 2D PLAN CONTRACT"] --> P2["Phase 2: PONYTAIL × DEEP MODULE SEAM EVALUATION"]
    P2 --> P3["Phase 3: RECORD implementation_plan.md (ARCHITECTURE & DECISION LOG)"]
    P3 --> P4["Phase 4: NATURAL CHAT DISCUSSION (ZERO POP-UP) → /xboost EXECUTION BRIDGE"]
```

---

### Phase 1: Silent Pre-Flight Discovery & 2D Plan Contract (`Step 0`)

**Always inspect local ground truth before proposing file mutations or raising design questions.**

#### 1. Composable Pre-Flight Hooks (Zero Default Overhead)
* **Workspace SSOT & Boundary Check ([`/xbrief`](../xbrief/SKILL.md) Mindset)**:
  * Perform a bounded read of pinned files, parent-umbrella `*PLAYBOOK*.md` / `*PROTOCOL*.md` files ([`/xlearn`](../xlearn/SKILL.md)), and top-authority specs (`README.md`, `AGENTS.md`, latest `*_vLatest.md`) using Pass A (headings/cardinality) → Pass B (relevant sections).
  * Record any `[FROZEN]`, `[DO NOT EDIT]`, or `[DEFERRED]` zones so the plan strictly respects them.
* **Automatic [`/xocr`](../xocr/SKILL.md) PDF & Image Specification Ingestion**:
  * When a user-pinned specification, reference architecture, or table exists only as a `.pdf` or raster image, automatically invoke [`/xocr`](../xocr/SKILL.md) ([`../xocr/scripts/ocr_runner.py`](../xocr/scripts/ocr_runner.py) with `--pages` slicing) to extract `extracted_document.md` and `table_p*.csv` before drafting the plan.
* **Primary-Source & Manifest Lock ([`/xdeep-research`](../xdeep-research/SKILL.md) Hook)**:
  * Check local manifests (`package.json`, `pyproject.toml`, `*.csproj`, `metadata.txt`) and target source files via `read_file` so proposed APIs match exact pinned versions and line ranges.
* **Strict Opt-In [`/xobsidian`](../xobsidian/SKILL.md) Combinator (`/xplan /xobsidian`)**:
  * **Default (Without `/xobsidian`)**: Never read from or write to any Obsidian vault.
  * **Opt-In (`/xplan /xobsidian` or `/xbrief /xplan /xobsidian`)**: Resolve `VAULT_ROOT` dynamically (`00 *Index*.md` → `Hub - *.md`) to pull reusable governing equations, SI unit bridges, or component contracts into the plan.
* **Opt-In [`/xlaya`](../xlaya/SKILL.md) Sidecar (`/xplan /xlaya`)**:
  * When planning across a large, unpinned documentation corpus, use `/xlaya` (`shortlist` / `score`) to shortlist relevant specification sections with zero context bloat.
* **Opt-In [`/xultra`](../xultra/SKILL.md) Multi-Architect Scout Mode (`/xplan /xultra`)**:
  * When `/xultra` is included in the command, spawn **`K` Orthogonal Architect Scouts** ([`/xultra`](../xultra/SKILL.md) Law 2: Vector A Simplification/Stdlib, Vector B Surgical Local Seam, Vector C Deep Module Interface, plus any domain-specific numerical/layout vector) paired with **Elastic Red-Team Seam & SSOT Critic(s) (`C ≥ 1` by Law 3)** to stress-test trade-offs, bidirectional counter-anchors (`UL-05`), and live-callable parity (`UL-08`) before synthesizing their findings into `implementation_plan.md`.

#### 2. Synthesize the 2D Plan Contract (`Task Archetype × Project Archetype`)
Cross the active **Task Intent** (`BUILD / FEATURE`, `REFACTOR / SIMPLIFY`, `SIMULATE / SOLVER`, `OPTIMIZE / SCALE`, `SHIP / RELEASE`) with the **Project Domain Harness** (`Backend / APIs / Distributed Systems`, `Web UI / Figma / Diagrams`, `Data / Cloud / ML`, `Numerical Solvers / Simulation / CAD / GIS`, `Agent Skills / CLI / Configs`) across [`/xboost`](../xboost/SKILL.md)'s 3 complexity tiers:
* **Tier 1 Plan (1–2 files, localized tactical change)**: Compact seam diff + open decisions log (if any) + 1 Red → Green command.
* **Tier 2 Plan (Multi-file architectural feature, refactor, solver, or UI)**: Full `mermaid` architecture diagram + Deep Module interface spec + component-by-component change matrix.
* **Tier 3 Plan (Multi-subsystem / `/goal` marathon initiative)**: Multi-wave execution roadmap, persistent `xboost_state.md` ratchet checkpoints, and cross-subsystem verification gates.
* **`SIMULATE / SOLVER` Overlay (Any Tier — Physics, Numerical, Scientific)**: Attach a mandatory **SI Unit & Step-Measure Bridge Table** (source schema units & discretization step `Δμ` ↔ SI `m`/`kg`/`s`/`N`/`W/m²`, `deg` ↔ `rad`), stability bounds (`dt`, convergence `ε`, max iterations), and the **Physics & Numerical Triad** verification plan (zero-forcing equilibrium identity `Δx = 0 ⇒ Δy = 0.0 / y == y_eq` with no `NaN`/`Inf`, 1D analytical toy benchmark, conservation/step-scaling convergence `UL-01..UL-08`).

---

### Phase 2: Ponytail × Deep Module Seam Evaluation

Before drafting `Proposed Changes`, evaluate candidate architectures against the **Ponytail × Deep Module Ladder**:

1. **Vector A — Simplification / Config / Deletion (YAGNI First)**:
   * Can the requirement be solved by deleting dead complexity, adjusting configuration, or calling an existing repo helper?
2. **Vector B — Surgical Local Seam**:
   * Can we extend an existing function/module with a minimal, stdlib-first diff?
3. **Vector C — Deep Module Interface**:
   * When a new module is genuinely warranted, design a **Deep Module**: *a tiny, obvious public signature (`Inputs → Outputs → Invariants`) hiding substantial internal logic*—never shallow pass-through wrappers.

---

### Phase 3: Recording `implementation_plan.md` (Plan & Decision Record)

#### 1. Plan-as-Record & Natural Chat Discussion Invariant (Zero `ask_question` Pop-Up)
* `implementation_plan.md` serves strictly as the **structured technical plan and decision record** (architecture, seam contracts, file changes, verification matrix, and an Open / Locked Decision Log).
* **NEVER call the `ask_question` pop-up tool** during `/xplan`.
* Continue all clarifying questions, trade-off analysis, and collaborative discussion **normally in the chat outside the plan**—always explaining background **context** (why the decision matters), the **question**, and the **options with trade-offs and recommendation** (never just asking the user to pick a bare option ID).
* Whenever the user resolves or refines decisions in chat, update `implementation_plan.md` in-place so the recorded plan stays synchronized.

#### 2. Required `implementation_plan.md` Schema
Structure `<appDataDir>/brain/<conversation-id>/implementation_plan.md` using this exact 5-section blueprint:

```markdown
# Implementation Plan: <Concise Title>

> **📐 XPlan 2D Contract** — `[Task Archetype]` × `[Project Archetype]` (`Tier 1|2|3`)
> - **Target Outcome**: <1-sentence concrete state after implementation>
> - **SSOT & Scope Guardrails**: <Locked cardinalities, [FROZEN]/[DEFERRED] zones, Dual-OS/OneDrive invariants>
> - **Primary Sources / Inspected Files**: `[file.py](file:///path/to/file.py#L1-L50)`, `[spec.md](file:///path/to/spec.md#L10-L30)`

---

## 1. Open Decisions & Locked Choices (Decision Log)

*(If zero ambiguities exist, state: `None — all requirements and invariants are locked by SSOT.` Otherwise, record each open or resolved decision concisely here AND discuss open items naturally with full context in the chat response:)*

### Decision 1: <Short Decision Title> `[OPEN | LOCKED]`
- **Context & Question**: <Explain the exact engineering challenge, trade-off, or ambiguity>
- **Options**:
  - **Option A (Recommended — <Short Label>)**: <Description, blast radius, and Ponytail × Deep Module rationale>
  - **Option B (<Alternative Label>)**: <Description and trade-offs>
- **Recommendation / Resolution**: **Option A (Recommended)** — <Why this path is cleanest, safest, and most maintainable; update with final user lock once decided>
- **Doc / Code References**: `[module.py](file:///.../module.py#L40-L65)`, `[ROADMAP.md](file:///.../ROADMAP.md#L12-L25)`

---

## 2. Architecture & Ponytail × Deep Module Seam Design

- **Selected Vector**: `Vector A (Simplification)` | `Vector B (Surgical Seam)` | `Vector C (Deep Module)`
- **Module Interface Contract**:
  - **Signature**: `<function_or_class_signature(inputs) -> outputs>`
  - **Invariants**: <Null/empty guards, unit conversions, O(N) bounds, Dual-OS path safety>
  - **Execution Engine & Swarm Blueprint (When scaling via `/xultra`)**: <Recommended tier (`Tier 1 Direct` | `Tier 2 invoke_subagent` | `Tier 3 run_workflow` DAG | `Tier 4 active /swarm`), Pre-Locked Shared Seam Header (signatures/tokens/schemas), Cognitive-Density Shard Partitioning (`N × K × C × T`), and Wave 2A Critic Shards → Wave 2B Main Checker probes>

```mermaid
flowchart LR
    In["Input Contract"] --> Seam["Deep Module Seam"]
    Seam --> Out["Verified Output"]
```

---

## 3. Proposed File Changes (Contract-Over-Code — By Component)

*(**Contract-Over-Code Invariant**: Specify exact `file#line` targets, `Shared Seam Header` signatures/invariants, `[FROZEN]` guardrails, edge-case pitfalls, and `Re-plan if:` triggers—**never write full file code or line-by-line pseudo-code inside the plan**.)*

### Component 1: <Component Name>
#### [MODIFY | NEW | DELETE] `[filename.ext](file:///absolute/path/to/filename.ext#L10-L45)`
- **Seam Contract & Pitfalls**: <Exact functions/classes, `Shared Seam Header` signatures/invariants, `[FROZEN]` boundaries, and known traps to avoid>
- **Re-plan if**: <Concrete condition discovered during live execution/probes that invalidates this seam and requires halting to re-plan>

---

## 4. Red → Green Verification Matrix (XBoost Phase 4 Ready)

| Tier | Verification Gate | Exact Command / Probe | Expected Pass Signal |
| :---: | :--- | :--- | :--- |
| **Tier 1 (Red / Baseline & Counter-Anchors)** | Repro failure / Pre-flight probe / 1D Toy Benchmark + domain-matched positive & negative counter-anchors (`A_pos ∧ A_neg`, `UL-05` where applicable) | `<exact CLI command>` | Proves baseline state, closed-form match, and simultaneous positive + negative counter-anchor bounds |
| **Tier 2 (Green + Live Entrypoint, Sensitivity & Invariants)** | Live production entrypoint (`UL-08`) + active-regime sensitivity (`ΔInput X → ΔOutput Y ≠ 0`) + domain invariants (`UL-01..UL-07` in [`deep_audit_protocol.md`](../xboost/references/deep_audit_protocol.md) where applicable) | `<exact CLI command>` | `0` errors, live entrypoint verified, non-zero active-regime sensitivity, `100%` expected coverage, `0` silent fallback masking |
| **Tier 3 (Parity, Cumulative Ratchet & Hygiene)** | Cumulative regression suite (`Pass_Set(t+1) ⊇ Pass_Set(t)`) + Anti-hardcode path sweep | `<exact CLI command>` | `0` regressions across prior turns, `0` hardcoded user paths |
```

---

### Phase 4: Plan Persistence, Native Read-Only Plan-Mode Guard & `/xboost` Handoff

1. **Write or Emit the Plan (Native Read-Only Plan-Mode Guard)**:
   * **Standard Writable Session**: Save the plan to `<appDataDir>/brain/<conversation-id>/implementation_plan.md` using `write_file` (or `edit_file` when updating in-place), passing `ArtifactMetadata` with `UserFacing = true` and `RequestFeedback = true` when halting for approval (or `RequestFeedback = false` when auto-advancing under `/xplan /xboost` with `0` open decisions or `/goal`).
   * **Native Read-Only Plan Mode (`write_file` Disabled by Host Planner Harness)**:
     * If open decisions remain or user review was requested, present the contract-over-code plan and discuss open questions **naturally in chat** (`0` `ask_question` pop-ups) and **stop**.
     * When `0` open decisions remain and execution is requested, hand off the plan strictly via the host's native approval/handoff gate (e.g., `exit_plan_mode`)—never attempt unauthorized edits in Plan Mode; let the downstream Executor persist `implementation_plan.md` / `xboost_state.md` only when Tier 2/3 `/goal` multi-turn tracking warrants it.
2. **Conversational Chat Handoff (Explain Context, Questions & Options — Zero Pop-Up)**:
   * When an artifact was saved, link to `[implementation_plan.md](file:///<appDataDir>/brain/<conversation-id>/implementation_plan.md)` without dumping full code diffs into chat.
   * **When Open Questions or Trade-Offs Exist**: Discuss them **normally in the chat response**—explaining **context**, **question**, and **options with trade-offs and recommendation** so the user can decide directly in chat. **NEVER** invoke `ask_question` pop-ups, and **NEVER** list bare `Decision 1, Decision 2` labels without explanation.
   * **When `0` Open Decisions Remain**: Summarize the target plan concisely and confirm whether to proceed with `/xboost` (or hand off via native Plan Mode gate / auto-advance under writable `/xplan /xboost` or `/goal`).
3. **Conditional Stage 3A → 3B Bridge (`/xplan` → [`/xboost`](../xboost/SKILL.md))**:
   * **When Open Decisions Exist (`Decision 1..M`) and `/goal` is Not Active**: Halt execution after recording the plan and discussing open questions in chat. Once the user responds, update the plan with locked choices before executing.
   * **When User Approves OR When Chained (`/xplan /xboost`) with `0` Open Ambiguities (or with `/goal`)**: Pass all 3 plan blocks—**(1) Header `[FROZEN]`/`[DEFERRED]` Guardrails**, **(2) Selected Options + `Shared Seam Header` / SI Unit Bridge + `Re-plan if:` Triggers**, and **(3) Section 4 `Red → Green Verification Matrix` (`UL-05` + `UL-08`)**—into [`/xboost`](../xboost/SKILL.md) (persisting `<artifactDir>/scratch/xboost_state.md` when Tier 2/3 or `/goal` multi-turn tracking applies) so `/xboost` runs its Upstream Plan Fast-Path directly.

---

## 3. Quality Rubric

- [ ] **Plan-as-Record + Natural Chat Discussion (Zero `ask_question` Pop-Up)**: Technical blueprint and Decision Log recorded in `implementation_plan.md`; open questions explained naturally in chat with full context, questions, options, trade-offs, and recommendations (`0` `ask_question` tool calls).
- [ ] **Structured Decision Record**: Every decision in `implementation_plan.md` includes `Context & Question`, `Options`, `(Recommended)` rationale, `[OPEN | LOCKED]` status, and clickable `file://` `Doc / Code References`.
- [ ] **2D Plan Contract & SSOT Alignment**: Checked pinned versions, locked cardinalities, and `[FROZEN]` / `[DEFERRED]` zones before proposing changes.
- [ ] **Ponytail × Deep Module Evaluated**: Justified Vector A/B/C choice and included a `mermaid` architecture diagram.
- [ ] **Falsifiable Red → Green Verification Matrix**: Included exact CLI commands for Tier 1 (Baseline/Toy), Tier 2 (Green + Boundary), and Tier 3 (Regression + Portability).
- [ ] **Artifact Metadata & Context-Rich Chat Handoff**: Saved with `UserFacing = true` (and `RequestFeedback = true` when halting for review), linking to the plan while conducting open Q&A naturally in chat.
