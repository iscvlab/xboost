---
name: xbrief
description: >
  Load related workspace markdown, extract structural architecture and locked invariants, then execute the user's task in the same turn (/xbrief, /brief).
  Use when the user runs /xbrief or /brief, or asks to read the docs then or brief then.
  Do NOT use for doc sync (/xsync), planning (/xplan), publishing (/xpublish), skill authoring (/xcreate-skill), or handoff (/xkickoff).
---

# `/xbrief` (Portable Workspace Briefing Engine)

Read a focused, high-authority set of **markdown documents** in the **current workspace**, extract overarching structural architecture and locked invariants, then execute the user's task in the same turn. Portable across any AI coding agent (cloud, IDE, CLI, or local LLM) across Windows, macOS, and Linux. Do not crawl the entire tree or dump raw files back to the user.

Red failure modes to prevent:
1. Suggesting answers, code, or structures from memory that contradict the workspace SSOT or active lock sheets.
2. Tunneling into isolated keyword snippets in large docs while missing late-file revisions, structural frameworks, or section counts.
3. Hallucinating content inside deferred zones (`[RESEARCH FIRST]`, `[DEFERRED]`), treating `[ARCHIVE]`/`[SUPERSEDED]` text as live truth, or silently editing `[FROZEN]` artifacts.

---

## When Not to Use

Plan creation → [`/xplan`](../xplan/SKILL.md) • Direct build/debug/simulation → [`/xboost`](../xboost/SKILL.md) • Primary-source research → [`/xdeep-research`](../xdeep-research/SKILL.md) • Doc sync → [`/xsync`](../xsync/SKILL.md) • Releases/PRs/QGIS zip → [`/xpublish`](../xpublish/SKILL.md) • Context health → [`/xcontext`](../xcontext/SKILL.md) • Skill authoring → [`/xcreate-skill`](../xcreate-skill/SKILL.md) • Playbook ratchet → [`/xlearn`](../xlearn/SKILL.md) • Standalone PDF/image OCR → [`/xocr`](../xocr/SKILL.md) • Desktop UIA / CAD SoM → `/cua-driver` / `/xmouse` • End-of-session handoff → [`/xkickoff`](../xkickoff/SKILL.md). If the task is exclusively one of these standalone workflows without needing a workspace doc briefing first, delegate and halt.

---

## Standard Operating Procedure (Every Run)

### Step 1: Parse the Task

* Extract slash arguments or text following `/xbrief` (or `/brief`). Attached or named files serve as direct Tier-1 entry seeds, not the entire corpus.
* **Empty task rule**: If no task is provided, run discovery, display the Briefing Table, and **halt**. Do not invent unrequested work.

### Step 2: Semantic Seed Expansion

Extract core nouns, identifiers, and status words from the prompt, discarding generic stopwords. Expand with first-degree structural and architectural synonyms:
* **Framework & Scaffolding**: `agenda` / `plan` → `framework`, `outline`, `phases`, `acts`, `stages`, `roadmap`, `curriculum`, `architecture`.
* **Authority & Invariants**: `rules` / `specs` → `invariants`, `master`, `ssot`, `constraints`, `guardrails`, `locked`, `frozen`, `active_locks`.
* **Scope & Context**: `summary` → `overview`, `table of contents`, `executive summary`, `index`.

### Step 3: Discover & Prioritize Markdown

Search `*.md` in the current workspace, including hidden skill or configuration directories when host permissions allow.

* **Bounded Up-Tree Parent-Umbrella Discovery (Symmetric with [`/xsync`](../xsync/SKILL.md) `--federated` & [`/xlearn`](../xlearn/SKILL.md))**:
  * Inspect outbound relative links (`../`, `../../`) in root Markdown files and check the immediate parent directory (`..`).
  * When `cwd.parent` is a multi-repo umbrella (`cwd.parent != cwd`, `cwd.parent != ~`, and `cwd.parent.name.lower()` is **not** in `{desktop, documents, downloads, users, home, root, tmp, temp, var, etc}`), include top-level parent umbrella SSOTs (`../*ACTIVE_LOCKS*.md`, `../*PLAYBOOK*.md`, `../*PROTOCOL*.md`, `../*PLAN*.md`, `../*PORTFOLIO*.md` maintained via [`/xlearn`](../xlearn/SKILL.md)) so shared playbooks and active lock guardrails are automatically inherited.
  * **Conditioned Hub-and-Shard & `L2` Companion Protocol Routing (`L1 → Selective L2`)**: When a discovered `*PLAYBOOK*.md` or index operates as an `L1` router hub with sibling child shards (`playbooks/*.md`, `docs/playbooks/*.md`) or an **`L2` Companion Protocol pointer table**, read `L1` in Pass A (`1` slot) and load **only** task-matched `L2` shard(s) and companion protocols in Pass B (via the `L1` dispatch table, or via [`/xsieve`](../xsieve/SKILL.md) `--mode shortlist` when `/xsieve` or `/xlaya` is chained or signals span domains). Enforce **visited-path cycle protection** (`A → B → A` stops immediately on revisit) and stay strictly within the 8-file per-window cap. When zero child shards or companion links exist, read as a normal single file.
