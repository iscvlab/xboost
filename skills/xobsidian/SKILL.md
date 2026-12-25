---
name: xobsidian
description: >
  Search, author, and maintain atomic notes in an AI-first Obsidian Second Brain using the 2-Hop Hub + Cross-Domain Bridge graph (/xobsidian, /obsidian-vault).
  Use when running /xobsidian (standalone or chained with /xbrief, /xdeep-research, /xboost, /xsync) to query or ratchet reusable domain knowledge.
  Do NOT use for repo-only sync (/xsync) or briefing (/xbrief) without /xobsidian.
---

# AI-First Obsidian Second Brain Protocol (`/xobsidian`)

Operate an AI-first Obsidian Second Brain structured as a **Flat-Root 2-Hop Small-World Knowledge Graph (GraphRAG)** (`/xobsidian`, alias `/obsidian-vault`). This skill is 100% repository-agnostic and resolves the active vault dynamically across Windows, macOS, and Linux—even when the IDE workspace is opened inside a child project or separate repository.

> [!IMPORTANT]
> **Strict Opt-In Combinator Invariant (with `DIRTY_IN_SESSION` Carve-Out)**:
> Other XBoost workspace skills ([`/xbrief`](../xbrief/SKILL.md), [`/xplan`](../xplan/SKILL.md), [`/xsync`](../xsync/SKILL.md), [`/xdeep-research`](../xdeep-research/SKILL.md), [`/xboost`](../xboost/SKILL.md), [`/xlearn`](../xlearn/SKILL.md), [`/xcreate-skill`](../xcreate-skill/SKILL.md), [`/xultra`](../xultra/SKILL.md), [`/xkickoff`](../xkickoff/SKILL.md), [`/xrelay`](../xrelay/SKILL.md), `/goal`) do not read from or write to the Obsidian vault unless `/xobsidian` (or `/obsidian-vault`) is explicitly included in the user's command (e.g., `/xdeep-research /xboost /xobsidian`)—with one narrow session-integrity carve-out: resyncing vault notes already modified earlier in the same session and marked `DIRTY_IN_SESSION` in `xboost_state.md` (§4 `/xboost /xobsidian`).

---

## 1. Dynamic Cross-Platform Vault Resolution (`Step 0`)

Never hardcode vault folder names, project names, or machine user paths. Whenever `/xobsidian` is invoked (standalone or in a skill combination), resolve `VAULT_ROOT` and the Hop-0 Index Router dynamically via the hardened 2-tier stdlib resolver implemented in [`scripts/verify_vault_graph.py`](scripts/verify_vault_graph.py):

1. **Tier 1 — Deterministic Workspace-First `.obsidian/` Discovery**:
   * Scan `cwd` and `cwd.parents[:2]` (`./.obsidian`, `./*/.obsidian`, `../*/.obsidian`, `../../*/.obsidian`), deduplicating candidates by resolved physical path.
   * When multiple vaults exist locally, rank candidates deterministically by `(-has_hop0_router, -is_open, -root_md_count, path_lower)` (never rely on arbitrary filesystem glob order).
2. **Tier 2 — OS-Native Obsidian Global Registry (`obsidian.json`)**:
   * **Windows**: `%APPDATA%/obsidian/obsidian.json`
   * **macOS**: `~/Library/Application Support/obsidian/obsidian.json`
   * **Linux**: `~/.config/obsidian/obsidian.json`
   * Reject blank or whitespace-only `"path"` entries (never construct `Path("")`), require `p.is_dir()`, and rank by `(-is_open, -ts, path_lower)`.
3. **Hop-0 Router Discovery**:
   * Inside `VAULT_ROOT`, deduplicate root index router matches (`00 *Index*.md`, `00_*Index*.md`, `00_*.md`) via set + sorted filename.
   * If `0` routers exist → `ROUTER=NONE`; if `> 1` routers exist → `ROUTER=AMBIGUOUS` (never silently merge; pass `--router "<filename>"` explicitly).

```bash
# Auto-resolve VAULT_ROOT + Hop-0 router and verify vault health (stdlib-only, zero bytecode):
python -B "<SKILL_DIR>/scripts/verify_vault_graph.py" --json
```

---

## 2. 2-Hop Small-World GraphRAG Architecture

The vault uses a **100% flat root directory (`<VAULT_ROOT>/*.md`)** so file tools (`read_file`, `grep`, `glob`) resolve every note deterministically without subfolder guessing:
`Hop 0 (00 *Index*.md)` → `Hop 1 (Hub - *.md, #tier/hub)` → `Hop 2A (#tier/method) ↔ Hop 2B (#tier/asset) ↔ Hop 2C (#tier/package)` *(Typed Cross-Domain Bridges & Quantified Proof Links)*

