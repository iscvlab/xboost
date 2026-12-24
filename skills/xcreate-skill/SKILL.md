---
name: xcreate-skill
description: >
  Author (Mode A/B), audit standalone, and land user-approved Tier B global agent skill upgrades with 5-Gate laws (/xcreate-skill, /create-skill).
  Use when creating, distilling, auditing, or landing approved global skills.
  Do NOT use for Playbook ratcheting or Tier B candidate falsification/Blind Critic vetting (/xlearn), doc sync (/xsync), or releases (/xpublish).
---

# Universal Skill Creator & Law Auditor (`/xcreate-skill`)

Author, distill, evolve, and verify portable global agent skills across **any AI coding agent (cloud, IDE, CLI, or local LLM)** on Windows, macOS, and Linux.

Core pillars:
1. **[`/xboost`](../xboost/SKILL.md) Lifecycle**: Red Invariant Gate → Ponytail × 5-Gate Filter → Dual-OS Surgical Build → 3-Tier Verification.
2. **Progressive-Disclosure Skill Craft**: Front-loaded triggers, single-source-of-truth (`SSOT`) pointers, and tight context budgets (`≤ 20 KB` / `≤ 500` lines).
3. **5-Gate Universal Law Falsification**: Pre-proposal `Archetypes A × B × C` stress testing and 9-point mathematical boundary auditing ([`references/universal_law_gates.md`](references/universal_law_gates.md)).
4. **Cross-Platform Globalization**: Cloud-synced real directories, Dual-OS POSIX paths, and zero-breakage sync.

---

## 1. Scope & Globalization Policy

Every reusable skill resides in the Global Agent Skills Root (`<GLOBAL_SKILLS_ROOT>/<skill-name>/`, e.g., `~/.agents/skills/` or `~/.<agent>/config/skills/`), never siloed inside a single repo's `.agents/skills/`.

