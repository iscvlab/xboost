---
name: xpublish
description: >
  Pre-flight security/AST audit, upstream PR & review-bot convergence, QGIS Qt6 zip packaging, and GitHub/Food4Rhino/skill release framework (/xpublish, /xpublish-audit, /xpublish-qgis, /publish).
  Use when running /xpublish, scanning secrets/paths, shipping PRs, packaging QGIS zips, or auditing global skills.
  Do NOT use for workspace doc sync (/xsync) or authoring skills (/xcreate-skill).
---

# Unified Publishing, Pre-Flight Audit & Upstream PR Framework (`/xpublish`)

> **Scope**: Deterministic pre-flight security/AST/privacy auditor, diff-scoped upstream PR verifier, and reproducible release packager across GitHub, Official QGIS Plugin Portal, McNeel Food4Rhino/YAK, and global AI agent skills (`/xpublish`, aliases `/xpublish-audit`, `/xpublish-qgis`, `/publish-audit`, `/publish-qgis`, `/publish`).  
> **Core Invariants**: `0` leaked secrets (high-entropy credential signatures), `0` hardcoded user paths (`Dual-OS` + WSL), `0` unsafe AST calls, diff-isolated `--platform pr` hygiene (`PAT-GIT-01` `LF`/`CRLF` parity), `≤ 400`-char target skill YAML + `≤ 500` lines / `≤ 20 KB` `SKILL.md` (`references/*.md < 35 KB` LF), publication-grade vector-first figures (`v1.5 §3.D`), fixed-epoch `(2026, 1, 1)` Qt6-compliant QGIS `.zip` archives, and explicit **Human-Consent Gate** before any `git push`, PR open, or external comment.  
> **Active Engine & Reference Files**: [`scripts/audit_engine.py`](scripts/audit_engine.py) • [`scripts/check_qt6.py`](scripts/check_qt6.py) • [`scripts/package_qgis.py`](scripts/package_qgis.py) • [`references/github_readme_protocol.md`](references/github_readme_protocol.md) (`v1.5`) • [`references/qgis_release_protocol.md`](references/qgis_release_protocol.md)

---

## 1. Platform Profiles, Security Gates & End-to-End Actions (`--platform`)

Engine flag `--platform`: `pr` | `github` | `qgis` | `food4rhino` | `skill` | `generic`.