* **Hop 0 (Root Index Router — `00 *Index*.md`)**: Single-file manifest cataloging all Master Domain Hubs and Subsystem Constellation Hubs. Read Hop 0 first when discovering an unfamiliar domain or verifying vault-wide counts.
* **Hop 1 (Constellation Hubs — `Hub - *.md`, `#tier/hub`)**: High-degree index notes organizing each domain subsystem with structured summary tables and direct `[[wikilinks]]` to atomic leaf nodes.
* **Hop 2 (Atomic Leaf Nodes)**:
  * `#tier/method`: Governing equations, numerical algorithms, engineering standards, architectural invariants, and analytical proofs.
  * `#tier/asset`: Reusable software/system components, empirical domain parameters, dataset schemas, and verified case study precedents.
  * `#tier/package` (or vault-specific `#tier/proof` / `#tier/career-cluster`): Open-source packages, production systems, and quantified engineering proofs.

### Fast 2-Hop Retrieval Workflow
1. **Hop 0 Read (or Direct Hop-1 Jump)**: Read `00 *Index*.md` inside `VAULT_ROOT` to locate the target `Hub - *.md` file(s)—or jump directly to `Hub - *.md` when the target Hub filename is already known in-session.
2. **Hop 1 Read**: Inspect the target `Hub - *.md` table to identify the exact atomic notes (`[[Note Name]]`), then read only the specific atomic notes linked to the active task.

---

## 3. Authoring, Anti-Parachute & Graph Integrity Invariants

Whenever creating or updating notes in `VAULT_ROOT`, enforce all five invariants:

1. **Durable Knowledge Boundary (Zero Ephemeral Repo Duplication)**:
   * Store **durable, reusable domain knowledge**: governing principles, equations, SI unit bridges, standards, verified case studies, component contracts, empirical parameters, and provenance.
   * Keep volatile coordinates, current gate/build versions, sprint schedules, local repo file trees, and live override locks in project repository SSOTs referenced via stable pointers. Preserve version-specific numbers in vault notes only when essential to a technical principle, formula, or verified benchmark (no blanket ban on numbers).
2. **Strict Frontmatter, Freshness & Tag Schema (Inherit Active Vault Convention)**:
   * Every note must begin on line 1 (BOM-safe) with paired YAML frontmatter (`---` ... `---` or `...`) containing `>= 1` non-empty `key: value` entry inheriting the active vault's schema (e.g., `role / tier / domain / hub / status` or `title / type / domain`, plus hierarchical `tags` such as `tier/hub`, `tier/method`, `tier/asset`, `tier/package`, `domain/*`, and `status/verified`).
   * Refresh the `updated:` frontmatter timestamp whenever a note is substantively edited.
3. **Unique Neighborhood Signature Invariant (`0` Parachutes)**:
   * Never batch-generate leaf notes that link only to the same parent hub or share identical `[[wikilink]]` sets (which causes Force-Atlas-2 graph layout engines to collapse them into artificial peripheral "parachute" arcs).
   * Every atomic note must link to:
     1. Its primary `[[Hub - ...]]` parent (`#tier/hub`)
     2. **At least 2 content-specific cross-domain bridges** (`#tier/method` ↔ `#tier/asset` ↔ `#tier/package`, sized to genuine domain couplings with zero arbitrary upper cap)
     3. At least **2 distinct peer notes** so that **zero node pairs share an identical set of undirected neighbors**.
4. **Hybrid Native Unicode + KaTeX Typography**:
   * Always use direct UTF-8 Unicode symbols (`→`, `←`, `↔`, `×`, `÷`, `±`, `≈`, `≠`, `≤`, `≥`, `∑`, `√`, `∝`, `²`, `³`, `°`, `µ`) for inline arrows, comparisons, operators, and units—never wrap trivial symbols in LaTeX (avoid `$\rightarrow$`, `$2 \times 3$`). Reserve KaTeX (`$...$` / `$$...$$`) for genuine multi-term governing equations and mathematical proofs.
5. **Obsidian Runtime Metadata & Graph Config Rule (`.obsidian/`)**:
   * Obsidian caches `.obsidian/graph.json` in memory while running and overwrites disk edits on exit. Before programmatically modifying `.obsidian/graph.json`, terminate the `Obsidian` process first, write the JSON atomically, and relaunch Obsidian afterward.
   * **Read-Only Vault Hash Exclusion (`OBS-07`)**: Desktop Obsidian continuously mutates runtime metadata and atomic temp/cache files under `.obsidian/` (e.g., `workspace.json`, `workspace.json.tmp`, `graph.json`, `app.json`). Always exclude the entire `.obsidian/` prefix (`rel.startswith(".obsidian/")`) from read-only vault integrity or no-mutation audits—hash only note content (`*.md`) and tracked attachments.

