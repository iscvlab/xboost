# 5-Gate Universal Law Falsification Protocol & 9-Point Mathematical Boundary Table

> **Canonical SSOT**: Shared on-demand reference for global skill authoring ([`/xcreate-skill`](../SKILL.md)) and Tier B post-session global skill evolution ([`/xlearn`](../../xlearn/SKILL.md)). Runtime code-audit probes (`UL-01..UL-08`) live in [`deep_audit_protocol.md`](../../xboost/references/deep_audit_protocol.md).

---

## 1. The 5-Gate Universal Law Falsification Protocol

Every rule, mathematical invariant, or verification probe proposed for any global skill **MUST pass all 5 gates in order**:

| Gate | Falsification Check | Pass / Conditioning / Removal Criterion |
| :---: | :--- | :--- |
| **Gate 1** | **Domain-Jargon & Vocabulary Strip** | Strip 100% of source-project nouns, domain metrics, and filenames. Express strictly in universal systems primitives: `Input/Control (X)`, `Output/Objective (Y, J)`, `Active_Regime(X)`, `Step Measure (Δμ)`, `Candidate Superset vs. Exact Subset (S_cand ⊇ S_exact)`, `Parent vs. Child + Remainder (P = ∪ C_i ∪ P_rem)`. |
| **Gate 2** | **3-Domain Counter-Paradigm Stress Test (`Archetypes A × B × C`, `∀` vs. `∃`)** | Test against **(A) Continuous/Stateful Numerical or Physics Solver**, **(B) Discrete/Web UI/API/CRUD System**, and **(C) Non-Code Research/Docs/Knowledge Graph**—and check all 5 Counter-Paradigm Stress Checks (§2). If falsified on *any* legitimate paradigm, **prune (`REMOVE`)** or prefix an explicit **Context-Conditioned Branch Guard (`When [Condition C] holds: ...`)**. |
| **Gate 3** | **9-Point Mathematical & Regime Boundary Audit** *(§3 Table below)* | Verify that equations and runtime probes do not fail on affine offsets (`y_eq ≠ 0`), non-zero intercepts (`Y(0) ≠ 0`), intensive measures (means/rates/temps), intentional deadbands/free budget zones (`τ_free`), stateful warmup lookbacks (`W > 1`), IEEE-754 float/serialization reductions (`rtol/atol`), `@decorator` wrappers, exact finite-difference Jacobians (`∂f/∂x`), or regularized `L_data + λ·R_sec` trade-offs. |
| **Gate 4** | **Ponytail YAGNI, No-Op & "Delete-Over-Debug" Filter** | Delete rules that (a) the model obeys by default (`No-Op`), (b) duplicate an existing `UL-01..UL-08` runtime probe, (c) force project-specific ceremony (e.g., mandatory `.bat`+`.sh` launchers) onto repos that don't need them, or (d) clash with standard language idioms or global typography rules. |
| **Gate 5** | **Cross-Skill SSOT Co-Location & Pointer-Over-Paste** | Every universal law has **one canonical owner file**: `UL-01..UL-08` live in [`deep_audit_protocol.md`](../../xboost/references/deep_audit_protocol.md); `N × K × C × T` orchestration lives in [`xultra/SKILL.md`](../../xultra/SKILL.md); the 5-Gate & 9-Point falsification tables live here; the Elastic Recursive Playbook Cascade (`Tier 0 → Tier 1 L1+L2 → Tier 2 → Optional Tier 3 Sub-Shards`) lives in [`xlearn/SKILL.md`](../../xlearn/SKILL.md); Mode A/B skill authoring & Tier B landing live in [`xcreate-skill/SKILL.md`](../SKILL.md). Never duplicate tables across skills; use relative **Context Pointers**, keeping each `SKILL.md ≤ 500` lines and `≤ 20 KB`. |

---

## 2. Gate 2 Reference: The 5 Counter-Paradigm Stress Checks (`∀` vs. `∃`)

Finding *one* example in Domains A, B, and C where a rule works (`∃ example : works`) does **NOT** prove universality. If there exists *any* legitimate paradigm where the rule causes mathematical errors, solver divergence, deadlocks, or false positives (`∃ valid_paradigm : breaks`), **prune it from global skills** and route it to Tier 1–3 Playbooks instead:

1. **Regularization & Pareto Trade-Offs**: Never enforce a greedy primary-objective floor (`M_primary(x_cand) ≥ M_primary(x_inc)`) that blocks legitimate regularization (`L_data + λ·R_sec` in ML, Tikhonov inverse problems, LQR control), simulated annealing, or Pareto frontier trade-offs.
2. **Exact Differentiability & Solver Precision**: Never mandate quantizing/bucketing continuous cache keys (`int(x // Δb)`) in a way that zeroes out finite-difference Jacobians (`f(x + δ) == f(x) ⇒ ∂f/∂x = 0` in Newton-Raphson/FEM/CAD solvers) or breaks `UL-03` `O(Δμ^p)` convergence.
3. **Lazy Dirty-Flag DAGs, Stateful Filters & Lossy Serialization**: Never force eager intermediate re-evaluation that breaks lazy DAGs (Grasshopper, React, incremental compilers), nor demand exact `== 0.0` float equality across text/quantized serialize-reload round-trips (`Gate 3.6`) or online stateful filters (Kalman/EMA/momentum buffers).
4. **Pre-Aggregated `O(1)` Prefix/Tree Structures**: Never ban reading valid `O(1)` pre-computed prefix/tree aggregates (Segment/Fenwick trees, container completeness headers) in favor of `O(N)` array re-slicing.
5. **Transient Readiness & `UL-01..UL-08` Redundancy**: Never unconditionally lock one-time init flags on transient I/O or warmup-incomplete (`t < W`) failures, and never duplicate defects already caught by `UL-01..UL-08` runtime probes (`UL-01` future-mutation probe, `UL-05` `A_pos ∧ A_neg`, `UL-07` DAG order, `UL-08` Axis 4 loop-invariant hoisting).

