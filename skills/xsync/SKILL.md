---
name: xsync
description: >
  Synchronize documentation after a system, API, schema, metric, or architectural change (/xsync, /update-doc, /doc-sync).
  Use when running /xsync, /update-doc, /doc-sync, or /audit-docs to sync docs,
  purge stale references, arbitrate conflicts, or update metrics across markdown and HTML.
  Do NOT use for publishing (/xpublish) or authoring skills (/xcreate-skill).
---

# `/xsync` (Portable Cross-Document Synchronizer)

Cross-document synchronization, conflict arbitration, instruction slimming, and zero-stale audit for **whatever repository is open now** (`/xsync`, aliases `/update-doc`, `/doc-sync`, `/audit-docs`). Deep recipes for pointer-only slimming, sanitization flags, staged overlays, and vault dual verification live in [`doc_slimming_and_sanitization.md`](references/doc_slimming_and_sanitization.md).

Discover changes from **the active conversation**, then systematically align **all markdown, HTML, and web documentation in the current workspace**. Portable across any AI coding agent across Windows, macOS, and Linux. Do not assume specific project filenames, schema counts, or local user paths.

Red failure modes to prevent:
1. Touching only surface files while leaving stale metrics, outdated cardinalities, or dead links in related documents.
2. Silently propagating conflicting claims between documents without formal arbitration against code, active locks, or ground truth.
3. Leaving ghost links pointing to renamed/deleted files, or repeating retired tokens inside active prose via negation clauses.
4. Copying numbers from doc to doc without verifying against underlying code or non-fallback data receipts.

---

## 1. Anti-Lazy Invariant (Scoped)

> [!IMPORTANT]
> The task is strictly incomplete until every file **in the relation set** is updated or explicitly verified current.
>
> The relation set consists of all files that share the changed symbols, numbers, cardinalities, status words, links, visual cards, or presentation slides. Files inspected and found already compliant must be recorded in the final ledger as `VERIFIED_CURRENT`.

---

## 2. Public Claim & Terminology Vocabulary

Use these 5 canonical terms in public documentation and deliverables:

| Term | Operational Meaning |
| :--- | :--- |
| **LIVE** | A stranger can use it now (install, URL, or download works). |
| **REGISTERED** | Listed somewhere; a public version or install may still be pending. |
| **PREPARED** | Built locally; not a public product page yet. |
| **IN PIPELINE** | Intended next; not released. |
| **DRAFT** | Internal only. |

Do not write LIVE, Published, or 1-click install without a verifiable receipt (URL, version table, or installer). [`/xpublish`](../xpublish/SKILL.md) advises on these terms; this skill owns their formal definitions.

### Formatting and Typography Rules
* Follow global Hybrid Unicode + KaTeX typography (native Unicode for inline symbols, KaTeX only for genuine multi-term formulas; zero raw symbol LaTeX), fenced `mermaid` blocks for workflows, and outer-pipe GFM tables (zero ASCII box art).

---

## 3. Conflict Arbitration Hierarchy & Replacement Discipline

When two or more documents contradict each other, resolve strictly top-down:
`Level 1 (Verified Code, Non-Fallback Receipts & Session User Locks)` → `Level 2 (Active Lock Sheets: ACTIVE_LOCKS*.md)` → `Level 3 (Canonical SSOT & *_vLatest)` → `Level 4 (Quarantine Unresolved Contradiction)`

1. **Level 1 (Verified Code, Schemas, Non-Fallback Receipts & Session User Locks)**: Source code constants, schemas, tests, runtime receipts passing Stage 3 Wave 2 verification (`source != "fallback"`, `N_processed == N_expected`, and `UL-04` partition conservation in [`deep_audit_protocol.md`](../xboost/references/deep_audit_protocol.md)), and explicit user locks from the active conversation override written prose across all tiers. Unverified or fallback-truncated outputs never override locked specs.
2. **Level 2 (Active Lock & Live-Override Sheets)**: Workspace or umbrella `ACTIVE_LOCKS*.md` and explicit live-override sheets rank immediately below verified code/session user locks and strictly above older Master SSOTs or iterative specs.
3. **Level 3 (Canonical SSOT & Version Leaders)**: Master architectural plans and active version leaders (`*_vLatest`) override older drafts (`*_vOlder`). Never treat `[ARCHIVE]` or `[SUPERSEDED]` sections as active authority.
4. **Level 4 (Conflict Quarantine)**: If two equal-tier specs have an unresolved contradiction not settled in chat, **do not guess**. Quarantine the conflict in a `Conflict Ledger` and halt for user confirmation.

