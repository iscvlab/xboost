# Universal 4-Axis Deep Forensic Audit Protocol (`XBoost Reference`)

Read this reference on demand for **`AUDIT / FORENSIC / SHIP`** tasks, **`SIMULATE / SOLVER`** or **`OPTIMIZE / SCALE`** hardening, and **Phase 4 / Wave 2–2.5 Blind Verification** under [`/xboost`](../SKILL.md), [`/xultra`](../../xultra/SKILL.md), and [`/xlearn`](../../xlearn/SKILL.md). Global-skill 5-Gate & 9-Point falsification criteria live in [`universal_law_gates.md`](../../xcreate-skill/references/universal_law_gates.md).

All laws below are **language- and domain-agnostic**, validated across continuous solvers/CAD, discrete web/API/distributed systems, and non-code research/knowledge graphs.

---

## 1. The 3-Wave Deep Forensic Audit Lifecycle (`Wave 1 → Wave 2 → Wave 2.5`)

```mermaid
flowchart LR
    W1["Wave 1: 4-Axis Forensic Shards (Truth • Criteria • Wiring • Hot-Path)"] --> W2A["Wave 2A: Blind Critic Shards (Ephemeral UL Probes)"]
    W2A --> W2B["Wave 2B: Serialized Main Checker (Build/Tests & Arbitration)"]
    W2B -->|"Verified Defects"| W25["Wave 2.5: Coordinate-Wise 1-Seam Fix + Ratchet Lock"]
    W25 --> W2A
    W2B -->|"0 Defects"| Done["Phase 4 Green Gate / Stage 4 Sync"]
```

1. **Wave 1 — 4-Axis Orthogonal Forensic Shards**:
   * **Axis 1 (`TRUTH & BOUNDARIES`)**: Bracketed support, graph-cut isolation, prefix causality, exact subset refinement, absorbing failure priority, and holdout isolation (`UL-01`, `UL-02`).
   * **Axis 2 (`CRITERIA, REACHABILITY & SCALING`)**: Step-measure invariance, bidirectional counter-anchors, feasibility dominance, piece-wise reachability, and seam scaling order (`UL-03`, `UL-05`, `UL-06`).
   * **Axis 3 (`WIRING, CONSERVATION & STATE`)**: Partition/remainder conservation, peer-branch completeness, read-only representation decoupling, exception transparency, DAG write-before-read order, and atomic rollback (`UL-04`, `UL-07`, `UL-08`).
   * **Axis 4 (`HOT-PATH COMPLEXITY & RESOURCES`)**: Monotonic commutation, loop-invariant hoisting, `O(log N)`/`O(M)` indexing, lazy post-gate serialization, bounded FIFO/LRU eviction, and warmup/GC benchmark hygiene (`UL-08`).
2. **Wave 2 — Refutation-First Blind Falsification (`Wave 2A`) → Serialized Main Checker (`Wave 2B`, `Maker ≠ Checker`)**:
   Zero "Draft-Only" exemption: deferring external dispatch (`"don't push/commit/post yet"`, `"draft a reply"`) never skips Wave 2 before Draft 1.
   * **Wave 2A (Refutation-First Critic Shards, `C ≥ 1` + Completeness Critic)**: Run isolated, non-mutating **Ephemeral Runtime Probes** (`python -c`, `node -e`, `sqlite3`, direct callables; `0` build-lock contention) actively attempting to refute claims and classifying every finding as **`[VERIFIED DEFECT]`** (`file:line` + counter-evidence delta), **`[UNVERIFIED]`** (stating the exact gap when a check cannot be proven), or **`[FALSE POSITIVE — PRUNED]`**. On broad multi-shard builds/audits, pair shard verifiers with a recommended **Completeness Critic** hunting cross-shard seams, omitted files, and gaps all Wave 1 shards missed.
   * **Wave 2B (Serialized Main Checker — Delegated in Active `/swarm`)**: Runs global build/tests **once** (inside an active `/swarm`, delegated to `@verifier`/`@integrator`—Coordinator never runs global builds/tests inline), arbitrates cross-shard conflicts (**`Truth/Conservation UL-01..UL-07` strictly overrides `Performance UL-08`**), verifies `Spec == Plan == Code` parity, and emits a deduplicated Wave 2.5 queue.