---

## 3. Gate 3 Reference: The 9-Point Mathematical & Regime Boundary Table

| # | Boundary Axis | ❌ Forbidden Over-Specific Form | ✅ Mandatory Universal / Context-Conditioned Form |
| :---: | :--- | :--- | :--- |
| **3.1** | **Equilibrium / Intercept** | `x = 0 → y = 0` *(fails on affine offsets `y = mx + b` & Kelvin/ambient baselines)* | **Zero-Forcing Equilibrium (`UL-03`)**: `Δx = 0 ⇒ Δy = 0.0` (or `y == y_eq`) with `0` `NaN`/`Inf`. |
| **3.2** | **Seam Scaling Order** | `d log\|Y\|/d log α == p` or `\|Y(α)/Y(1)\| == α^p` *(fails when `Y(0) ≠ 0` or at clamp walls)* | **Interior Baseline-Subtracted Marginal Scaling (`UL-06`)**: With `ΔY(α) = Y(α) - Y(0)` at `α_1, α_2 ∈ Interior(Dom(α))`, `\|ΔY(α_2) / ΔY(α_1)\| ≈ (α_2 / α_1) ^ p_theory`. |
| **3.3** | **Partition Conservation** | Unqualified `sum(Child) == Parent` *(fails on intensive means/rates/temps & partial matches)* | **Extensive Partition & Remainder Conservation (`UL-04`)**: *For extensive conserved measures*, `abs((∑ μ(C_i) + μ(P_rem)) - μ(P)) <= max(rtol·max(1.0, abs(μ(P))), atol)`. |
| **3.4** | **Parameter Sensitivity** | Unqualified `∀ x, f(x + δ) ≠ f(x)` *(flags intentional deadbands & free budget zones)* | **Active-Regime Sensitivity (`UL-08`)**: `∃ x ∈ Active_Regime(X) : ΔY ≠ 0` (permitting `ΔY == 0` in deadbands and `Penalty = 0.0` inside budgeted free zones `c ≤ τ_free` per `UL-05`). |
| **3.5** | **Prefix Causality** | Memoryless `f(x)[k:] == f(x[k:])` *(fails on stateful filters/EMA/ODEs with warmup `W > 1`)* | **Prefix Causality & Warmup Lookback (`UL-01`)**: `f(x[:T_1])[:t] == f(x[:T_2])[:t]` (`t < T_1 < T_2`), and finite-lookback `W` sufficiency `f(x)[k:] == f(x[k - W + 1:])[W - 1:]`. |
| **3.6** | **Float & Serialization Equivalence** | Exact `max(\|y_opt - y_base\|) == 0.0` on float reductions or `Eval_Live(S) == Eval_Disk(Load(Save(S)))` on text/quantized formats & stateful filters | **ULP / Relative Tolerance (`UL-08`)**: `max(\|y_opt - y_base\|) <= max(rtol·\|y_base\|, atol)` for numerical refactors and serialize-reload paths; reserve exact `0.0` for in-process deterministic cache replay (`UL-07`). |
| **3.7** | **Callable Provenance** | `callable.__module__ == prod_module` *(breaks on `@wraps` decorators, re-exports, C-exts)* | **Wrapper-Safe Live Entrypoint Proof (`UL-08`)**: Import & invoke the live production entrypoint directly on live-resolved inputs; assert `N_processed == N_expected` & `source != "fallback"`. |
| **3.8** | **Memo Key Precision vs. Bucketing** | Universal `int(x // Δb)` float-key bucketing *(zeroes out finite-difference Jacobians `∂f/∂x = 0` & breaks `O(Δμ^p)` convergence in exact solvers)* | **Exact Keying vs. Opt-In Heuristic Coarsening (`UL-03`, `UL-08`)**: Preserve exact floating-point inputs on continuous numerical/CAD solvers; restrict coarse bucket keys strictly to discrete heuristic regime classifiers. |
| **3.9** | **Regularization & Pareto Freedom** | Greedy primary floor `M_primary(x_cand) ≥ M_primary(x_inc)` *(destroys `L_data + λ·R_sec` ML/Tikhonov regularization & Pareto trade-offs)* | **Feasibility Dominance & Anchor Calibration (`UL-05`)**: Enforce `J(x_infeas) ≺ J(x_feas)` and calibrate objective weights via bidirectional counter-anchors (`A_pos ∧ A_neg`) without banning valid regularized trade-offs. |
