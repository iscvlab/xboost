# Changelog

## v3.9.0 (`XSieve v3.0.0 LIVE` Atomic Migration: `/xlaya → /xsieve`, `--canonical xsieve` MCP, `LEGACY_GHOST_SKILLS` & `100%` 3-Mirror Parity)

- **Atomic `/xlaya → /xsieve` Ecosystem Migration (`16/16` Skills, Zero Ghost Dirs, `100%` SHA-256 Parity)**:
  - Renamed `skills/xlaya/` → [`skills/xsieve/`](skills/xsieve/SKILL.md) (`name: xsieve`, preserving slash-command aliases `(/xsieve, /xlaya, /laya)` within `≤ 400`-char YAML description budgets and keeping `scripts/laya_triage.py`, `scripts/xlaya_mcp_server.py`, `scripts/doc_drift.py`, `resources/sieve_genomes.json`, and `references/architecture.md` byte-identical across `xsieve/`, `agent-skills/`, and `~/.gemini/config/skills/`).
  - Updated [`scripts/xlaya_mcp_server.py`](skills/xsieve/scripts/xlaya_mcp_server.py) with `--canonical xsieve` so resident MCP servers advertise canonical `xsieve-mcp` / `xsieve_*` tools matching `alwaysAllow` while preserving 100% backward-compatible `xlaya_*` dispatch aliases and default `xlaya-mcp` mode (`xsieve-mcp==3.0.0`, `xlaya-mcp==3.0.0` shim, and Official MCP Registry `io.github.iscvlab/xsieve@3.0.0` LIVE).
  - Added `"xlaya"` to `LEGACY_GHOST_SKILLS` in [`audit_workspace_docs.py`](skills/xsync/scripts/audit_workspace_docs.py) and to `LegacyDirs` / `LEGACY_DIRS` in [`scripts/install.ps1`](scripts/install.ps1) and [`scripts/install.sh`](scripts/install.sh) (`v3.9.0`) so legacy `skills/xlaya/` directories are purged automatically on install and blocked by `/xsync --federated`.
  - Updated cross-skill links (`../xlaya/` → `../xsieve/`) across all `11` sibling `skills/x*/SKILL.md` protocols (`xboost`, `xbrief`, `xcontext`, `xdeep-research`, `xkickoff`, `xlearn`, `xocr` [preserving `--xlaya-bridge` CLI flag], `xplan`, `xpublish`, `xsync`, `xultra`), [`benchmarks/run_xboost_benchmark.py`](benchmarks/run_xboost_benchmark.py), [`NOTICE`](NOTICE), [`llms.txt`](llms.txt), [`README.md`](README.md), and the sanitized Public-Safe playbook mirrors (`docs/COMPOUND_LEARNING_PLAYBOOK.md` & `docs/playbooks/PLAYBOOK_1{A,B,C,D}_*.md`).

## v3.8.0 (`XSync` Read-Only Auditor `v2` & `--stage-map`, `XObsidian` `verify_vault_graph.py`, `XRelay`/`XKickoff` Contracts, `12` CLI/MCP Engines / `33,714` LOC & `174/174` Pytest)

- **Hardened `/xsync` Read-Only Auditor (`audit_workspace_docs.py`, `822 → 3,882` LOC), Slimming Guide & `DECIMAL_LED_INLINE_MATH_RE`**:
  - Expanded [`audit_workspace_docs.py`](skills/xsync/scripts/audit_workspace_docs.py) (`3,882` LOC, strictly read-only) with `DECIMAL_LED_INLINE_MATH_RE` precedence over `INLINE_DOLLAR_RE` currency guards (`$1.2 \times ...$` math masked cleanly without colliding with currency ranges), virtual staged overlay `--stage-map` (repeatable `::` or `@manifest.json` batch manifest plus allowlisted federated-sibling overlays under `--federated`), `--federated-scope {all,skills,docs,primary}` raw byte SHA-256 parity with `auto_doc` `<!-- xsync:sanitized-edition reason="..." -->` opt-out, primary instruction byte budgets (`16 KB` Advisory / `24 KB` Blocking for `AGENTS.md`/`CLAUDE.md`/`GEMINI.md` + `@[label](path)` inlining advisories), Unicode/Thai-safe `--deprecated` / `--deprecated-regex` / `--deprecated-file`, `--must-keep` active-lock survival, `--check-paths`, pre-exclusion `--forbid-link-regex`, and opt-in `--run-repo-audit`.
  - Added [`skills/xsync/references/doc_slimming_and_sanitization.md`](skills/xsync/references/doc_slimming_and_sanitization.md) and upgraded [`/xsync`](skills/xsync/SKILL.md) + [`skills/xsync/scripts/README.md`](skills/xsync/scripts/README.md) with `Level 2` `ACTIVE_LOCKS*.md` conflict arbitration, Positive-Only replacement, `[FROZEN]` conflict reporting, and transactional 3-gate `/xsync /xobsidian` dual verification.
- **Deterministic `/xobsidian` Graph Verifier (`verify_vault_graph.py`, `1,753` LOC — 12th CLI Engine) & `OBS-07`**:
  - Added stdlib-only [`skills/xobsidian/scripts/verify_vault_graph.py`](skills/xobsidian/scripts/verify_vault_graph.py) (`1,753` LOC, zero runtime `assert` statements) featuring hardened 2-tier vault resolution, CommonMark/table-pipe-safe wikilink extraction, NFC canonical identity & case-collision detection, directed 2-Hop BFS reachability, hidden-dot flat-root checks, BOM-safe YAML frontmatter validation, `--hub-counts`, and read-only `--stage-map` / `@manifest.json` virtual overlay pre-verification.
  - Upgraded [`/xobsidian`](skills/xobsidian/SKILL.md) with **`OBS-07`** full `.obsidian/` prefix exclusion (`rel.startswith(".obsidian/")`) for read-only vault hashes, durable knowledge boundary refinement, and `updated:` freshness rules.
- **`/xrelay`, `/xkickoff` & `/xbrief` Hardening + Executable Contract Test Suite (`174/174` Pytest)**:
  - Upgraded [`/xrelay`](skills/xrelay/SKILL.md) and [`references/contracts_and_templates.md`](skills/xrelay/references/contracts_and_templates.md) with explicit `_codex_cmd` flags (`-m`/`--effort`/`-f`/`--timeout` + Turn-1 prompt file), `reuse_r1_codex_pass` R2+ call-cap control, `cache_read_tokens` sizing guidance for `with_budget`, `hash_format` Stage 0 pin metadata, `difflib.unified_diff(..., lineterm="")` patch hygiene, Stage 3A `≤ 2–3` round cap + Delta Re-Verify Mode, `2×` complexity/bloat circuit breaker, and scope-locked `P0`/`P1` blocking vs `P2 / Known Boundary` non-blocking rubric.
  - Upgraded [`/xkickoff`](skills/xkickoff/SKILL.md) with `≤ 3`-hop `## Upstream Session & Visual Provenance (Read-Only Pointers)` (`USER_INPUT` `step_index` + `.user_uploaded/` shared Tier-1 seam with `/xrelay`), Anti-Kitchen-Sink Turn-0 selection (forbidding `/xrelay`/`/swarm`/`/run-workflow` on visual layout work), and multi-root/`/xrelay` preflight pin (Codex `-m`/`--effort` + call cap, `--stage-map` topology, post-promotion test command).
  - Upgraded [`/xbrief`](skills/xbrief/SKILL.md) with `Tier 1.5 ACTIVE_LOCKS*.md` authority ranking, `> 46 KB` / `> 800`-line full-file `^#{1,3}` heading grep, header/date supersession comparison, cycle-safe `L2` companion protocol following, `[ARCHIVE]`/`[SUPERSEDED]` vs `[FROZEN]` editability-fence conflict surfacing, and resolved-path `meta.files_scanned > 0` guard for `/xlaya`.
  - Expanded pytest coverage from `91` to **`174/174` passing tests** across [`tests/test_audit_workspace_docs.py`](tests/test_audit_workspace_docs.py) (`75`), [`tests/test_skill_contracts.py`](tests/test_skill_contracts.py) (`68`), [`tests/test_xcontext.py`](tests/test_xcontext.py) (`23`), and [`tests/test_xrelay_xkickoff_contracts.py`](tests/test_xrelay_xkickoff_contracts.py) (`8`); raised bundled CLI/MCP engines to **`12` engines (`33,714` total LOC)**.