3. **Wave 2.5 — Coordinate-Wise Remediation & Cumulative Ratchet (`Pass_Set(t+1) ⊇ Pass_Set(t)`)**:
   Patch and benchmark **one logical seam at a time** so fixes never mask regressions (`author fixes, verifier re-checks`; cap `author ↔ verifier` loops at `≤ 2–3` rounds per defect before escalating unresolved impasses to Coordinator/user with exact counter-evidence). Promote verified invariant/counterexample assertions into permanent regression tests (or `<artifactDir>/scratch/ratchet_invariants.py` + `xboost_state.md` / [`/xlearn`](../../xlearn/SKILL.md)) and delete disposable scratch scripts.

---

## 2. The 5 Universal Builder Gates (`G1..G5`)

| Gate | First-Principles Rule | Laws |
| :--- | :--- | :---: |
| **G1. Anti-"Green-Linter" & Live-Callable** | Static linter/compiler `0 warnings` proves syntax only; invoke the live production entrypoint directly. | `UL-08` |
| **G2. Perturbation, Reachability & Coverage** | Active inputs must drive output (`ΔX → ΔY ≠ 0`), every declared branch must be reachable, `N_processed == N_expected`, and `source != "fallback"`. | `UL-06`, `UL-08` |
| **G3. Conservation, Causality & Invariance** | Bracketed support, exact subset refinement, step-measure convergence, extensive partition/remainder conservation, prefix causality, read-only stream decoupling, and atomic rollback. | `UL-01..UL-04`, `UL-07` |
| **G4. Counter-Anchors & Feasibility Dominance** | Simultaneous positive/negative anchors (`A_pos ∧ A_neg`), strict feasibility dominance (`infeasible ≺ feasible`), and theoretical seam scaling parity. | `UL-05`, `UL-06` |
| **G5. Hot-Path Complexity & Benchmark Hygiene** | `O(1)`/`O(log N)` inner loops, bounded FIFO/LRU eviction, lazy post-gate snapshots, untimed warmup + `gc.collect()`, and output equivalence within tolerance. | `UL-08` |

---

## 3. Canonical `UL-01..UL-08` Runtime Audit Matrix (Single SSOT)

Execute the matching ephemeral probe in the project's native runtime during Wave 2:

### `UL-01` — Bracketed Support, Graph-Cut Isolation & Prefix Causality *(G3 × Axis 1)*
* **Rule**: Interpolate only between opposing verified anchors (`x_left ≤ x ≤ x_right`); compute graph distances along valid edges `E` (never unconstrained norms across missing edges); enforce prefix causality (`F(x[:T_1])[:t] == F(x[:T_2])[:t]`, finite-lookback `W` sufficiency when windowed) and a strict `Train / Validation / Blind Holdout` split. When claiming blind generalization on a fixed holdout `H` (distinct from deterministic regression/conformance suites), track cumulative cross-round inspections `N_eval(H)`; if `N_eval(H) > 1` with intervening revisions, disclose `N_eval(H)` and downgrade `H` from `"blind holdout"` to `"reused benchmark"`.
* **Flaws**: Single-sided extrapolation; straight-line shortcuts across graph barriers; joining sequences on period *open* instead of *completion* timestamps (`t_end_A ≤ t_end_B`); warm-seed leakage in cold benchmarks; holdout reuse.
* **Probe**: Test `x_ext ∉ [x_left, x_right]` → assert `OUT_OF_BOUNDS` or prior clamp; sever edge `e` → assert routing stays in `E ∖ {e}`; mutate `x[t+1..T]` → assert `max(|F(x_mut)[0..t] - F(x)[0..t]|) == 0.0` (and `f(x)[k:] == f(x[k - W + 1:])[W - 1:]` when windowed with lookback `W`) with `0` holdout queries; count prior post-revision evaluations of `H` across artifacts/rounds → assert `N_eval(H) ≤ 1` for any `"blind holdout"` claim (else disclose `N_eval(H)` and downgrade label).

