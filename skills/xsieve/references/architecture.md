# XSieve v3.0 (formerly XLaya) Deep Architecture, Calibration Specs & Python SDK

> **On-Demand Reference**: Loaded when inspecting internal Stage 0–2 calibration math, sequence-room limits, or raw Python `laya` SDK primitives. Operational MCP/CLI routing lives in [`SKILL.md`](../SKILL.md).

---

## 1. Encoder Context Window & Sequence Room Math (`room = max_len - head_len - 1`)

| Tier / Checkpoint | Backbone | `max_len` (Tokens) | Effective State `room` & Chunking Rule |
| :--- | :--- | :--- | :--- |
| **Stage 1 — English / Typed / Ensemble** (`en`, `typed`, `ensemble`) | `ModernBERT-large` | `512` | Leaves `~380–463` state tokens (`512 - head_len - 1`); `--max-chars 1200–1600` (`≈ 300–380` tokens) prevents silent truncation |
| **Stage 1 — Multilingual** (`subfolder="multilingual"`) | `mmBERT` | `1,024` (default) / up to `8,192` | Handles dense Thai/CJK/multilingual scripts and shared non-English heads without clipping |
| **Stage 2 — Conformal Verifier** (`vega_model="auto" \| "0.8b" \| "4b" \| "gemma-1b" \| "27b"`) | `vega-U` / `VegaVision` | Up to `73,728` | Supports top-K finalist adjudication, `--whole-file` long-document verification, `views=1..3` debiasing, `policy_path` TTT heads, and local `image`/`audio`/`video` |

---

## 2. Stage 0–2 Internal Architecture & Calibration Constants

### Stage 0: Pure-Python Structural, AST Code-Graph & Evolved Simplex Sieve (`0 ms` / Zero PyTorch)
- **2-Tier Source-First Pre-Ranker & Compact AST + Brace-Code Chunker**:
  - Parses `#{1,6}` Markdown headings with a 6-level breadcrumb stack and 4-backtick fence safety.
  - Pre-ranks Tier-1 core package `.py`/`.pyi`/web-code files ahead of Tier-2 `docs_src/`, `tests/`, `examples/`, and `scripts/`.
  - Parses Python modules via `ast` into enclosing `def`/`async def`/`class` spans (`skeleton_header`s), and chunks `.js`/`.jsx`/`.ts`/`.tsx`/`.mjs`/`.css`/`.cs`/`.go`/`.rs`/`.sql` via `_chunk_brace_code` (`--pattern web` excludes raw `.geojson`, `> 100 KB` JSON preview-capped).
  - Emits structured multi-format chunks (`.py`, `.pyi`, `.json`, `.jsonl`, `.csv`, `.html`, `.txt`, `.md`) with exact 1-based `#L<start>-L<end>` line spans and disambiguated relative `ref` paths (`subdir/file.py#L10-L42` whenever basenames collide).
- **Regime-Invariant 8-Feature Code-Graph Sieve (`sieve_code_graph` + `triage_tool_call`)**:
  - Backed by the repo-disjoint Wallacei `v2.7` K-Fold OOF `NSGA-II` CUDA-evolved [`resources/sieve_genomes.json`](../resources/sieve_genomes.json) policy (`6,237 B` LF JSON).
  - Scores candidate chunks over `[bm25, ident_exact, ast_enclosing_def, call_graph_hop1, async_depends_hop2, emb_256d_cos, test_file_penalty, traceback_line_boost]` on the sign-constrained L1 simplex (`‖w‖₁ = 1`, `w_6 ≤ 0`).
  - Incorporates universal Corpus-IDF seed propagation (`f_5_tfidf`), All-but-the-Mean Top-4 PC `.npz` whitening, isolated NetworkX `node_link_data` call edges, and Smooth Channel Availability (`M_avail`, `gamma_max = 1.45`).
  - **Slot-1 Platt & Conformal Calibration (`min_ece_calibrated`)**:
    - `e4b_sniper_distilled`: `T = 1.67`, `b = -0.795`, `conformal_q_hat = 0.5885` (`K=3` slots, `≤ 800` tok precision-first).
    - Stage B promoted `31b_deep`: `T = 1.2`, `b = -0.5435`, `conformal_q_hat = 0.575` (`K=8` slots = `3` frozen sniper anchors + `5` conditional residual halo slots, `≤ 4,096` tok).
  - **2-Stage Causal Monotonic Tool-Schema Gate (`triage_tool_call`)**: Pure Python stdlib with zero `torch` or `numpy` dependency (`"torch" not in sys.modules`, `ΔRSS ≤ 25 MB`, `~4 ms` warm query).
- **Hybrid Lexical Fusion**: Combines BM25 + exact code-identifier/CLI-flag matching + Thai character 3-gram overlap (`--lexical-prefilter` candidate pruning and zero-dependency `lexical_fallback` / `xlaya-nano-sieve`).