- **Sanitized Public-Safe Playbook Mirrors & Dogfood Ratchet (`docs/COMPOUND_LEARNING_PLAYBOOK.md` & `docs/playbooks/PLAYBOOK_1A..1E`)**:
  - Standardized standalone `<!-- xsync:sanitized-edition reason="public-safe-redacted" -->` headers across all `6` public-safe playbook mirrors (`L1` hub + `PLAYBOOK_1A..1E`) and ratcheted verified dogfooding learnings (`DECIMAL_LED_INLINE_MATH_RE` precedence, `--stage-map @manifest.json` + federated-sibling overlay, `OBS-07` `.obsidian/` prefix hash exclusion, explicit Codex CLI flags / `reuse_r1_codex_pass` / `cache_read_tokens` sizing, `lineterm=""` diffs, `hash_format` Stage 0 pins, and multi-root `/xkickoff` preflight pin) while keeping every file `< 35 KB` UTF-8 LF.

## v3.7.0 (`XRelay v2`, `XContext` Vector B+ Safe-WAL, `XLaya v2.5.0 LIVE`, `28,901` CLI/MCP LOC & `15/15` Federation Parity)

- **Two-Stage Warm → Cold-Start Relay (`/xrelay v2`) & Decoupled Context Telemetry (`/xcontext` Vector B+)**:
  - Upgraded [`/xrelay`](skills/xrelay/SKILL.md) with `low|mid|full` structural profiles, `claims.json` (`xrelay.claims.v2`) 3-bucket premortem & fail-closed `run_workflow` Stage 2A/3A templates ([`references/contracts_and_templates.md`](skills/xrelay/references/contracts_and_templates.md)), optional read-only `/codex` cross-model auditing, Gate 2.5 `/teamwork [skip-interview]` handoff, and Stage 3A SHA-256-immutable read-only verification + `Completeness Critic` before Stage 3B serial land-back.
  - Upgraded [`/xcontext`](skills/xcontext/SKILL.md) and [`check_context.py`](skills/xcontext/scripts/check_context.py) (`2,261` LOC, `23/23` pytest) to Decoupled 2-Axis Health (`Cumulative Compaction Drift × Token-First Active Window Pressure`), conditional read-only Safe-WAL `conversations/*.db` URI fusion, Stack-Rewind JSONL deduplication, and cross-agent token telemetry (`--window-tokens`, `--tokens`, `--days N`, `--all-time`).