### Deterministic Graph Integrity Gate ([`scripts/verify_vault_graph.py`](scripts/verify_vault_graph.py))
After adding or modifying vault notes, run [`scripts/verify_vault_graph.py`](scripts/verify_vault_graph.py) (stdlib-only, zero runtime `assert` statements, identical `sys.exit(1)` enforcement under `python -B` and `python -B -O`):

```bash
# Standard flat-root 2-Hop vaults (enforces BROKEN=0, AMBIGUOUS_LINKS=0, ORPHANS=0,
# DUP_NEIGHBOR_GROUPS=0, UNREACHABLE_2HOP=0, NON_ROOT_MDS=0, MISSING_FM=0):
python -B "<SKILL_DIR>/scripts/verify_vault_graph.py" --vault "<VAULT_ROOT>" --strict --hub-counts

# Read-only staged pre-verification (zero vault copying; supports repeatable :: pairs or @manifest.json):
python -B "<SKILL_DIR>/scripts/verify_vault_graph.py" --vault "<VAULT_ROOT>" --strict --stage-map "<staged>/Note.md::Note.md" --json

# Legacy / transitional vaults (keeps 2-Hop, flat-root, and frontmatter checks advisory;
# combine --strict-2hop, --strict-flat, --strict-fm, --router "<file>", or --json as needed):
python -B "<SKILL_DIR>/scripts/verify_vault_graph.py" --vault "<VAULT_ROOT>" --hub-counts
```

The verifier strips CommonMark fences, inline code spans, and HTML comments before parsing `[[...]]` and non-media `![[Note]]` embeds, handles Markdown-table escaped `[[Note\|Alias]]`, skips media/attachment extensions (`.canvas`, `.m4a`, `.excalidraw`, `.json`, images/audio/video/office) plus existing non-`.md` disk files, enforces NFC canonical identity with case-collision detection, separates directed 2-Hop BFS reachability from undirected orphan/duplicate checks, prunes hidden dot-directories (`.obsidian`, `.trash`, `.git`) during flat-root scanning, and prints deterministic per-Hub atomic destination counts (`--hub-counts`).

---

## 4. Composable Skill Combination Protocol (Opt-In Wiring)

When `/xobsidian` is combined with other slash skills in the same prompt, execute the corresponding composite workflow:

