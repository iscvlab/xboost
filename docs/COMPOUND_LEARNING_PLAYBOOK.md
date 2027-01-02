# XBoost Cross-Workspace Compound Learning & Pattern Playbook (`L1` Router Hub `v3.9.0` — Public-Safe Edition)

<!-- xsync:sanitized-edition reason="public-safe-redacted" -->

> **Scope**: **Public-Safe `L1` Router Hub** of the **4-Tier [XBoost (`iscvlab/xboost`)](https://github.com/iscvlab/xboost) (`v3.9.0`) Cascade** (`16` `/x*` Skills) → **`5` `L2` Shards** (`docs/playbooks/PLAYBOOK_1A..1E_*.md`, `< 35 KB` LF): **`36` `PAT-*/OPT-*` / `27` Fam**, **`36` `FALS-01..36`**, **`11` `GOV-01..11`**, **`26+1` PRs (`14 MERGED` [13 net; `#1350` rev, `#1358/#1349` closed `2026-12-11`], `1 OPEN`, `1 Hold`, `11 Closed`)**.  
> **Lifecycle**: **Stage 1** (`/xbrief` `L1`→`L2` or `/xsieve`) → **Stage 4** (`/xlearn` × `/xsync --federated`) • Optional opt-in Second Brain (`/xobsidian`).

---

## 1. The 4-Tier XBoost Elastic Recursive Cascade (`Tier 0 → Tier 1 L1+L2 → Tier 2 → Tier 3`)

```mermaid
%%{init: {'theme': 'neutral'}}%%
flowchart TD
  subgraph Canvas [" "]
    W1["1. Discovery (/xbrief L1->L2 + /xdeep-research + /xsieve)"]
    W2["2. First-Principles Audit (/xboost UL-01..UL-08)"]
    W3["3. Parallel Patch & Critic (/xultra Maker != Checker)"]
    W4["4. Pre-Flight Gate (/xpublish platform: pr)"]
    G1{"5. Empirical Gate (/xlearn)?"}
    T0["Tier 0: Universal Laws (deep_audit_protocol.md + universal_law_gates.md)"]
    T1["Tier 1 L1 -> 5 L2 Shards: 36 PAT/OPT (1A-1D, 1E) + FALS-01..36 & GOV-01..11 (1D)"]
    T2A["2A: OSS & Ledger"]
    T2B["2B: Botanical & 3D"]
    T2C["2C: Quant & MOO"]
    T2D["2D: EnvSim Core"]
    T2E["2E: CanopyGIS CV"]
    T2F["2F: XSieve & SWE"]
    T2G["2G: Parametric CAD"]
    T3["Tier 3A Wind • 3B Acoustics • 3C Solar"]
    VLT[("Optional Obsidian Vault (/xobsidian)")]

    W1 --> W2 --> W3 --> W4 --> G1
    G1 -->|"No (FALS-*)"| T1
    G1 -->|"Yes (Universal)"| T0
    G1 -->|"Yes (Domain)"| T1
    T0 --> T1 --> T2A & T2B & T2C & T2D & T2E & T2F & T2G
    T2D --> T3
    T2A & T2B & T2C & T2E & T2F & T2G & T3 --> VLT
    VLT -.->|"Prior-Art Feed"| W1
  end
  classDef default fill:#ffffff,stroke:#000000,color:#000000,stroke-width:1px
  style Canvas fill:#ffffff,stroke:#000000,stroke-width:1px,color:#000000
```

| Tier | Canonical Scope (Public-Safe Edition) | Gov | Role & Core Live Gate |
| :--- | :--- | :---: | :--- |
| **Tier 0 — Universal Laws** | [`deep_audit_protocol.md`](../skills/xboost/references/deep_audit_protocol.md) (`UL-01..UL-08`, `G1..G5`), [`universal_law_gates.md`](../skills/xcreate-skill/references/universal_law_gates.md) (`5-Gate` & `9-Point`), `skills/*/SKILL.md` (`v3.9.0`) | **Tier B** | `/xlearn` 5-Gate Sieve + Wave 2A Critic; zero domain leakage. |
| **Tier 1 — `L1` + `5 L2`** | `docs/COMPOUND_LEARNING_PLAYBOOK.md` → `docs/playbooks/PLAYBOOK_1A..1E_*.md` | **Tier A** | `< 15 KB` `L1` hub + `< 35 KB` `L2` shards (`36 PAT-*/OPT-*`, `36 FALS`, `11 GOV`). |
| **Tier 2A — OSS** | Upstream PR governance, deep-scan lifecycle & `26`-PR + `1`-Hold rollup (`PLAYBOOK_1D`) | **A / B** | Phases 0–7, `GOV-01..11`, `audit_engine.py --platform pr`. |
| **Tier 2B — Botanical & 3D** | Empirical botanical database `NULL` preservation, allometry & procedural 4D PBR baking | **Tier A** | Zero fake imputation, pantropical allometry, seam-free 4D Clifford Torus PBR. |
| **Tier 2C — Quant & MOO** | Walk-forward validation, dual-endpoint execution parity, MOO orthogonality & clean daemon sunset | **Tier A** | `60/20/20` WF, `OPT-MOO-01(b)/(c)`, per-symbol dual-cancel flatten, anti-respawn teardown. |
| **Tier 2D & 3A–3C** | [`iscvlab/environmental-simulation`](https://github.com/iscvlab/environmental-simulation) shared 3D/BVH core → **3A (`Wind LBM`)**, **3B (`Acoustics`)**, **3C (`Solar/SVF`)** | **Tier A** | Pull-stream SoA `D3Q19` LBM, `ISO 9613-2` acoustics, `CIE 171:2006` solar/SVF, Thermal/IPC. |
| **Tier 2E — `CanopyGIS` CV** | [`iscvlab/CanopyGIS`](https://github.com/iscvlab/CanopyGIS) (`v1.8.2 LIVE` @ `43ea7a4`, `main @ c43c798`) × [`weecology/MillionTrees#184`](https://github.com/weecology/MillionTrees/pull/184) (`MERGED` `61e3e06`) | **Tier A** | `5,815` tile evals / `458,851` crowns, `Overlap=0`, `Euler=1`, `4.27 GiB` VRAM, OOD `F1 0.744`. |
| **Tier 2F — `XSieve` & SWE** | [`iscvlab/xsieve`](https://github.com/iscvlab/xsieve) (`v3.1.0 LIVE`, PyPI `xsieve-mcp==3.1.0` + `xlaya-mcp==3.1.0` shim, MCP Registry `io.github.iscvlab/xsieve@3.1.0`, **`104/104` pytest**) | **Tier A** | `A1+MC` (`78.81%`), LORO (`83.46%`), `9`-lang, `30%` Docker (`76%` apply), DOI `25888194`. |
| **Tier 2G — Parametric CAD** | Watertight terrain mesh grids, civil corridor leveling, CAD/GIS hatches & local SemVer | **Tier A** | FP64 coordinates, USGS/ISO hatch standards, metadata-complete cache hashing, `GOV-08`. |

---

## 2. Tier 1 `L2` Shard Dispatch & `36`-Pattern Quick-Trigger Index

### 2.1 `L2` Domain Shard Dispatch (`/xbrief` Pass B & `/xsieve --profile nano`)

| `L2` Shard | Roster | Trigger Domains |
| :--- | :---: | :--- |
| **[`1A` — `PLAYBOOK_1A_ALGORITHMS_VECTOR_GPU_CONCURRENCY.md`](playbooks/PLAYBOOK_1A_ALGORITHMS_VECTOR_GPU_CONCURRENCY.md)** | `15` / `12` fam | Vector, GPU SoA/BVH, CSR/sweep-line, mem, num, conc, cache, tri-OS/SLURM, Bandit/Qt6, I/O, `OPT-MOO-01`, `PAT-OPS-01` |
| **[`1B` — `PLAYBOOK_1B_SPATIAL_VISION_OCR_AGENTS.md`](playbooks/PLAYBOOK_1B_SPATIAL_VISION_OCR_AGENTS.md)** | `8` / `5` fam | GIS nodata/CRS/MAUP, `SAM 3`/CV/Gen-RGB, PyMuPDF/OCR, SQL `NULL`, SWE/ADK, prose/JSONL, 2-Tier SLM→LLM |
| **[`1C` — `PLAYBOOK_1C_CAD_MCP_WEB_IOT_QUANT.md`](playbooks/PLAYBOOK_1C_CAD_MCP_WEB_IOT_QUANT.md)** | `8` / `5` fam | AutoCAD/Rhino/GH/Civil/Substratum, 4D PBR, CAD/GIS/COM/Adobe/Antigravity MCP, `BLE`, Quant |
| **[`1D` — `PLAYBOOK_1D_FALSIFICATION_GOVERNANCE_OSS_ROLLUP.md`](playbooks/PLAYBOOK_1D_FALSIFICATION_GOVERNANCE_OSS_ROLLUP.md)** | `1` PAT / `36` FALS / `11` GOV / `26+1` | Falsification (`FALS-01..36`: Gate/C2PA, `/xrelay v2`, FP8 KV & staging/GIS), org/JOSS/pack/`7-Lens` (`GOV-01..11`), `PAT-PACK-01`, OSS |
| **[`1E` — `PLAYBOOK_1E_VISUAL_PRESENTATION_FIGMA_UI.md`](playbooks/PLAYBOOK_1E_VISUAL_PRESENTATION_FIGMA_UI.md)** | `4` / `4` fam | Figma Clean-Room/Slides/Gate (`FALS-32/33`), Default Track B `FL-01..11` (Projector Contrast + PPTX COM/PDF Parity), `F1–F6`/MAUP, Web |

### 2.2 Compact Quick-Trigger Directory (`36 PAT-*/OPT-*` across `27` Families)

| ID | Shard | Primary AST / Grep Trigger | Verified Fix & Core Receipt |
| :--- | :---: | :--- | :--- |
| `PAT-VEC-01` | `1A` | `np.vectorize()`, `.apply(axis=1)`, scalar `shapely.box()` | Broadcast ufuncs & `shapely.box`/`bounds` (`DeepForest#1449` `421.3×`, `CLIMADA#1350` `69.9×`) |
| `PAT-VEC-02` | `1A` | `x in B_list`, `.loc[id==i]`, `(labels==i)`, 4D masks | `set`, `.to_dict()`, `find_objects`/`np.bincount` (`physrisk#651` `1,669.6×`, `geoai#960` `385.5×`) |
| `PAT-VEC-03` | `1A` | Loop-invariant `sum()`, R-tree `GetFeature`, `exp` pre-`argmax` | Hoist invariants & `O(M)` prepared index (`uwg#292` `1,735.6×`, `invest#2829` `23.1×`) |
| `PAT-GPU-01` | `1A` | AoS `f[c*19+q]`, `FP64` BVH, `RH/100`, `std(correction=1)` | SoA `f[q*N+c]`, `FP32` `FlatBvh`, `std(correction=0)`, `hybrid` (`tile_k=64`), binary `MiB`/`GiB` |
| `PAT-GRAPH-01` | `1A` | `nx.Graph()` SSSP, undirected ASA, 3D NumPy isovist, `cleaner.rs` `N²` | `CSR` + `2N` `(seg, dir)`, sweep-line `O(M log M)` (`2.54×–4.63×`), grid hash (`N≈5k`), flat CSR (`sse v1.2.2`, `R²=1.00000000`) |
| `PAT-GRAPH-02` | `1A` | `float32` `segment_lengths` before `acos(dot)` | Normalize & compute `math.acos` in `float64` (`sse` err `1.20e-4 → 9.34e-7`) |
| `PAT-MEM-01` | `1A` | CSR slice loops, `csr_mat.nonzero()` dropping `0.0`, `len!=n_exp` | 1D `len==n_exp` `ValueError` + `(imp_mat @ reg_ind).toarray()` (`CLIMADA#1358` `11.7×–61.7×`) |
| `PAT-NUM-01` | `1A` | `searchsorted - 1`, `uint8>254`, float `calcHist`, `/ np.float64(0)` | `np.maximum(0, r-1)`, `uint16`, `uint8`-only `calcHist`+`np.percentile`, `float()` (`osmnx#1412`, `CLIMADA#1349`) |
| `PAT-CONC-01` | `1A` | Caller array mutate, un-cleared step lists, `[0]` zone hardcode | `np.minimum()`, `.clear()` step buffers, `[zone_idx]` (`uwg#292` `68/68`, `physrisk#651`) |
| `PAT-CACHE-01` | `1A` | `cache.clear()`, 3-pt array key, per-box `from_crs()`, warm bench cache | FIFO `pop`, full-array `blake2b(16)`, `@lru_cache(64)` (`189×`), `--cold-cpu-timing` + exit flush (`samgeo#569`, `CanopyGIS v1.8.2`) |
| `PAT-PARITY-01` | `1A` | `PYTHON*`, `#[cfg(unix)]`, `CRLF→LF`, Win `num_workers>0`, SLURM `--viz-dir` | Strip `PYTHON*`, `#[cfg(unix)]`, `b'\r\n'`, `num_workers=0`, `-u`+`ForEach\|Tee`, `--viz-n-per-source 2`, `LeelawUI` |
| `PAT-SEC-01` | `1A` | `B112`/`B310`, `.bandit` in ZIP, unscoped `QgsWkbTypes.*` | `_validate_http_url`, log errors, scoped Qt6/QGIS4 enums (`sse v1.2.2`, `qgis-axonometric-transformer`) |
| `PAT-IO-01` | `1A` | Unbuffered `writeln!()`/`write!()`, `serde_json::Value` DOM `to_string_pretty` | `BufWriter::with_capacity(1<<20)` + streaming JSON preserving `G-08` (`CSV <9.5s`, `GeoJSON <550 MB`) |
| `OPT-MOO-01` | `1A` | Scalarized MOO, `-Calmar` (`(b)`), single-topology (`(c)`), uneven mode weights, single-axis cliff | Orthogonal `-CAGR %`, topology registry, Null-Pool+knee, coupled `3×3` plateau+equal weights (`xsieve v3.1.0` `104/104`) |
| `PAT-OPS-01` | `1A` | Kill PID pre-task disable, bare `os.replace`, `0`-B `.lock`, `pythonw` stdout, dangling junction | XML backup+unregister pre-kill+`>65s` gate, `_replace_atomic_retry`, `pid` lock, junction check (`1A`) |
| `PAT-GIS-01` | `1B` | `~(nodata(A) & nodata(B))`, GDAL 3 swap, `round(lon/0.1)`, parcel MAUP, DEM sans `D8` flow | `~(A\|B)`, `TRADITIONAL_GIS_ORDER`, `math.floor`, `useNoData=1`, natural-unit MAUP+`D8` thalweg check (`hydromt#1566`) |
| `PAT-CV-01` | `1B` | `brightness<40`/`ExG>8`, `bs>1` BF16 drift, pre-carve remap, circular prompts | Planar Euler-1 `CanopyGIS v1.8.2` (`#184` `MERGED` `61e3e06`, `5,815t`, `Overlap=0`, `4.27 GiB`), CPU-offload hooks, clean public lineage |
| `PAT-CV-02` | `1B` | `generateContent` JPEG RGB-seg, `max_working_side=512`, `Aligned` vs `Metric δ₁`, `seed` `400`, `~coverage` | `v1beta` PNG + `max_working_side=None`, exact `d(w±Δw)`, `edit_ROI&~fg`, offline cache, ToS no-distill (`arXiv:2604.20329`) |
| `PAT-OCR-01` | `1B` | `<1800px` upscale, PUA/Sara-Am, bare `fitz`, `vLLM` unscaled FP8 KV | `xocr v3.0.1 LIVE` (`--backend apache` `0 fitz`, `0.775×`, `AGPL/Comm`, `31/31`, `vLLM BF16 +51.13 pts`) |
| `PAT-DATA-01` | `1B` | `!= 'Proprietary'`, `or 10.0`, temperate fallback in tropics, uncached `<f>` | Preserve `NULL`, pantropical allometry (`\|lat\|<23.5°`), `<f>↔<v>` + cycle guard + `CF0+NPV` (`WestFall_Allometries`) |
| `PAT-AGENT-01` | `1B` | `cap=1×8` depth loss, `lineterm=""` CRLF, bare-tar `refs/`, `RECORD` clash | `XSieve v3.1.0` (`104/104`, `A1+MC`, LORO, Depth `[3,2,1,1,1]`, transactional `S/R`, dual-wheel shim) |
| `PAT-AGENT-02` | `1B` | Self-reviewed RFC, `splitlines()`, `BudgetExceeded`, `INLINE_DOLLAR_RE`, `.obsidian/*.json` | Paraphrase, iter JSONL, `/xrelay v2`+`/codex` (`-m`/`--effort`, `reuse_r1_codex_pass`), `--stage-map`, `OBS-07` |
| `PAT-AGENT-03` | `1B` | Hourly LLM cron poll, ring-buf acks, silent `meta["error"]`, binary SL bool | 2-Tier SLM→LLM zero-token sleep, 4-field stat waiter, explicit `error` logs, `{T,F,None}` arbitration (`1B`) |
| `PAT-CAD-01` | `1C` | `Brep`/`RTree`, `UserDictionary.Set` in `Parallel.For`, `File3dm` overwrite, `NamedViews.Delete+Add`, `ExplodeGeometry()` | FP64, main-thread UD, `_-SaveAs _SavePlugInData=_Yes`, `NamedViews.Add(name,vp.Id)`, `CreateBooleanRegions`+OBB, Release-JIT |
| `PAT-CAD-02` | `1C` | Non-conformal TIN zipper holes, `tCursor+2.5e-4f`, `P_a>5 kPa`, untrusted IPC `new T[len]` | Watertight MeshGrid + ADA LUT, local-AABB voxel, 3-BVH acoustics, `UTCI` NaN, 2D Oracle→3D Delta (`EnvSim v1.2.3`) |
| `PAT-CAD-03` | `1C` | Visual layers in physics arrays, non-trailing pins, late datum, null 3D skin | Trailing decoupled schema block (`ΔPhysics=0`), hoist cut datum pre-pass, explicit clip masks |
| `PAT-CAD-04` | `1C` | Raw-DEM spots, `abs(nz)`, post-resample corner smooth, raw-DEM overlay, fixed-iter smooth | Pre-IDW+Hermite pads, pre-resample round, post-grading overlay (skip basins), `Δx²` batter smooth + MS saddle + ribbon lift |
| `OPT-PBR-01` | `1C` | `np.round(Y+wy)%h`, `normalScale>1.5`, 2D/3D UV seams | **Blender 5.2 Cycles 4D Clifford Torus** seamless baking (`0.0` seam, conformal `cy ≈ cx`) |
| `PAT-MCP-01` | `1C` | `QgsFillSymbol`, `solve=true`, `\n` COM, `ctrl_id=102`, inline `entrypoints` | `.qml`+`QgsMapCanvas`, `solve=false` (`18.5×`), `Esc` `ctrl_id=102`, `app` tools (`mcp-bridges`, `iscv-chart-studio`) |
| `PAT-FIGMA-01` | `1E` | `createFrame`/tofu, Slides `12px`, `0` `use_figma`, `addCard`, legacy file/axo bank, shrink`<minFs`, `/iso/` regex gate | `fills=[]`, `^S\d\d`, Clean-Room+Default-B `FL-01..11`+re-read+prior fence+`FALS-33` adversarial gate (`allowedAxoSlides`)+`11%` critic |
| `PAT-DECK-01` | `1E` | Prose/Gantt, Track-A cards/`10`-sl cram, `#FFF` on `#FAFAFA`/25% dim, `ExportAsFixedFormat2`/`emph`/`[wght]`/`mp4v` | Track A `3s`/`F1–F5` vs Track B `FL-01..11`+`24px` caption seam, `#F1F5F9` Contrast (`28–32px`), PPTX `0.50pt/px`+`SaveAs(32)`+`exit=emph=0`+`F5` PoC |
| `PAT-GIS-VIZ-01` | `1E` | `addMapLayer` dirty `.qgz`, baked callouts, `M>1.04×` HUD clip | `register=False`, `del tmp_lyr`, `F6` (`≥5.5mm/2.5%`, `M≤1.02×`), native overlays, MAUP discipline |
| `PAT-WEB-01` | `1E` | `MutationObserver`, 8-bit DEM/`?key=`, bare `1fr`, `<88%` fill | Guard DOM, `(dist,time DESC)`, `Uint16`, `HttpOnly`, `minmax(0,1fr)`, `≥88%` QA (`iscv-live-preview`) |
| `PAT-IOT-01` | `1C` | `writeValueWithoutResponse` `0000feb1`, level `0xA1`, `AXP192` | 20-byte `writeValueWithResponse`, rising-edge `0xA0→0xA1`, init `AXP192` + `2200 µF` cap |
| `PAT-QUANT-01` | `1C` | `np.maximum(bar_r,-sl_d)`, `np.any`/`n>=500`, `cancel_all(None)`, `.pop()` `.env` leak, warmup ACI | `60/20/20` WF, causal prefix, per-symbol dual-cancel flatten, explicit `""` key blanking, `N_eval` disclosure |
| `PAT-PACK-01` | `1D` | `-W error::...` PEP 517 miss, missing `package-data`, stale `NOTICE`, `.venv` in `.flake8` | `PYTHONWARNINGS=error`, `[tool.setuptools.package-data]`, `cargo metadata` `NOTICE`, `.venv` exclude (`sse v1.2.2`) |
| `FALS-01..36` | `1D` | Silent `HEAD`, `"0 NULLs"`, `WD∩OOD`, PoW `200`, `GEMINI.md`, rural/HDPE, MOO, Figma, GPL/dual-lic, UDS/Nyquist, C++, pin, shrink, C2PA/PII, `/xrelay`, FP8 KV, staging/GIS | `36` checks incl. `FALS-32..36` (Clean-Room, C2PA/PII, `/xrelay v2`, FP8 KV `-51.13 pts`, staging/rescale/PIL) (`1D`) |
| `GOV-01..11` | `1D` | Missing DCO `-s`, wrong base, bare `#1/#2`, `Sphinx -W`, nested-git, JOSS `<6mo`/AI-disc, forked manifests, unaudited lock | `11` org/SemVer/JOSS/pack/`7-Lens` gates + `26+1` PRs (`14 MERGED` [13 net], `1 OPEN`, `11 Closed`) |