| Profile | Blocking Gates (Must Fix Before Ship) | Advisory Checks | End-to-End Packaging & Shipping Protocol |
| :--- | :--- | :--- | :--- |
| **`pr`**<br>*(Upstream PR)* | **Diff-scoped (`git diff` added lines/files)**: secrets, Dual-OS/WSL paths, AST/Flake8, new binaries (outside `test*/fixture*`/LFS), `CRLF`/mode flip, dirty untracked debris, placeholder git author, **unpushed ancestry leaks (`R_pub/<base>..HEAD`)** | PR template parity (`--pr-body`); archives `> 1 MiB`; rebase `AuthorDate` skew (`> 24h`); `author.name` drift; multi-commit ancestry notice; review-bot convergence | Follow [`github_readme_protocol.md`](references/github_readme_protocol.md) (`§6`): Dual-Credit Fork, Owner PR Template Precedence, `Fixes #N` vs. `Part of #N`, `UTF-16LE` clipboard, explicit **Human-Consent Gate** before `git push`/PR/comments, and Review-Bot cap (`≤ 2–3` rounds once `0` blockers remain). |
| **`github`**<br>*(Public Repo)* | Secrets, Dual-OS/WSL paths, **missing `LICENSE`**, Python AST/Flake8, orphan `160000` gitlinks, **unpushed ancestry leaks (`R_pub/<base>..HEAD`)** | Missing `README.md`; debris; tracked binaries/`> 1 MiB` archives; root SemVer drift; `CITATION.cff` v1.2.0; `--academic` FAIR checks; unverified `Published`/`LIVE`/`1-click install` claims; multi-commit notice | Follow [`github_readme_protocol.md`](references/github_readme_protocol.md) (`v1.5`, `§1–§5`, `§7–§8`): `20-block` Unicode bars, White-Mode Mermaid, vector-first figures (`§3.D`), `<details>`, and consent-gated profile sync. |
| **`qgis`**<br>*(QGIS Portal)* | Secrets, paths, unescaped `%` / missing keys in `metadata.txt`, missing `def classFactory(iface)`, Qt6 AST errors ([`check_qt6.py`](scripts/check_qt6.py)), Flake8, unsafe AST | Debris; tracked binaries/`> 1 MiB` archives; SemVer drift; missing `icon.png`/`icon.svg`; Qt6 warnings; bare `except Exception: pass` without `# nosec B110` | Run [`package_qgis.py`](scripts/package_qgis.py) (`--bump patch\|minor\|major`) & follow [`qgis_release_protocol.md`](references/qgis_release_protocol.md) (consent-gated tag push & portal upload). |
| **`food4rhino`**<br>*(Rhino / GH)* | Secrets, paths, **no compiled `.gha`/`.dll`**, unsafe AST | Missing sample `.gh` canvas | Verify compiled `.gha`/`.dll` and sample `.gh` canvas before upload. |
| **`skill`**<br>*(Global Skill)* | Malformed frontmatter; invalid `name`; `description > 1024`; `SKILL.md > 35 KB` or `> 750 L`; body after frontmatter `> 24,000 B` (host truncates); secrets/paths; `\` / broken / tracked → untracked relative links; orphan `160000` gitlinks; self-nesting; `SyntaxError`/unsafe AST in `scripts/*.py` | Workspace `.agents/skills/` silo; `description > 500` (`≤ 400` target); `SKILL.md > 500 L` or `> 20 KB`; `references/*.md > 35 KB`/CRLF; unmatched `#heading` anchors (GitHub-style slug); missing `Do NOT use for...`; `disable-model-invocation: true`; Bucket 3/plan/model leaks, Gate 3 equations, raw LaTeX, HTML in Mermaid, unscoped `add -A` docs, persona strings; late/missing bytecode/UTF-8 header | Enforce 5-Gate Falsification in [`/xcreate-skill`](../xcreate-skill/SKILL.md) & [`/xlearn`](../xlearn/SKILL.md); commit locally to `<GLOBAL_SKILLS_ROOT>` (zero `git push` without consent). |
| **`generic`**<br>*(Deliverable)* | Secrets, paths, unsafe AST, Flake8 | Build debris; tracked binaries/`> 1 MiB` archives; root SemVer drift; `CITATION.cff` keys; missing `README`/`LICENSE` | Clean blocking issues and scratch debris before handoff. |

Public-claim **vocabulary** (`LIVE`, `REGISTERED`, `PREPARED`, `IN PIPELINE`, `DRAFT`) is owned by [`/xsync`](../xsync/SKILL.md). This skill advises on unverified `Published` / `LIVE` / `1-click install` claims in README files.

---

## 2. 6-Pillar Security, Quality & Packaging Architecture

1. **High-Entropy Secret & Dual-OS Privacy Gate (`0` Leaks)**:
   - Scans `pat.finditer()` multi-token lines (+ head/tail `64 KiB` on oversized minified lines) against high-entropy signatures (AWS `AKIA`/`ASIA`, GitHub PATs, OpenAI, Anthropic, Google AI, HuggingFace, PyPI, GitLab, NPM, Stripe, SendGrid, Discord, Telegram, 3-segment Bearer JWT, RSA/SSH/PKCS#8 keys, DB URIs incl. Redis/AMQP/MSSQL). Blocking secrets require `# audit:ignore-pattern <reason>` (never `# pattern` comments or `# nosec`).
   - **Dual-OS + WSL Path Invariant**: Blocks hardcoded home paths (`C:\Users\<user>`, `/mnt/<drive>/users/<user>`, `/Users/<user>/`, `/home/<user>`), enforcing dynamic resolution (`%USERPROFILE%`, `%APPDATA%`, `~`, `<SKILL_DIR>`).
2. **Python AST Vulnerability & Bytecode Inspector**:
   - Resolves `import`/`from ... import ... as ...` aliases and dotted calls to block `eval()`, `exec()`, `compile()`, `builtins.eval`, `os.system()`, `subprocess.*(..., shell=True)`, `pickle.load*()`, unsafe `yaml.load()`, and `tempfile.mktemp()`, with `# nosec`-honoring advisories for `torch.load()` (without `weights_only=True`) and `urllib.request.urlopen()`.
3. **Diff-Scoped PR & Public-Push Commit Ancestry Gate (`--platform pr` / `--platform github`)**:
   - Restricts secret, path, AST, and Flake8 checks strictly to added/modified `git diff` lines on `--platform pr`; enforces worktree cleanliness, `LF`/`CRLF` & `100644` parity, non-placeholder author, `AuthorDate` freshness (`--reset-author`), and PR template parity (`--pr-body`).
   - **Commit Ancestry Gate (`R_pub/<base>..HEAD`)**: Resolves `<ancestry_base>` (`--base-ref` or `git merge-base HEAD` across `@{upstream}`, `upstream/main`, `upstream/master`, `origin/main`, `origin/master`, `origin/develop`, `main`, `master`, `develop`; capped at `200` commits / `5 MiB`) to block deleted credential/key files (`.env`, `*.pem`, `*.key`, `id_rsa`, `credentials.json`) and ancestor-commit secrets or home paths.
4. **Agent Skill Invariant Enforcer (`--platform skill`)**:
   - Enforces `<GLOBAL_SKILLS_ROOT>`, budgets (`description ≤ 400` target / `≤ 500` adv; `SKILL.md ≤ 500 L` & `≤ 20 KB` adv [`> 750 L` / `> 35 KB` / body `> 24,000 B` blocking]; `references/*.md < 35 KB` LF), POSIX & Git-tracked relative links (no broken/untracked targets or orphan `160000` gitlinks), zero raw LaTeX outside code/display math, zero HTML tags in Mermaid fences, zero unscoped `add -A` doc footguns, zero Bucket 3/plan/model leaks or Gate 3 equations, and top-level `sys.dont_write_bytecode = True` before non-stdlib imports.
5. **Deterministic Platform Packagers**:
   - **QGIS (`--platform qgis`)**: [`scripts/check_qt6.py`](scripts/check_qt6.py) (scoped enums, `QAction`/`QDesktopWidget`, `exec_()` gated on `qgisMaximumVersion>=4.0` / legacy `supportsQt6=True` / `--qt6-strict`) + [`scripts/package_qgis.py`](scripts/package_qgis.py) (5-rung slug, SemVer bumper, `tests/` & scanner-config stripper, fixed-epoch `(2026, 1, 1)` single-root `.zip`; spec in [`references/qgis_release_protocol.md`](references/qgis_release_protocol.md)).
   - **GitHub / PRs (`--platform github` / `pr`)**: Visual hierarchy, Mermaid/static figures (`§3.D`), Dual-Credit Fork, Human-Consent Gate, and bounded Review-Bot convergence in [`references/github_readme_protocol.md`](references/github_readme_protocol.md).
6. **Debris, Manifest Parity & FAIR Readiness**:
   - Flags OS/build debris, tracked binaries/`> 1 MiB` archives (exempting `food4rhino`, LFS, wrappers, `test*/fixture*`), root SemVer drift (skipping private JS/Cargo workspaces/dynamic versions), `CITATION.cff` v1.2.0 gaps, and opt-in `--academic` FAIR advisories.

---

## 3. Deterministic CLI Execution

Run the bundled scripts with `python -B` relative to this skill's directory (`<SKILL_DIR>`):

### A. Universal Pre-Flight Audit Engine ([`scripts/audit_engine.py`](scripts/audit_engine.py))

```bash
# Audit any target profile (pr | github | qgis | food4rhino | skill | generic):
python -B "<SKILL_DIR>/scripts/audit_engine.py" <target_dir> --platform <pr|github|qgis|food4rhino|skill|generic>
python -B "<SKILL_DIR>/scripts/audit_engine.py" --self-test
```

*Optional Flags*:
- `--base-ref <git_ref>`: Explicit git base ref for `--platform pr` diff comparison and `--platform pr` / `--platform github` commit-ancestry auditing (`<base>..HEAD`).
- `--full-history`: Scan full commit history including the root commit (`git log --root -p`, safely bounded) on `--platform pr` / `--platform github` so root-commit secrets are auditable on demand.
- `--init-pr-body <output.md>` *(alias `--extract-pr-template`)*: Extract the upstream repo's PR template (with `<!-- ... -->` comments stripped) into a ready-to-fill starter file before drafting a PR.
- `--pr-body <draft_pr_body.md>`: Verify draft PR body headings (`^#{1,4}`) and task-list checkboxes (`- [x]`) against the upstream repository's `.github/pull_request_template.md` (`--platform pr`).
- `--skip-flake8` / `--skip-qt6`: Bypass Flake8 or Qt6 AST check when unavailable.
- `--qt6-strict`: Escalate Qt5 `exec_()` calls to Blocking errors during `--platform qgis` audits even without `qgisMaximumVersion>=4.0` (or legacy `supportsQt6=True`) in `metadata.txt`.
- `--academic`: Emit opt-in FAIR / research-release advisories (`CITATION.cff` v1.2.0, `CONTRIBUTING.md`, code-conditioned CI & test-suite checks, and neutral factual git commit-span telemetry).
- `--self-test`: Execute built-in stdlib `A_pos ∧ A_neg` regression fixtures (`< 200 ms`).