* **Exclusions**: `.git`, `node_modules`, `dist`, `build`, `__pycache__`, `.venv`, vendor bundles, and **any directory containing an `.obsidian/` subfolder** (so Obsidian Second Brain notes never pollute or consume the 8-file Repository SSOT cap during standard `/xbrief` runs).
* **Strict Opt-In [`/xobsidian`](../xobsidian/SKILL.md) Combinator Rule (`/xbrief /xobsidian`)**:
  * **Default (Without `/xobsidian`)**: Do **not** read or query any Obsidian vault.
  * **Opt-In (`/xbrief /xobsidian`)**: Keep the 8-file per-window discovery cap strictly for project repository SSOTs, and perform a separate bounded 2-Hop read via [`/xobsidian`](../xobsidian/SKILL.md) (`00 *Index*.md` → target `Hub - *.md` → task-relevant atomic notes) for reusable domain formulas, precedents, or component specs.
* **Opt-In [`/xsieve`](../xsieve/SKILL.md) Sidecar Rule (`/xbrief /xsieve`, alias `/xlaya`)**:
  * On multi-file unpinned documentation corpora, long specs, or sharded `L1`/`L2` playbook directories, prefer warm `xsieve_triage` MCP first (CLI `laya_triage.py` fallback) using `shortlist` (`--profile nano` for fast speed) or `rubric` (`--profile auto`; never `nano` for `rubric`) to rank heading sections and pick exact `#L<start>-L<end>` spans before Pass B reads.
  * **Resolved Path & Scan-Count Guard**: Always pass **resolved absolute paths** to `xsieve_triage` MCP and verify **`meta.files_scanned > 0`** before trusting rankings; if `0`, re-resolve the absolute path(s) and retry or fall back to CLI `laya_triage.py` / native heading grep.
* **Opt-In [`/xultra`](../xultra/SKILL.md) Elastic Subsystem Scout Rule (`/xbrief /xultra`)**:
  * Across a multi-root workspace or large specification corpus, fan out **Elastic Read-Only Subsystem Scouts** (1 scout per subsystem root or spec cluster, each applying the 8-file Pass-B reading bound) returning Telegraphic Briefing Table Rows. In an active `/swarm`, delegate once to 1 dedicated scout worker (Coordinator never runs heavy Pass A/B sweeps inline), post as `#seq`, and pass `fork:"<member>"` or `#seq` so peer workers avoid repeating Pass A/B reads.
* **Discovery & Reading Tools**: Use `read_file` and platform search (`rg --hidden`, `grep`, PowerShell `Select-String`). When a pinned/canonical spec exists only as `.pdf`/raster image with no extracted `.md`, invoke [`/xocr`](../xocr/SKILL.md) ([`../xocr/scripts/ocr_runner.py`](../xocr/scripts/ocr_runner.py), using `--pages`) to extract `extracted_document.md` and `table_p*.csv`.

#### Authority Hierarchy (Cap at 8 Files per Context Window)

Rank discovered documents by authority rather than raw keyword frequency:

1. **Tier 1 (Explicit Intent)**: User-pinned or directly specified file paths.
2. **Tier 1.5 (Active Lock & Live-Override Sheets)**: Workspace or umbrella `ACTIVE_LOCKS*.md` and live-override sheets—strictly below user-pinned Tier-1 paths and strictly above older Tier-2 Master SSOTs. Active lock files **consume existing slots within the 8-file per-window cap**; when candidates exceed 8 slots, report **slot overflow** (omitted files) and **lock-vs-SSOT conflicts** explicitly in the Briefing Table.
3. **Tier 2 (Canonical SSOT & Version Leaders)**: Master specs, roadmaps, and active canonical leaders (`*_vLatest` supersedes older drafts; see Supersession Invariant).
4. **Tier 3 (Active Operational Plans)**: Active sprint plans, handoffs, and implementation trackers.
5. **Tier 4 (Contextual Hits)**: Search relevance tiebreaker among equal-tier files.

* **Archive & Supersession Exclusion**: Exclude `[ARCHIVE]` and `[SUPERSEDED]` files/sections from active invariant extraction (retain historical context only when explicitly requested).

#### The Two-Pass Reading Protocol for Large Documents (> 200 lines)

