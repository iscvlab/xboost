# Document Slimming, Sanitization & Staged Audit Reference

Companion guide for [`SKILL.md`](../SKILL.md) and [`audit_workspace_docs.py`](../scripts/audit_workspace_docs.py).

## Table of Contents

1. [Pointer-Only Instruction Architecture](#1-pointer-only-instruction-architecture)
2. [Positive-Only Replacement and Safety-Lock Survival](#2-positive-only-replacement-and-safety-lock-survival)
3. [CLI Recipes and Matching Semantics](#3-cli-recipes-and-matching-semantics)
4. [Transactional Dual-Verification Checklist for Vault Sync](#4-transactional-dual-verification-checklist-for-vault-sync)

---

## 1. Pointer-Only Instruction Architecture

Always-loaded instruction files (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, including `.agents/AGENTS.md`) consume context every turn. Keep them pointer-only; move deep tables and narrative into linked repo SSOTs.

* **Primary-Only Raw Byte Budgets**: Measured via `stat().st_size` strictly on primary/staged `AGENTS.md`, `CLAUDE.md`, and `GEMINI.md` (never arbitrary `.md`, `SKILL.md`, or federated siblings): `> 16,384 B` (`16 KB`) Advisory, `> 24,000 B` (`24 KB`) Blocking. Override with `--max-bytes "PATH=BYTES"` (POSIX path; fails closed if missing or `<= 0`).
* **Lazy `[label](path)` vs. Eager `@[label](path)`**: Standard `[label](path)` loads on demand. `@[label](path)` expands inline in some harnesses; the auditor resolves non-code local `@[...]` refs (overlay-aware, cycle-guarded, depth `8`, `200,000 B` cap) and emits an **Advisory** when `raw_bytes + inlined_bytes > 24,000 B`.
* **`.agents/` Link Depth**: Files in `.agents/*.md` sit one level below repo root, so root links must prefix `../` (e.g., `../README.md`). Broken `.agents/` links matching `<workspace_root>/<rel>` print an explicit `../` hint.

> [!CAUTION]
> **Cross-Harness Caution**:
> 1. Host harnesses silently truncate instruction files at differing thresholds (`16 KB`–`24 KB`).
> 2. `@[label](path)` inlining and `.agents/` discovery vary across IDE, CLI, and cloud runtimes.
> 3. Keep raw instruction files `< 16 KB` with lazy `[label](path)` pointers instead of inline tables.
> 4. Keep mandatory locks inline in the active file and verify survival with `--must-keep`.

---

## 2. Positive-Only Replacement and Safety-Lock Survival

* **Positive-Only Replacement**: Rewrite active docs affirmatively—state live truth directly without repeating retired tokens in negations (avoid `"previously X, now Y"` or `"never use old Z"`). Negated mentions still pollute context and fail `--deprecated`. Keep retirement logs strictly in immutable changelogs (`CHANGELOG.md`, `HISTORY.md`, `CHANGES.md`, `RELEASES.md`) or `[ARCHIVE — SUPERSEDED]` sections.
* **Safety-Lock Survival (`--must-keep` / `--must-keep-file`)**: Pin critical locks via repeatable `--must-keep "PATH_GLOB::LITERAL"` (`**` POSIX glob) or UTF-8 `--must-keep-file` (`#` comments ignored). The auditor strips fence-aware `[ARCHIVE]`/`[SUPERSEDED]` ATX sections and `<details>` blocks, skips exact historical files, and fails closed if `0` files match or any matched file drops `LITERAL`.

| Tag | Authority & Editability | Auditor & `/xbrief` Behavior |
| :--- | :--- | :--- |
| **`[ACTIVE]`** | Live authority; editable. | Must pass `--deprecated`, `--must-keep`, link, and typography gates. |
| **`[ARCHIVE — SUPERSEDED]`** | Historical only; non-active. | Stripped from `--must-keep` active text and excluded from `/xbrief` invariants. |
| **`[FROZEN]`** | **Editability fence** (do not edit). | Kept by `--must-keep`; report conflicts with `ACTIVE_LOCKS*.md` explicitly without editing. |

---

## 3. CLI Recipes and Matching Semantics

`audit_workspace_docs.py` is strictly **read-only** (`0` `--apply`/`--plan-replace`). Targets accept positional `workspace`, `--root`, or `--workspace` (single `.md`/`.html` supported; conflicting roots exit `2`).

* **Unicode/Thai-Safe `--deprecated`**: Independent left/right ASCII alphanumeric and decimal/thousands boundaries (`y=1032` ignores `y=10320`/`y=1032.5`; `1,000` ignores `1,000,000`) while matching Thai-adjacent tokens. Combine repeatable `--deprecated`, `--deprecated-regex`, `--deprecated-file`, and `--include-fenced`. Prints every match as `rel_path:line:col [rule] snippet`.
* **Local User Paths (`--check-paths`)**: Raw-line scan flags machine paths (`C:/Users/<user>/...`, `/Users/<username>/...`, `/home/<user>/...`, `users/...`). Exact-segment allowlist exempts `<...>` placeholders and exact lowercase tokens `default`, `default user`, `public`, `shared`, `runner`, `runneradmin`, `username`, `your_username`, `yourname` (never substring or bare `user`). Advisory globally; `--check-paths` promotes to **Blocking** strictly on primary, `--files`, `--stage-map`, and `skills`-scope files.
* **Pre-Exclusion `--forbid-link-regex`**: Evaluated before scheme/placeholder exclusions across inline links, nested badges, reference defs (`[id]: url`, excluding `[^1]:` footnotes), URI autolinks, and HTML `href`/`src` (raw + decoded), with centralized `<REDACTED>` output.
* **Overlay (`--stage-map`) & Scoped Federation**: `--stage-map "STAGED_PATH:REL_PATH"` (or `::`, drive-safe lexer shared with `--mirror`, or `@manifest.json` batch manifest) dry-runs staged files across links, anchors, budgets, `@[...]` inlining, `--must-keep`, `--check-paths`, and sanitized-edition checks; under `--federated` / `--federated-scope {all,skills,docs}`, allowlisted existing sibling files inside the safe 2-level umbrella may also be overlaid read-only (promoting `--check-paths` to Blocking while preserving sibling umbrella link resolution). `--files`/`--exclude-glob` scope targets (missing/excluded `--files` fail closed). `--federated-scope {all,skills,docs,primary}` auto-enables federation for `all`/`skills`/`docs` (workspace-only for `primary`) using **raw byte SHA-256 parity** (flagging CRLF vs LF drift).
* **Decimal-Led Inline Math**: Balanced inline math starting with a coefficient followed by a LaTeX macro or math operator (e.g., `$1.2 \times D_{95} \le Z_{\text{cap}}$`) is masked as math rather than currency, while plain currency ranges (`$100 - $200`) stay untouched.
* **Sanitized-Edition Marker (`auto_doc` Only)**: `<!-- xsync:sanitized-edition reason="..." -->` in lines `1..25` (outside fences) of an `auto_doc` mirror downgrades only hash drift to Advisory; never waives explicit `--mirror`, `skills/*`, or missing files.

```bash
# 1. Slimming + lock survival + positive-only deprecated sweep
python -B "<SKILL_DIR>/scripts/audit_workspace_docs.py" "<workspace_root>" \
  --deprecated "<old_count>,<old_token>" --must-keep "AGENTS.md::<LOCK_ID>" \
  --max-bytes "AGENTS.md=24000" --check-paths

# 2. Staged dry-run overlay + pre-exclusion forbidden link policy
python -B "<SKILL_DIR>/scripts/audit_workspace_docs.py" "<workspace_root>" \
  --stage-map "<staged_root>/skills/xsync/SKILL.md::skills/xsync/SKILL.md" \
  --forbid-link-regex "(?i)internal-secret\.example" --check-paths

# 3. Scoped federation: skills-only vs docs-only raw SHA-256 parity
python -B "<SKILL_DIR>/scripts/audit_workspace_docs.py" "<workspace_root>" --federated-scope skills
python -B "<SKILL_DIR>/scripts/audit_workspace_docs.py" "<workspace_root>" --federated-scope docs
```

---

## 4. Transactional Dual-Verification Checklist for Vault Sync

Federated runs hermetically skip ancestor/sibling `.obsidian/` vaults even with `--include-obsidian` on a repo root (`0` `.obsidian/` dirs emits an Advisory). For `/xsync /xobsidian` (or `DIRTY_IN_SESSION` notes), run strictly in order:

- [ ] **Gate 1 — Repo Audit**: `audit_workspace_docs.py "<workspace_root>" ...` exits `0`.
- [ ] **Gate 2 — Vault Audit**: `audit_workspace_docs.py "<VAULT_ROOT>" --include-obsidian` (optional `--files`) exits `0`.
- [ ] **Gate 3 — Graph Gate**: `python -B "<XOBSIDIAN_SKILL_DIR>/scripts/verify_vault_graph.py" --vault "<VAULT_ROOT>" --strict` (optional `--hub-counts`) exits `0` (`BROKEN=0`, `ORPHANS=0`, `DUP_NEIGHBOR_GROUPS=0`, `UNREACHABLE_2HOP=0`, `NON_ROOT_MDS=0`, `MISSING_FM=0`).
- [ ] **Gate 4 — Clear State**: Clear `DIRTY_IN_SESSION` in `xboost_state.md` **only** after Gates 1–3 all exit `0`.