### Stage 1: `laya 0.4.31+` Encoder & Calibrated Ensemble (System 1)
- **Checkpoints & Weighted Ensemble**: `convaiinnovations/laya` (`en`, `subfolder="typed-decisions"`, `subfolder="multilingual"`) and calibrated `lang="ensemble"` (`0.45 × P_en + 0.55 × P_typed`) running with `sort_by_length=True` dynamic batching (`output_tokens: 0`).
- **Inter-Model Disagreement Gate**: Computes `disagreement = max_k |P_en(k) − P_typed(k)|` and flags `disagreement ≥ 0.15` for Stage 2 escalation.
- **Head-Language Guard**: Evaluates `laya.is_english()` on both the state chunk and shared head (`query`, `ssot`, `labels`, `questions`); if the head contains any non-English script, `100%` of chunks route to `multilingual`.
- **3-Question Joint NLI Contradiction Triad**: Computes `P_eff = P(is_relevant) × P(contradicts_ssot) × (1 − P(is_consistent))` in one forward pass. Requires Stage 1 encoder (`--profile auto|edge|workstation|max`; `nano` sets `stage0_only=True` and disables NLI).
- **`--thorough` Full-Document Scan & 4-Facet Rubric**: Raises `max_chunks=4096`, sets `lexical_prefilter=0`, scores `specificity`, `completeness`, `consistency`, `actionability` across presets (`default|architecture|code_audit|doc_sync|research`), aggregates sliding-window `file_summaries` (`mean_score`, `min_score`, `weakest_section`, `contradiction_hotspots`, `facet_breakdown`), and defaults `top_k=20` on non-`classify` modes (`--top-k 0` returns all chunks). Stage 2 escalation requires explicit `vega=True` / `--vega` (`views=3` auto-triggers on `max + vega`).
- **Tournament Elimination (`> 20` Choice Labels)**: Uses `laya.predict_tournament(..., group_size=16)` (never `embed_fn_from_agent`, which collapses accuracy above 20 labels).

### Stage 2: `--vega` Conformal Verifier, Multi-View Debiasing & Persistent `TTTHead` Policy (System 1.5)
- **Hardware-Aware Auto-Tiering**: `"auto"` picks `4b` on `≥ 10 GB` free VRAM, `0.8b` otherwise, up to `27b` (`max` profile, up to `73,728` tokens).
- **Multi-View Debiasing (`views=1|2|3`)**: `views=2` reverses `choice`/`score` option order and un-permutes posteriors; `views=3` adds a deterministic prose-template paraphrase pass, returning `view_agreement` and forcing `route = "review"` on disagreement.
- **Persistent `TTTHead` + Split-Conformal Policy (`xsieve_fit` / `xlaya_fit` / `--fit-rows` / `policy_path`)**: Fits ridge-regression `TTTHead` weights (`heads.npz`), out-of-fold split-conformal thresholds (`calibration.json`), OOD feature centroids (`outbound` guard), `manifest.json`, and `questions.json` in seconds without neural backpropagation.
- **Local Multimodal Support**: `VegaVision` for images, local ASR + decision heads for audio, and speech/frame contact sheets for video via `xsieve_predict` / `xlaya_predict` / `--image` / `--audio` / `--video`.
- **Strict Calibration Guardrail**: Always gate on `prediction_set`, `abstain`, `outbound`, `view_agreement`, and `route` (`"auto"` vs `"review"`) — never `action.act_probability` or `unbound`.

---

## 3. Core Python Primitives (`laya 0.4.31+` & [`scripts/laya_triage.py`](../scripts/laya_triage.py))

Every question entry in `questions` MUST define `"type"` (`"choice"`, `"score"`, or `"noul"`) and `"instructions"`:

```python
import laya

# 1. Head-Language Guard + Calibrated Ensemble (0.45 * en + 0.55 * typed)
head_blob = f"{query_text} {ssot_text}"
if not (laya.is_english(state_text) and laya.is_english(head_blob)):
    agent = laya.load("convaiinnovations/laya", subfolder="multilingual")
else:
    agent_en = laya.load("convaiinnovations/laya", subfolder=None)
    agent_typed = laya.load("convaiinnovations/laya", subfolder="typed-decisions")

# 2. Large label sets (>20 choice labels): ALWAYS use tournament elimination (NEVER embed_fn_from_agent)
tour_q = {"topic": {"type": "choice", "instructions": "Classify engineering topic.", "criteria": large_label_dict}}
tour_res = laya.predict_tournament(agent_en, state_text, tour_q, group_size=16)

# 3. Stage 2 System 1.5 conformal escalation + Persistent TTTHead / Split-Conformal Policy
vega = laya.load(vegaml="0.8b")
vega.fit(rows=train_rows, questions=questions, folds=5, calibrate=True, target_precision=0.95)
v_res = vega.predict(state_text, questions)  # Consume prediction_set, abstain, outbound, route ("auto" | "review")

# 4. Zero-torch code-graph localization & 2-stage conformal tool gate (scripts/laya_triage.py)
from laya_triage import sieve_code_graph, triage_tool_call
loc = sieve_code_graph(paths=[repo_dir], query=issue_text, agent_tier="31b-deep", sieve_weights=genome_json)
gate = triage_tool_call(query=user_prompt, tools=tool_schemas, sieve_weights=genome_json)
```
