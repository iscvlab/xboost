---
name: xboost
description: >
  XBoost deep reasoning, Task × Project goal synthesis, and high-discipline problem solving (/xboost).
  Use when solving complex coding tasks, bugs, physics/CAD simulations, or architecture via falsifiable hypotheses,
  Ponytail × Deep Module ladder, red-green loops, Dual-OS/OneDrive/CLI parity, or with /goal.
  Do NOT use for trivial edits, syntax typos, or doc-only sync (use /xsync).
---

# XBoost Protocol (`/xboost`)

When `/xboost` is invoked or high-discipline engineering is required, enter the **XBoost Protocol**: lock a **Task-Smart × Project-Smart Goal Contract**, establish a Red signal before editing, apply the **Ponytail × Deep Module Ladder**, uphold Dual-OS + OneDrive + IDE/CLI parity, and sign off only on executed runtime proof.

---

## 1. Execution Engine & Complexity Tier

* **Engine A — Direct Main-Thread (Tier 1 Default)**: For localized 1-seam, zero-ambiguity work, run directly with warm context: **Investigator Persona** (root cause + Red repro/baseline) → **Builder Persona** (shortest Ponytail diff + runtime proof).
* **Engine B — Multi-Agent & [`/xultra`](../xultra/SKILL.md) Multiplier (Tiers 2–5)**: For multi-file builds, competing designs, programmatic fan-out, or audits, route through [`/xultra`](../xultra/SKILL.md):
  * *Tier 2 (`invoke_subagent`)*: One-shot scouts (`TypeName="research"`), builders/critics (`TypeName="self"`), or `< 30s` visual probes (`TypeName="browser", Model="flash"`).
  * *Tier 3 (`run_workflow`)*: Python DAG loops, stateful `Reviewer ↔ Fixer`, or `T`-gen ratchets (fault-isolated `async def` `try/except` in `parallel()`, `model="inherit"` default).
  * *Tier 4 (Active `/swarm`)*: User-invoked shared-board collaboration (`workspace:"share"`, `fork`, `#seq` peer handoffs; never auto-start `/swarm`).
  * *Tier 5 (Multi-Milestone Team, e.g., `/teamwork`)*: XBoost gates travel inside the Portable Team Contract ([`/xkickoff`](../xkickoff/SKILL.md)); never wrap the team in `/goal`, and run Phase 4 on the landed outputs.
* **Complexity Tiers**: **Tier 1** Tactical Strike (localized 1-seam: hypothesis → diff → 1 Red → Green check) • **Tier 2** Architectural Build (load [`/xbrief`](../xbrief/SKILL.md) invariants → Deep Module seam → incremental Green → sync) • **Tier 3** `/goal` Marathon (§4.A checkpoints, 3-strike breaker, ratchet lock).
* **Host-Loop Layering**: Inside a host iterative or planner-executor loop, apply XBoost as the per-pass engineering discipline (Red → Green, Ponytail seam, parity, verification) without duplicating the host's outer loop.

---

## 2. The 4-Phase XBoost Lifecycle

`Phase 1 (2D Goal Contract & Red Signal)` → `Phase 2 (Ponytail × Deep Module Filter)` → `Phase 3 (Surgical Execution & Parity)` → `Phase 4 (3-Tier Runtime Verification — Green Gate)`

### Phase 1: 2D Goal Contract & Tri-Track Signal (Pre-Edit Gate)

Ground every edit in observed state rather than assumptions. Select **only the active Task Row** and cross it with the project stack:

| Task Archetype | Goal Contract & Execution Strategy |
| :--- | :--- |
| **`DEBUG / RCA`** | Reproduce exact failure (**Red**) → test cheapest falsifiable hypothesis (`0` speculative edits) → minimal fix → prove **Green** with `0` regressions. |
| **`BUILD / FEATURE`** | Design Deep Module interface (tiny I/O, rich internals) → stdlib/native happy path first (Ponytail) → verify end-to-end + boundaries → sync docs/logs. |
| **`SIMULATE / SOLVER`** | Lock governing equations, step measure (`Δμ`), SI unit bridge (source ↔ `m`/`kg`/`s`/`N`/`W/m²`, `deg` ↔ `rad`), & timestep/iteration caps → pass the **Physics & Numerical Triad**: zero-forcing equilibrium (`Δx = 0 ⇒ Δy = 0.0 / y == y_eq`, no `NaN`/`Inf`), 1D analytical toy benchmark, and conservation/step convergence ([`deep_audit_protocol.md`](references/deep_audit_protocol.md)). |
| **`REFACTOR / SIMPLIFY`** | Capture baseline behavior snapshot first → strip bloat, pass-through wrappers, and dead code → prove bit-for-bit (or `rtol`/`atol` for continuous floats per Gate 3.6) equivalence. |
| **`OPTIMIZE / SCALE`** | Record baseline metric (ms, MB, tokens, score) → **Two-Stage Unlock** (Stage A: zero-retrain seam/wiring check; Stage B: fix #1 hot bottleneck or warm-start search) → prove `Before → After` gain within tolerance (`max(\|y_opt - y_base\|) <= max(rtol·\|y_base\|, atol)`). |
| **`AUDIT / FORENSIC / SHIP`** | Load [`references/deep_audit_protocol.md`](references/deep_audit_protocol.md) on demand → run the **3-Wave 4-Axis Audit** across `UL-01..UL-08` ephemeral probes → fix defects coordinate-wise in Wave 2.5 → promote assertions to ratchet suite. For shipping: [`/xpublish`](../xpublish/SKILL.md). |

On **Tier 2–3** or ambiguous work, emit the 3-line Goal Contract before mutating files (when chained with [`/xultra`](../xultra/SKILL.md), emit **1 unified Goal + Swarm Contract**—never stack two boxes); on obvious 1-seam **Tier 1** strikes, keep the contract concise/implicit to avoid context bloat while still locking target state, guardrails, and the Track A/B/C Red signal:
> **🎯 XBoost Goal Contract** — `[Task Archetype]` × `[Project Stack]` (`Tier 1|2|3`)
> • **Target State**: `<1-sentence concrete outcome>`
> • **Red → Green Proof**: `<Exact falsifiable command or probe>`
> • **Guardrails**: `<Ponytail boundary + Parity/Unit/Frozen invariant>`

**Tri-Track Signal (Mandatory All Tiers — excluding pure conceptual/plan-only prompts with zero edits or runnable claims per Phase 4)**: **Track A (Bugs)** run 1 repro command and observe **Red** first • **Track B (Greenfield)** run a Pre-Flight Contract Probe confirming inputs, schemas, and baseline • **Track C (Solvers)** lock SI unit bridge, stability limits (`dt`, `ε`, max iterations), and a 1D analytical toy benchmark • **Multi-Turn Pre-Gate**: lock simultaneous `A_pos ∧ A_neg` counter-anchors on the live callable and run `Ratchet_Suite(1..t) ∪ New_Signal(t+1)` (`Pass_Set(t+1) ⊇ Pass_Set(t)`).

---

### Phase 2: Ponytail × Deep Module Ladder

Weigh all three orthogonal vectors before choosing a design (using [`/xsieve`](../xsieve/SKILL.md) pruning discipline); on **Tier 2–3** or ambiguous trade-offs, present a short Vector A/B/C trade-off table (choice + one-line reason), and on obvious 1-seam **Tier 1** strikes go straight to the winning seam:
1. **Vector A (Simplification / Deletion / Config)**: Eliminate complexity (YAGNI) or fix config/stdlib usage.
2. **Vector B (Surgical Local Fix)**: Smallest blast radius; patch the root cause at the seam.
3. **Vector C (Deep Module Seam)**: When new structure is warranted, build a **Deep Module**—a tiny, obvious public interface hiding substantial internals (zero shallow wrappers).

Apply the **Ponytail Filter**: **(1) YAGNI** → **(2) Codebase Reuse** → **(3) Stdlib / Native First** → **(4) Shortest Working Diff** (tag deliberate shortcuts `// ponytail: <reason>`).

---

### Phase 3: Surgical Execution & Builder Gates

1. **Coordinate-Wise Mutation**: Modify one logical seam at a time; never bundle untested edits across files; roll back state and caches atomically.
2. **5 Universal Builder Gates (`G1..G5` — Canonical `UL-01..UL-08` Probes in [`references/deep_audit_protocol.md`](references/deep_audit_protocol.md))**:
   * **G1 (Live-Callable)**: Linter/compiler `0 warnings` proves syntax only; invoke the live production entrypoint directly.
   * **G2 (Wiring & Coverage)**: No broad `except Exception: return default` masking; confirm active-regime `ΔX → ΔY ≠ 0`, reachable branches, `N_processed == N_expected`, and `source != "fallback"`.
   * **G3 (Conservation & Causality)**: Enforce bracketed support, exact subset refinement, step-measure invariance, extensive partition/remainder conservation, and idempotent read-only feature streams.
   * **G4 (Counter-Anchors & Scaling)**: Lock `A_pos ∧ A_neg`, strict feasibility dominance, and intended seam scaling order.
   * **G5 (Hot-Path Discipline)**: Hoist invariants, commute monotonic transforms before `argmax`, prefer FIFO/LRU over `cache.clear()`, and run warmup + `gc.collect()` before benchmarks.
3. **Surgical Edits**: Use `edit_file` on existing files to preserve comments, docstrings, and types. Reserve `write_file` for new files; never pass `ArtifactMetadata` for project codebase files.

---

### Phase 4: 3-Tier Runtime Verification (Green Gate & Wave 2.5)

Close implementation and evidence tasks with fresh local execution proof. **Draft-Only Scope**: Deferring external dispatch (`"don't push/commit/post yet"`, `"draft a reply"`, `"suggest only"`) gates external side effects (`git push`, `gh pr`), while runnable code, fixes, and factual/Tier B claims still verify locally before Draft 1; only pure conceptual or plan-only prompts with zero edits or runnable claims skip terminal execution proof.

1. **Tier 1 (Before State)**: Confirm Track A/B/C baseline; read the **full enclosing `def`/`fn` body** before writing assertions.
2. **Tier 2 (After State)**: Run the signal on the live production callable (stubbing only unavailable outer drivers via `sys.modules`—never hand-guessing `expected`), confirm **Green**, perturb an active input (`ΔX → ΔY ≠ 0`), verify `N_processed == N_expected`, `source != "fallback"`, and a boundary/equilibrium check (with warmup + `gc.collect()` on benchmarks).
3. **Tier 3 (Wave 2.5, Bloat Strip & Anti-Hardcode Sweep)**: Fix uncovered defects coordinate-wise in Wave 2.5 and pin regression tests; strip unused helpers; run sibling tests; sweep diffs for hardcoded user paths (`C:\Users\<User>\...`, `/Users/<username>/...`, `/home/<username>/...`) or secrets:
   ```powershell
   git diff --name-only --diff-filter=ACMRT | Where-Object { Test-Path -LiteralPath $_ } | ForEach-Object { Select-String -LiteralPath $_ -CaseSensitive -Pattern '([A-Za-z]:[/\\][Uu]sers[/\\]|/Users/[^/\s]+/|/home/[^/\s]+/)' }
   ```
   ```bash
   git diff --name-only --diff-filter=ACMRT -z | xargs -0 grep -E "([A-Za-z]:[/\\][Uu]sers[/\\]|/Users/[^/[:space:]]+/|/home/[^/[:space:]]+/)" || true
   ```

* **Anti-Test-Hacking**: Never special-case test inputs or weaken/delete assertions to force Green; modify tests only when the specification changed or the test itself is proven wrong, explicitly stating why.
* **Real-Check Transparency**: A check that failed to start, errored on setup, collected `0` tests, or silently skipped never counts as Green—explicitly report which check did not run and why.

---

## 3. Universal Parity Protocol (Dual-OS + OneDrive + IDE/CLI)

1. **Dynamic & Relative Paths**: Never hardcode machine user paths. Derive script paths via `os.path.dirname(os.path.abspath(__file__))` and home paths via `~/`, `$env:USERPROFILE`, `$HOME`, or `Path.home()`.
2. **POSIX Separators & Shell Dialects**: Use `/` or `pathlib.Path` in code/configs. Distinguish PowerShell from bash/zsh; note PowerShell 5.1 `Get-ChildItem -Recurse` skips NTFS junctions unless targeted directly.
3. **IDE ↔ Headless CLI Hook Parity**: CLI hooks execute directly without a shell wrapper and fail-closed on non-zero exit—use relative script filenames with zero `; exit 0` suffixes.
4. **Bytecode, UTF-8 & LF Standard**: Put `sys.dont_write_bytecode = True` at **module top-level** in standalone scripts; scope `sys.stdout.reconfigure(encoding="utf-8")` strictly inside `main()` / `if __name__ == "__main__":` (never library top-level). Enforce LF (`\n`).
5. **Cloud Sync & Hygiene**: Use atomic temp-file replacement in OneDrive/Drive folders; prevent recursive `dir/dir` or nested junctions; delete disposable scratch while keeping verified counterexamples in permanent tests or `ratchet_invariants.py`.
6. **Clean-Config Parity**: When portable code reads optional user/host config or injects config overrides, also probe its absent/empty-config path (isolated temp config dir or offline config-loader/dry-run seam—without copying credentials or triggering interactive auth/downloads) alongside the host config so host-local state cannot mask clean-install failures.

---

## 4. `/goal` Marathon, Sibling Bridges & Timeout Safety

### A. `/goal` Marathon & Multi-Turn Ratchet
1. **Checkpoint Ledger (`<artifactDir>/scratch/xboost_state.md`)**: Keep a compact rolling ledger of the Goal Contract, active `RESEARCH_<TOPIC>.md`, `Ratchet_Suite(1..t)`, falsified dead ends, and `DIRTY_IN_SESSION` vault notes (prune resolved scratch noise each checkpoint so state stays concise).
2. **3-Strike Breaker (Transient vs. Deterministic Pivot)**: Cap retries (`≤ 3`) strictly on *transient/nondeterministic* failures (preserving intentional flake/race repros); on *deterministic non-transient* errors, never blindly repeat the identical failing call—pivot arguments/strategy or isolate a minimal repro in `scratch/` immediately. Retain non-obvious hypotheses, generate fresh ones when disproven, and report unbypassable environment locks cleanly.
3. **Symmetric Stopping Discipline & `GOAL_COMPLETE`**: While unblocked scoped work or required verification remains, keep executing rather than pausing with a progress summary, a non-blocking decision list, `"want me to continue?"`, or stopping early merely because the turn is long or a milestone finished (stop early only for human-consent external mutations, blocking ambiguity/environment locks, or async wakeups). Once scoped deliverables and fresh Phase 4 verification (`100%` `Ratchet_Suite` *after* the final edit) pass, stop and report cleanly without inventing unrequested files or speculative out-of-scope refactors—never cutting scoped thoroughness short. Never emit `<!-- GOAL_COMPLETE -->` before that fresh Green pass; in any active `/swarm` with a monitor (not only `/goal`), land workspaces and post an unaddressed `[done] <summary>` (no `@`) upon completion (and before `<!-- GOAL_COMPLETE -->` under `/goal`).

### B. Sibling Bridges (Stay Local & Fast by Default)
* **[`/xplan`](../xplan/SKILL.md) → `/xboost` (Upstream Plan Fast-Path)**: When an upstream `/xplan` or host Planner handoff already locks target files, `Shared Seam Header`, `[FROZEN]`/`[DEFERRED]` guardrails, `Section 1 Decision Log`, SI Bridge, `Section 4 Red → Green` probes, and `Re-plan if:` triggers, inherit it directly into Phase 1 (and `xboost_state.md` when multi-turn) without repeating Phase 1–2 architectural re-discovery—run Track A/B/C Red baseline → Phase 3 Surgical Edits → Phase 4 Runtime Proof directly, and halt/hand back for re-plan **only** when a live probe, hidden codebase fact, or `UL-01..UL-08` invariant triggers `Re-plan if:`.
* **[`/xultra`](../xultra/SKILL.md)**: Normalize chains into the Canonical Stage DAG, merge Goal + Swarm into 1 unified contract header, and run Tier 2–5 with scoped `Maker ≠ Checker`.
* **[`/xdeep-research`](../xdeep-research/SKILL.md)**: Lock verified signatures, equations, SI bridges, and 1D toy benchmarks into Phase 1 (updating one canonical `RESEARCH_<TOPIC>.md` in-place).
* **[`/xocr`](../xocr/SKILL.md)** *(Automatic for PDFs/Tables)*: Extract `.pdf`/image tables via [`../xocr/scripts/ocr_runner.py`](../xocr/scripts/ocr_runner.py) (`garble_ratio == 0.0`); use `read_file` directly on UI/CAD screenshots.
* **[`/xlearn`](../xlearn/SKILL.md) / [`/xobsidian`](../xobsidian/SKILL.md)**: Distill root causes into Playbooks (`--federated` sync) post-Phase 4. Never touch any Obsidian vault unless `/xobsidian` is invoked (or `DIRTY_IN_SESSION` resync; verify `BROKEN=0`, `ORPHANS=0`, `DUP_NEIGHBOR_GROUPS=0`).
* **[`/xcontext`](../xcontext/SKILL.md) / [`/xkickoff`](../xkickoff/SKILL.md) / [`/xcreate-skill`](../xcreate-skill/SKILL.md)**: Check context compaction pressure during marathons, hand off clean state on chat transition, or land user-approved Tier B global skill edits.

### C. Timeout Safety
Never block synchronously `> 30s`; pass non-interactive flags (`-y`, `--yes`, `--no-input`, `PAGER=cat`, `CI=true`, `GIT_TERMINAL_PROMPT=0`, `MPLBACKEND=Agg`). Launch long builds/tests async (`WaitMsBeforeAsync=500`) and continue independent work or end the turn; never poll `manage_task`.

---

## 5. XBoost Completion Checklist

- [ ] **Goal & Red Signal Locked**: Task × Stack matched; Track A/B/C baseline proved before editing.
- [ ] **Ponytail × Deep Module Applied**: Minimal stdlib-first diff via `edit_file`; zero speculative bloat.
- [ ] **Green + Perturbation Proof**: Live production entrypoint passed, `ΔX → ΔY ≠ 0`, `N_processed == N_expected`, boundary/equilibrium verified, `0` silent fallbacks.
- [ ] **Parity & Anti-Hardcode Clean**: Dynamic paths, LF endings, `main()`-scoped `reconfigure`, `0` hardcoded user paths/secrets, `0` regressions.
- [ ] **Hygiene & Ratchet Closed**: Disposable scratch cleaned; counterexamples pinned; docs/Playbooks synced.