* **Positive-Only Replacement Rule**: Rewrite active docs affirmatively—state current live truth directly without repeating retired tokens, deprecated counts, or old-vs-new negation phrases inside active prose (negated mentions still pollute LLM context and fail `--deprecated` sweeps). Keep retirement history strictly inside immutable changelogs or `[ARCHIVE — SUPERSEDED]` sections.
* **Frozen-Sibling Conflict Reporting**: `[FROZEN]` marks an **editability fence**—do **not** edit frozen files. When a `[FROZEN]` sibling contradicts a governing active lock (`ACTIVE_LOCKS*.md`) or verified code, leave the frozen file untouched and report the conflict, governing active lock, and downstream consequence explicitly in the Sync / Conflict Ledger.

---

## 4. Standard Operating Procedure (Every Run)

### Step 1: Delta Formulation & Deprecation Registry

From the active conversation and git status, explicitly record:
1. **What changed**: Exact identifiers, formulas, cardinalities, paths, statuses, or slide counts.
2. **Canonical source of truth**: Passing test, running benchmark, schema file, `ACTIVE_LOCKS*.md`, or user lock.
3. **Deprecated values & safety locks**: Retired terms/counts that must reach **zero hits** in active docs (`--deprecated` / `--deprecated-regex` / `--deprecated-file`) and critical locks that must survive slimming (`--must-keep`).
4. **Deleted / Renamed Artifacts**: Files merged, renamed, or deleted that require a ghost reference sweep.
5. **Historical Boundary**: Active SSOTs must be 100% updated affirmatively; immutable changelogs (`CHANGELOG.md`, `HISTORY.md`, `CHANGES.md`, `RELEASES.md`) preserve historical context while logging the new milestone.

### Step 2: Dynamic Workspace Scan, Up-Tree Federation, `/xsieve` Sidecar & Ghost Sweep

Search markdown, HTML, and web documentation across the workspace and its federated upstream/sibling mirrors (excluding `.git/`, `node_modules/`, and **any directory containing an `.obsidian/` subfolder**):