- **Real Directories Only**: On Windows where the global root is an NTFS junction to cloud storage (`OneDrive`), create **real directories** inside `skills/<name>/` — never nested secondary junctions (IDE watchers and Node.js globbers skip recursive reparse points).
- **Global Git Ledger (Path-Scoped, Local-Only)**: When `<GLOBAL_SKILLS_ROOT>` is git-tracked, inspect status, mark any newly linked relative target intent-to-add (`git -C "<GLOBAL_SKILLS_ROOT>" add -N -- "<new-rel-path>"`) before Tier 3 when updating a tracked skill (satisfying `audit_engine.py`'s tracked-link coherence gate without prematurely staging contents), then stage and commit strictly the modified skill path(s) after Tier 3 exits `VERDICT: PASS` (never unscoped `add -A` staging, and never run `git push` without explicit user approval):
  ```bash
  git -C "<GLOBAL_SKILLS_ROOT>" status --short
  git -C "<GLOBAL_SKILLS_ROOT>" add -- "<skill-rel-path>" && git -C "<GLOBAL_SKILLS_ROOT>" commit -m "feat(skills): update <skill-name>"
  ```

---

## 2. Ingestion Modes (`Mode A`, `Mode B`, `Mode C`)

- **Mode A — Session Distillation (*"Make this a new skill"*)**: Reads `transcript.jsonl` (falling back to the matching line in `transcript_full.jsonl` when `truncated_fields` is present), extracts verified commands/tool calls/schemas, strips debugging detours, and packages a repeatable skill.
- **Mode B — Greenfield Architecture (*"Create a skill for X"*)**: Builds a skill from an API, SDK, or standard via a 3-question interview (`Intent`, `Tools/Inputs/Outputs`, `Edge Cases`).
- **Mode C (`Tier B` Landing) — Candidate Vetting Delegated to [`/xlearn`](../xlearn/SKILL.md)**: Post-session Playbook ratchets (`Tier A`) and global skill candidate falsification + Blind Critic gating (`Tier B`) are owned by [`/xlearn`](../xlearn/SKILL.md). Once a surviving universal law receives explicit user approval, return to §3 (`Mode C`) to land the edit and run Phase 4 verification.

---

## 3. The 4-Phase Skill Lifecycle

`Phase 1 (Red Invariant Gate & Structural Probes)` → `Phase 2 (Ponytail, 3-Bucket & 5-Gate Falsification)` → `Phase 3 (Dual-OS Build: ≤ 500 L / ≤ 20 KB, LF UTF-8)` → `Phase 4 (3-Tier Verification & audit_engine.py)`

### Phase 1: The Red Invariant Gate
1. **Red Agent Failure Mode**: What concrete defect does the agent commit without this skill or rule?
2. **Invocation Mode**:
   - **Model-Invoked (Default)**: `description` (`≤ 400` chars target) with leading words, positive triggers, and `Do NOT use for...`.
   - **User-Invoked**: Set `disable-model-invocation: true` (still keep a 1-line `description`). Warning: this strips the skill from the agent's `<skills>` catalog — use only for manual commands.
3. **Structural Probes (`A_pos ∧ A_neg`)**: Define positive standalone (`A_pos`), multi-skill chain parity, and out-of-scope rejection (`A_neg`) probes so the skill triggers cleanly, composes without seam drift, and never falsely triggers or breaks.

### Phase 2: Ponytail Filter, 3-Bucket Numerics & 5-Gate Falsification

#### A. Ponytail Filter (Rungs 1–4)
- **Rung 1 (YAGNI / No-Op)**: Delete any rule the model already obeys by default (`No-Op`).
- **Rung 2 (SSOT Reuse)**: If native tools, MCP servers, or an owner skill already cover it, link to the owner (`` `../<owner>/SKILL.md` ``) instead of duplicating prose.
- **Rung 3 (Archetype)**: Pick **Workflow** (ordered steps), **Task Toolkit** (independent actions), or **Reference** (peer rules).
- **Rung 4 (Code vs. No-Code)**: Default to **Pure Instruction**. Add `scripts/<name>.py` only for deterministic, domain-agnostic stdlib parsing/auditing (`argparse`, `pathlib`, `json`, `re`, `ast`).

#### B. Core Invariant 1 — 3-Bucket Numeric Litmus Test
1. **Bucket 1 — Physical / Platform Constants (Keep & Cite)**: Runtime/model bounds (`512`-tok `ModernBERT` window, `< 30s` sync timeout, `2-Hop` GraphRAG diameter, `≤ 400`-char YAML description target, `≤ 500`-line / `≤ 20 KB` `SKILL.md` budget, `24,000 B` host preloaded-body cap after frontmatter, 1-level `references/*.md < 35 KB` under the `46,080 B` `read_file` cap).
2. **Bucket 2 — Per-Window Working-Set Bounds (Keep Per Window)**: Single-thread caps (e.g., [`/xbrief`](../xbrief/SKILL.md) `8`-file Pass-B cap) paired with [`/xultra`](../xultra/SKILL.md) horizontal scaling.
3. **Bucket 3 — Arbitrary Quotas, Snapshot Counts, Billing Plans & Plumbing Leaks (Forbidden)**: Never hardcode fixed subagent counts (`3+2`, `4–12`, `2–4 scouts`), arbitrary word/line caps (`≤ 150 words`), transient dataset row counts, personal hardware/persona strings, subscription/billing plan tiers, volatile model codenames/API inference knobs, or duplicated host runtime plumbing *(explicitly carving out live host tool parameter enums such as `Model="inherit"|"flash_lite"|"flash"|"pro"`, `TypeName`, and `workspace`, which remain allowed as contract schema parity)*.

#### C. Core Invariant 2 — 5-Gate Universal Law Falsification Protocol
Every rule, equation, or probe distilled into a global skill must pass all 5 gates in order. Load the canonical 5-Gate Protocol, Counter-Paradigm Stress Checks (§2), and 9-Point Mathematical Boundary Table in **[`universal_law_gates.md`](references/universal_law_gates.md)** before proposing or editing any global law.

### Phase 3: Dual-OS Surgical Execution

#### 1. Blueprint & YAML Frontmatter (`≤ 500` Lines, `≤ 20 KB`, `≤ 400`-Char Description)
```text
skill-name/
├── SKILL.md              ← Frontmatter + Core Steps & Invariants (≤ 500 lines, ≤ 20 KB, LF UTF-8)
├── references/           ← 1-level on-demand deep matrices (< 35 KB LF, relative pointers)
└── scripts/              ← Universal, domain-agnostic stdlib CLI helpers
```

```yaml
---
name: [lowercase-hyphenated-name-max-64-chars]
description: >
  [Leading-word 1-sentence summary]. Use when [triggers & slash commands]. Do NOT use for [exclusions].
---
```
Standardize strictly on `name` and `description` (plus optional `disable-model-invocation: true`); omit non-standard keys like `argument-hint`.

#### 2. Dual-OS, Shell Escaping & Python Script Header Standards
- **POSIX Links & LF UTF-8**: Zero backslashes (`\`) in Markdown links; UTF-8 with LF (`\n`) endings; zero hardcoded user paths (`C:\Users\<User>\...` or `/Users/<user>/...` — use relative paths, `~/`, `$env:USERPROFILE`, `%APPDATA%`).
- **Backtick Safety**: Inside double-quoted `python -c "..."` one-liners, never write literal backticks `` ` ``; use `\x60` in regexes.
- **Split Python Script Header Standard (`scripts/*.py`)**:
  1. **Module Top-Level Bytecode Guard**: Place `sys.dont_write_bytecode = True` at **module top-level** (immediately after stdlib `import sys`, before non-stdlib/sibling imports) so imports never write `__pycache__/` debris.
  2. **`main()`-Scoped UTF-8 Reconfigure**: Place `sys.stdout.reconfigure(encoding="utf-8")` strictly inside **`main()` / `if __name__ == "__main__":`** (never at module top-level, avoiding pytest/MCP stream mutation — matching [`/xboost`](../xboost/SKILL.md)). Pass `encoding="utf-8", errors="replace"` to all `subprocess.run(..., text=True)` calls.

### Phase 4: 3-Tier Verification

`Tier 1 (YAML, Byte, Line & Mermaid Lint)` → `Tier 2 (5-Gate, Anti-Hardcode, Sibling Parity & Live CLI Probe)` → `Tier 3 (audit_engine.py --platform skill)`

- **Tier 1 (Static Lint)**: `name` matches `^[a-z0-9-]+$` (`≤ 64` chars) and folder name; `description` `≤ 400` chars target (`≤ 500` advisory, `1024` hard max) with triggers + `Do NOT use for...`; `SKILL.md` is **`≤ 500` lines AND `≤ 20 KB`** (`> 20 KB` triggers density bloat advisory; body after frontmatter `> 24,000 B` blocks); `references/*.md` stay 1-level deep, `< 35 KB`, LF UTF-8 (`0` CRLF); zero raw LaTeX symbol macros (`\rightarrow`, `\times`, `\approx`) outside code spans/display math; zero HTML tags (`</?(?:br|b|i|span|div|strong|em)\b`) inside fenced `mermaid` blocks (math inequalities like `< 35 KB` remain valid).
- **Tier 2 (5-Gate, Anti-Hardcode, Sibling Parity & Live CLI Probe)**:
  - Verify global location, zero Bucket 3 quotas/plan leaks, zero excluded-skill or legacy tool refs, and zero Gate 3 anti-patterns.
  - Scan `.md`/`.py`/`.sh`/`.json` via the canonical `PATH_PATTERNS` and `SECRET_PATTERNS` in [`audit_engine.py`](../xpublish/scripts/audit_engine.py) (never duplicate stale regexes).
  - **Dynamic Sibling CLI/MCP Parity**: Whenever a skill cites sibling script flags, modes, or MCP tool schemas, verify them live against the sibling's `--help` / tool schema (never hardcode sibling flags inside the universal auditor).
  - For every modified/new `scripts/*.py`: run `python -B -m flake8 --max-line-length=120 <script.py>` (`0` issues), `python -B <script.py> --help` (`exit 0`), `python -B <script.py> --self-test` when modifying auditor scripts, and live **`A_pos ∧ A_neg`** probes (`0 Blocking` on valid edge cases; catches synthetic defects).
- **Tier 3 (Pre-Flight Engine)**:
  ```bash
  python -B "<SKILLS_ROOT>/xpublish/scripts/audit_engine.py" "<SKILLS_ROOT>/<skill-name>" --platform skill
  ```
  Must exit **`VERDICT: PASS`** (`0` blocking, `0` unaddressed advisories; never `VERDICT: INCOMPLETE`) before committing locally.

---

## 4. Composable Ecosystem Chaining (`/xcreate-skill × /x*`)

| Chained Command | Execution Upgrade |
| :--- | :--- |
| **`/xcreate-skill` + [`/xlearn`](../xlearn/SKILL.md)** | `/xlearn` runs the 5-Step Pre-Proposal Sieve and Blind Critic; after user approval, `/xcreate-skill` applies the edit and runs Phase 4. |
| **`/xcreate-skill` + [`/xdeep-research`](../xdeep-research/SKILL.md)** | Locks pinned SDKs/specs in Wave 1 before drafting Mode B tool skills (`0` hallucinated flags). |
| **`/xcreate-skill` + [`/xboost`](../xboost/SKILL.md)** | Applies Red → Green engineering for stdlib `scripts/*.py` helpers and live `A_pos ∧ A_neg` verification. |
| **`/xcreate-skill` + [`/xultra`](../xultra/SKILL.md)** | **3-Wave Adversarial Audit (`Maker ≠ Checker`)**: Wave 1 authors/auditors run with `Model="inherit"` (`invoke_subagent`) or `model` unset (`swarm{action:"add"}`, Stop-When-Done once scoped checks pass); inside an active `/swarm`, Coordinator delegates `audit_engine.py` sweeps and edits to dedicated workers. Wave 2A dispatches a read-only Refutation-First Blind Counter-Domain Critic (`TypeName="research"` or peer `@verifier` across `Archetypes A × B × C`: `REMOVE` vs. `SURGICAL FIX`). Obtain explicit user consent for Tier B global edits before Wave 2.5 author landing and verifier re-audit. |
| **`/xcreate-skill` + [`/xsync`](../xsync/SKILL.md)** | Sweeps sibling skills sharing modified flags, modes, or `UL` IDs for zero cross-skill drift. |
| **`/xcreate-skill` + [`/xobsidian`](../xobsidian/SKILL.md)** *(Strict Opt-In)* | Never touch any vault without `/xobsidian`; when chained, ratchet `#tier/method` or `#tier/package` notes after Tier 3 passes (`BROKEN=0`, `ORPHANS=0`, `DUP_NEIGHBOR_GROUPS=0`). |

---

## 5. Summary Rubric

Report: (1) **Pruned vs. Approved Universal Laws** *(Mode C / Tier B)*, (2) **3-Domain Proof (`Archetypes A × B × C`)**, (3) clickable `file://` links to changed SSOT files, and (4) **Verification Scorecard** (`audit_engine.py`, `flake8`, live `A_pos ∧ A_neg`, Git commit).