| Skill Combination | Step 0 Retrieval (Read from Vault) | Completion Action (Automatic Knowledge Ratchet) |
| :--- | :--- | :--- |
| **`/xbrief /xobsidian`** | Resolve `VAULT_ROOT` → Read `00 *Index*.md` → `Hub - *` to load domain equations, precedents, and component invariants alongside the 8-file Repo SSOT cap. | Include Second Brain domain invariants in the Briefing Table (no vault writes unless requested). |
| **`/xplan /xobsidian`** | Resolve `VAULT_ROOT` → Read `00 *Index*.md` → `Hub - *` to pull reusable equations, SI unit bridges, and component contracts into Phase 1 of [`/xplan`](../xplan/SKILL.md). | Bind reusable Second Brain specs directly into `implementation_plan.md` Architecture & Verification sections. |
| **`/xdeep-research /xobsidian`** | In Wave 1, inspect `00 *Index*.md` → `Hub - *` as a **Tier-1 Prior-Art Cache** so existing verified precedents, empirical parameters, API specs, or formulas are not redundantly re-harvested. | In Wave 5, save the primary research study to the repo **AND** automatically mint/update reusable atomic notes + `Hub - *` index tables in `VAULT_ROOT`, record touched notes in `<artifactDir>/scratch/xboost_state.md` (`Session_Touched_Vault_Notes`), and run `verify_vault_graph.py --strict --hub-counts`. |
| **`/xboost /xobsidian`** | In XBoost Phase 1, load governing formulas, SI unit bridges, component contracts, or domain audit invariants ([`deep_audit_protocol.md`](../xboost/references/deep_audit_protocol.md)) from `00 *Index*.md` → `Hub - *`. | **Converged-Only Ratchet & Dirty-Note Rule**: Defer vault writes until **after** Phase 4 / Wave 2 passes (`0` verified defects). Record touched notes in `xboost_state.md` (`Session_Touched_Vault_Notes`); if a later turn in the same session modifies the backing code/formula, mark the note `DIRTY_IN_SESSION` and sync it before task exit. |
| **`/xdeep-research /xboost /xobsidian`** *(+ optional `/goal`)* | **Full-Stack Loop**: Vault Cache Check → `/xdeep-research` Primary-Source Probe / Harvester on delta → Lock 2D Contract & Analytical Toy Benchmark into [`/xboost`](../xboost/SKILL.md) Phase 1. | Execute XBoost Phases 1–4 → Ratchet converged findings & component specs into `VAULT_ROOT` (`0` intermediate unverified writes) → Run `verify_vault_graph.py --strict --hub-counts` (`exit 0`) before `<!-- GOAL_COMPLETE -->`. |
| **`/xlearn /xobsidian`** & **`/xcreate-skill /xobsidian`** | Resolve `VAULT_ROOT` → Read `00 *Index*.md` → `Hub - *` to cross-check existing `#tier/method` and `#tier/package` notes before Playbook or skill distillation. | After [`/xlearn`](../xlearn/SKILL.md) updates the Elastic Recursive Playbooks (`Tier 1–3`) (or [`/xcreate-skill`](../xcreate-skill/SKILL.md) passes Tier 3 `audit_engine.py --platform skill`), mint/update converged atomic notes in `VAULT_ROOT` and run `verify_vault_graph.py --strict --hub-counts`. |
| **`/xsync /xobsidian`** | Resolve `VAULT_ROOT` alongside the workspace relation set. | **Transactional Dual Verification**: Synchronize repo docs AND matching atomic notes / `Hub - *` tables (updating `updated:`), then execute in order: (1) [`audit_workspace_docs.py`](../xsync/scripts/audit_workspace_docs.py) on the repo workspace → (2) `audit_workspace_docs.py "<VAULT_ROOT>" --include-obsidian` (add `--files` to scope touched notes) → (3) `verify_vault_graph.py --vault "<VAULT_ROOT>" --strict --hub-counts` → clear `DIRTY_IN_SESSION` in `xboost_state.md` **ONLY after all 3 gates exit `0`**. |
| **`/xocr /xobsidian`** *(or auto-triggered on PDF/image sources)* | Resolve `VAULT_ROOT` and run [`/xocr`](../xocr/SKILL.md) ([`../xocr/scripts/ocr_runner.py`](../xocr/scripts/ocr_runner.py)) on target PDF papers, technical reports, or image tables (`garble_ratio == 0.0`). | Distill `extracted_document.md` and `table_p*.csv` into atomic vault notes (`#tier/method`, `#tier/asset`) + `Hub - *.md` tables with `0%` glyph/encoding corruption (`garble_ratio == 0.0`) or collapsed tables, then run `verify_vault_graph.py --strict --hub-counts`. |
| **`/xobsidian /xultra`** *(or with `run_workflow`, active `/swarm`, or a multi-milestone team)* | Resolve `VAULT_ROOT` → Parallel read-only 2-Hop Scouts (`workspace:"inherit"` in `/swarm`) inspect candidate `Hub - *.md` constellations (or jump directly to known Hubs) and share receipts via `#seq` / `fork:"<member>"` so peers avoid repeating Hop 0/1 reads. | Lock a **Pre-Assigned Bridge Matrix** in the [`/xultra`](../xultra/SKILL.md) Shared Seam Header (assigning each target note a guaranteed-unique `[[wikilink]]` neighbor signature before spawning builders); under `run_workflow` or `/swarm`, 2-Hop scouts run read-only (`workspace:"inherit"`), while **strictly 1 designated Vault Writer** (never Coordinator inline in `/swarm`) updates `Hub - *.md` tables, `00 *Index*.md` node counts, & `.obsidian/graph.json`, followed by `verify_vault_graph.py --strict --hub-counts` (`exit 0`). Multi-milestone team agents never write `VAULT_ROOT` incidentally; the main agent ratchets their landed outputs as that single writer unless an approved [`/xrelay`](../xrelay/SKILL.md) contract explicitly targets a vault file with consent. |

---

## 5. Completion Checklist

- [ ] **Dynamic Vault Resolution**: Located `VAULT_ROOT` and `00 *Index*.md` via deterministic Tier-1 ranking or Tier-2 `obsidian.json` (blank paths rejected) with zero hardcoded paths.
- [ ] **2-Hop Navigation & Durable Boundary**: Traversed `00 *Index*.md` → `Hub - *.md` → Atomic Nodes without blind full-vault dumping, keeping volatile repo state out of the vault.
- [ ] **Hub, Freshness & Hop-0 Index Synchronized**: Updated `updated:` frontmatter on touched notes, linked every new/relocated atomic note in its parent `Hub - *.md` table, and matched Hub + `00 *Index*.md` node counts against `--hub-counts`.
- [ ] **Graph Integrity & Dual Verification Passed**: Confirmed `exit 0` from `python -B "<SKILL_DIR>/scripts/verify_vault_graph.py" --vault "<VAULT_ROOT>" --strict --hub-counts` (and all 3 transactional `/xsync /xobsidian` gates before clearing `DIRTY_IN_SESSION`).