1. **Target Asset Discovery & Composable Boundaries**:
   * *Markdown & Interactive Web Assets*: Root README, instruction files (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`), module docs, schemas, specs, slide decks, dashboards, and distribution shadow mirrors.
   * *3-Signal Bounded Up-Tree & Cross-Repo Federation (`--federated` / `--federated-scope`)*: Never restrict sync strictly to `cwd` when the delta touches shared skills ([`/xcreate-skill`](../xcreate-skill/SKILL.md)), compound playbooks ([`/xlearn`](../xlearn/SKILL.md)), canonical protocols, or cross-repo links (symmetric with [`/xbrief`](../xbrief/SKILL.md)):
     1. **Signal A — Outbound Relative Link Graph (`../` & `../../`)**: Parse outbound relative links targeting sibling repositories.
     2. **Signal B — Parent Umbrella SSOTs, Sibling Clones & Global Skill Mirrors**: Inspect parent umbrella docs (`../*PLAYBOOK*.md`, `../*PROTOCOL*.md`, `../*PLAN*.md`, `../*PORTFOLIO*.md`, `../*ACTIVE_LOCKS*.md`), immediate sibling directories, and installed global skill roots (`~/.agents/skills/`, `~/.<agent>/skills/`, `~/.<agent>/config/skills/`):
        - **Scoped Partitioning (`--federated-scope`)**: Partition checks via `all` (default with `--federated`), `skills` (primary + sibling `*/skills/**` + host skill mirrors + ghost skill checks), `docs` (primary + umbrella/sibling protocol, playbook, and profile mirrors), or `primary` (workspace-only). Passing `all`, `skills`, or `docs` auto-enables federation.
        - **Raw SHA-256 Parity & Sanitized-Edition Opt-Out**: Enforce exact **raw byte SHA-256 parity** across mirrored skill trees, protocols, playbooks, and profile READMEs (flagging CRLF vs LF drift explicitly, plus `0` ghost skill dirs). Only auto-discovered doc mirrors (`auto_doc`) may downgrade hash drift to Advisory via a standalone `<!-- xsync:sanitized-edition reason="..." -->` marker in lines `1..25` (never waives explicit `--mirror`, `skills/*`, or missing files).
        - **Standalone Cross-Repo Link Hygiene**: Never write relative file links (`../<other-repo-skill>/SKILL.md` or `../SKILL.md`) inside files mirrored to separate git repositories or root protocol mirrors; use inline code identifiers (`` `/<skill>` ``) so each standalone repo passes link checks independently.
     3. **Signal C — Safe Parent Stop-List & Hermetic Opt-In Vault Boundary**: Never climb into OS root or generic user directories (`/`, `C:\`, `~`, `Desktop`, `Documents`, `Downloads`), and **never** scan or modify any ancestor/sibling `.obsidian/` vault during federated runs. Only audit a vault when [`/xobsidian`](../xobsidian/SKILL.md) is explicitly chained (`/xsync /xobsidian`) or resyncing `DIRTY_IN_SESSION` notes by passing the resolved `<VAULT_ROOT>` directly (Step 5).
   * *Opt-In [`/xsieve`](../xsieve/SKILL.md) Semantic Contradiction Pre-Filter (`/xsync /xsieve`, alias `/xlaya`)*: Always pass **resolved absolute paths** to warm **`xsieve_triage` MCP** first and verify **`meta.files_scanned > 0`** before trusting results (if `meta.files_scanned == 0`, re-resolve absolute paths and retry, or fall back to CLI `laya_triage.py --mode contradiction --profile auto`; **never `--profile nano`**, which disables Stage 1 ModernBERT NLI). Apply surgical fixes via `edit_file`.
   * *Opt-In [`/xultra`](../xultra/SKILL.md) Cognitive-Density Sync (`/xsync /xultra`)*: Lock the **Canonical Fact & Metric Delta Header** in Step 1 first, then partition relation-set updates via **Cognitive-Density Sharding** (1 worker per heavy HTML deck/viewer; tier-clustered workers for Markdown specs) via Tier 3 `run_workflow` or disjoint-file / `workspace:"share"` workers in an active `/swarm`, followed by an independent **Blind Adversarial Sync Auditor** (`Maker ≠ Checker`) running `audit_workspace_docs.py --federated` and raw SHA-256 verification.
2. **Ghost Reference, Dead Link & Forked Sibling Doc Sweep**:
   * Grep the workspace for renamed, merged, or deleted filenames and purge dangling links, cards, and broken `#heading` anchors.
   * Consolidate forked duplicate sibling docs in `docs/` (`RESEARCH_*.md` / `*_AUDIT.md` with cloned sections) into the single canonical SSOT.
3. **Quantitative Variation Sweep**:
   * Search for old exact counts (`[OldNumber] [Unit]`), sequential counters (`SLIDE 01 / [Old]` → `SLIDE 01 / [New]`), and mismatched pluralities or schema sizes.

### Step 3: Construct the 5-Tier Document Matrix

| Tier | Kind | Artifacts in This Repository |
| :---: | :--- | :--- |
| **1** | In-code contracts | Docstrings, types, route handlers, XML summaries |
| **2** | Component specifications | Module READMEs, local specs, data schemas, test manifests |
| **3** | Subsystem handshakes | Pipeline runbooks, intermediate indices, ETL handoffs |
| **4** | Master architecture | System maps, master roadmaps, interactive viewers, proposals |
| **5** | Public deliverables | Changelogs, presentation decks, release notes, portfolios |

*Superseded Version Rule*: Ensure active navigation cards, README links, and architecture maps point exclusively to the active canonical leader (`_vLatest`), never to `[ARCHIVE]`/`[SUPERSEDED]` drafts.

### Step 4: Inner-to-Outer Synchronization & Slimming Discipline

Apply updates inside-out (Tier 1–2 → Tier 3 → Tier 4 → Tier 5) using surgical `edit_file` replacements:

1. **Inner Specs & Non-Fallback Provenance First**: Update code signatures, parameter tables, and module READMEs first. Before writing metrics into high-level docs, verify against the real artifact (SQLite, `df.shape`, JSON/CSV headers, code constants) with `source != "fallback"`, `N_processed == N_expected`, and `UL-04` partition conservation ([`deep_audit_protocol.md`](../xboost/references/deep_audit_protocol.md)).
2. **Instruction Slimming, Sanitization & Staged Triggers**:
   * Keep primary instruction files (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, including `.agents/AGENTS.md`) pointer-only within raw byte budgets (`16 KB` Advisory / `24 KB` Blocking; override per file with `--max-bytes "PATH=BYTES"`), and watch `@[label](path)` effective inlined-bytes advisories (`> 24 KB`).
   * Enforce Positive-Only replacement, protect active safety locks with `--must-keep "PATH_GLOB::LITERAL"`, block local user-path leaks via `--check-paths`, block forbidden link destinations pre-exclusion via `--forbid-link-regex` (redacted output), and pre-verify staged edits read-only via `--stage-map "STAGED_PATH:INSTALLED_REL"` before landing. See [`doc_slimming_and_sanitization.md`](references/doc_slimming_and_sanitization.md) for full recipes and semantics.
3. **Interactive HTML Deliverable Parity**: Align container counts (`.slide`, `.card`), sequential headings (`SLIDE 01 / N`), embedded JS state (`totalSlides`, nav arrays, HUD counters), and native CSS design tokens.
4. **Distribution Mirror Parity**: Synchronize mirror files byte-for-byte (verified via raw SHA-256 hash equality; apply `<!-- xsync:sanitized-edition reason="..." -->` only to intentional sanitized `auto_doc` editions).

### Step 5: Programmatic Verification & Sync Ledger

1. **Zero-Stale & Link Sweep**: Confirm zero hits for deprecated terms in active docs and zero broken relative links (`../`) or `#heading` anchors.
2. **Execute Universal Sync Verifier**: Run [`scripts/audit_workspace_docs.py`](scripts/audit_workspace_docs.py) read-only with `python -B` relative to `<SKILL_DIR>` and verify exit code `0`:
   ```bash
   python -B "<SKILL_DIR>/scripts/audit_workspace_docs.py" "<workspace_root>" \
     --federated-scope all --deprecated "<old_1>,<old_2>" --must-keep "AGENTS.md::<LOCK_ID>" --check-paths
   ```
   *Key Opt-In Flags (full CLI reference in [`doc_slimming_and_sanitization.md`](references/doc_slimming_and_sanitization.md))*:
   - `--federated` / `--federated-scope {all,skills,docs,primary}`: Scope cross-repo skill/doc mirror parity (raw SHA-256) without false cross-contamination.
   - `--deprecated` (repeatable, Unicode/Thai-safe) / `--deprecated-regex` / `--deprecated-file` / `--include-fenced`: Occurrence-level stale sweeps.
   - `--must-keep` / `--must-keep-file` / `--max-bytes` / `--check-paths` / `--forbid-link-regex` / `--stage-map` / `--files` / `--exclude-glob`: Active lock survival, instruction budgets, sanitization, and staged dry-run overlays.
   - `--run-repo-audit`: Explicit opt-in to run trusted `<workspace>/scripts/audit_docs.py` (`timeout=60`, `XSYNC_DELEGATED=1`; default skips foreign scripts).
3. **Transactional `/xsync /xobsidian` Dual Verification**: When chained with [`/xobsidian`](../xobsidian/SKILL.md) (or clearing `DIRTY_IN_SESSION` vault notes), run all three gates in strict order:
   1. Repo sync audit: `audit_workspace_docs.py "<workspace_root>" ...`
   2. Vault doc audit: `audit_workspace_docs.py "<VAULT_ROOT>" --include-obsidian` *(pass resolved `<VAULT_ROOT>` directly; add `--files` to scope touched notes)*
   3. Vault graph gate: `python -B "<XOBSIDIAN_SKILL_DIR>/scripts/verify_vault_graph.py" --vault "<VAULT_ROOT>" --strict`
   4. Clear `DIRTY_IN_SESSION` **only** after all three gates exit `0`.
4. **Render the Synchronization Ledger**:

| Tier | File Path | Action | Deprecated Value Purged | Ground-Truth Invariant Verified | Status |
| :---: | :--- | :---: | :--- | :--- | :---: |
| **T4** | `path/to/spec.md` | Updated | Old Term / Number | New Invariant / Receipt | `SYNCED` |
| **T5** | `path/to/deck.html` | Updated | Old Counter | Container & JS state parity | `SYNCED` |
| **T2** | `path/to/schema.md` | Inspected | Verified current | Ground-truth match | `VERIFIED_CURRENT` |

---

## 5. Domain Archetypes (Adapt as Hints)

* **Computational Simulation & Numerical Solvers**: XML/docstring contracts (T1) → solver component manuals & benchmark latency (T2) → pipeline runbooks & GPU requirements (T3) → system dataflow diagrams (T4) → technical portfolio & conference decks (T5).
* **Web Applications, APIs & Dashboards**: Route annotations & fetch handlers (T1) → endpoint schemas & query dictionaries (T2) → dev server scripts & CORS policies (T3) → portal launch cards & system architecture viewers (T4) → release notes & UI previews (T5).
* **Embedded Hardware & IoT Firmware**: Pinout headers & baud rate constants (T1) → wiring diagrams & sensor specs (T2) → telemetry handoffs & field sampling protocols (T3) → hardware inventory & power budgets (T4) → field testing whitepapers & hardware photos (T5).
* **Data Pipelines, Analytics & Domain Databases**: Attribute codebooks & schema metadata (T1) → table specs & validation rules (T2) → ETL pipeline manifests & runbooks (T3) → master data architecture & decision matrices (T4) → publication reports & presentation decks (T5).

---

## 6. Self-Check Completion Rubric

- [ ] Chat delta recorded (changed items, canonical source, deprecated values, `--must-keep` locks, ghost references).
- [ ] Conflict Arbitration Hierarchy applied (verified code/user locks → `ACTIVE_LOCKS*.md` → Canonical SSOT); `[FROZEN]` conflicts reported explicitly without editing frozen files.
- [ ] Positive-Only replacement applied (zero retired tokens repeated in active prose; zero hits outside immutable changelogs).
- [ ] Ghost references, dead links, `#heading` anchors, and quantitative counts verified across the relation set.
- [ ] Instruction files (`AGENTS.md`/`CLAUDE.md`/`GEMINI.md`) comply with `16 KB`/`24 KB` raw budgets and `@[label](path)` advisories.
- [ ] Ground-truth receipts verified against real code/data/tests (`source != "fallback"`), and interactive HTML DOM/JS/CSS synced.
- [ ] Distribution mirrors verified byte-for-byte via raw SHA-256 (or scoped `<!-- xsync:sanitized-edition reason="..." -->` on `auto_doc` only).
- [ ] Hybrid Unicode + KaTeX typography verified (native Unicode inline; zero raw LaTeX symbol macros).
- [ ] If chained with `/xobsidian`, transactional 3-gate verification (`audit_workspace_docs.py` repo + vault `--include-obsidian` + `verify_vault_graph.py --strict`) exited `0` before clearing `DIRTY_IN_SESSION`.
- [ ] Synchronization Ledger displayed with file tiers, actions, frozen/conflict notes, and verification status.