### B. QGIS Qt6 Checker & Deterministic ZIP Packager ([`scripts/check_qt6.py`](scripts/check_qt6.py) & [`scripts/package_qgis.py`](scripts/package_qgis.py))

```bash
python -B "<SKILL_DIR>/scripts/check_qt6.py" "<plugin_dir>"          # add --qt6-strict or --self-test
python -B "<SKILL_DIR>/scripts/package_qgis.py" "<plugin_dir>" --bump patch
```
*(See [`references/qgis_release_protocol.md`](references/qgis_release_protocol.md) for representative Qt6 enum migration patterns, 5-rung package slug ladder, and `plugins.qgis.org` upload steps).*

---

## 4. Composable XBoost Skill Combinations (`/xpublish` × `/x*` × `/browser`)

| Chained Command | End-to-End Execution Synergy |
| :--- | :--- |
| **[`/xdeep-research`](../xdeep-research/SKILL.md) [`/xboost`](../xboost/SKILL.md) [`/xultra`](../xultra/SKILL.md) `/xpublish`** *(+ optional `/browser`)* | **End-to-End Upstream PR & Release Pipeline**:<br>1. **Fetch & Triage (`Law 1 API/CLI` + Bounded `/browser`)**: Inspect `CONTRIBUTING.md`, issue comments, and open PRs via GitHub API/CLI (`gh`, `urllib`); use `/browser` (`< 30s`) only for authenticated web sessions or DOM/diagram inspection.<br>2. **Build & Verify ([`/xboost`](../xboost/SKILL.md) [`/xultra`](../xultra/SKILL.md))**: Implement minimal surgical fix on a feature branch (`MPLBACKEND=Agg`) + Blind Critic audit.<br>3. **Pre-Flight & Consent-Gated Ship (`/xpublish --platform pr`)**: Run `audit_engine.py <repo> --platform pr`, verify `Fixes #N` vs. `Part of #N` ([`references/github_readme_protocol.md`](references/github_readme_protocol.md) `§6.D`), present the draft PR/comment & diff for **explicit user approval before any `git push`, PR open, or external post**, and converge inline + `outside_diff_range_comments` review-bot feedback (`@coderabbitai`) in `≤ 2–3` rounds once `0` blockers remain. |
| **`/xpublish` + [`/xsieve`](../xsieve/SKILL.md)** | **System 1 Public Claim Verifier**: Pairs `audit_engine.py` with [`/xsieve`](../xsieve/SKILL.md) (warm `xsieve_triage` MCP first; CLI fallback `laya_triage.py --mode contradiction --profile auto` — never `nano`, which disables Stage 1 NLI) to verify that `LIVE` / `REGISTERED` / `PREPARED` claims in READMEs match verifiable receipts. |
| **`/xpublish` + [`/xultra`](../xultra/SKILL.md)** | **Adversarial Release Gatekeeper (`Maker ≠ Checker`)**: Runs Law 1 `audit_engine.py` first; scales multi-package/skill audits via Tier 3 `run_workflow` (`call_tool` / fault-isolated `parallel()`, `model="inherit"`) or Tier 4 active `/swarm` (single-call `add{tasks:[...]}` with `model` unset; Coordinator delegates `audit_engine.py` sweeps and global checks to `@verifier`), gating release on independent Refutation-First verification. |
| **`/xpublish` + [`/xlearn`](../xlearn/SKILL.md)** | **Post-PR & Release Playbook Ratchet**: After shipping an upstream PR or package release, distills review-bot lessons (`GOV-*`) and benchmark receipts into Tier 2 domain Playbooks and `COMPOUND_LEARNING_PLAYBOOK.md` via [`/xlearn`](../xlearn/SKILL.md). |
| **`/qgis /xpublish`** | **Live QGIS → Official Portal Release Handoff**: Transitions from live QGIS MCP plugin testing (`/qgis`) directly to `audit_engine.py --platform qgis` and `package_qgis.py --bump patch`. |

---

## 5. Exit Verdict Contract

`audit_engine.py` prints a structured Pre-Flight Audit Scorecard and exits `0` **only** on **`VERDICT: PASS`** (`0` Blocking; address or justify Advisories). Timed-out subprocess checks emit `SKIPPED` + **`VERDICT: INCOMPLETE`** (non-zero exit), and any Blocking finding emits **`VERDICT: FAIL`** (non-zero exit).