### `UL-02` — Candidate Pre-Filter (`S_cand`) vs. Exact Refinement (`S_exact`) & Absorbing Failure *(G3 × Axis 1)*
* **Rule**: Coarse indexes, windows, or buckets return a superset (`S_cand ⊇ S_exact`); compute all predicates and aggregates strictly on `S_exact = {x ∈ S_cand : P(x)}`. On intra-step fatal breaches (`τ ∈ [t, t + Δt]`), terminate immediately with pessimistic tie-breaking (`Failure > Success`).
* **Flaws**: Computing stats over unfiltered `S_cand` boundary noise; end-of-step `min/max` clamping hiding mid-step breaches; optimistic `if success` before `if failure`.
* **Probe**: Inject `x_noise ∈ S_cand ∖ S_exact` → assert `x_noise ∉ Output` and aggregates match `S_exact`; inject mid-step breach `g(s(t + Δt/2)) < 0` → assert terminal state `∈ F_fail`.

### `UL-03` — Discretization & Step-Measure Scaling Invariance (`Δμ`) *(G3 × Axis 2)*
* **Rule**: Parameterize windows, derivatives, rates, and thresholds by domain step measure `Δμ` (`Δt`, `Δx`, weight) rather than raw index counts; verify convergence as `Δμ → Δμ/2`. Match geometric encoding to dimension (`R ∝ √Value` for 2D area glyphs, `R = Value` for 1D lengths/CAD buffers, `R ∝ ∛Value` for 3D volume glyphs).
* **Flaws**: Step-count thresholds drifting on resampling; treating upsampled grids as native ground truth; `R ∝ Value` quadratic distortion on 2D area glyphs.
* **Probe**: Resample at `Δμ/2` and `2·Δμ` → assert `abs(I(Δμ) - I(Δμ/2)) < ε(Δμ)`; assert **Zero-Forcing Equilibrium** (`Δx = 0 ⇒ Δy = 0.0 / y == y_eq`, zero `NaN`/`Inf`).

### `UL-04` — Hierarchical Partition Conservation, Remainder Forwarding & Peer-Branch Completeness *(G3 × Axis 3)*
* **Rule**: Child fragments `C_i ⊂ P` inherit parent macro-constraints (`C_i.parent_id == P.id`); partial stage consumption (`P_A ⊂ P`) forwards remainder `P_rem = P ∖ P_A` downstream; extensive measures conserve `∑ μ(C_i) + μ(P_rem) ≈ μ(P)` (`C_i ∩ C_j == ∅` when disjoint, or `∑ w_i == 1` when overlapping); intended peer candidate branches are all evaluated (`K_peer ⊆ K_eval`, allowing intentional read-only metadata).
* **Flaws**: Limit checks only on fragments; blocking `continue` dropping remainders; unlogged post-filters dropping bulk records; selector loops hardcoding a subset of peer branches.
* **Probe**: Assert `abs((sum(Child_k) + Remainder) - Parent) <= max(rtol * max(1.0, abs(Parent)), atol)`, pairwise disjointness when disjoint, `K_peer <= K_eval`, `0` child bypasses of rejected parents, and logged survival ratios `|Out_k| ÷ |In_k|`.

### `UL-05` — Bidirectional Counter-Anchors (`A_pos ∧ A_neg`) & Strict Feasibility Dominance *(G4 × Axis 2)*
* **Rule**: Lock simultaneous positive (`A_pos`) and negative (`A_neg`) anchors plus `(x_min, x_max)` before tuning; enforce strict feasibility dominance (`∀ x_infeas, x_feas : J(x_infeas) ≺ J(x_feas)`) including on initial seeds; keep `|∂J/∂M| > 0` across active search ranges of unbounded objectives (preserving intentional caps on bounded specs); use hard binary gates for invariants vs. continuous costs for trade-offs.
* **Flaws**: One-sided threshold see-sawing; high secondary scores masking hard constraint failures; infeasible initial seeds; saturating transforms flattening unbounded objectives.
* **Probe**: Single-command check over `(A_pos, A_neg, x_min, x_max)` → assert `100%` pass on `A_pos ∧ A_neg`, expected `sign(f(x + δ) - f(x))`, `|∂J/∂M| > 0` on active unbounded intervals, and `J(x_infeas) ≺ J(x_feas)`.