- **XLaya `v2.5.0 LIVE` (`PyPI` `xlaya-mcp==2.5.0` & Official MCP Registry) & `11` Bundled CLI/MCP Engines (`28,901` Total LOC)**:
  - Synchronized `laya_triage.py` (`skills/xlaya/scripts/laya_triage.py`, `8,507` LOC), `xlaya_mcp_server.py` (`skills/xlaya/scripts/xlaya_mcp_server.py`, `1,411` LOC), `doc_drift.py` (`skills/xlaya/scripts/doc_drift.py`, `429` LOC, zero-model Tier 0 doc-vs-code drift & spec-readiness auditor), and `skills/xlaya/SKILL.md` (later renamed to [`skills/xsieve/SKILL.md`](skills/xsieve/SKILL.md) in `v3.9.0`) at 4-way SHA-256 parity with standalone [`iscvlab/xlaya`](https://github.com/iscvlab/xlaya) [`v2.5.0 LIVE`](https://github.com/iscvlab/xlaya/releases/tag/v2.5.0) (`43/43` pytest): Windows commit-charge OOM headroom guard, lazy `get_status(probe_hardware=False)`, supervised exit-`75` commit recycler, stoppable parent-PID orphan watchdog, and `NEW-05` `main()`-scoped bytecode hygiene.
- **QGIS 4 Release Guardrails (`/xpublish`), Dormant-Aware Federation (`/xsync`) & Installer Hygiene**:
  - Updated [`audit_engine.py`](skills/xpublish/scripts/audit_engine.py) (`4,020` LOC), [`check_qt6.py`](skills/xpublish/scripts/check_qt6.py) (`820` LOC), [`package_qgis.py`](skills/xpublish/scripts/package_qgis.py) (`726` LOC), and [`qgis_release_protocol.md`](skills/xpublish/references/qgis_release_protocol.md) for QGIS 4 `qgisMaximumVersion>=4.0` gating, deprecated `supportsQt6` warnings, orphan `160000` gitlink detection, and expanded model-leak regexes.
  - Updated [`audit_workspace_docs.py`](skills/xsync/scripts/audit_workspace_docs.py) (`822` LOC) to resolve `skills_dormant/` SHA-256 mirrors cleanly without requiring `skills.json["exclude"]`, backed by [`tests/test_audit_workspace_docs.py`](tests/test_audit_workspace_docs.py) (**`91/91` pytest**).
  - Hardened [`scripts/install.ps1`](scripts/install.ps1) (LF normalized) and [`scripts/install.sh`](scripts/install.sh) with `INSTALLED_REALPATHS` deduplication, independent boolean flags, conditional `.codex` exclusion across explicit and auto-discovery paths, and `skills_dormant/<skill>` preservation; converged all `15/15` shared `/x*` skills to `100%` SHA-256 parity and synced `5` public-safe `L2` shards (`PLAYBOOK_1A..1E`, `36 PAT-*/OPT-*`, `34 FALS-01..34`, `11 GOV-01..11`).

## v3.6.0 (Public-Safe Sharded Playbooks `L1+L2`, `OPT-MOO-01`, `23,368` CLI/MCP LOC & `XLaya v2.4.0`)

- **Public-Safe Sharded Compound Learning Architecture (`L1` Router Hub + `4` `L2` Domain Shards `< 35 KB` LF) & `OPT-MOO-01`**:
  - Refactored `docs/COMPOUND_LEARNING_PLAYBOOK.md` (`12,185 B` LF, `102` lines, Public-Safe Edition) into an `L1` Router Hub dispatching cleanly into **`4` `L2` domain shards** under `docs/playbooks/` (`PLAYBOOK_1A_ALGORITHMS_VECTOR_GPU_CONCURRENCY.md` `14,738 B`, `PLAYBOOK_1B_SPATIAL_VISION_OCR_AGENTS.md` `8,405 B`, `PLAYBOOK_1C_CAD_MCP_WEB_IOT_QUANT.md` `16,189 B`, `PLAYBOOK_1D_FALSIFICATION_GOVERNANCE_OSS_ROLLUP.md` `17,225 B`), codifying **`28 PAT-*/OPT-*`** across `21` prefix families incl. **`OPT-MOO-01` / `OPT-MOO-01(b)`**, **`20 FALS-01..20`**, **`8 GOV-01..08`**, and **`26` Upstream PRs + `1` Hold (`12 MERGED` [11 net active], `5 OPEN`, `1 Hold`, `9 Closed`)**.
- **Tier B Global Skill Upgrades (`/xbrief`, `/xlearn`, `/xsync` + `audit_workspace_docs.py`, `/xpublish` + `audit_engine.py`, & `/xultra` Relation-Set Sync)**:
  - Upgraded [`/xbrief`](skills/xbrief/SKILL.md) with conditioned `L1 → Selective L2` shard routing (preserving the `8`-file Pass-B window cap with zero ceremony on single-file or `0`-playbook repos).
  - Upgraded [`/xlearn`](skills/xlearn/SKILL.md) to elastic `Single File < 35 KB → L1 Hub + L2 Shards < 35 KB LF` with cross-shard `/xlaya` deduplication, Gate 5 pointer-over-paste enforcement, and purged Bucket-3 snapshot counts across `/xlearn` and [`/xultra`](skills/xultra/SKILL.md).
  - Upgraded [`/xsync`](skills/xsync/SKILL.md) and [`audit_workspace_docs.py`](skills/xsync/scripts/audit_workspace_docs.py) (`702` LOC) + [`audit_engine.py`](skills/xpublish/scripts/audit_engine.py) (`1,972` LOC across **`23,368` total CLI/MCP LOC** over `10` engines) with bidirectional `L1+L2` mirror parity, `skills_dormant`-aware primary-host discovery, `R_pub/<base>..HEAD` public-push ancestry gating, and diff-scoped PR hygiene checks.
- **`/xlaya v2.4.0` Wave 1 Core + Wave 2 Wallacei `v2.7` OOF MOO & `/xocr v2.4.0` Engine Sync (`23,368` Total LOC)**:
  - Synchronized `laya_triage.py` (`skills/xlaya/scripts/laya_triage.py`, `7,948` LOC), `xlaya_mcp_server.py` (`skills/xlaya/scripts/xlaya_mcp_server.py`, `1,123` LOC, `6` tools, AST-checked hot-reload), `resources/sieve_genomes.json` (`skills/xlaya/resources/sieve_genomes.json`, `6,237 B` LF: `8.50–10.41 MB` `--profile nano`, `65.12%` `E4B R@3` / `79.07%` `31B R@8` blind `Kaggle 129 R1`, `78.72%` `SWE-bench_Verified` `R@8`, `81.37%` Val / `71.69%` MCQ `When2Call`, **`35/35` pytest**; remote [`v2.3.1 LIVE`](https://github.com/iscvlab/xlaya/releases/tag/v2.3.1)), [`ocr_runner.py`](skills/xocr/scripts/ocr_runner.py) (`7,454` LOC, `v2.4.0`), and [`xmouse_cli.py`](skills/xmouse/scripts/xmouse_cli.py) (`2,011` LOC).

## v3.5.0

- **Suite Rename to `XBoost` (`iscvlab/xboost`) & Expansion to `15 Composable /x* Skills` + `9 Deterministic CLI Engines` (`7,652` Total LOC)**:
  - **Canonical `XBoost` (`iscvlab/xboost`) Identity**: Unified the suite name and repository slug to **`XBoost` (`iscvlab/xboost`)** so the brand name aligns 1:1 with the `/x*` slash-command prefix (`xboost`, `xbrief`, `xcontext`, `xcreate-skill`, `xdeep-research`, `xkickoff`, `xlaya`, `xlearn`, `xmouse`, `xobsidian`, `xocr`, `xplan`, `xpublish`, `xsync`, `xultra`).
  - **Dedicated `/xlearn` Compound Learning & 5-Gate Universal Law Ratchet (`skills/xlearn/SKILL.md`)**: Carved `Mode C` (`Post-Session Skill Evolution & Universal Law Ratchet`) out of [`/xcreate-skill`](skills/xcreate-skill/SKILL.md) into a dedicated Stage 4 skill [**`/xlearn`**](skills/xlearn/SKILL.md) (`/xlearn`, `/learn`). Separates greenfield skill scaffolding (`/xcreate-skill` Modes A & B) from post-session compound learning (`/xlearn`), routing **Tier A** verified `PAT-*` / `GOV-*` / `FALS-*` entries autonomously across the **3-Tier Playbook Cascade** with built-in automatic [`/xsync`](skills/xsync/SKILL.md) (`--federated`) closure, while enforcing the **Tier B** 5-Gate Universal Law Falsification Sieve (`3-Domain Translation Proof Table` + `9-Point Mathematical Boundary Table`) + Wave 2A Blind Counter-Domain Critic and Report-First Human-Consent Gate before editing any global `SKILL.md` or [`UL-01..UL-08`](skills/xboost/references/deep_audit_protocol.md).
  - **Dedicated `/xmouse` Non-Intrusive Ghost Mouse & Multi-Agent Visual Cursor HUD (`skills/xmouse/SKILL.md` + `scripts/xmouse_cli.py` `1,891` LOC)**: Added [**`/xmouse`**](skills/xmouse/SKILL.md) and its bundled zero-dependency Python CLI & FastMCP sidecar [`skills/xmouse/scripts/xmouse_cli.py`](skills/xmouse/scripts/xmouse_cli.py) (`1,891` LOC), delivering background Win32 `PostMessageW` Ghost Click/Type/Scroll (`0 px` physical cursor hijack), `SendInput` instant save/restore fallback, Windows UI Automation (UIA) COM tree inspection, Set-of-Mark (SoM) vision grid annotation, and a `60 FPS` Click-Through Multi-Agent Visual Cursor HUD (`WS_EX_LAYERED | WS_EX_TRANSPARENT`).
- **3-Tier Compound Learning Playbook Cascade (`4` Synchronized Playbooks `< 35 KB` Each)**:
  - Restructured [`docs/COMPOUND_LEARNING_PLAYBOOK.md`](docs/COMPOUND_LEARNING_PLAYBOOK.md) (`34,954` bytes, `< 35 KB` single-pass `read_file` budget) into **19 Cross-Domain Engineering Defect & Bottleneck Archetypes (`PAT-*` across `16` families)**, **7 Institutional CI Governance Fingerprints (`GOV-01..07`)**, and **11 Universal Falsification & Mirage Guardrails (`FALS-01..11`)**, linked via a **3-Tier Bridge Cascade** to 3 specialized Tier 2 domain playbooks:
    - **Tier 2A (`GitHub PR & OSS Protocol`)**: Upstream PR lifecycle, review-bot convergence, and `22`-contribution ledger (`5 MERGED`, `9 OPEN PRs`, `4 OPEN Issues`, `4 Staged/Withdrawn`).
    - **Tier 2B (`Plant Allometry & 3D Botanical Modeling Protocol`)**: `PAT-PLANT-01..07` allometric scaling, pipe-model area conservation, and dual-visual parity gates (`FALS-PLANT-01..05`).
    - **Tier 2C (`Quant Trading & Evolution Ratchet Protocol`)**: `PAT-QUANT-01..12` execution realism, regime hysteresis, and evolutionary ratchet falsification gates (`FALS-QUANT-01..06`).
- **9 Deterministic CLI Engine Hardening Fixes (`7,652` Total LOC across `9` Engines, `100.0%` Red-Team Recall in `6.79 ms`)**:
  - **[`audit_engine.py`](skills/xpublish/scripts/audit_engine.py) (`1,069` LOC) & [`package_qgis.py`](skills/xpublish/scripts/package_qgis.py) (`567` LOC)**: Added `(?<![a-zA-Z]:)` negative lookbehind on macOS `/Users/` path regexes to prevent duplicate dual-matches on Windows `C:/Users/...`, upgraded secret scanning to `pat.finditer()` so multi-token lines report every match when placeholder tokens co-occur, disabled `%` interpolation via `ConfigParser(interpolation=None)`, added multi-skill suite root recursion `(target / "skills").glob("*/SKILL.md")`, and anchored `EXCLUDE_PATTERNS` (`^...$`).
  - **[`check_qt6.py`](skills/xpublish/scripts/check_qt6.py) (`499` LOC)**: Anchored `DEFAULT_IGNORES` with `^...$` so `build_vector_layer.py` / `dist_matrix.py` are never skipped, and added `QDialog.DialogCode`, `QDialogButtonBox.StandardButton` / `ButtonRole`, and `QAbstractItemView` to `KNOWN_QT_SCOPED_ENUMS`.
  - **`laya_triage.py`** (`skills/xlaya/scripts/laya_triage.py`, `649` LOC): Fixed `should_split` chunk boundary calculation, implemented continuation sub-chunking with repeated leading Markdown table headers (`| <col1> | ... (cont.)`) so wide Playbook tables suffer `0` character truncation (`845` chunks across `27` specs in `17.71 ms`), fixed `fallback_evaluate` contradiction polarity, and raised `--max-chunks` default to `2048`.
  - **[`audit_workspace_docs.py`](skills/xsync/scripts/audit_workspace_docs.py) (`480` LOC)**: Added `"learnx"` and `"mousex"` to `LEGACY_GHOST_SKILLS`, separated repo-local `skills/` directories from host agent skill roots (`~/.gemini/config/skills`, `~/.agents/skills`, etc.), skipped `_audit*` / `scratch` / nested `.git` clones, and auto-discovered all 4 Compound Learning Playbooks in `--federated` mode.
  - **[`check_context.py`](skills/xcontext/scripts/check_context.py) (`651` LOC), [`verify_evidence.py`](skills/xdeep-research/scripts/verify_evidence.py) (`256` LOC) & [`ocr_runner.py`](skills/xocr/scripts/ocr_runner.py) (`1,490` LOC)**: Added `sys.dont_write_bytecode = True` and `.system_generated/logs` UUID unwrapping in `check_context.py`; added malformed `--year-range` blocking error and double-backtick strip in `verify_evidence.py`; added graceful `ValueError` handling in `parse_page_selection` and URL scheme validation in `ocr_runner.py`.
- **22 Empirical Upstream Open-Source Contributions (`5 MERGED`, `9 OPEN PRs`, `4.0×` – `1,735.6×` Verified Speedups)**:
  - **5 Merged Upstream PRs**: [`scb-10x/typhoon-ocr #15`](https://github.com/scb-10x/typhoon-ocr/pull/15) (`MERGED`), [`xerj-org/xerj #2925`](https://github.com/xerj-org/xerj/pull/2925) (`MERGED`), [`martibosch/pylandstats #77`](https://github.com/martibosch/pylandstats/pull/77) (`4.0×` speedup, `MERGED`), [`ladybug-tools/uwg #292`](https://github.com/ladybug-tools/uwg/pull/292) (`1,735.6×` speedup, `MERGED`), and [`opengeos/geoai #960`](https://github.com/opengeos/geoai/pull/960) (`MERGED` as `0b13f11`).
  - **New & Expanded Live PRs (`v3.5.0`)**: [`Weecology/DeepForest #1449`](https://github.com/Weecology/DeepForest/pull/1449) (`74.4×` – `421.3×` vectorized `shapely.box` & `STRtree` speedups, closes `#1447`), [`gboeing/osmnx #1412`](https://github.com/gboeing/osmnx/pull/1412) (`40.2×` speedup & zero-length self-loop guard in `stats.circuity_avg`, closes `#1410`), and [`mufeedvh/code2prompt #348`](https://github.com/mufeedvh/code2prompt/pull/348) (`9/9` `cargo test` PASS).

### Install

See [README.md](README.md). Tag: `v3.5.0`.
```bash
git clone --branch v3.5.0 https://github.com/iscvlab/xboost.git
```

## v3.4.0

- **Cross-Workspace Compound Learning Playbook ([`docs/COMPOUND_LEARNING_PLAYBOOK.md`](docs/COMPOUND_LEARNING_PLAYBOOK.md)) & Two-Tier Autonomy Architecture (`Tier A` Auto-Ratchet vs. `Tier B` Human-Consent Gate)**:
  - **Public Compound Learning Playbook ([`docs/COMPOUND_LEARNING_PLAYBOOK.md`](docs/COMPOUND_LEARNING_PLAYBOOK.md))**: Codified **17 Reusable Engineering Defect & Bottleneck Archetypes** (`PAT-VEC-01..03`, `PAT-SPARSE-01`, `PAT-GRAPH-01`, `PAT-STATE-01..02`, `PAT-NUM-01`, `PAT-GIS-01..02`, `PAT-3D-01`, `PAT-CAD-01`, `PAT-MCP-01`, `PAT-OCR-01`, `PAT-WEB-01`, `PAT-QUANT-01`, `PAT-IOT-01`, `PAT-ENV-01`, `PAT-GIT-01`), **7 Institutional CI Governance Fingerprints (`GOV-01..07`)**, and **4 False-Positive Mirage Guardrails (`FALS-01..04`)**, illustrated with a monochrome academic engineering workflow diagram.
  - **Two-Tier Autonomy Boundary**: Separated **Tier A (`Autonomous Pattern & Doc Ratchet` across [`docs/COMPOUND_LEARNING_PLAYBOOK.md`](docs/COMPOUND_LEARNING_PLAYBOOK.md), repository docs, and opt-in [`/xobsidian`](skills/xobsidian/SKILL.md) notes)** from **Tier B (`Report-First Human-Consent Gate` for global `SKILL.md` files, [`UL-01..UL-08`](skills/xboost/references/deep_audit_protocol.md), bundled `scripts/*.py`, and public upstream PR submissions)**.
- **`S1–S4` Skill Protocol & CLI Upgrades ([`/xbrief`](skills/xbrief/SKILL.md), [`/xsync`](skills/xsync/SKILL.md), [`/xdeep-research`](skills/xdeep-research/SKILL.md), [`/xcreate-skill`](skills/xcreate-skill/SKILL.md), [`/xpublish`](skills/xpublish/SKILL.md) — `5,458` Total CLI LOC)**:
  - **`S1` ([`/xbrief`](skills/xbrief/SKILL.md) + [`/xsync`](skills/xsync/SKILL.md) Bounded Up-Tree Playbook Discovery & Tier A Auto-Ratchet, [`audit_workspace_docs.py`](skills/xsync/scripts/audit_workspace_docs.py) `462` LOC)**: Upgraded `/xbrief` to walk up to `2` ancestor levels under a safe stop-list to load `COMPOUND_LEARNING_PLAYBOOK.md` in Stage 1, and upgraded `/xsync` (`--federated`) + `audit_workspace_docs.py` (`454 → 462` LOC; `5,450 → 5,458` total CLI LOC across `8` engines) to autonomously ratchet verified `PAT-*` / `GOV-*` / `FALS-*` entries in Stage 4.
  - **`S2` ([`/xdeep-research`](skills/xdeep-research/SKILL.md) Wave 1 Live `HEAD` Verification, Enclosing-Scope AST Check & Unlinked-PR Collision Gate)**: Embedded `FALS-01` (Silent `HEAD` Fix check), `FALS-02` (upward `def`/`class` enclosing-method check), `FALS-03` (unlinked open PR scan), `FALS-04` (intersection `|` vs union `&` nodata semantics), and `GOV-01..07` into `/xdeep-research`.
  - **`S3` ([`/xcreate-skill`](skills/xcreate-skill/SKILL.md) Mode C Tier B Human-Consent Gate)**: Locked the Report-First Human-Consent boundary requiring the 5-Gate Universal Law Falsification Sieve + Wave 2A Blind Counter-Domain Critic before editing any global skill.
  - **`S4` ([`/xpublish`](skills/xpublish/SKILL.md) `--platform pr` Mixed `CRLF` / `LF` Upstream Line-Ending Parity Guard — `PAT-GIT-01`)**: Upgraded `/xpublish` and [`references/github_readme_protocol.md`](skills/xpublish/references/github_readme_protocol.md) to verify `b'\r\n' in git show origin/<base>:<file>` before committing upstream PRs, preventing accidental whole-file line-ending diffs.
- **18 Empirical Upstream Open-Source Contributions (`Batch 0` + `Group A` + `Group B`, `4.0×` – `1,735.6×` Verified Speedups)**:
  - **Batch 0 ([`xerj-org/xerj` `#2922–#2927`](https://github.com/xerj-org/xerj/pulls?q=is%3Apr+author%3Anapattan) & [`scb-10x/typhoon-ocr` `#15`](https://github.com/scb-10x/typhoon-ocr/pull/15))**: `2 MERGED` PRs (`typhoon-ocr#15`, `xerj#2925`) + open PRs/benchmarks (`-35.9%` vision token bloat, `1,912/1,954` Windows MSVC tests passing, `25/25` Thai PDF PUA tests passing).
  - **Group A — Geospatial & Vision (`5` Contributions)**: [`opengeos/geoai #960`](https://github.com/opengeos/geoai/pull/960) (CodeRabbit `APPROVED`), [`opengeos/segment-geospatial #569`](https://github.com/opengeos/segment-geospatial/pull/569) (CodeRabbit `APPROVED`), [`martibosch/pylandstats #77`](https://github.com/martibosch/pylandstats/pull/77) (`4.0×` vectorized `np.bincount` patch centroids), [`Weecology/DeepForest #1440`](https://github.com/Weecology/DeepForest/issues/1440), and [`gboeing/osmnx #1405`](https://github.com/gboeing/osmnx/issues/1405).
  - **Group B — Climate Risk, ESG & Urban Physics (`6` Contributions across `5` Ecosystems)**: [`os-climate/physrisk #651`](https://github.com/os-climate/physrisk/pull/651) (`32.5×` & `1,669.6×` speedups), [`ladybug-tools/uwg #292`](https://github.com/ladybug-tools/uwg/pull/292) (`1,735.6×` deep-soil speedup + `Fixes #291`), [`Deltares/hydromt #1566`](https://github.com/Deltares/hydromt/pull/1566) (`27.5×` `shapely.box` speedup + `Fixes #1563`), [`CLIMADA-project/climada_python #1349`](https://github.com/CLIMADA-project/climada_python/pull/1349) & [`#1350`](https://github.com/CLIMADA-project/climada_python/pull/1350) (`69.9×` & `11.7×` speedups + `Fixes #1331`), and [`natcap/invest #2813`](https://github.com/natcap/invest/issues/2813) & [`#2829`](https://github.com/natcap/invest/pull/2829) (`23.1×` UCM & `18.1×` UFRM speedups).

### Install

See [README.md](README.md). Tag: `v3.4.0`.
```bash
git clone --branch v3.4.0 https://github.com/iscvlab/xboost.git
```

## v3.3.0

- **Unified `/xpublish` Consolidation (`14 → 13 Composable Skills`, `5,450` CLI LOC, `--platform pr` Diff-Scoped Auditor, `GITHUB_PUBLISHING_PROTOCOL.md` `v1.3` `§6.D` Review-Bot Convergence, and `/xboost` + `/xultra` + `/xdeep-research` Bounded `/browser` & Headless Test Routing)**:
  - **Skill Consolidation (`14 → 13 Composable /x* Skills`)**: Unified `/xpublish-audit` and `/xpublish-qgis` into **`/xpublish`** (backward-compatible aliases `/xpublish-audit`, `/xpublish-qgis`, `/publish`) with progressive disclosure (`SKILL.md` `113` lines + `references/github_readme_protocol.md` `v1.3` + `references/qgis_release_protocol.md` `163` lines) and bundled `scripts/{audit_engine.py,check_qt6.py,package_qgis.py}` (`1,997` combined LOC; `5,450` total LOC across all `8` Python CLI engines).
  - **`--platform pr` Diff-Scoped Upstream PR Auditor (`audit_pr_diff_invariants` in `audit_engine.py`, `1,049` LOC)**: Added `--platform pr` (`--base-ref`, `--issue-ref`) inspecting `git diff --name-status <base_ref>...HEAD` to block accidental repo-root modifications, unrequested binary/submodule additions, secret/path leaks in diff hunks, and closing-keyword mismatches (`Fixes #N` vs `Part of #N` / `Addresses #N`).
  - **`GITHUB_PUBLISHING_PROTOCOL.md` `v1.3` (`§6.D` Upstream PR Etiquette, Closing-Keyword Parity & Review-Bot Convergence)**: Codified single-concern branch hygiene, review-bot convergence loops (CodeRabbit, Copilot, Gemini Code Assist), and non-interactive test gates (`GIT_TERMINAL_PROMPT=0`, `MPLBACKEND=Agg`, `QT_QPA_PLATFORM=offscreen`).
  - **`/xsync` 3-Signal Bounded Up-Tree & Cross-Repo Mirror Federation (`--federated` in `audit_workspace_docs.py`, `454` LOC)**: Upgraded `/xsync` and `audit_workspace_docs.py` with `--federated` to auto-discover sibling git repositories, global `~/.gemini/config/skills/` mirrors, canonical protocol mirrors (`GITHUB_PUBLISHING_PROTOCOL.md`), org/personal profile READMEs, and sister repo READMEs under a safe parent stop-list.
  - **Bounded `/browser` Escalation & Headless Test Routing**: Wired `REST API / CLI → Raw HTTP Fetch → Bounded /browser (< 30s) → Graceful Skip` escalation and headless test environment guards into `/xboost`, `/xultra`, and `/xdeep-research`.
- **Context-Conditioned Single-Layer Universal First-Principles Laws (`UL-01..UL-08` in `skills/xboost/references/deep_audit_protocol.md`)**:
  - **`UL-01` (Bracketed Support, Scale Conditioning & Graph-Cut Isolation)**: Enforces exact bracketed domain support (`x_left ≤ x ≤ x_right`), explicit scale conditioning, and `0.0` future/cross-cut information leakage across partition boundaries.
  - **`UL-02` (Exact-Condition Refinement & Absorbing Failure Precedence)**: Enforces exact predicate refinement on candidate sets (`S_exact = {x ∈ S_cand : P(x)}`) and pessimistic absorbing failure tie-breaking (`Failure > Success`).
  - **`UL-03` (Step-Measure Scaling Convergence & Zero-Forcing Equilibrium Identity)**: Enforces theoretical step-measure convergence order (`O(Δμ^p)`) and exact zero-forcing equilibrium identity (`Δx = 0 ⇒ Δy = 0.0 / y == y_eq` with `0` `NaN`/`Inf`).
  - **`UL-04` (Extensive Partition, Remainder Conservation & Intended Peer-Branch Routing Completeness)**: Enforces extensive conservation (`∑ Child_k + Remainder ≈ Parent`) and peer-branch routing completeness (`K_peer ⊆ K_eval`, `0` blocking-`continue` drops).
  - **`UL-05` (Bidirectional Counter-Anchors, Strict Feasibility Dominance & Goal-Matched Objective/Constraint Polarity)**: Pairs simultaneous positive and negative counter-anchors (`A_pos ∧ A_neg`) with strict feasibility dominance (`J(x_infeas) ≺ J(x_feas)`), non-zero marginal sensitivity (`|∂J/∂M| > 0`) on unbounded objectives, goal-matched dispersion (`symmetric MSE/σ` for setpoint tracking vs `one-sided σ_fail` for directional goals), and role-matched `binary / continuous / budgeted` constraints.
  - **`UL-06` (Piece-Wise Codomain Reachability, Marginal Seam Scaling Order & Non-Degeneracy)**: Verifies live reachability of every declared codomain branch (`count(Branch_k) > 0`), interior marginal seam scaling (`|ΔY(α_2)/ΔY(α_1)| ≈ (α_2/α_1)^p_theory` without accidental `α²` double-application), and non-degeneracy.
  - **`UL-07` (Read-Only Feature-Stream Decoupling, Cache Idempotency & Post-Gate Non-Regression)**: Prevents in-place feature-stream mutation and cache compounding (`0` `T(T(x))` double-transforms) while locking post-gate non-regression.
  - **`UL-08` (Live-Entrypoint Parity, Active-Regime Sensitivity & Bounded Complexity)**: Requires testing the live production entrypoint directly (`∃ x ∈ Active_Regime(X) : ΔY ≠ 0`, `N_proc == N_exp`, `source != "fallback"`) under bounded asymptotic complexity.
- **`/xdeep-research` Wave 2.5 Rejected-Candidate Graveyard & Zero-Retrain Counterfactual Ablation Forensics**:
  - Mandates inspecting existing pruning logs, rejected candidate archives, and post-processing dampers via zero-retrain counterfactual ablation before proposing new external architectures or expensive retraining loops.
- **`/xultra` Two-Stage Evolutionary Ratchet (`Stage A → Stage B`)**:
  - **Stage A (Zero-Retrain Post-Processing Audit)**: Audits existing model/solver states (`0` retraining cost) for unintended post-processing throttles (`UL-04..UL-07`) to lock `Floor_StageA ≥ Floor_0`.
  - **Stage B (Warm-Start Evolutionary Generations `1..T`)**: Runs warm-start evolutionary generations seeded from the Stage A champion while strictly enforcing `Pass_Set(t+1) ⊇ Pass_Set(StageA)`.
- **`/xcreate-skill` Mode C (`Post-Session Skill Evolution, Universal Law Ratchet & Pre-Proposal Sieve`) & `5-Gate Universal Law Falsification Protocol`**:
  - Enforces **Agent-Process Law vs. Domain-Equation Inversion**, the **Global CLI Script Ban** (zero project-specific domain math inside global `skills/*/scripts/*.py`), a mandatory **Pruned Project-Specific Ideas** ledger, a **3-Domain Translation Proof Table** (`Archetypes A × B × C`), and a **7-Point Mathematical Boundary Table** before proposing or editing any global skill.
- **`/xpublish` (`audit_engine.py` `1,049` LOC across `8` CLI Engines / `5,450` Total LOC) & YAML Budget Compression (`370.54 ± 16.97` Chars)**:
  - Upgraded `audit_engine.py` with **`--platform pr` Diff-Scoped PR Invariant Auditor (`audit_pr_diff_invariants`)**, **Gate 3 Over-Specific Law Detector (`Check 4B`)**, **`≤ 500`-Line Sprawl Gate (`Check 4C`)**, **Raw LaTeX Macro Scanner (`Check 4D`)**, and the **Tri-OS Native Clipboard Protocol (`CF_UNICODETEXT` / `pbcopy` / `wl-copy`)**.
  - Tightened all `13` BoostX `/x*` skill YAML discovery descriptions to **`370.54 ± 16.97` chars** (`Median 374.0`, range `322–389` chars, `100.0%` within `≤ 400`-char target and `≤ 500`-char gate, `1,249` total discovery tokens).

### Install

See README. Tag: `v3.3.0`.
```bash
git clone --branch v3.3.0 https://github.com/iscvlab/xboost.git
```

## v3.2.0

- **Prefix `/x*` Namespace Migration & `/xocr` Hybrid PDF/Table Engine (`14 Composable Skills` & `8 Bundled CLI Engines`) — Instant `/x` Autocomplete Discovery**:
  - **Standardized `x...` Prefix Namespace**: Migrated every skill in the BoostX ecosystem to the `x-` prefix so typing `/x` in any IDE/CLI slash-command menu immediately surfaces all 14 BoostX skills in a single contiguous block without memorizing base names:
    - `/boostx` → **`/xboost`**
    - `/briefx` → **`/xbrief`**
    - `/contextx` → **`/xcontext`**
    - `/create-skillx` → **`/xcreate-skill`**
    - `/deep-researchx` + `/researchx` → **`/xdeep-research`**
    - `/kickoffx` → **`/xkickoff`**
    - `/layax` → **`/xlaya`**
    - `/obsidianx` → **`/xobsidian`**
    - `/unlimited-ocr` + `/ocrx` + `/ocr` → **`/xocr`** *(NEW in public suite)*
    - `/planx` → **`/xplan`**
    - `/publishx-audit` → **`/xpublish-audit`**
    - `/publishx-qgis` → **`/xpublish-qgis`**
    - `/syncx` → **`/xsync`**
    - `/ultrax` → **`/xultra`**
  - **`/xocr` High-Speed Hybrid PDF & Table Engine (`skills/xocr/scripts/ocr_runner.py`)**: Combines single-pass C++ `PyMuPDF` (`fitz`) coordinate-sorted text (`sort=True`), a Two-Stage Grid + LaTeX `booktabs` table extractor (`page.find_tables()` with horizontal-rule grouping, extracting `6/6` tables from `Unlimited-OCR.pdf` in `2.48 s`), Thai PUA (`U+F700..U+F71A`) & toned decomposed Sara-Am (`\u0e4d([\u0e48-\u0e4b]?)\u0e32` → `\1\u0e33`) glyph normalization, a per-page garble & image-coverage router, and a 4-tier OCR backend ladder (`SGLang :10000` → HuggingFace `baidu/Unlimited-OCR` CUDA VLM with `no_repeat_ngram_size=35` → process-cached `EasyOCR` → `pytesseract`), with automatic PDF/image routing wired into `/xdeep-research`, `/xbrief`, `/xboost`, `/xobsidian`, and `/xultra`.
  - **Backward-Compatible Trigger Aliases**: All 14 `SKILL.md` YAML frontmatter descriptions preserve legacy `-x` (`/*x`) and unprefixed triggers while maintaining **`100%` compliance** within the `≤ 400`-char `audit_engine.py --platform skill` context budget guard.
- **Elastic Cognitive Swarm (`N × K × C × T` Topology, 4-Law First-Principles Sizing & `UL-01..UL-08` Universal Laws)**:
  - **4-Law Swarm Sizing Calculus (`N × K × C × T`)**: Upgraded `/xultra` and integrated first-principles swarm sizing across all 14 skills—replacing arbitrary headcount quotas (`3+2`, `4–12 agents`, `≤ 3 items/agent`, `2–4 scouts`) with:
    1. **Law 1 (Code-Over-Swarm Split)**: Offloads deterministic sweeps (`laya_triage.py`, `audit_engine.py`, `verify_evidence.py`, regex/SQLite/AST probes) to zero-token CLI scripts before spawning System 2 subagents.
    2. **Law 2 (True Orthogonality Sizing — `K` Vectors)**: Spawns `K ≥ 2` competing builders on coupled problems (`N = 1`) strictly for genuinely orthogonal algorithms, module seams, or visual paradigms.
    3. **Law 3 (Cognitive-Density Partitioning — `N` Shards)**: Sizes parallel fleets by per-shard working-set weight (1 dedicated subagent per heavy module, case study, or interactive HTML deck; domain-clustered subagents for lightweight items) bound by a **Pre-Locked Shared Seam Header** (and a **Pre-Assigned Bridge Matrix** for `/xobsidian /xultra`).
    4. **Law 4 (Two-Stage Elastic Verification — `Wave 2A` Parallel Critic Shards `C ≥ 1` → `Wave 2B` Serialized Main Checker Gate + `T`-Generation Cumulative Monotonic Ratchet)**: Scales read-only critic shards (`C = 1..3`) elastically by coupled invariant clusters, serializes global integration & build locks through a single Wave 2B Main Checker Gate, and enforces `Pass_Set(t+1) ⊇ Pass_Set(t)` across iterative turns (`<artifactDir>/scratch/boostx_state.md`).
  - **Single-Layer Universal First-Principles Laws (`UL-01..UL-08` in `skills/xboost/references/deep_audit_protocol.md`)**: Codified 8 domain-neutral mathematical & runtime laws (`UL-01` Dimensional & Scale Invariance, `UL-02` Dual-Stream Operator Separation, `UL-03` Partition Seam & Boundary Continuity, `UL-04` Set-Partition Conservation & Non-Blocking Cascade, `UL-05` Bidirectional Counter-Anchor & Monotonicity, `UL-06` Numerical Stability & Degeneracy Guard, `UL-07` Topological & Graph Invariants, `UL-08` Live-Callable Parity & Zero-Input Identity) separated cleanly from Builder Self-Audit Gates (`G1..G5`) and Scout Structural Defect Classes (`Axis 1..4`).
  - **Pointer-Not-Payload Return Contract & 3-Bucket Numeric Litmus Test**: Replaced arbitrary word-count caps (`≤ 150 words`) with **Compact Pointer Receipts** (for write-capable subagents) and **Schema-Complete Telegraphic Evidence Tables** (for read-only scouts), and embedded the **3-Bucket Numeric Litmus Test** into `/xcreate-skill`, `/xdeep-research`, `/xultra`, and `audit_engine.py`.
- **Unified `/xdeep-research`, `/xsync` Level 1 Receipts & `/xobsidian` Converged-Only Ratchet**:
  - Merged `researchx`'s **3-Tier Adaptive Scope Routing** (`Tier 1: Fast Inline Probe ≤ 2 sources`, `Tier 2: Single Isolated Scout`, `Tier 3: 5-Wave Adversarial Swarm`), **4-Tier Primary-Source Authority Ladder** (local pinned manifests, SQLite/AST/CLI probes first), **Single-SSOT In-Place Upsert & Iterative Delta Routing** (banning duplicate `RESEARCH_*.md` file forking on `Turn t > 1`), and **Capability-Aware Subagent Write-Permission Contract** directly into **`/xdeep-research`** (and `/xboost` Track B).
  - Upgraded **`/xsync`** Level 1 to require verified non-fallback runtime receipts (`source != "fallback"`, `N_proc == N_exp`, `UL-04` Partition Conservation) and forked sibling doc consolidation, and upgraded **`/xobsidian`** with the **Converged-Only Ratchet & Session Dirty-Note Ledger (`DIRTY_IN_SESSION`)**.
- **Automated Legacy Directory Cleanup & Empirical Re-Benchmarking**:
  - Updated `scripts/install.ps1` and `scripts/install.sh` to automatically purge deprecated `*x` and pre-`v3.0` folders from `~/.gemini/config/skills`, `~/.claude/skills`, and `~/.grok/skills` during upgrades.
  - Re-ran the full multi-trial benchmark harness (`benchmarks/run_boostx_benchmark.py` and `benchmarks/generate_figures.py`) across `109` installed skills, `752` markdown files, `25` red-team defects (`100%` catch rate in `6.45 ms`), and `214` real IDE sessions (`987` prompt turns).

### Install

See README. Tag: `v3.2.0`.
```bash
git clone --branch v3.2.0 https://github.com/iscvlab/xboost.git
```

## v3.1.0

- **`/ultrax` (`13 → 14 Composable Skills`) — Dynamic Topology-Matched Multi-Agent Swarm & Blind Verification Multiplier**:
  - **Order-Independent Canonical Stage DAG**: Normalizes any slash-command combination regardless of typing order into `Stage 0: RETRIEVE (/briefx, /obsidianx, /layax) → Stage 1: RESEARCH (/researchx, /deep-researchx) → Stage 2: PLAN (/planx) → Stage 3: BUILD (/boostx) → Stage 4: AUDIT & SYNC (/syncx, /publishx-audit) → Stage 5: RATCHET (/obsidianx) → Stage 6: VERIFY (/goal)`.
  - **Dynamic `N × K` Topology Sizer (Zero Fixed-Count Bloat)**:
    - **Complexity Floor (`2-Agent Fast Pair`)**: Automatically bypasses swarm fan-out on localized 1-file tasks (`1 Maker + 1 Blind Verifier`).
    - **Archetype 1 (`3 + 2` Best-of-3 Tournament)**: Spawns 3 orthogonal Makers (`Vector A: Stdlib/Minimal`, `Vector B: Performance/Algorithmic`, `Vector C: Deep Module/UX`) + 2 Blind Verifiers (`Adversarial Spec Critic` + `Red-Team Edge-Case Breaker`). Supports Objective Auto-Promote vs. Aesthetic Visual QA Side-by-Side (`_vA`/`_vB`/`_vC`) modes.
    - **Archetype 2 (`N + 2` Partitioned Batch Swarm)**: Enforces a strict `≤ 3` items/files per subagent cap (`N = ceil(M / 3)`, max `6` concurrent per wave) and locks a **Pre-Locked Shared Seam Header** in the main thread before fan-out to prevent cross-partition interface drift.
    - **Archetype 3 (`Multi-Wave DAG`)**: Chains Scout Wave → Builder Wave → Blind Audit Wave for full-stack cross-layer features.
  - **Universal 5-Domain Adaptation, Multi-Host Dispatch & Build-Lock Serialization**:
    - Adapts seamlessly across Software/Web/Cloud, Data/ML/SQL, CAD/GIS/Physics, Presentation/UI/Docs, and General Research/Strategy across Antigravity (`invoke_subagent`), Claude Code (`Task`), and Sequential Personas.
    - Enforces **Wave 1 Isolation** (write-only to partitioned paths or `Workspace="share"`/`"branch"`, zero concurrent `dotnet build`/`pytest`/`cargo` lock contention) followed by **Wave 2 Serialized Build & Red-Team Verification** and **`≤ 150-Word` Caveman Receipt** returns.
- **`/contextx` Cross-Platform Token Telemetry Upgrade (`scripts/check_context.py`)**:
  - Added pure-stdlib Protobuf wire decoding for SQLite `conversations/<id>.db` step metadata alongside `transcript.jsonl` parsing, surfacing active-session token counts (`input_tokens`, `cache_read_tokens`, `output_tokens`, `thinking_tokens`, `cache_hit_pct`) and cross-platform aggregation flags (`--tokens`, `--days <N>`, `--all-time`) across Antigravity 2.0, Antigravity IDE, and Antigravity CLI.
- **Zero-Persona Neutrality & Bidirectional Ecosystem Wiring**:
  - Added opt-in `/ultrax` composable hooks across `/boostx`, `/planx`, `/briefx`, `/researchx`, `/deep-researchx`, `/syncx`, `/obsidianx`, and `/kickoffx`.
  - Sanitized personal hardware/persona references across `/boostx`, `/create-skillx`, and `/kickoffx`, and added automated persona-neutrality checks to `/create-skillx` and `publishx-audit/scripts/audit_engine.py`.

### Install

See README. Tag: `v3.1.0`.
```bash
git clone --branch v3.1.0 https://github.com/iscvlab/xboost.git
```

## v3.0.0

- **Unified BoostX (`-x`) Composable Ecosystem & 13-Skill Suite Expansion**:
  - **Standardized `-x` Command Namespace**: Unified all core workflow skills under the `-x` suffix while preserving backward-compatible legacy triggers in YAML descriptions:
    - `/brief` → **`/briefx`**
    - `/obsidian-vault` → **`/obsidianx`**
    - `/update-doc` → **`/syncx`**
    - `/plan` → **`/planx`**
    - `/context` → **`/contextx`**
    - `/kickoff` → **`/kickoffx`**
    - `/laya` → **`/layax`**
    - `/create-skill` → **`/create-skillx`**
    - `/publish-audit` → **`/publishx-audit`**
    - `/publish-qgis` → **`/publishx-qgis`**
    - Retained **`/boostx`**, **`/researchx`**, and **`/deep-researchx`**.
  - **5 Newly Added Skills in Public Distribution (`8 → 13 Skills`)**:
    - **`/obsidianx` (NEW)**: Portable 2-Hop Obsidian Second Brain & Cross-Domain Knowledge Graph Architect. Features zero-hardcode dynamic vault resolution via OS `obsidian.json` (`open: true`) or ancestor `.obsidian/` discovery, strict opt-in execution (zero vault I/O when `/obsidianx` is omitted from the prompt), 2-Hop navigation (`00 Index.md` → `Hub - <Domain>.md` → Atomic Note), Cross-Domain Concept Bridges, and a 4-check Post-Ratchet Graph Verifier.
    - **`/planx` (NEW — BoostX v2.0 Architecture Planner)**: Locks a 2D Plan Contract (`Scope × Risk`), runs blast-radius & invariant discovery, evaluates Ponytail × Deep Module Vectors A/B/C, embeds an Inline Grilling Decision Matrix (`DEC-01..N`) and Red → Green Verification Table inside `implementation_plan.md` with zero chat Q&A spam, and halts for user approval.
    - **`/layax` (NEW — System 1 Semantic Decision & Triage Sidecar)**: Non-autoregressive System 1 decision layer (`choice`, `score`, `noul`) powered by `convaiinnovations/laya` (~7–33 ms local forward pass) and bundled `scripts/laya_triage.py` (fence-safe `≤ 1,200`-char heading chunker with exact `#L<start>-L<end>` line ranges and `laya.is_english()` bilingual routing). Accelerates `/syncx /layax` contradiction hunting, `/briefx /layax` large-corpus section shortlisting, `/deep-researchx /layax` candidate triage, and `/publishx-audit /layax` public claim verification, with 100% graceful fallback to native tools when `laya` is not installed.
    - **`/contextx` (NEW)**: IDE conversation transcript compaction & active window pressure analyzer (`scripts/check_context.py`). Features automatic subagent transcript filtering (`is_user_conversation`), strict `CHECKPOINT` boundary detection, exact checkpoint step indices, active window fill `%`, and a 4-tier 2D memory drift rubric (`HEALTHY`, `NOMINAL`, `CAUTION`, `CRITICAL`).
    - **`/kickoffx` (NEW)**: End-of-session handover protocol enforcing pre-handover `/syncx` verification, task-smart command routing, strategic next-step options, and a self-contained copy-pasteable kickoff prompt for fresh conversations.
  - **6th & 7th Bundled CLI Engines (`syncx/scripts/audit_workspace_docs.py` & `layax/scripts/laya_triage.py`)**:
    - Added repo-agnostic workspace documentation auditor verifying relative links, Zero-LaTeX compliance, SHA-256 mirror parity, and `--deprecated` sweeps.
    - Added `layax/scripts/laya_triage.py` with fence-safe heading chunking (`≤ 1,200` chars / `~300` tokens), automatic English vs multilingual model selection (`laya.is_english`), 4 triage modes (`rubric`, `contradiction`, `shortlist`, `classify`), and deterministic pure-Python fallback.
  - **Composable Pipeline Wiring & Visual Architecture Diagrams**:
    - Wired left-to-right composable handoffs (`Context → Research → Plan/Execute → Sync + Modifiers/Sidecars`) across `/briefx`, `/researchx`, `/deep-researchx`, `/planx`, `/boostx`, `/syncx`, `/obsidianx`, and `/layax`.
    - Added vector architecture diagrams (`docs/assets/boostx-master-ecosystem.svg` and `docs/assets/boostx-composable-routing.svg`).

### Install

See README. Tag: `v3.0.0`.
```bash
git clone --branch v3.0.0 https://github.com/iscvlab/xboost.git
```

## v2.0.0

- **Core 8 Portable Skill Suite Expansion**:
  - **`/deep-researchx` (NEW)**: Universal, domain-agnostic 5-Wave Multi-Agent Deep Research & 100%-Proof Synthesis Engine:
    - **Wave 1 (`Intent × Domain` 2D Contract)**: Dynamically synthesizes evaluation axes, quotas, and disambiguation rules across Built Environment/Case Studies, Physical Sciences/Simulations, Software/Systems, Natural Sciences, and Policy/Strategy.
    - **Wave 2 (Parallel Harvester Swarm)**: Concurrent subagent fan-out with mandatory primary deep-link scraping (banning bare homepage URLs and snippet-only claims).
    - **Wave 3 & 3.5 (Blind Adversarial Auditor + `scripts/verify_evidence.py` + Prune & Replace Loop)**: Independent red-team falsification of completion vs policy years, attributions, units, and metrics, paired with a deterministic Python CLI verifier (`verify_evidence.py`) and zero-forgery replacement harvesting.
    - **Wave 4 & 5 (100%-Proof Synthesis & Composable Handoff)**: Strict `[VERIFIED FACT]` vs `[RECOMMENDED SYNTHESIS]` binding, dual Markdown + JSON/SQLite persistence, and direct spec-to-code handoff into `/boostx` and `/goal`.
  - **`/researchx` (NEW)**: Fast tactical primary-source research protocol:
    - **3-Tier Execution Routing**: Inline probe (`≤ 2` sources) vs single isolated scout vs parallel multi-angle swarm.
    - **4-Tier Primary-Source Authority Ladder**: Local pinned manifests (`package.json`, `pyproject.toml`, `*.csproj`, `metadata.txt`) and local SQLite/XML/AST probes first, version-matched official specs second, upstream source/tests third, standards/papers fourth.
    - **Capability-Aware Subagent Routing**: Prevents read-only subagent write deadlocks and enforces `≤ 150`-word compressed main-thread return digests.
  - **`/boostx` (v2.0 Upgrade)**:
    - **2D `Task × Project` Goal Contract Synthesis**: Crosses 6 Task Archetypes (`DEBUG/RCA`, `BUILD/FEATURE`, `SIMULATE/SOLVER`, `REFACTOR/SIMPLIFY`, `OPTIMIZE/SCALE`, `AUDIT/PLAN/SHIP`) with 5 Project Verification Harnesses (`CAD/Rhino/GH`, `GIS/QGIS`, `Web UI/Figma`, `Data/GCP/ML`, `Agent Skills/CLI`).
    - **Simulation Physics Triad**: Enforces explicit CAD-to-SI unit bridges, CFL/timestep caps, zero-load identity checks (zero `NaN`/`Inf`), and 1D analytical toy benchmarks.
    - **Composable Escalation**: Native hooks for `/goal` marathon state checkpointing, `/researchx` tactical lookups, and `/deep-researchx` 5-wave formulation.
  - **`/create-skill` & `/publish-audit` (`--platform skill` Globalization & Context Budget Guard)**:
    - Added `--platform skill` profile to `audit_engine.py` verifying frontmatter schema, `≤ 350`-char description budget (preventing system-prompt truncation of sibling skills), Universal Globalization placement, POSIX link integrity, and `sys.dont_write_bytecode` hygiene.
  - **`/brief` & `/update-doc` Upgrades**:
    - `/brief`: Added 4-tier authority hierarchy, Two-Pass reading (`Pass A` structural skeleton/cardinality before `Pass B` section deep dive), and deferred/frozen zone gates.
    - `/update-doc`: Added 4-level Conflict Arbitration Hierarchy (Code/Data Receipts > Canonical SSOT > Chat Lock > Drafts), ghost reference sweeps, quantitative cardinality sweeps, and Sync Ledger output.

### Install

See README. Tag: `v2.0.0`.
```bash
git clone --branch v2.0.0 https://github.com/iscvlab/xboost.git
```

## v1.3.0

- `/publish-audit`:
  - **5-Pillar High-Security & Privacy Architecture**: expanded secret detection across 16 high-entropy token patterns (AWS, GitHub classic & fine-grained, OpenAI, Anthropic, Google AI, Slack, HuggingFace, PyPI, GitLab, NPM, Stripe, SendGrid, Discord webhooks, SSH/RSA private keys, and database connection strings).
  - **Deep Python AST Vulnerability Scanner**: static AST analysis blocking dynamic execution (`eval()`, `exec()`, `compile()`, `__import__()`), shell injection (`os.system()`, `os.popen()`, `subprocess.*(shell=True)`), insecure deserialization (`pickle`, `_pickle`, `marshal`, `shelve`), race-condition temp files (`tempfile.mktemp()`), and memory injection primitives (`VirtualAlloc`, `WriteProcessMemory`, `CreateRemoteThread`).
  - **Undeclared Network Activity Auditing**: inspects and flags outbound socket connections and HTTP clients (`urllib`, `requests`, `httpx`, `aiohttp`, `socket`).
  - **Flake8 Quality Gate**: integrated code quality audit strictly enforcing the project's local `.flake8` configuration.
  - **QGIS Architecture Invariants**: validates mandatory `classFactory(iface)` hook in `__init__.py`, INI interpolation syntax (zero raw unescaped `%`), HTTPS-only public metadata links, and integrated Qt6 forward-compatibility checks.
- `/publish-qgis`:
  - **Qt6 / QGIS 4 Forward-Compatibility Scoped Enum Expansion**: added scoping for `QPageSize.Unit.Point`, `QPageLayout.Orientation.Portrait`, `QPageSize.PageSizeId`, and `QPageLayout.Mode`, guaranteeing the green **"QGIS 4 Ready"** badge on `plugins.qgis.org`.
  - **Pure Runtime Release Packaging**: automatically excludes developer setup scripts (`install_plugin.py`, `generate_icons.py`), test suites (`test_*.py`), scratch files, and linter configs (`.flake8`, `.bandit`, `.secrets.baseline`) from release archives.
  - **Deterministic Byte-Reproducible ZIP Creation**: fixed epoch timestamp `(2026, 1, 1, 0, 0, 0)` and normalized POSIX permissions (`0o644`) to eliminate developer timestamp and metadata leaks.

### Install

See README. Tag: `v1.3.0`.
```bash
git clone --branch v1.3.0 https://github.com/iscvlab/xboost.git
```

## v1.2.0

- `/update-doc`: major upgrade to the cross-document synchronization protocol:
  - **Interactive HTML & Web Artifact Parity**: explicitly governs slide decks, architecture viewers, and dashboard portals. Mandates DOM container parity (`<section class="slide">`), sequential heading counters (`SLIDE 01 / N`), embedded JavaScript state (`totalSlides = N`), and repository CSS design token compliance.
  - **Distribution Mirrors & Shadow References Invariant**: detects duplicated documents across distribution or export bundles (`dist/docs/`, `package/docs_reference/`) and enforces deterministic byte-for-byte synchronization.
  - **Historical Boundary Protocol**: separates active SSOT invariants (must hit zero stale references) from immutable historical changelogs / ADRs (preserving past event context).
  - **Cross-Platform Scripting Hygiene**: mandates Python standard library scratch execution with UTF-8 stdout reconfiguration for multi-line DOM / regex replacements, eliminating shell-specific CLI quote mangling.
- `/update-doc`: added dedicated MIT LICENSE file and clean scripts guidance for standalone packaging.

### Install

See README. Tag: `v1.2.0`.
```bash
git clone --branch v1.2.0 https://github.com/iscvlab/xboost.git
```

## v1.1.0

- `/brief`: load related workspace markdown (cap 8), then do `/brief <task>` in the same turn. HTML only when the task is a specific page. Portable: no baked-in filename list.
- `/create-skill`: machine-path ban uses `C:\Users\<user>` so `/publish-audit --platform github` does not treat ellipsis placeholders as a real home path.

### Install

See README. Tag: `v1.1.0`.
```bash
git clone --branch v1.1.0 https://github.com/iscvlab/xboost.git
```

## v1.0.0

First tagged public line of this skill suite.

**Who it is for:** anyone who wants the same `/boostx`, `/create-skill`, `/update-doc`, `/publish-audit`, and `/publish-qgis` behavior on Claude Code, Grok, Gemini/Antigravity, Cursor, or Codex, in an IDE or a CLI, on Windows, macOS, or Linux.

**Who it is not for:** a drop-in thesis-workspace auditor. That HTML checker is not in this package. Add `scripts/audit_docs.py` in **your** repo if you need extra checks.

### Skills in this release

| Command | Role in v1.0.0 |
|:---|:---|
| `/boostx` | Red / Ponytail / dual-OS / green. Task classes: code, docs, audit. Host tools are optional. |
| `/create-skill` | Discover skill roots, approve description, write a full SKILL.md. |
| `/update-doc` | Chat delta + workspace markdown/HTML scan + relation sync + zero-stale grep. |
| `/publish-audit` | Pre-flight engine for generic, qgis, food4rhino, github. |
| `/publish-qgis` | QGIS zip / SemVer / Qt6 packager (unchanged role; still the zip SSOT). |

### Changed (vs untagged `main` before this tag)

- `/update-doc` no longer assumes one author's filenames or a bundled thesis HTML auditor.
- `/create-skill` is not Gemini-only and does not stop at a stub README.
- `/boostx` does not require Antigravity `invoke_subagent` / `DeepCoder` / `manage_task`.
- `/publish-audit` scans `.env` and shell/toml; GitHub LICENSE and Food4Rhino `.gha` are blocking; README overclaim is advisory; no PyPI/NPM platform claim.

### Install

See README. Tag: `v1.0.0`.
```bash
git clone --branch v1.0.0 https://github.com/iscvlab/xboost.git
```