Never grep isolated keyword lines without establishing structural context:
* **Pass A (Structural Skeleton, Large-Doc Guard & Cardinality)**: Read header, TOC, Executive Summary, and Level 1–2 headings via `read_file` to establish declared cardinality. Whenever a doc exceeds **`46 KB` or `800` lines**, run a **full-file Level 1–3 heading grep (`^#{1,3} `)** before Pass B so late-file addenda, lock revisions, or updated sections are never hidden by `read_file` truncation.
* **Pass B (Targeted Deep Dive & Cycle-Safe `L2` Follow)**: Read only task-matched line ranges, `L2` shards, and `L2` Companion Protocol pointers within the 8-file cap, enforcing visited-path cycle protection.
* **Supersession Invariant**: When versioned siblings exist—or an unversioned canonical file (`FOO.md`) competes with a legacy versioned sibling (`FOO_v1_0.md`)—compare **document version headers, revision dates, and active-status markers** (not filename suffixes alone) to select the active leader and exclude superseded files.

### Step 4: Boundary & HTML Gates

* **Deferred, Archived & Frozen Zone Gate**:
  * Exclude `[ARCHIVE]` and `[SUPERSEDED]` files/sections from active invariants.
  * Honor `[RESEARCH FIRST]`, `[DO NOT EDIT]`, `[DEFERRED]`, `[TBD]`, and `[POSTPONE]` as out-of-scope or awaiting-research zones.
  * Treat `[FROZEN]` strictly as an **editability fence** (never edit frozen files), **not** automatically invalid authority. If a `[FROZEN]` doc conflicts with `ACTIVE_LOCKS*.md` or a newer active SSOT, surface the frozen-vs-active conflict, governing active lock, and consequence explicitly in the Briefing Table.
* **HTML Gate**: Skip HTML files by default; open an HTML file only if explicitly named in the task.

### Step 5: Briefing Table

Present the structured briefing table before proceeding:

| Source Document | Authority Tier | Structural Framework / Cardinality | Locked Invariants to Obey | Deferred / Frozen / Do-Not-Touch Zones |
| :--- | :---: | :--- | :--- | :--- |
| `path/to/spec.md` | SSOT (vLatest) | Declared count (e.g. 6 Acts, 4 Phases) | Core rules, performance metrics | Explicitly deferred or `[FROZEN]` items |

* Explicitly report **equal-tier contradictions**, **frozen-vs-active conflicts** (naming the governing active lock), and **8-file slot overflow** before editing or generating content.
* Public status terms (`LIVE`, `REGISTERED`, `PREPARED`, `IN PIPELINE`, `DRAFT`) belong to [`/xsync`](../xsync/SKILL.md); adhere to that vocabulary.

### Step 6: Pre-Flight Verification & Composable Execution Handoff

1. **Cardinality & Boundary Check**: Confirm the outline matches SSOT counts, avoids deferred/research-first zones, never edits `[FROZEN]` artifacts, and excludes `[ARCHIVE]`/`[SUPERSEDED]` text from active truth.
2. **Alignment Gate**: If the user prompt contradicts `ACTIVE_LOCKS*.md` or the locked SSOT, highlight the discrepancy and confirm before generating.
3. **Execute or Chain**:
   * **Standalone `/xbrief <task>`**: Complete the parsed task within validated boundaries in the same turn.
   * **Chained `/xbrief /xplan`**: Pass Briefing Table invariants into [`/xplan`](../xplan/SKILL.md) Phase 1 (`implementation_plan.md`).
   * **Chained `/xbrief /xboost`**: Lock Briefing Table invariants into [`/xboost`](../xboost/SKILL.md) Phase 1 Goal Contract and execute.

---

## Quality Rubric

- [ ] Task parsed cleanly, or empty-task command stopped immediately after the table.
- [ ] Ranked via Tier 1 → Tier 1.5 `ACTIVE_LOCKS*.md` → Tier 2 SSOT/canonical leader (header/date supersession); capped at 8 files per window with overflow/conflicts reported.
- [ ] Large docs (`> 200` lines) read via Pass A before Pass B; docs `> 46 KB` or `> 800` lines scanned with full-file `^#{1,3} ` grep; `L2` companion follows cycle-protected.
- [ ] `[ARCHIVE]`/`[SUPERSEDED]` excluded from active invariants; `[FROZEN]` treated as editability fence with conflicts surfaced explicitly; deferred zones honored.
- [ ] If chained with `/xsieve` (`/xlaya`), resolved absolute paths passed & `meta.files_scanned > 0` verified; strict opt-in `/xobsidian` invariant preserved.
- [ ] Briefing Table rendered and task executed (or chained to `/xplan` / `/xboost`) in strict alignment with discovered invariants.