### `UL-06` — Piece-Wise Codomain Reachability & Seam Scaling Order *(G2, G4 × Axis 2)*
* **Rule**: Every declared piece-wise branch, gate `τ_gate`, or bucket `[τ_k, τ_{k+1})` must be reachable (`inf S < τ_gate ≤ sup S`, `Range(S) ∩ [τ_k, τ_{k+1}) ≠ ∅`). Across producer-consumer seams `B(A(u, α), α)`, baseline-subtracted marginal scaling `ΔY(α) = Y(α) - Y(0)` at interior points `α_1, α_2 ∈ Interior(Dom(α))` must match the domain equation's theoretical order `p_theory` (`|ΔY(α_2) / ΔY(α_1)| ≈ (α_2 / α_1)^p_theory`: `p_theory = 1` linear weights, `p_theory = 2` quadratic laws).
* **Flaws**: Upstream clamps turning downstream gates into `100%` tautologies; accidental double-application or premature clipping across seams; uncalibrated multi-stage multipliers starving nominal gain.
* **Probe**: Synthetic sweep over `[x_min, x_max]` → assert `0 < pass_rate(τ_gate) < 1`, `count(Branch_k) > 0`, and interior ratio `abs(ΔY(α_2) / ΔY(α_1))` matches `(α_2 / α_1)^p_theory`.

### `UL-07` — Read-Only Representation Decoupling, Cache Idempotency & Atomic Rollback *(G3 × Axis 3)*
* **Rule**: Keep derived/normalized transforms `φ(x)` in read-only streams—evaluate hard constraints and conservation on raw `x` and never write post-transform state `T(x)` into base caches (`T(T(x))`). Enforce DAG write-before-read ordering (`t_write < t_read`), preserve invariants across promotion/commit boundaries, and restore state + auxiliary sets atomically on rollback.
* **Flaws**: Evaluating physical/accounting limits on transformed `φ(x)`; cache compounding across runs; reading auxiliary tables pre-initialization; partial rollback corrupting visited sets or caches.
* **Probe**: Run cached pipeline twice (`y1 = run(x); y2 = run(x)`) → assert `max(|y1 - y2|) == 0.0` for in-process deterministic replay (use `max(rtol·|y|, atol)` across lossy serialize-reload paths per Gate 3.6); verify raw-`x` constraint invariance; reject candidate and assert exact `(state, aux_sets, caches)` equality pre/post rollback.

### `UL-08` — Live-Callable Parity, Active-Regime Sensitivity, Hot-Path Discipline & Ratchet *(G1, G2, G5 × Axis 3, 4)*
* **Rule**: Read the full enclosing `def`/`fn` body and invoke the live production entrypoint directly (stubbing only unavailable outer drivers via `sys.modules`). Verify active-regime sensitivity (`∃ x ∈ Active_Regime(X) : ΔY ≠ 0`), full batch coverage (`N_processed == N_expected`), non-fallback provenance (`source != "fallback"`), hot-path hygiene (commute monotonic transforms before `argmax`, hoist loop invariants, use `O(log N)` or `O(M)` inverted query indexes when `M ≪ N` streaming `N` in `O(1)` RAM, share sibling computations, defer heavy snapshots post-gate, evict via FIFO/LRU instead of `cache.clear()`), and pin confirmed failures into `Ratchet_Suite(1..t)`.
* **Flaws**: Toy-formula test drift; `except Exception: return default` masking; live circuit breakers truncating offline batches; `O(N²)` inner loops; cyclic `cache.clear()` thrashing; cold-start GC skewing `tracemalloc`.
* **Probe**: Import and call `prod_fn` directly → assert `prod_fn(x + δ) != prod_fn(x)` in active regime, `N_processed == N_expected`, `provenance != "fallback"`, untimed warmup + `gc.collect()` before `t_opt < t_base` and `sign(ΔMem_obs) == sign(Mem_added - Mem_freed)` within `max(|y_opt - y_base|) <= max(rtol·|y_base|, atol)`, and `100%` pass on `Ratchet_Suite(1..t)`.

---

## 4. Wave 2 Ephemeral Probe Receipt Schema

| Law / Gate | Target (`file:line`) | Ephemeral Probe Executed | Observed Delta | Verdict |
| :---: | :--- | :--- | :--- | :---: |
| `UL-0X` (`GX`) | `path/to/mod.py:42` | `<exact 1-line command or callable probe>` | `<observed output>` | `[VERIFIED DEFECT]` \| `[UNVERIFIED]` \| `[FALSE POSITIVE — PRUNED]` \| `[PASS]` |
