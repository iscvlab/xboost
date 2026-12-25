"""Regression & contract tests for skills/xsync/scripts/audit_workspace_docs.py and verify_vault_graph.py."""
import sys

sys.dont_write_bytecode = True

import ast  # noqa: E402
import importlib.util  # noqa: E402
import io  # noqa: E402
import json  # noqa: E402
import re  # noqa: E402
import subprocess  # noqa: E402
from contextlib import redirect_stdout  # noqa: E402
from pathlib import Path  # noqa: E402

import pytest  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MOD_PATH = ROOT / "skills" / "xsync" / "scripts" / "audit_workspace_docs.py"
VVG_PATH = ROOT / "skills" / "xobsidian" / "scripts" / "verify_vault_graph.py"


def _load_awd():
    spec = importlib.util.spec_from_file_location("audit_workspace_docs_mod", str(MOD_PATH))
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_vvg():
    spec = importlib.util.spec_from_file_location("verify_vault_graph_mod", str(VVG_PATH))
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run_awd(*cli_args: str, cwd: Path = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-B", str(MOD_PATH), *cli_args],
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def _run_vvg(*cli_args: str, optimize: bool = False, cwd: Path = None) -> subprocess.CompletedProcess:
    py_flags = ["-B", "-O"] if optimize else ["-B"]
    return subprocess.run(
        [sys.executable, *py_flags, str(VVG_PATH), *cli_args],
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


# ---------------------------------------------------------------------------
# Preserved Existing Dormant / Legacy-Ghost Skill Federation Regression Tests
# ---------------------------------------------------------------------------
def test_dormant_skill_recognized_without_skills_json_exclude(tmp_path: Path, monkeypatch) -> None:
    """H-CON-04: skills_dormant/<name> resolves by SHA-256 without requiring skills.json['exclude']."""
    awd = _load_awd()
    host_cfg = tmp_path / "host_cfg"
    primary_skills = host_cfg / "skills"
    dormant_xmouse = host_cfg / "skills_dormant" / "xmouse"
    primary_skills.mkdir(parents=True)
    dormant_xmouse.mkdir(parents=True)
    (dormant_xmouse / "SKILL.md").write_text("---\nname: xmouse\n---\nDormant body\n", encoding="utf-8")

    ws = tmp_path / "agent-skills"
    ws_xmouse = ws / "skills" / "xmouse"
    ws_xmouse.mkdir(parents=True)
    (ws_xmouse / "SKILL.md").write_text("---\nname: xmouse\n---\nDormant body\n", encoding="utf-8")

    monkeypatch.setattr(awd, "discover_agent_skill_roots", lambda _ws: [primary_skills])
    _extra, mirrors, ghosts = awd.discover_federated_context(ws)
    assert ghosts == []
    assert any(src == dormant_xmouse / "SKILL.md" and dst == ws_xmouse / "SKILL.md" for src, dst in mirrors)


def test_legacy_ghost_skill_still_blocked(tmp_path: Path, monkeypatch) -> None:
    """Removing skills.json gating must never mask LEGACY_GHOST_SKILLS."""
    awd = _load_awd()
    host_cfg = tmp_path / "host_cfg"
    primary_skills = host_cfg / "skills"
    primary_skills.mkdir(parents=True)
    legacy_name = sorted(awd.LEGACY_GHOST_SKILLS)[0]
    dormant_legacy = host_cfg / "skills_dormant" / legacy_name
    dormant_legacy.mkdir(parents=True)
    (dormant_legacy / "SKILL.md").write_text("legacy\n", encoding="utf-8")

    ws = tmp_path / "agent-skills"
    (ws / "skills" / legacy_name).mkdir(parents=True)
    (ws / "skills" / legacy_name / "SKILL.md").write_text("legacy\n", encoding="utf-8")

    monkeypatch.setattr(awd, "discover_agent_skill_roots", lambda _ws: [primary_skills])
    _extra, _mirrors, ghosts = awd.discover_federated_context(ws)
    assert any(legacy_name in g for g in ghosts)


# ---------------------------------------------------------------------------
# G2: 3-View Newline-Preserving Masking, Exact line:col, Boundaries & Links
# ---------------------------------------------------------------------------
def test_g2_newline_preserving_line_col_after_fence_math_and_details(tmp_path: Path) -> None:
    """Verify exact 1-based file:line:col after 4-backtick fences, multiline $$, and <details>."""
    doc = tmp_path / "spec.md"
    doc.write_text(
        "# Title\n"                          # L1
        "````md\n"                           # L2
        "```\n"                              # L3 (inner 3-tick must NOT close 4-tick fence)
        "old_token \\times\n"                # L4 (inside fence -> excluded by default)
        "````\n"                             # L5
        "$$\n"                               # L6
        "a = b + c\n"                        # L7
        "$$\n"                               # L8
        "Inline `y=1032` and \\times here\n"  # L9: y=1032 at col 9, \times at col 22
        "<details><summary>More</summary>\n"  # L10
        "[dead](missing.md) and old_token\n"  # L11: link col 1, old_token col 25
        "</details>\n",                      # L12
        encoding="utf-8",
    )
    res = _run_awd(str(tmp_path), "--deprecated", "y=1032", "--deprecated", "old_token")
    assert res.returncode == 1
    out = res.stdout
    assert "spec.md:9:9 [deprecated-term]" in out
    assert "spec.md:9:21 [latex-raw-macro]" in out
    assert "spec.md:11:1 [broken-link]" in out
    assert "spec.md:11:24 [deprecated-term]" in out
    # Line 4 inside 4-backtick fence must NOT fire unless --include-fenced
    assert "spec.md:4:" not in out

    res_fenced = _run_awd(str(tmp_path), "--deprecated", "old_token", "--include-fenced")
    assert res_fenced.returncode == 1
    assert "spec.md:4:1 [deprecated-term]" in res_fenced.stdout


def test_g2_unclosed_fence_html_comment_and_heading_slugs(tmp_path: Path) -> None:
    """CODEX-06/07: balanced link stripping in headings, HTML comment & quoted fence exclusion."""
    awd = _load_awd()
    md = (
        "# [Title](a_(b).md)\n"
        "<!--\n# Phantom Comment\n-->\n"
        "> ```\n> # Quoted Fence Heading\n> ```\n"
        "```\n# Unclosed Fence Heading\n"
    )
    slugs = awd.github_heading_slugs(md)
    assert "title" in slugs
    assert "titlemd" not in slugs
    assert "phantom-comment" not in slugs
    assert "quoted-fence-heading" not in slugs
    assert "unclosed-fence-heading" not in slugs


@pytest.mark.parametrize(
    "term, text, should_hit",
    [
        ("5 โฉนด", "พื้นที่5 โฉนดเดิม", True),
        ("5 โฉนด", "จำนวน 15 โฉนด", False),
        ("5 โฉนด", "พื้นที่ 0.5 โฉนด", False),
        ("y=1032", "Active `y=1032` rule.", True),
        ("y=1032", "See y=1032.", True),
        ("y=1032", "See y=10320.", False),
        ("y=1032", "See y=1032.5.", False),
        ("LOCK-01", "Obey LOCK-010 now", False),
        ("LOCK-01", "Obey LOCK-01 now", True),
        ("-old", "Use -older flag", False),
        ("old-", "Use xold- prefix", False),
        ("1,000", "Total 1,000,000 units", False),
        ("1,032บาท", "ราคา 1,032บาท ถ้วน", True),
    ],
)
def test_g2_unicode_thai_and_numeric_boundaries(tmp_path: Path, term: str, text: str, should_hit: bool) -> None:
    """S2 + CODEX-08 + H-CON-02: Unicode/Thai/decimal/thousands boundaries."""
    (tmp_path / "doc.md").write_text(text + "\n", encoding="utf-8")
    res = _run_awd(str(tmp_path), "--deprecated", term)
    assert (res.returncode == 1) is should_hit, res.stdout


def test_g2_deprecated_repeat_file_regex_and_exact_historical(tmp_path: Path) -> None:
    """XS-02 + CODEX-09: repeatable --deprecated, literal --deprecated-file, --deprecated-regex, history-api.md."""
    (tmp_path / "history-api.md").write_text("Active legacy_v1 and 1,000,200 and tok_rx_99\n", encoding="utf-8")
    (tmp_path / "CHANGELOG.md").write_text("Historical legacy_v1\n", encoding="utf-8")
    dep_file = tmp_path / "dep_terms.txt"
    dep_file.write_text("# comment\n1,000,200\n", encoding="utf-8")
    res = _run_awd(
        str(tmp_path),
        "--deprecated", "legacy_v1",
        "--deprecated", "never_present",
        "--deprecated-file", str(dep_file),
        "--deprecated-regex", r"tok_rx_\d+",
    )
    assert res.returncode == 1
    assert "history-api.md:1:8 [deprecated-term]" in res.stdout
    assert "history-api.md:1:22 [deprecated-term]" in res.stdout
    assert "history-api.md:1:36 [deprecated-regex]" in res.stdout
    assert "CHANGELOG.md" not in res.stdout


def test_g2_balanced_links_badges_angles_refdefs_and_inline_code_skip(tmp_path: Path) -> None:
    """XS-06 + CODEX-10: balanced parens, nested badge images, <spaces>, ref-defs, footnote & inline-code skip."""
    (tmp_path / "note_(v2).md").write_text("# OK\n", encoding="utf-8")
    (tmp_path / "my note (v2).md").write_text("# Spaced\n", encoding="utf-8")
    (tmp_path / "a)b.md").write_text("# Escaped\n", encoding="utf-8")
    (tmp_path / "ok.md").write_text("# Target\n", encoding="utf-8")
    (tmp_path / "index.md").write_text(
        "[Paren](note_(v2).md)\n"
        "[Spaced](<my note (v2).md> \"title (with) paren\")\n"
        "[Esc](a\\)b.md)\n"
        "[`code_label`](ok.md)\n"
        "Inline code example `[ignored](does_not_exist.md)` and `@[inc](missing.md)`.\n"
        "[^1]: Footnote text is not a broken link\n"
        "[NOTE]: Prose colon line is not a ref-def\n"
        "[![Badge](missing_img.svg)](missing_target.md)\n"
        "[ref1]:\n  missing_ref.md\n",
        encoding="utf-8",
    )
    res = _run_awd(str(tmp_path))
    assert res.returncode == 1
    out = res.stdout
    assert "note_(v2)" not in out
    assert "my note (v2)" not in out
    assert "does_not_exist.md" not in out
    assert "Footnote" not in out
    assert "missing_img.svg" in out
    assert "missing_target.md" in out
    assert "missing_ref.md" in out


def test_g2_dummy_sync_args_backwards_compat(tmp_path: Path) -> None:
    """H-TRD-01: benchmarks/run_xboost_benchmark.py DummySyncArgs passes str deprecated & counts '✗ '."""
    awd = _load_awd()
    (tmp_path / "README.md").write_text(
        "# Doc\n[Missing](./missing_a.md)\nDeprecated: OLD_LEGACY_API_V1\n",
        encoding="utf-8",
    )

    class DummySyncArgs:
        workspace = str(tmp_path)
        include_obsidian = False
        deprecated = "OLD_LEGACY_API_V1"
        allow_latex = False
        mirror = []

    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = awd.audit_workspace(DummySyncArgs())
    assert rc == 1
    err_lines = [ln for ln in buf.getvalue().splitlines() if ln.strip().startswith("✗ ")]
    assert len(err_lines) == 2


# ---------------------------------------------------------------------------
# G3: Containment, Hermetic Vault Exclusion & @include Cycle Guard
# ---------------------------------------------------------------------------
def test_g3_containment_blocks_external_anchor_read(tmp_path: Path, monkeypatch) -> None:
    """CODEX-01: Relative link escaping workspace with #heading must be blocked BEFORE reading disk."""
    awd = _load_awd()
    outside = tmp_path / "outside.md"
    outside.write_text("# Secret Heading\n", encoding="utf-8")
    ws = tmp_path / "repo"
    ws.mkdir()
    (ws / "doc.md").write_text("[Leak](../outside.md#secret-heading)\n", encoding="utf-8")

    reads = []
    orig_rt = Path.read_text
    orig_rb = Path.read_bytes

    def _spy_rt(self, *a, **kw):
        reads.append(self.name)
        return orig_rt(self, *a, **kw)

    def _spy_rb(self, *a, **kw):
        reads.append(self.name)
        return orig_rb(self, *a, **kw)

    monkeypatch.setattr(Path, "read_text", _spy_rt)
    monkeypatch.setattr(Path, "read_bytes", _spy_rb)

    class _A:
        workspace = str(ws)
        allow_latex = True

    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = awd.audit_workspace(_A())
    assert rc == 1
    assert "[containment-violation]" in buf.getvalue()
    assert "outside.md" not in reads


def test_g3_hermetic_sibling_vault_exclusion_and_zero_vault_advisory(tmp_path: Path, monkeypatch) -> None:
    """OBS-06 + H-HOS-04 + CODEX-19: never half-ingest sibling or nested-sibling vaults; emit 0-vault advisory."""
    awd = _load_awd()
    umb = tmp_path / "umbrella"
    ws = umb / "child_repo"
    ws.mkdir(parents=True)
    (ws / "README.md").write_text("# Clean\n", encoding="utf-8")

    sib_vault = umb / "second_brain"
    (sib_vault / ".obsidian").mkdir(parents=True)
    (sib_vault / "PROTOCOL_LEAK.md").write_text("[dead](nope.md)\n", encoding="utf-8")

    sib_skill = umb / "sib_repo"
    (sib_skill / "skills" / "demo").mkdir(parents=True)
    (sib_skill / "skills" / "demo" / "SKILL.md").write_text("---\nname: demo\n---\nOK\n", encoding="utf-8")
    (sib_skill / "nested_vault" / ".obsidian").mkdir(parents=True)
    (sib_skill / "nested_vault" / "VaultDoc.md").write_text("[dead](nope2.md)\n", encoding="utf-8")

    host_skills = tmp_path / "host_skills"
    (host_skills / "demo").mkdir(parents=True)
    (host_skills / "demo" / "SKILL.md").write_text("---\nname: demo\n---\nOK\n", encoding="utf-8")

    monkeypatch.setattr(awd, "discover_agent_skill_roots", lambda _ws: [host_skills])
    extra, _mirrors, ghosts = awd.discover_federated_context(ws, include_obsidian=True, scope="all")
    assert ghosts == []
    names = {p.name for p in extra}
    assert "PROTOCOL_LEAK.md" not in names
    assert "VaultDoc.md" not in names

    res = _run_awd(str(ws), "--include-obsidian")
    assert res.returncode == 0
    assert "[no-obsidian-in-root]" in res.stdout


def test_g3_at_include_cycle_guard_and_effective_bytes_advisory(tmp_path: Path) -> None:
    """XB-03A + CODEX-17: @[label](path) cycle protection + expanded bytes advisory >24,000 B."""
    (tmp_path / "AGENTS.md").write_text("# Agents\n@[Part A](a.md)\n", encoding="utf-8")
    (tmp_path / "a.md").write_text("@[Part B](b.md)\n" + ("x" * 15000) + "\n", encoding="utf-8")
    (tmp_path / "b.md").write_text("@[Loop A](a.md)\n" + ("y" * 15000) + "\n", encoding="utf-8")
    res = _run_awd(str(tmp_path))
    assert res.returncode == 0
    assert "[inlined-bytes-cycle]" in res.stdout
    assert "[inlined-bytes-budget]" in res.stdout


# ---------------------------------------------------------------------------
# G4: Virtual --stage-map Overlay, Drive-Safe Pairs & File-Scoped --must-keep
# ---------------------------------------------------------------------------
def test_g4_stage_map_overlay_anchors_non_md_and_drive_safe_mirror(tmp_path: Path) -> None:
    """S4 + XS-01 + CODEX-12/13: staged->staged anchors override disk, non-.md staged, drive-safe pairs."""
    ws = tmp_path / "ws"
    ws.mkdir()
    (ws / "b.md").write_text("# Old Disk Heading\n", encoding="utf-8")
    (ws / "disk_unmapped.md").write_text("[New Staged](new_staged.md#staged-sec)\n", encoding="utf-8")

    stg = tmp_path / "staged"
    stg.mkdir()
    st_a = stg / "a.md"
    st_b = stg / "b.md"
    st_new = stg / "new_staged.md"
    st_py = stg / "helper.py"
    st_a.write_text("[To B](b.md#new-staged-heading)\n[To Py](scripts/helper.py)\n", encoding="utf-8")
    st_b.write_text("# New Staged Heading\n[Missing Anchor](b.md#old-disk-heading)\n", encoding="utf-8")
    st_new.write_text("# Staged Sec\n", encoding="utf-8")
    st_py.write_text("print('ok')\n", encoding="utf-8")

    # Drive-safe absolute Windows/POSIX paths in --stage-map & --mirror
    res = _run_awd(
        str(ws),
        "--stage-map", f"{st_a}:a.md",
        "--stage-map", f"{st_b}:b.md",
        "--stage-map", f"{st_new}:new_staged.md",
        "--stage-map", f"{st_py}:scripts/helper.py",
        "--mirror", f"{st_new}:{st_new}",
    )
    assert res.returncode == 0, res.stdout
    assert "old-disk-heading" in res.stdout  # Advisory broken-anchor caught against staged b.md!
    assert "occurrences /" in res.stdout

    # Duplicate logical destination fails closed
    res_dup = _run_awd(str(ws), "--stage-map", f"{st_a}:a.md", "--stage-map", f"{st_b}:a.md")
    assert res_dup.returncode == 2

    # Drive-relative Windows path rejected (CODEX-12)
    awd = _load_awd()
    with pytest.raises(ValueError):
        awd.parse_pair_spec("C:rel.md:b.md", "--mirror")
    assert awd.parse_pair_spec(r"C:\tmp\a.md:C:\tmp\b.md", "--mirror") == (r"C:\tmp\a.md", r"C:\tmp\b.md")


def test_g4_must_keep_file_scoped_archive_strip_and_frozen_preserve(tmp_path: Path) -> None:
    """S3 + CODEX-09: --must-keep rejects CHANGELOG/ARCHIVE/SUPERSEDED/missing, preserves [FROZEN]."""
    (tmp_path / "CHANGELOG.md").write_text("LOCK-ACTIVE-99\n", encoding="utf-8")
    (tmp_path / "AGENTS.md").write_text(
        "# Rules\n"
        "## [FROZEN] Core Rule\nKEEP-FROZEN-OK\n"
        "## [ARCHIVE] Old Rules\nLOCK-ACTIVE-99\n"
        "## Live Section\nLIVE-TOKEN-OK\n",
        encoding="utf-8",
    )
    res_ok = _run_awd(
        str(tmp_path),
        "--must-keep", "AGENTS.md::KEEP-FROZEN-OK",
        "--must-keep", "AGENTS.md::LIVE-TOKEN-OK",
    )
    assert res_ok.returncode == 0, res_ok.stdout

    res_arch = _run_awd(str(tmp_path), "--must-keep", "AGENTS.md::LOCK-ACTIVE-99")
    assert res_arch.returncode == 1
    assert "[must-keep-missing]" in res_arch.stdout

    res_miss = _run_awd(str(tmp_path), "--must-keep", "MISSING.md::ANY")
    assert res_miss.returncode == 1
    assert "[must-keep-unmatched]" in res_miss.stdout


# ---------------------------------------------------------------------------
# G5: Budgets, Local Paths (Runtime-Assembled), Redaction, D6 & D7 CLI
# ---------------------------------------------------------------------------
def test_g5_primary_instruction_byte_budgets_and_max_bytes_override(tmp_path: Path) -> None:
    """D2: >16,384 B advisory, >24,000 B blocking strictly on primary instruction files; scoped --max-bytes."""
    (tmp_path / "AGENTS.md").write_text("# A\n" + ("a" * 24500) + "\n", encoding="utf-8")
    (tmp_path / "regular_doc.md").write_text("# Big\n" + ("b" * 30000) + "\n", encoding="utf-8")
    res_blk = _run_awd(str(tmp_path))
    assert res_blk.returncode == 1
    assert "AGENTS.md [byte-budget]" in res_blk.stdout
    assert "regular_doc.md" not in res_blk.stdout

    res_ov = _run_awd(str(tmp_path), "--max-bytes", "AGENTS.md=26000")
    assert res_ov.returncode == 0, res_ov.stdout


def test_g5_local_paths_unicode_exact_allowlist_and_forbid_redaction(tmp_path: Path) -> None:
    """H-HOS-02 + CODEX-03/18: runtime-assembled paths, Thai combining marks, exact allowlist, 0 sentinel leaks."""
    sentinel = "SECRET_SENTINEL_TOKEN_987654"
    win_real = "C:/" + "Users/" + "Alice/doc.md"
    win_esc4 = "C:\\\\" + "\\\\" + "Users\\\\" + "\\\\" + "Bob\\\\" + "\\\\" + "file.txt"
    win_thai = "C:\\" + "Users\\" + "น้ำฝน\\" + "Desktop"
    win_def_admin = "C:\\" + "Users\\" + "DefaultAdmin\\" + "secret.txt"
    win_bare_user = "C:/" + "Users/" + "User/" + "work.md"
    mac_space = "/" + "Users/" + "Jane Doe/" + "proj"
    safe_allow = (
        "Exclude C:\\" + "Users\\" + "Default or /" + "Users/" + "Shared and /" + "home/" + "runner/work "
        "and C:/" + "Users/" + "<user>/ok and https://example.com/" + "Users/" + "Alice/profile.\n"
    )
    forbid_url = "file:///" + "C:/" + "Users/" + f"Alice/{sentinel}.pdf"

    (tmp_path / "clean.md").write_text(safe_allow, encoding="utf-8")
    res_clean = _run_awd(str(tmp_path), "--check-paths")
    assert res_clean.returncode == 0, res_clean.stdout

    (tmp_path / "leaks.md").write_text(
        f"1: {win_real}\n2: {win_esc4}\n3: {win_thai}\n4: {win_def_admin}\n5: {win_bare_user}\n"
        f"6: {mac_space}\n7: [Scan]({forbid_url})\n",
        encoding="utf-8",
    )
    # Default mode: local paths are advisory (exit 0 without --forbid-link-regex)
    res_adv = _run_awd(str(tmp_path))
    assert res_adv.returncode == 0
    assert res_adv.stdout.count("[local-path]") >= 6

    # --check-paths + --forbid-link-regex: blocking AND 0 sentinel occurrences in stdout/stderr!
    res_blk = _run_awd(str(tmp_path), "--check-paths", "--forbid-link-regex", sentinel)
    assert res_blk.returncode == 1
    assert "[forbid-link]" in res_blk.stdout
    assert sentinel not in res_blk.stdout
    assert sentinel not in res_blk.stderr


def test_g5_d6_sanitized_edition_and_d7_cli_ergonomics(tmp_path: Path) -> None:
    """D6 provenance priority + D7 --root/--workspace conflict, --files, single-file target, .agents/ hint."""
    ws = tmp_path / "repo"
    ws.mkdir()
    (ws / ".agents").mkdir()
    (ws / "docs").mkdir()
    (ws / "docs" / "GUIDE.md").write_text("# Guide\n", encoding="utf-8")
    (ws / ".agents" / "AGENTS.md").write_text("[Wrong Depth](docs/GUIDE.md)\n", encoding="utf-8")

    # .agents/ broken-link hint
    res_hint = _run_awd("--root", str(ws))
    assert res_hint.returncode == 1
    assert "prefix relative path with '../'" in res_hint.stdout

    # Conflicting --root vs --workspace fails closed
    other = tmp_path / "other"
    other.mkdir()
    res_conf = _run_awd("--root", str(ws), "--workspace", str(other))
    assert res_conf.returncode == 2

    # Single-file target & --files
    res_single = _run_awd(str(ws / "docs" / "GUIDE.md"))
    assert res_single.returncode == 0
    res_files_miss = _run_awd(str(ws), "--files", "nonexistent.md")
    assert res_files_miss.returncode == 2

    # D6: explicit --mirror MUST NOT be waived by sanitized-edition marker!
    src = ws / "src.md"
    dst = ws / "dst.md"
    src.write_text("Private text\n", encoding="utf-8")
    dst.write_text("<!-- xsync:sanitized-edition reason=\"public-safe\" -->\nRedacted\n", encoding="utf-8")
    res_exp = _run_awd(str(ws), "--files", "docs/GUIDE.md", "--mirror", f"{src}:{dst}")
    assert res_exp.returncode == 1
    assert "Mirror content drift detected" in res_exp.stdout


# ---------------------------------------------------------------------------
# G6: Raw SHA-256 Parity (LOCK_CONCERN-01), Duplicate Skill Drift & Scopes
# ---------------------------------------------------------------------------
def test_g6_raw_sha256_detects_crlf_vs_lf_and_codex15_multi_repo_skills(tmp_path: Path, monkeypatch) -> None:
    """LOCK_CONCERN-01 + CODEX-15 + D6 auto_doc waiver + --federated-scope."""
    awd = _load_awd()
    umb = tmp_path / "umb"
    umb.mkdir()
    (umb / "COMPOUND_LEARNING_PLAYBOOK.md").write_text("# Private Playbook\n", encoding="utf-8")

    repo_a = umb / "repo_a"
    (repo_a / "skills" / "demo").mkdir(parents=True)
    (repo_a / "skills" / "demo" / "SKILL.md").write_bytes(b"---\nname: demo\n---\nBody\n")
    (repo_a / "docs").mkdir(parents=True)
    (repo_a / "docs" / "COMPOUND_LEARNING_PLAYBOOK.md").write_text(
        "<!-- xsync:sanitized-edition reason=\"public-safe\" -->\n# Public Playbook\n",
        encoding="utf-8",
    )

    # Second sibling repo carrying stale copy of SAME skill 'demo' (CODEX-15!)
    repo_b = umb / "repo_b"
    (repo_b / "skills" / "demo").mkdir(parents=True)
    (repo_b / "skills" / "demo" / "SKILL.md").write_bytes(b"---\nname: demo\n---\nSTALE\n")

    host = tmp_path / "host_skills"
    (host / "demo").mkdir(parents=True)
    (host / "demo" / "SKILL.md").write_bytes(b"---\nname: demo\n---\nBody\n")

    monkeypatch.setattr(awd, "discover_agent_skill_roots", lambda _ws: [host])
    _extra, mirrors, _ghosts = awd.discover_federated_context(repo_a, scope="skills")
    assert any(dst == repo_b / "skills" / "demo" / "SKILL.md" for _s, dst in mirrors)

    # LOCK_CONCERN-01: CRLF vs LF fails raw SHA-256 parity with explicit line-ending note
    lf_f = tmp_path / "lf.md"
    crlf_f = tmp_path / "crlf.md"
    lf_f.write_bytes(b"alpha\n")
    crlf_f.write_bytes(b"alpha\r\n")
    res_crlf = _run_awd(str(repo_a), "--files", "skills/demo/SKILL.md", "--mirror", f"{lf_f}:{crlf_f}")
    assert res_crlf.returncode == 1
    assert "CRLF vs LF" in res_crlf.stdout

    # D6 auto_doc waiver on playbook mirror under --federated-scope docs
    res_d6 = _run_awd(str(repo_a), "--federated-scope", "docs")
    assert res_d6.returncode == 0, res_d6.stdout
    assert "[sanitized-edition-drift]" in res_d6.stdout


# ---------------------------------------------------------------------------
# G8: D9 verify_vault_graph.py (-B and -B -O Parity, Directed 2-Hop, Embeds)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("optimize", [False, True], ids=["normal", "opt_O"])
def test_g8_verify_vault_graph_core_and_strict_modes(tmp_path: Path, optimize: bool) -> None:
    """D9 + CODEX-25..29: identical behavior under -B and -B -O, directed 2-Hop, pipes, embeds, FM, flat."""
    # 1. Missing & empty vault fail closed (exit 1 even under -O!)
    assert _run_vvg("--vault", str(tmp_path / "missing"), optimize=optimize).returncode == 1
    empty_v = tmp_path / "empty_v"
    empty_v.mkdir()
    assert _run_vvg("--vault", str(empty_v), optimize=optimize).returncode == 1

    # 2. Single isolated note -> ORPHANS=1, DUP=0, exit 1
    single_v = tmp_path / "single_v"
    single_v.mkdir()
    (single_v / "Solo.md").write_text("---\ntier: method\n---\nNo links\n", encoding="utf-8")
    r_single = _run_vvg("--vault", str(single_v), "--json", optimize=optimize)
    assert r_single.returncode == 1
    j_single = json.loads(r_single.stdout)
    assert j_single["counts"]["orphans"] == 1
    assert j_single["counts"]["dup_neighbor_groups"] == 0

    # 3. Healthy 2-Hop vault with escaped table pipes, attachment embeds, hidden .obsidian/.trash, + 3-hop leaf
    v = tmp_path / "vault"
    (v / ".obsidian" / "plugins" / "dv").mkdir(parents=True)
    (v / ".obsidian" / "plugins" / "dv" / "README.md").write_text("# Plugin\n", encoding="utf-8")
    (v / ".trash").mkdir()
    (v / ".trash" / "Deleted.md").write_text("# Trash\n", encoding="utf-8")
    (v / "sub").mkdir()
    (v / "sub" / "Stray.md").write_text("# Stray subfolder note\n", encoding="utf-8")

    (v / "00 Master Index.md").write_text(
        "---\nrole: router\n---\n[[Hub - Core]]\n", encoding="utf-8"
    )
    (v / "Hub - Core.md").write_text(
        "---\ntier: tier/hub\n---\n| [[Leaf A\\|A]] | [[Leaf B]] | [[Leaf D]] |\n![[Board.canvas]] ![[Voice.m4a]]\n",
        encoding="utf-8",
    )
    (v / "Leaf A.md").write_text(
        "---\ntier: method\n---\n[[Hub - Core]] [[Leaf B]] ![[Leaf C]]\n", encoding="utf-8"
    )
    (v / "Leaf B.md").write_text(
        "\ufeff---\ntier: asset\n---\n[[Hub - Core]] [[Leaf A]] [[Leaf D]]\n", encoding="utf-8"
    )
    (v / "Leaf D.md").write_text(
        "---\ntier: package\n---\n[[Hub - Core]] [[Leaf B]]\n", encoding="utf-8"
    )
    # Leaf C links back to Hub - Core, NOT linked from Hub -> backlink-only / 3-hop stranded!
    # Also lacks frontmatter to test --strict-fm!
    (v / "Leaf C.md").write_text(
        "# No FM\n[[Hub - Core]] [[Leaf A]] [[#Local Heading]]\n", encoding="utf-8"
    )

    # Default mode: core invariants pass (BROKEN=0, ORPHANS=0, DUP=0), extended metrics reported as advisories
    r_def = _run_vvg("--vault", str(v), "--hub-counts", "--json", optimize=optimize)
    assert r_def.returncode == 0, r_def.stdout
    jd = json.loads(r_def.stdout)
    assert jd["counts"]["broken"] == 0
    assert jd["counts"]["orphans"] == 0
    assert jd["counts"]["dup_neighbor_groups"] == 0
    assert jd["counts"]["unreachable_2hop"] == 1
    assert jd["counts"]["non_root_mds"] == 1
    assert jd["counts"]["missing_fm"] == 1
    assert jd["hub_counts"]["Hub - Core.md"] == 3

    # Strict flags promote each advisory to exit 1
    assert _run_vvg("--vault", str(v), "--strict-2hop", optimize=optimize).returncode == 1
    assert _run_vvg("--vault", str(v), "--strict-flat", optimize=optimize).returncode == 1
    assert _run_vvg("--vault", str(v), "--strict-fm", optimize=optimize).returncode == 1
    assert _run_vvg("--vault", str(v), "--strict", optimize=optimize).returncode == 1


# ---------------------------------------------------------------------------
# G7 & G9: Skill Packaging Ceilings, Pointers & Composite Workflow Contracts
# ---------------------------------------------------------------------------
def test_g7_g9_skill_caps_pointers_and_composite_contracts() -> None:
    """Enforce locked raw byte caps, 1-level ref pointer, D9 script pointer, and composite guards."""
    xsync_md = ROOT / "skills" / "xsync" / "SKILL.md"
    xsync_ref = ROOT / "skills" / "xsync" / "references" / "doc_slimming_and_sanitization.md"
    xbrief_md = ROOT / "skills" / "xbrief" / "SKILL.md"
    xobs_md = ROOT / "skills" / "xobsidian" / "SKILL.md"

    assert xsync_md.stat().st_size <= 19500
    assert xsync_ref.is_file() and xsync_ref.stat().st_size < 35000
    assert xbrief_md.stat().st_size <= 14000
    assert xobs_md.stat().st_size <= 17500
    assert VVG_PATH.is_file()

    xsync_txt = xsync_md.read_text(encoding="utf-8")
    xbrief_txt = xbrief_md.read_text(encoding="utf-8")
    xobs_txt = xobs_md.read_text(encoding="utf-8")

    assert "references/doc_slimming_and_sanitization.md" in xsync_txt
    assert "--check-paths" in xsync_txt
    assert "files_scanned" in xsync_txt
    assert "ACTIVE_LOCKS" in xbrief_txt
    assert "files_scanned" in xbrief_txt
    assert "scripts/verify_vault_graph.py" in xobs_txt
    assert "DIRTY_IN_SESSION" in xobs_txt

    # G7/G9 neutral packaging hygiene invariants (LF-only, 0 UUIDs, 0 local user paths, <=500 lines, desc<=400)
    awd = _load_awd()
    uuid_re = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I)
    all_8_targets = (
        MOD_PATH,
        ROOT / "skills" / "xsync" / "scripts" / "README.md",
        xsync_md,
        xsync_ref,
        xbrief_md,
        xobs_md,
        VVG_PATH,
        Path(__file__),
    )
    for target in all_8_targets:
        raw = target.read_bytes()
        assert b"\r\n" not in raw, f"CRLF found in {target}"
        txt = raw.decode("utf-8")
        assert not uuid_re.findall(txt), f"Conversation UUID leaked in {target}"
        assert not awd._scan_local_paths_in_text(txt, target.name), f"Hardcoded local path leaked in {target}"

    for md_skill in (xsync_md, xbrief_md, xobs_md):
        md_txt = md_skill.read_text(encoding="utf-8")
        assert len(md_txt.splitlines()) <= 500
        parts = md_txt.split("---", 2)
        assert len(parts) >= 3
        m_desc = re.search(r"^description:\s*(.*?)(?=^\S[\w-]*:|\Z)", parts[1], re.M | re.S)
        assert m_desc
        desc_text = " ".join(m_desc.group(1).replace(">", " ").replace("|", " ").split())
        assert 1 <= len(desc_text) <= 400

    for prod_py in (MOD_PATH, VVG_PATH):
        tree = ast.parse(prod_py.read_text(encoding="utf-8"))
        assert not [n for n in ast.walk(tree) if isinstance(n, ast.Assert)]
        assert any(
            isinstance(n, ast.Assign)
            and any(isinstance(t, ast.Attribute) and t.attr == "dont_write_bytecode" for t in n.targets)
            for n in tree.body
        )
        imports = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.add(node.module.split(".")[0])
        assert not (imports - sys.stdlib_module_names)

    # G9 composite workflow assertions across all 4 doc targets
    ref_txt = xsync_ref.read_text(encoding="utf-8")
    assert "--check-paths" in ref_txt and "--must-keep" in ref_txt and "--stage-map" in ref_txt
    assert "verify_vault_graph.py" in xsync_txt and "--strict" in xsync_txt
    assert "46 KB" in xbrief_txt and "800" in xbrief_txt
    assert "[FROZEN]" in xbrief_txt and "[ARCHIVE]" in xbrief_txt and "[SUPERSEDED]" in xbrief_txt


# ---------------------------------------------------------------------------
# Stage 3A Hardening Regressions (CODEX P0/P1/P2 + Completeness Critic G2-G9)
# ---------------------------------------------------------------------------
def test_s3a_p0_at_include_pre_read_forbid_and_empty_guard(tmp_path: Path, monkeypatch) -> None:
    """CODEX P0 #1 + P2 #12: @[x](DENY.md) must NOT read DENY.md when forbidden; @[x]( ) never crashes."""
    awd = _load_awd()
    (tmp_path / "AGENTS.md").write_text("# A\n@[x](DENY.md)\n@[empty]( )\n", encoding="utf-8")
    deny = tmp_path / "DENY.md"
    deny.write_text("SECRET_BODY\n", encoding="utf-8")

    reads = []
    orig_read = Path.read_bytes

    def _spy_read(self):
        reads.append(self.name)
        return orig_read(self)

    monkeypatch.setattr(Path, "read_bytes", _spy_read)

    class _Args:
        workspace = str(tmp_path)
        files = ["AGENTS.md"]
        forbid_link_regex = ["DENY\\.md"]
        allow_latex = True

    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = awd.audit_workspace(_Args())
    assert rc == 1
    assert "DENY.md" not in reads
    assert "[forbid-link]" in buf.getvalue()


def test_s3a_p0_federated_include_obsidian_blocks_sibling_vault_link(tmp_path: Path) -> None:
    """CODEX P0 #2 + Completeness P0: --federated --include-obsidian must block sibling & nested sibling vaults."""
    umb = tmp_path / "umb"
    repo = umb / "repo"
    sib_v = umb / "sib_vault"
    sib_r = umb / "sib_repo"
    sib_nv = sib_r / "nested_vault"
    repo.mkdir(parents=True)
    (sib_v / ".obsidian").mkdir(parents=True)
    (sib_v / "Secret.md").write_text("# Real Heading\n", encoding="utf-8")
    (sib_r / ".git").mkdir(parents=True)
    (sib_r / "README.md").write_text("# Sibling xboost docs\n", encoding="utf-8")
    (sib_nv / ".obsidian").mkdir(parents=True)
    (sib_nv / "NestedSecret.md").write_text("# Nested Heading\n", encoding="utf-8")
    (repo / "doc.md").write_text(
        "[Leak](../sib_vault/Secret.md#real-heading)\n"
        "[LeakNested](../sib_repo/nested_vault/NestedSecret.md#nested-heading)\n",
        encoding="utf-8",
    )

    res = _run_awd(str(repo), "--federated", "--include-obsidian")
    assert res.returncode == 1
    assert "[containment-violation]" in res.stdout or "[vault-boundary]" in res.stdout
    assert "[vault-boundary]" in res.stdout


def test_s3a_p0_long_anchored_forbid_url_redacted_before_truncation(tmp_path: Path) -> None:
    """CODEX P0 #3: Long forbidden URL + anchored regex must NOT leak sentinel via truncated deprecated snippet."""
    sentinel = "ULTRA_SECRET_SENTINEL_XYZ99"
    long_url = f"https://private.invalid/{'a' * 95}/{sentinel}"
    (tmp_path / "doc.md").write_text(f"old_term [L]({long_url})\n", encoding="utf-8")

    res = _run_awd(str(tmp_path), "--deprecated", "old_term", "--forbid-link-regex", r"^https://private\.invalid")
    assert res.returncode == 1
    assert sentinel not in res.stdout
    assert sentinel not in res.stderr
    assert "<REDACTED>" in res.stdout


def test_s3a_p1_comment_fence_bq_termination_and_inline_details_order(tmp_path: Path) -> None:
    """CODEX P1 #5 + Domain-Code P1 #1 + G2 nested <details> & HTML <pre>."""
    # 1. Fence opener inside HTML comment + unclosed blockquote fence terminated by non-BQ line
    (tmp_path / "cf.md").write_text(
        "<!--\n```\n-->\n"
        "[Bad](https://forbidden.test/item)\n"
        "> ```\n"
        "> quoted_code\n"
        "Active old_tok outside blockquote\n",
        encoding="utf-8",
    )
    res_cf = _run_awd(
        str(tmp_path / "cf.md"),
        "--deprecated", "old_tok",
        "--forbid-link-regex", r"forbidden\.test",
    )
    assert res_cf.returncode == 1
    assert "[forbid-link]" in res_cf.stdout
    assert "[deprecated-term]" in res_cf.stdout

    # 2. Inline-code `<details>` must NOT swallow trailing raw LaTeX, while real nested <details> & HTML <pre> mask it
    (tmp_path / "det.md").write_text(
        "Docs mention `<details>` inline.\n"
        "Trailing \\times leak here.\n"
        "<details><summary>Outer</summary><details><summary>Inner</summary>\\times</details>\\times</details>\n",
        encoding="utf-8",
    )
    (tmp_path / "page.html").write_text(
        "<html><style>.x{}</style><pre>\\times</pre><body>ok</body></html>\n",
        encoding="utf-8",
    )
    res_det = _run_awd(str(tmp_path), "--files", "det.md,page.html")
    assert res_det.returncode == 1
    assert "det.md:2:10 [latex-raw-macro]" in res_det.stdout
    assert "det.md:3:" not in res_det.stdout
    assert "page.html" not in res_det.stdout


def test_s3a_p1_archive_depth_nested_details_and_unreadable_must_keep(tmp_path: Path, monkeypatch) -> None:
    """CODEX P1 #6/#7 + Domain-Code P1 #2/#7 + G4 --must-keep-file & missing --stage-map."""
    awd = _load_awd()
    docs_dir = tmp_path / "docs"
    docs_dir.mkdir()
    (docs_dir / "a.md").write_text(
        "Mentions `<details>` inline.\n"
        "<details><summary>Active</summary>\n"
        "  <details><summary>[ARCHIVE] Nested</summary>NESTED_RETIRED</details>\n"
        "</details>\n"
        "## [ARCHIVE] Outer Archive\n"
        "### [SUPERSEDED] Inner\n"
        "### Sibling Still Archived\n"
        "OUTER_ARCHIVE_LEAK\n"
        "## Active Tail\n"
        "LIVE_OK\n",
        encoding="utf-8",
    )
    (docs_dir / "b.md").write_text("LIVE_OK\n", encoding="utf-8")
    mk_file = tmp_path / "mk.txt"
    mk_file.write_text("# comment\ndocs/a.md::LIVE_OK\n", encoding="utf-8")

    assert _run_awd(str(tmp_path), "--must-keep-file", str(mk_file)).returncode == 0
    assert _run_awd(str(tmp_path), "--must-keep", "docs/a.md::NESTED_RETIRED").returncode == 1
    assert _run_awd(str(tmp_path), "--must-keep", "docs/a.md::OUTER_ARCHIVE_LEAK").returncode == 1

    # Missing physical --stage-map source fails closed (exit 2)
    assert _run_awd(str(tmp_path), "--stage-map", f"{tmp_path / 'no_such.md'}:docs/a.md").returncode == 2

    # Unreadable matched file fails --must-keep closed
    orig_read = Path.read_bytes

    def _fail_b(self):
        if self.name == "b.md":
            raise PermissionError("denied")
        return orig_read(self)

    monkeypatch.setattr(Path, "read_bytes", _fail_b)

    class _Args:
        workspace = str(tmp_path)
        must_keep = ["docs/*.md::LIVE_OK"]
        allow_latex = True

    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = awd.audit_workspace(_Args())
    assert rc == 1
    assert "[must-keep-unreadable]" in buf.getvalue()


def test_s3a_p1_glob_dot_preservation_standalone_d6_cli_conflicts_and_max_bytes(tmp_path: Path) -> None:
    """CODEX P1 #8/#9/#10 + Domain-Code P1 #3/#5/#6 + G5/G6 scopes, budgets, D6 & --run-repo-audit."""
    awd = _load_awd()
    # Segment-aware glob: leading '.' preserved and '*' does not cross '/'
    assert awd._match_posix_glob(".agents/AGENTS.md", ".agents/**")
    assert not awd._match_posix_glob("agents/README.md", ".agents/**")
    assert not awd._match_posix_glob("docs/sub/a.md", "docs/*.md")
    assert awd._match_posix_glob("docs/sub/a.md", "docs/**/*.md")

    # Standalone D6 marker: backticked inline mention must NOT waive drift
    inline_marker = 'Use `<!-- xsync:sanitized-edition reason="ex" -->` in docs.\n'
    standalone_marker = '<!-- xsync:sanitized-edition reason="public-safe" -->\n# Doc\n'
    assert awd._detect_sanitized_edition(inline_marker) == ""
    assert awd._detect_sanitized_edition(standalone_marker) == "public-safe"

    # Explicit --max-bytes on non-instruction primary file is enforced (not silently no-op!)
    (tmp_path / "SKILL.md").write_text("# Skill\n" + ("x" * 2000) + "\n", encoding="utf-8")
    (tmp_path / "AGENTS.md").write_text("# Agents\n" + ("a" * 17000) + "\n", encoding="utf-8")
    res_adv_band = _run_awd(str(tmp_path))
    assert res_adv_band.returncode == 0
    assert "AGENTS.md [byte-budget]" in res_adv_band.stdout  # 16,384..24,000 B advisory band
    assert _run_awd(str(tmp_path), "--max-bytes", "SKILL.md=500").returncode == 1
    assert _run_awd(str(tmp_path), "--max-bytes", "DOES_NOT_EXIST.md=500").returncode == 1

    # Single-file target + --files conflict rejected (exit 2)
    assert _run_awd(str(tmp_path / "SKILL.md"), "--files", "AGENTS.md").returncode == 2
    # Malformed empty CSV component in --deprecated rejected (exit 2)
    assert _run_awd(str(tmp_path), "--deprecated", "a,,b").returncode == 2
    # --federated --federated-scope primary disables federation cleanly
    res_prim = _run_awd(str(tmp_path), "--federated", "--federated-scope", "primary")
    assert res_prim.returncode == 0
    assert "Scope:     primary" in res_prim.stdout
    # Repo-local scripts/audit_docs.py skipped by default unless --run-repo-audit
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "audit_docs.py").write_text("import sys\nsys.exit(1)\n", encoding="utf-8")
    res_skip = _run_awd(str(tmp_path))
    assert res_skip.returncode == 0
    assert "Skipped repo-local" in res_skip.stdout
    assert _run_awd(str(tmp_path), "--run-repo-audit").returncode == 1


def test_s3a_p2_federated_scopes_sibling_budget_and_d6_provenance(tmp_path: Path, monkeypatch) -> None:
    """CODEX P2 #13/#14: all scope partitions, sibling 29,555 B AGENTS.md isolation, D6 non-waiver & dedup."""
    awd = _load_awd()
    umb = tmp_path / "umb"
    repo = umb / "agent-skills"
    sib = umb / "other-repo"
    host_cfg = tmp_path / "host_cfg"
    global_skills = host_cfg / "skills"

    (repo / "skills" / "demo").mkdir(parents=True)
    (global_skills / "demo").mkdir(parents=True)
    (repo / "docs" / "playbooks").mkdir(parents=True)
    (umb / "playbooks").mkdir(parents=True)
    sib.mkdir(parents=True)

    # Primary AGENTS.md small; sibling AGENTS.md is 29,555 B (must NOT block primary-only budget!)
    (repo / "AGENTS.md").write_text("# Primary\n", encoding="utf-8")
    (sib / "AGENTS.md").write_text("# Sibling\n" + ("s" * 29545), encoding="utf-8")

    # Skill mirror intentionally drifted WITH a sanitized-edition comment (D6 must NEVER waive skills/*!)
    (repo / "skills" / "demo" / "SKILL.md").write_text("# Demo v1\n", encoding="utf-8")
    (global_skills / "demo" / "SKILL.md").write_text(
        '<!-- xsync:sanitized-edition reason="illegal-skill-waiver" -->\n# Demo v2\n',
        encoding="utf-8",
    )

    # Auto-doc mirror intentionally drifted WITH valid standalone D6 comment (downgrades auto_doc to Advisory)
    (umb / "COMPOUND_LEARNING_PLAYBOOK.md").write_text("# Private L1\n", encoding="utf-8")
    (repo / "docs" / "COMPOUND_LEARNING_PLAYBOOK.md").write_text(
        '<!-- xsync:sanitized-edition reason="public-safe" -->\n# Public L1\n',
        encoding="utf-8",
    )
    (umb / "playbooks" / "PLAYBOOK_1A_TEST.md").write_text("# Private Playbook\n", encoding="utf-8")
    (repo / "docs" / "playbooks" / "PLAYBOOK_1A_TEST.md").write_text(
        '<!-- xsync:sanitized-edition reason="public-safe" -->\n# Public Playbook\n',
        encoding="utf-8",
    )

    def _fake_roots(_ws_root=None):
        return [global_skills]

    monkeypatch.setattr(awd, "discover_agent_skill_roots", _fake_roots)

    def _run_inproc(**kw):
        class _A:
            workspace = str(repo)
            allow_latex = True
            federated = kw.get("federated", False)
            federated_scope = kw.get("scope")
            mirror = kw.get("mirror", [])
        b = io.StringIO()
        with redirect_stdout(b):
            code = awd.audit_workspace(_A())
        return code, b.getvalue()

    # 1. docs scope: enumerates NO skill mirrors (passes via D6 auto_doc downgrade) and ignores sibling 29.5 KB AGENTS
    rc_docs, out_docs = _run_inproc(scope="docs")
    assert rc_docs == 0
    assert "Scope:     docs" in out_docs
    assert "sanitized-edition" in out_docs
    assert "[byte-budget]" not in out_docs

    # 2. explicit --mirror on same auto_doc pair wins provenance (explicit > auto_doc) -> BLOCKS even with D6 marker
    exp_pair = f"{umb / 'playbooks' / 'PLAYBOOK_1A_TEST.md'}:{repo / 'docs' / 'playbooks' / 'PLAYBOOK_1A_TEST.md'}"
    rc_exp, out_exp = _run_inproc(scope="docs", mirror=[exp_pair])
    assert rc_exp == 1
    assert "Mirror content drift detected:" in out_exp

    # 3. skills scope: D6 marker NEVER waives skills/* mirror drift -> BLOCKS
    rc_sk, out_sk = _run_inproc(scope="skills")
    assert rc_sk == 1
    assert "Scope:     skills" in out_sk
    assert "Mirror content drift detected:" in out_sk

    # 4. all scope: includes both skills & docs, blocks on skill drift, never blocks on sibling 29.5 KB AGENTS.md
    rc_all, out_all = _run_inproc(scope="all")
    assert rc_all == 1
    assert "Scope:     all" in out_all
    assert "[byte-budget]" not in out_all

    # 5. primary scope: no federated mirrors -> passes cleanly
    rc_pri, out_pri = _run_inproc(federated=True, scope="primary")
    assert rc_pri == 0
    assert "Scope:     primary" in out_pri


@pytest.mark.parametrize("optimize", [False, True], ids=["normal", "opt_O"])
def test_s3a_g8_vvg_extended_edge_cases(tmp_path: Path, optimize: bool, monkeypatch) -> None:
    """Completeness Critic + CODEX P2 #14 + Domain-Code P1 #8: YAML seq, 2 iso, routers, ranking, blank reg, case."""
    # 1. Zero-indent YAML block sequence frontmatter passes --strict-fm
    zv = tmp_path / "zero_indent"
    zv.mkdir()
    (zv / "00 Master Index.md").write_text("---\ntags:\n- tier/router\n---\n[[Hub - A]]\n", encoding="utf-8")
    (zv / "Hub - A.md").write_text("---\ntags:\n- tier/hub\n---\n[[Leaf 1]] [[Leaf 2]]\n", encoding="utf-8")
    (zv / "Leaf 1.md").write_text("---\ntags:\n- tier/method\n---\n[[Hub - A]] [[Leaf 2]]\n", encoding="utf-8")
    (zv / "Leaf 2.md").write_text("---\ntags:\n- tier/asset\n---\n[[Hub - A]]\n", encoding="utf-8")
    assert _run_vvg("--vault", str(zv), "--strict", optimize=optimize).returncode == 0

    # 2. Two isolated notes -> ORPHANS=2, DUP_NEIGHBOR_GROUPS=1, exit 1
    two = tmp_path / "two_iso"
    two.mkdir()
    (two / "A.md").write_text("---\ntier: method\n---\nSolo A\n", encoding="utf-8")
    (two / "B.md").write_text("---\ntier: method\n---\nSolo B\n", encoding="utf-8")
    r_two = _run_vvg("--vault", str(two), "--json", optimize=optimize)
    assert r_two.returncode == 1
    j_two = json.loads(r_two.stdout)
    assert j_two["counts"]["orphans"] == 2
    assert j_two["counts"]["dup_neighbor_groups"] == 1

    # 3. Multiple routers -> ROUTER=AMBIGUOUS (advisory default / exit 1 under --strict-2hop / resolved via --router)
    amb = tmp_path / "amb_router"
    amb.mkdir()
    (amb / "00 Alpha Index.md").write_text("---\nrole: router\n---\n[[Hub - X]]\n", encoding="utf-8")
    (amb / "00 Beta Index.md").write_text("---\nrole: router\n---\n[[Hub - X]] [[Leaf X]]\n", encoding="utf-8")
    (amb / "Hub - X.md").write_text("---\ntier: tier/hub\n---\n[[Leaf X]] [[00 Beta Index]]\n", encoding="utf-8")
    (amb / "Leaf X.md").write_text("---\ntier: method\n---\n[[Hub - X]]\n", encoding="utf-8")
    r_amb_def = _run_vvg("--vault", str(amb), "--json", optimize=optimize)
    assert r_amb_def.returncode == 0
    assert json.loads(r_amb_def.stdout)["router_status"] == "AMBIGUOUS"
    assert _run_vvg("--vault", str(amb), "--strict-2hop", optimize=optimize).returncode == 1
    assert _run_vvg("--vault", str(amb), "--router", "00 Alpha Index.md", "--strict", optimize=optimize).returncode == 0

    # 4. Deterministic Tier-1 multi-vault ranking (vault with router + notes beats empty stub)
    parent = tmp_path / "multi_v"
    stub = parent / "a_empty_stub"
    real = parent / "z_real_vault"
    (stub / ".obsidian").mkdir(parents=True)
    (real / ".obsidian").mkdir(parents=True)
    (real / "00 Master Index.md").write_text("---\nrole: router\n---\n[[Hub - R]]\n", encoding="utf-8")
    (real / "Hub - R.md").write_text("---\ntier: tier/hub\n---\n[[Leaf R]] [[Leaf R2]]\n", encoding="utf-8")
    (real / "Leaf R.md").write_text("---\ntier: method\n---\n[[Hub - R]] [[Leaf R2]]\n", encoding="utf-8")
    (real / "Leaf R2.md").write_text("---\ntier: asset\n---\n[[Hub - R]]\n", encoding="utf-8")
    r_auto = _run_vvg("--json", cwd=parent, optimize=optimize)
    assert r_auto.returncode == 0
    assert Path(json.loads(r_auto.stdout)["vault_root"]).resolve() == real.resolve()

    # 5. Blank/whitespace obsidian.json paths rejected (never resolve Path("").resolve() to CWD!)
    vvg = _load_vvg()
    cfg = tmp_path / "obsidian.json"
    cfg.write_text(
        json.dumps({"vaults": {"b1": {"path": "", "open": True}, "b2": {"path": "   ", "ts": 99}}}),
        encoding="utf-8",
    )
    empty_cwd = tmp_path / "no_vault_here"
    empty_cwd.mkdir()
    resolved_v, err_v = vvg.resolve_vault(vault_arg=None, cwd=empty_cwd, config_paths=[cfg])
    assert resolved_v is None and err_v is not None

    # 6. Case-collision & ambiguous wikilink detection (OS-independent via mocked root entries)
    cc_dir = tmp_path / "case_col"
    cc_dir.mkdir()
    p_upper = cc_dir / "Alpha.md"
    p_upper.write_text("---\ntier: method\n---\n[[Hub - C]]\n", encoding="utf-8")

    class _FakeMd:
        def __init__(self, name: str, body: str) -> None:
            self.name = name
            self.stem = name[:-3]
            self._body = body

        def read_text(self, encoding: str = "utf-8") -> str:
            return self._body

    fake_entries = [
        _FakeMd("00 Master Index.md", "---\nrole: router\n---\n[[Hub - C]]\n"),
        _FakeMd("Hub - C.md", "---\ntier: tier/hub\n---\n[[ALPHA]]\n"),
        _FakeMd("Alpha.md", "---\ntier: method\n---\n[[Hub - C]]\n"),
        _FakeMd("alpha.md", "---\ntier: method\n---\n[[Hub - C]]\n"),
    ]
    monkeypatch.setattr(vvg, "_list_root_md_files", lambda _root: fake_entries)
    rep = vvg.analyze_vault(cc_dir)
    assert rep["exit_code"] == 1
    assert rep["counts"]["case_collisions"] == 1
    assert rep["counts"]["ambiguous_links"] == 1


# ---------------------------------------------------------------------------
# Stage 3A Round 2 Regressions (Inline Comment, Total Redaction, Vault, VVG)
# ---------------------------------------------------------------------------
def test_s3a_r2_p0_inline_comment_code_and_zero_sentinel_leaks(tmp_path: Path) -> None:
    """CODEX P0 #1/#2 + Completeness P0 + Domain-Code P0 #1/#2: inline `<!--` + total sentinel redaction."""
    # 1. Unclosed `<!--` inside inline code must NOT blind links, LaTeX, [ARCHIVE], or fence tracking
    (tmp_path / "ic.md").write_text(
        "Never leave an unclosed `<!--` tag in docs.\n"
        "[Dead](does_not_exist.md)\n"
        "[Bad](https://forbidden.invalid/SECRET_333)\n"
        "Raw \\times leak.\n"
        "## [ARCHIVE] Retired\n"
        "RETIRED_LOCK_TOKEN\n"
        "```python\n"
        "DEP_IN_FENCE = 1\n"
        "```\n",
        encoding="utf-8",
    )
    res_ic = _run_awd(
        str(tmp_path / "ic.md"),
        "--forbid-link-regex", r"forbidden\.invalid",
        "--must-keep", "ic.md::RETIRED_LOCK_TOKEN",
        "--deprecated", "DEP_IN_FENCE",
    )
    assert res_ic.returncode == 1
    assert "[forbid-link]" in res_ic.stdout
    assert "does_not_exist.md" in res_ic.stdout
    assert "[latex-raw-macro]" in res_ic.stdout
    assert "[must-keep-missing]" in res_ic.stdout
    assert "DEP_IN_FENCE" not in res_ic.stdout
    assert "SECRET_333" not in res_ic.stdout and "SECRET_333" not in res_ic.stderr

    # 2. Zero sentinel leaks across autolink >40 chars, URL-labeled inline, file:/// [local-path], & deprecated-regex
    u_pfx = "file:///" + "C:/Us" + "ers/"
    (tmp_path / "leak.md").write_text(
        "<https://a.invalid/SECRET_TOKEN_99/xxxxxxxxxxxxxxxxxxxxxxxxxxxxxx>\n"
        "[https://private.invalid/SECRET_LBL_888_EXTRA.pdf](https://private.invalid/SECRET_LBL_888_EXTRA.pdf)\n"
        f"[Doc]({u_pfx}SECRET_USER_XYZ777/report.pdf)\n"
        "[Ref](https://evil.invalid/SENTINELXYZ/page)\n",
        encoding="utf-8",
    )
    res_lk1 = _run_awd(
        str(tmp_path / "leak.md"),
        "--check-paths",
        "--forbid-link-regex", r"^https://a\.invalid",
        "--forbid-link-regex", r"\.pdf$",
        "--forbid-link-regex", r"file://",
        "--forbid-link-regex", r"evil\.invalid",
        "--deprecated-regex", r"[A-Z]{11}",
    )
    assert res_lk1.returncode == 1
    combined1 = res_lk1.stdout + res_lk1.stderr
    for tok in ("SECRET_TOKEN_99", "SECRET_LBL_888", "SECRET_USER_XYZ777", "SENTINELXYZ"):
        assert tok not in combined1

    # Also verify anchored file:/// regex against secondary [local-path]
    res_lk2 = _run_awd(
        str(tmp_path / "leak.md"),
        "--check-paths",
        "--forbid-link-regex", r"^file:///.*SECRET_USER_XYZ777",
    )
    assert res_lk2.returncode == 1
    assert "SECRET_USER_XYZ777" not in (res_lk2.stdout + res_lk2.stderr)


def test_s3a_r2_p0_p1_vault_containment_ctrl_char_pair_and_inlined_cap(tmp_path: Path, monkeypatch) -> None:
    """CODEX P0 #3 + P1 #4/#5/#6 + P2 #9 + Completeness P0/P1: nested vault, auto-mirror, --files, %00, C:rel."""
    awd = _load_awd()
    umb = tmp_path / "umb"
    repo = umb / "repo"
    peer = umb / "peer"
    sib_v = umb / "sib_vault"
    (repo / "docs").mkdir(parents=True)
    (repo / "nested_vault" / ".obsidian").mkdir(parents=True)
    (repo / "nested_vault" / "docs_reference").mkdir(parents=True)
    (peer / "docs" / ".obsidian").mkdir(parents=True)
    (peer / "docs" / "playbooks").mkdir(parents=True)
    (sib_v / ".obsidian").mkdir(parents=True)

    (repo / "docs" / "SPEC.md").write_text("# Live Spec\n", encoding="utf-8")
    (repo / "nested_vault" / "docs_reference" / "SPEC.md").write_text("# Vault Diverged\n", encoding="utf-8")
    (repo / "nested_vault" / "Inside.md").write_text("# Inside Vault\n", encoding="utf-8")
    (peer / "docs" / "playbooks" / "Note.md").write_text("# Nested Peer Vault Note\n", encoding="utf-8")
    (sib_v / "Secret.md").write_text("# Sibling Vault\n", encoding="utf-8")

    # 1. Nested sibling vault (peer/docs/.obsidian) NOT admitted by discover_federated_context
    ex_docs, fed_mirrors, _ = awd.discover_federated_context(repo, include_obsidian=False, scope="docs")
    assert all("peer" not in p.as_posix() for p in ex_docs)
    assert all("peer" not in s.as_posix() and "peer" not in d.as_posix() for s, d in fed_mirrors)

    # 2. docs/ -> vault/docs_reference/ auto-mirror skips excluded vault (exit 0, never reads vault file)
    assert _run_awd(str(repo)).returncode == 0

    # 3. --files ../sib_vault/Secret.md and --files nested_vault/Inside.md fail closed (exit 2)
    assert _run_awd(str(repo), "--files", "../sib_vault/Secret.md").returncode == 2
    assert _run_awd(str(repo), "--files", "nested_vault/Inside.md").returncode == 2

    # 4. Resolved-root containment blocks symlink/resolver escape in discover_doc_files (OS-independent)
    (repo / "escape.md").write_text("# Escape\n", encoding="utf-8")
    outside = tmp_path / "outside.md"
    outside.write_text("# Outside\n", encoding="utf-8")
    orig_resolve = Path.resolve

    def _fake_resolve(self, *a, **kw):
        if self.name == "escape.md":
            return orig_resolve(outside)
        return orig_resolve(self, *a, **kw)

    monkeypatch.setattr(Path, "resolve", _fake_resolve)
    discovered = awd.discover_doc_files(repo, include_obsidian=False)
    assert all(p.name != "escape.md" for p in discovered)
    monkeypatch.undo()

    # 5. Control char %00 in external URL rejected pre-exclusion (exit 1)
    (repo / "ctrl.md").write_text("[x](https://safe.example/%00)\n", encoding="utf-8")
    res_ctrl = _run_awd(str(repo / "ctrl.md"))
    assert res_ctrl.returncode == 1
    assert "Control char" in res_ctrl.stdout

    # 6. parse_pair_spec rejects bare drive-relative "C:rel.md"
    with pytest.raises(ValueError):
        awd.parse_pair_spec("C:rel.md", "--mirror")

    # 7. --max-bytes AGENTS.md=50000 still emits effective-inlining advisory above 24,000 B
    (repo / "AGENTS.md").write_text("# A\n@[big](big_inc.md)\n", encoding="utf-8")
    (repo / "big_inc.md").write_text("# Big\n" + ("b" * 25500) + "\n", encoding="utf-8")
    res_inc = _run_awd(str(repo), "--files", "AGENTS.md", "--max-bytes", "AGENTS.md=50000")
    assert res_inc.returncode == 0
    assert "[inlined-bytes-budget]" in res_inc.stdout


def test_s3a_r2_p1_p2_completeness_matrix(tmp_path: Path, monkeypatch) -> None:
    """Completeness P1/P2: --exclude-glob, sibling --check-paths advisory, URL canonicalization, CODEX-08/15/18."""
    awd = _load_awd()
    # 1. --exclude-glob hides excluded broken doc during discovery & fails closed (exit 2) on --files conflict
    ex_ws = tmp_path / "ex_ws"
    (ex_ws / "generated").mkdir(parents=True)
    (ex_ws / "README.md").write_text("# Clean\n", encoding="utf-8")
    (ex_ws / "generated" / "broken.md").write_text("[Dead](nope.md)\n", encoding="utf-8")
    assert _run_awd(str(ex_ws), "--exclude-glob", "generated/**").returncode == 0
    assert _run_awd(str(ex_ws), "--files", "generated/broken.md", "--exclude-glob", "generated/**").returncode == 2

    # 2. --federated-scope docs --check-paths keeps sibling user-path Advisory (exit 0) while primary blocks (exit 1)
    umb = tmp_path / "umb_cp"
    pri = umb / "pri"
    sib = umb / "sib"
    pri.mkdir(parents=True)
    sib.mkdir(parents=True)
    win_p = "C:/Us" + "ers/devname/proj"
    (pri / "README.md").write_text("# Clean Primary\n", encoding="utf-8")
    (sib / "PLAYBOOK_SIB.md").write_text(f"# Sibling\nPath: {win_p}\n", encoding="utf-8")
    res_sib_cp = _run_awd(str(pri), "--federated-scope", "docs", "--check-paths")
    assert res_sib_cp.returncode == 0
    assert "[local-path]" in res_sib_cp.stdout

    # 3. CODEX-18: WSL /mnt/c/Users/<user>, Linux /home/<user>, and %3A-encoded paths block on primary --check-paths
    wsl_p = "/mnt/c/Us" + "ers/devname/work"
    lin_p = "/ho" + "me/devname/work"
    enc_p = "file:///C%3A/Us" + "ers/devname/doc.pdf"
    (pri / "paths.md").write_text(f"{wsl_p}\n{lin_p}\n{enc_p}\n", encoding="utf-8")
    res_pri_cp = _run_awd(str(pri / "paths.md"), "--check-paths")
    assert res_pri_cp.returncode == 1
    assert res_pri_cp.stdout.count("[local-path]") >= 3

    # 4. Pre-exclusion --forbid-link-regex on %73 / %2573 / malformed %ZZ / autolink / HTML href/src / unused ref-def
    (pri / "forb.md").write_text(
        "[E1](https://x.test/%73ecret)\n"
        "[E2](https://x.test/%2573ecret)\n"
        "[E3](https://x.test/%ZZsecret)\n"
        "<file:///tmp/secret_auto>\n"
        '<a href="https://x.test/secret_href">h</a> <img src="https://x.test/secret_src">\n'
        "[unused_ref]: https://x.test/secret_unused\n",
        encoding="utf-8",
    )
    res_f = _run_awd(str(pri / "forb.md"), "--forbid-link-regex", "secret")
    assert res_f.returncode == 1
    assert res_f.stdout.count("[forbid-link]") == 7

    # 5. CODEX-08: invalid --deprecated-regex (exit 2), missing --deprecated-file (exit 2), CSV --deprecated
    assert _run_awd(str(pri / "README.md"), "--deprecated-regex", "[").returncode == 2
    assert _run_awd(str(pri / "README.md"), "--deprecated-file", str(tmp_path / "no.txt")).returncode == 2
    (pri / "csv.md").write_text("alpha_tok and beta_tok\n", encoding="utf-8")
    res_csv = _run_awd(str(pri / "csv.md"), "--deprecated", "alpha_tok,beta_tok")
    assert res_csv.returncode == 1
    assert res_csv.stdout.count("[deprecated-term]") == 2

    # 6. CODEX-15: 3-repo (repo_a, repo_b, repo_c + host) end-to-end drift fails when ONLY 3rd repo drifts
    u3 = tmp_path / "u3"
    host_sk = tmp_path / "host3" / "skills"
    (host_sk / "demo").mkdir(parents=True)
    (host_sk / "demo" / "SKILL.md").write_text("---\nname: demo\n---\nCanonical\n", encoding="utf-8")
    for rname, body in (("repo_a", "Canonical\n"), ("repo_b", "Canonical\n"), ("repo_c", "Drifted 3rd!\n")):
        sd = u3 / rname / "skills" / "demo"
        sd.mkdir(parents=True)
        (sd / "SKILL.md").write_text(f"---\nname: demo\n---\n{body}", encoding="utf-8")
    monkeypatch.setattr(awd, "discover_agent_skill_roots", lambda _ws=None: [host_sk])

    class _A3:
        workspace = str(u3 / "repo_a")
        allow_latex = True
        federated_scope = "skills"

    buf3 = io.StringIO()
    with redirect_stdout(buf3):
        rc3 = awd.audit_workspace(_A3())
    assert rc3 == 1
    assert "Mirror content drift detected:" in buf3.getvalue()


@pytest.mark.parametrize("optimize", [False, True], ids=["normal", "opt_O"])
def test_s3a_r2_vvg_comment_bq_embed_router_and_codex28(tmp_path: Path, optimize: bool) -> None:
    """CODEX P1 #7/#8 + P2 #10 + Domain-Code P1 + Completeness P2: VVG fences, embeds, CODEX-28, routers."""
    # 1. Comment-wrapped fence & blockquote-terminated fence must NOT hide subsequent broken wikilinks
    vf = tmp_path / "v_fence"
    vf.mkdir()
    (vf / "00 Master Index.md").write_text("---\nrole: router\n---\n[[Hub - A]]\n", encoding="utf-8")
    (vf / "Hub - A.md").write_text(
        "---\ntier: tier/hub\n---\n<!--\n```\n-->\n[[Broken After Comment]]\n[[Leaf 1]]\n",
        encoding="utf-8",
    )
    (vf / "Leaf 1.md").write_text(
        "---\ntier: method\n---\n> ```\n> quoted\n[[Hub - A]] [[Broken After BQ]]\n",
        encoding="utf-8",
    )
    rf = _run_vvg("--vault", str(vf), "--strict", "--json", optimize=optimize)
    assert rf.returncode == 1
    jf = json.loads(rf.stdout)
    broken_tgts = {b["target"] for b in jf["broken"]}
    assert "Broken After Comment" in broken_tgts
    assert "Broken After BQ" in broken_tgts

    # 2. Ordinary [[Missing.pdf]] blocks; embeds ![[Missing.pdf]] & existing ![[data.parquet]] + CODEX-28 pass
    ve = tmp_path / "v_embed"
    ve.mkdir()
    (ve / "assets").mkdir()
    (ve / "assets" / "data.parquet").write_bytes(b"PAR1")
    (ve / "00 Master Index.md").write_text("---\nrole: router\n---\n[[Hub - E]]\n", encoding="utf-8")
    (ve / "Hub - E.md").write_text(
        "---\ntier: tier/hub\n---\n"
        "[[Leaf A.md]] [[Leaf B#Sec\\|Alias]] [[Leaf B#^blk1]]\n"
        "![[Missing.pdf]] ![[assets/data.parquet]]\n"
        "`[[Fake Code Link]]` <!-- [[Fake Comment Link]] -->\n",
        encoding="utf-8",
    )
    (ve / "Leaf A.md").write_text("---\ntier: method\n---\n[[Hub - E]] [[Leaf B]]\n", encoding="utf-8")
    (ve / "Leaf B.md").write_text("---\ntier: asset\n---\n[[Hub - E]]\n", encoding="utf-8")
    assert _run_vvg("--vault", str(ve), "--strict", optimize=optimize).returncode == 0

    (ve / "Leaf B.md").write_text("---\ntier: asset\n---\n[[Hub - E]] [[Missing.pdf]]\n", encoding="utf-8")
    re_bad = _run_vvg("--vault", str(ve), "--strict", "--json", optimize=optimize)
    assert re_bad.returncode == 1
    assert any(b["target"] == "Missing.pdf" for b in json.loads(re_bad.stdout)["broken"])

    # 3. Negative router families: 00Index.md and 00-Index.md are NOT routers & lose Tier-1 ranking
    vr = tmp_path / "v_router_neg"
    bad_v = vr / "a_fake_router"
    good_v = vr / "z_real_router"
    (bad_v / ".obsidian").mkdir(parents=True)
    (good_v / ".obsidian").mkdir(parents=True)
    (bad_v / "00Index.md").write_text("---\ntier: method\n---\n[[00-Index]]\n", encoding="utf-8")
    (bad_v / "00-Index.md").write_text("---\ntier: method\n---\n[[00Index]]\n", encoding="utf-8")
    r_neg = _run_vvg("--vault", str(bad_v), "--json", optimize=optimize)
    assert json.loads(r_neg.stdout)["router_status"] == "NONE"

    (good_v / "00 Master Index.md").write_text("---\nrole: router\n---\n[[Hub - G]]\n", encoding="utf-8")
    (good_v / "Hub - G.md").write_text("---\ntier: tier/hub\n---\n[[Leaf G1]] [[Leaf G2]]\n", encoding="utf-8")
    (good_v / "Leaf G1.md").write_text("---\ntier: method\n---\n[[Hub - G]] [[Leaf G2]]\n", encoding="utf-8")
    (good_v / "Leaf G2.md").write_text("---\ntier: asset\n---\n[[Hub - G]]\n", encoding="utf-8")
    r_rank = _run_vvg("--json", cwd=vr, optimize=optimize)
    assert r_rank.returncode == 0
    assert Path(json.loads(r_rank.stdout)["vault_root"]).resolve() == good_v.resolve()


# ---------------------------------------------------------------------------
# Stage 3A Round 3 Regressions (Fence-Info Comment, Escaped Backtick, D6 Profile, Exact-Segment)
# ---------------------------------------------------------------------------
def test_s3a_r3_fence_comment_latex_redaction_escaped_tick_d6_and_allowlist(tmp_path: Path) -> None:
    """CODEX R3 P0/P1 + Domain-Code R3 P1: fence info <!--, -->```, \\`, latex redaction, D6 profile, exact segment."""
    # 1. CODEX R3 P0 #1: [x](https://blocked/$SENTINEL_1$) + --strict-zero-latex -> 0 SENTINEL_1 leak
    (tmp_path / "lx.md").write_text("[x](https://blocked/$SENTINEL_1$)\n", encoding="utf-8")
    res_lx = _run_awd(
        str(tmp_path / "lx.md"),
        "--forbid-link-regex", r"^https://blocked/",
        "--strict-zero-latex",
    )
    assert res_lx.returncode == 1
    assert "SENTINEL_1" not in (res_lx.stdout + res_lx.stderr)

    # 2. CODEX R3 P0 #2 + Domain-Code P1 #2: ~~~ <!--, ```html <!--, and <!--\n-->``` never blind subsequent links
    (tmp_path / "fc.md").write_text(
        "~~~ <!--\ninside tilde\n~~~\n"
        "[Evil1](https://forbidden.invalid/SECRET_T1)\n"
        "```html <!--\n<div>x</div>\n```\n"
        "[Dead1](missing_after_fence.md)\n"
        "<!--\n-->```\n"
        "[Evil2](https://forbidden.invalid/SECRET_T2)\n"
        "Raw \\times here.\n",
        encoding="utf-8",
    )
    res_fc = _run_awd(str(tmp_path / "fc.md"), "--forbid-link-regex", r"forbidden\.invalid")
    assert res_fc.returncode == 1
    assert res_fc.stdout.count("[forbid-link]") == 2
    assert "missing_after_fence.md" in res_fc.stdout
    assert "[latex-raw-macro]" in res_fc.stdout
    assert "SECRET_T1" not in res_fc.stdout and "SECRET_T2" not in res_fc.stdout

    # 3. Domain-Code P1 #1: Escaped backtick \` in prose must NOT invert inline-code masking to EOF
    (tmp_path / "bt.md").write_text(
        "Use \\` to write a literal backtick.\n"
        "[evil_ref]: https://forbidden.invalid/SECRET_REF_1\n"
        "<https://forbidden.invalid/SECRET_AUTO_2>\n"
        '<a href="https://forbidden.invalid/SECRET_HREF_3">x</a>\n'
        "Raw \\times on L5.\n"
        "Normal `code_span` on L6.\n"
        "Safe inline `\\times` on L7.\n"
        "<details><summary>[ARCHIVE] Old</summary>RETIRED_BT_TOK</details>\n",
        encoding="utf-8",
    )
    res_bt = _run_awd(
        str(tmp_path / "bt.md"),
        "--forbid-link-regex", r"forbidden\.invalid",
        "--must-keep", "bt.md::RETIRED_BT_TOK",
    )
    assert res_bt.returncode == 1
    assert res_bt.stdout.count("[forbid-link]") == 3
    assert "bt.md:5:" in res_bt.stdout and "bt.md:7:" not in res_bt.stdout
    assert "[must-keep-missing]" in res_bt.stdout

    # 4. CODEX R3 P1 #3: D6 profile mirror destination undergoes full content checks (broken link + deprecated block!)
    umb = tmp_path / "umb_prof"
    repo = umb / "repo"
    (repo / "docs").mkdir(parents=True)
    (umb / "org_repo" / "profile").mkdir(parents=True)
    (repo / "docs" / "GITHUB_ORG_PROFILE_README.md").write_text("# Canonical Profile\n", encoding="utf-8")
    (umb / "org_repo" / "profile" / "README.md").write_text(
        '<!-- xsync:sanitized-edition reason="public-safe" -->\n'
        "# Profile Mirror\n[Broken](missing_prof.md)\nOLD_PROF_TOK\n",
        encoding="utf-8",
    )
    res_prof = _run_awd(str(repo), "--federated-scope", "docs", "--deprecated", "OLD_PROF_TOK")
    assert res_prof.returncode == 1
    assert "missing_prof.md" in res_prof.stdout
    assert "[deprecated-term]" in res_prof.stdout

    # 5. CODEX R3 P1 #4: Exact-segment allowlist rejects Public+Private and Public Name More Words
    win_pfx = "C:\\Us" + "ers\\"
    (tmp_path / "allow_neg.md").write_text(
        f"{win_pfx}Public+Private\\file.txt\n"
        f"{win_pfx}Public Name More Words\\file.txt\n"
        f'"{win_pfx}Public Name More Words"\n'
        f"{win_pfx}Public\\safe_ok.txt\n",
        encoding="utf-8",
    )
    res_an = _run_awd(str(tmp_path / "allow_neg.md"), "--check-paths")
    assert res_an.returncode == 1
    assert res_an.stdout.count("[local-path]") == 3


@pytest.mark.parametrize("optimize", [False, True], ids=["normal", "opt_O"])
def test_s3a_r3_vvg_fence_info_comment_and_comment_close_fence(tmp_path: Path, optimize: bool) -> None:
    """CODEX R3 P0 #2 + Domain-Code R3 P1 #3: ~~~ <!--, ```html <!--, and <!--\nlong --> ``` in VVG."""
    v = tmp_path / "v_r3"
    v.mkdir()
    (v / "00 Master Index.md").write_text("---\nrole: router\n---\n[[Hub - R3]]\n", encoding="utf-8")
    (v / "Hub - R3.md").write_text(
        "---\ntier: tier/hub\n---\n"
        "~~~ <!--\ninside tilde\n~~~\n"
        "[[Broken After Tilde]]\n"
        "```html <!--\n<div>x</div>\n```\n"
        "[[Broken After HtmlFence]]\n"
        "<!--\nlong comment text --> ```\n"
        "[[Broken After CommentClose]]\n"
        "[[Leaf 1]]\n",
        encoding="utf-8",
    )
    (v / "Leaf 1.md").write_text("---\ntier: method\n---\n[[Hub - R3]]\n", encoding="utf-8")
    res = _run_vvg("--vault", str(v), "--strict", "--json", optimize=optimize)
    assert res.returncode == 1
    data = json.loads(res.stdout)
    broken_tgts = {b["target"] for b in data["broken"]}
    assert "Broken After Tilde" in broken_tgts
    assert "Broken After HtmlFence" in broken_tgts
    assert "Broken After CommentClose" in broken_tgts


# ---------------------------------------------------------------------------
# Stage 3A Round 4 Regressions (Nested Badge, Escapes, Junction, Multiline Code, Mac/Linux, Placeholder, Canvas)
# ---------------------------------------------------------------------------
def test_s3a_r4_nested_badge_escapes_junction_multiline_mac_placeholder_and_dedup(
    tmp_path: Path, monkeypatch
) -> None:
    """CODEX R4 P0/P1/P2 + Domain-Code R4 P0/P1: nested badge, \\:, junction escape, multiline ``, mac/lin, <ph>."""
    awd = _load_awd()
    # 1. Nested badge redaction leak under prefix-anchored (^https://) and suffix-anchored (\.pdf$) rules
    (tmp_path / "nb.md").write_text(
        "[![badge](https://private.invalid/SECRET_INNER_999999999999999999)](https://private.invalid/outer)\n"
        "[![b2](https://private.invalid/SECRET_SUFFIX_999999999999999.pdf)](https://private.invalid/outer.pdf)\n",
        encoding="utf-8",
    )
    res_nb1 = _run_awd(str(tmp_path / "nb.md"), "--forbid-link-regex", r"^https://private\.invalid")
    assert res_nb1.returncode == 1
    assert "SECRET_INNER" not in (res_nb1.stdout + res_nb1.stderr)
    res_nb2 = _run_awd(str(tmp_path / "nb.md"), "--forbid-link-regex", r"\.pdf$")
    assert res_nb2.returncode == 1
    assert "SECRET_SUFFIX" not in (res_nb2.stdout + res_nb2.stderr)

    # 2. Complete CommonMark punctuation unescaping (\:, \@) before --forbid-link-regex
    (tmp_path / "esc.md").write_text("[x](https://private\\:443/user\\@host)\n", encoding="utf-8")
    res_esc = _run_awd(str(tmp_path / "esc.md"), "--forbid-link-regex", r"^https://private:443/user@host")
    assert res_esc.returncode == 1
    assert "[forbid-link]" in res_esc.stdout

    # 3. Duplicate autolink suppression on [a](<https://SENTINEL.example>) -> exactly 1 finding
    (tmp_path / "dup_ang.md").write_text("[a](<https://SENTINEL.example>)\n", encoding="utf-8")
    res_da = _run_awd(str(tmp_path / "dup_ang.md"), "--forbid-link-regex", r"SENTINEL\.example")
    assert res_da.returncode == 1
    assert res_da.stdout.count("[forbid-link]") == 1
    assert "SENTINEL" not in (res_da.stdout + res_da.stderr)

    # 4. Multiline inline code span containing <!-- must NOT blind subsequent links or LaTeX
    (tmp_path / "ml.md").write_text(
        "See ``first line\n"
        "text <!-- second line``\n\n"
        "[Evil](https://forbidden.invalid/SECRET_ML)\n"
        "[Dead](missing_after_ml.md)\n"
        "Raw \\times leak.\n",
        encoding="utf-8",
    )
    res_ml = _run_awd(str(tmp_path / "ml.md"), "--forbid-link-regex", r"forbidden\.invalid")
    assert res_ml.returncode == 1
    assert "[forbid-link]" in res_ml.stdout
    assert "missing_after_ml.md" in res_ml.stdout
    assert "[latex-raw-macro]" in res_ml.stdout
    assert "SECRET_ML" not in (res_ml.stdout + res_ml.stderr)

    # 5. macOS/Linux exact-segment parity (+, @, :, ; continuations caught; allowlist intact)
    m_pfx = "/Us" + "ers/"
    l_pfx = "/ho" + "me/"
    (tmp_path / "unix_paths.md").write_text(
        f"{m_pfx}Public+Private/file.txt\n"
        f"{l_pfx}runner+1/file.txt\n"
        f"{l_pfx}alice@corp.com/work\n"
        f"{m_pfx}Alice: permission denied\n"
        f"{m_pfx}Shared/ok.txt\n",
        encoding="utf-8",
    )
    res_up = _run_awd(str(tmp_path / "unix_paths.md"), "--check-paths")
    assert res_up.returncode == 1
    assert res_up.stdout.count("[local-path]") == 4

    # 6. Angle-bracket single-token <placeholder> exempt; spaced <my note (v2).md> & forbidden <url> validated
    (tmp_path / "ph.md").write_text(
        "[P1](<placeholder>)\n"
        "[Spaced](<my note (v2).md>)\n",
        encoding="utf-8",
    )
    (tmp_path / "my note (v2).md").write_text("# Target\n", encoding="utf-8")
    assert _run_awd(str(tmp_path / "ph.md")).returncode == 0
    (tmp_path / "ph_bad.md").write_text("[Forbid](<https://forbidden.invalid/x>)\n", encoding="utf-8")
    assert _run_awd(str(tmp_path / "ph_bad.md"), "--forbid-link-regex", r"forbidden\.invalid").returncode == 1

    # 7. Federated sibling skills/ junction escape rejected before enumeration (OS-independent mock)
    umb = tmp_path / "umb_junc"
    pri = umb / "pri"
    sib = umb / "sib"
    outside = tmp_path / "outside_escape"
    pri.mkdir(parents=True)
    (sib / "skills" / "demo").mkdir(parents=True)
    (sib / "skills" / "demo" / "SKILL.md").write_text("# Escaping Skill\n", encoding="utf-8")
    outside.mkdir(parents=True)
    (outside / "example.md").write_text("# Outside\n", encoding="utf-8")
    orig_resolve = Path.resolve

    def _junc_resolve(self, *a, **kw):
        if self == (sib / "skills"):
            return orig_resolve(outside)
        return orig_resolve(self, *a, **kw)

    monkeypatch.setattr(Path, "resolve", _junc_resolve)
    ex_docs, _, _ = awd.discover_federated_context(pri, include_obsidian=False, scope="skills")
    assert all("outside_escape" not in p.as_posix() and "sib" not in p.as_posix() for p in ex_docs)


@pytest.mark.parametrize("optimize", [False, True], ids=["normal", "opt_O"])
def test_s3a_r4_vvg_multiline_code_and_attachment_collision(tmp_path: Path, optimize: bool) -> None:
    """CODEX R4 P1 #4/#5 + Domain-Code R4 P0: multiline inline code <!-- & ![[Board.canvas]] vs Board.canvas.md."""
    # 1. Multiline inline code span with <!-- must NOT blind subsequent broken wikilink
    v1 = tmp_path / "v_ml"
    v1.mkdir()
    (v1 / "00 Master Index.md").write_text("---\nrole: router\n---\n[[Hub - M]]\n", encoding="utf-8")
    (v1 / "Hub - M.md").write_text(
        "---\ntier: tier/hub\n---\n"
        "[[Leaf 1]] [[Leaf 2]]\n"
        "See ``first line\n"
        "text <!-- second line``\n\n"
        "[[Broken After Multiline Code]]\n",
        encoding="utf-8",
    )
    (v1 / "Leaf 1.md").write_text("---\ntier: method\n---\n[[Hub - M]] [[Leaf 2]]\n", encoding="utf-8")
    (v1 / "Leaf 2.md").write_text("---\ntier: asset\n---\n[[Hub - M]]\n", encoding="utf-8")
    r1 = _run_vvg("--vault", str(v1), "--strict", "--json", optimize=optimize)
    assert r1.returncode == 1
    assert any(b["target"] == "Broken After Multiline Code" for b in json.loads(r1.stdout)["broken"])

    # 2. Attachment exclusion runs BEFORE note-stem lookup: ![[Board.canvas]] must NOT link Board.canvas.md
    v2 = tmp_path / "v_canvas"
    v2.mkdir()
    (v2 / "00 Master Index.md").write_text("---\nrole: router\n---\n[[Hub - C]]\n", encoding="utf-8")
    (v2 / "Hub - C.md").write_text("---\ntier: tier/hub\n---\n![[Board.canvas]]\n", encoding="utf-8")
    (v2 / "Board.canvas.md").write_text("---\ntier: asset\n---\nOrphaned note\n", encoding="utf-8")
    r2 = _run_vvg("--vault", str(v2), "--strict", "--json", optimize=optimize)
    assert r2.returncode == 1
    assert json.loads(r2.stdout)["counts"]["orphans"] >= 1

    # Explicit ![[Board.canvas.md]] IS still eligible as a note edge!
    (v2 / "Hub - C.md").write_text(
        "---\ntier: tier/hub\n---\n![[Board.canvas.md]] [[Leaf C]]\n", encoding="utf-8"
    )
    (v2 / "Board.canvas.md").write_text("---\ntier: asset\n---\n[[Hub - C]] [[Leaf C]]\n", encoding="utf-8")
    (v2 / "Leaf C.md").write_text("---\ntier: method\n---\n[[Hub - C]]\n", encoding="utf-8")
    assert _run_vvg("--vault", str(v2), "--strict", optimize=optimize).returncode == 0


# ---------------------------------------------------------------------------
# Stage 3A Round 5 Regressions (Stderr Redaction, Mirror Escape, BOM, Cache, Para Bounds, Title, UNC, BQ Ref)
# ---------------------------------------------------------------------------
def test_s3a_r5_redaction_mirror_escape_bom_cache_para_title_unc_and_bq_ref(
    tmp_path: Path, monkeypatch
) -> None:
    """CODEX R5 P0/P1 + Domain-Code R5 P1: stderr/rx redaction, mirror escape, BOM, cache, para, title, UNC, bq ref."""
    awd = _load_awd()
    # 1. CODEX R5 P0 #1: --files CANARY987.md --forbid-link-regex CANARY987 redacts stderr; regex source redacted too
    res_err = _run_awd(str(tmp_path), "--files", "CANARY987.md", "--forbid-link-regex", "CANARY987")
    assert res_err.returncode == 2
    assert "CANARY987" not in (res_err.stdout + res_err.stderr)

    (tmp_path / "can.md").write_text("[L](https://blocked.test/CANARY987/x)\n", encoding="utf-8")
    res_rx = _run_awd(
        str(tmp_path / "can.md"),
        "--forbid-link-regex", "CANARY987",
        "--deprecated-regex", "CANARY987",
    )
    assert res_rx.returncode == 1
    assert "CANARY987" not in (res_rx.stdout + res_rx.stderr)

    # 2. CODEX R5 P0 #2: Reconstructed escaping mirror endpoint fails closed before read callback
    umb_m = tmp_path / "umb_mir"
    repo_m = umb_m / "repo"
    host_m = tmp_path / "host_mir" / "skills"
    outside_m = tmp_path / "outside_mir"
    (repo_m / "skills" / "demo").mkdir(parents=True)
    (host_m / "demo").mkdir(parents=True)
    outside_m.mkdir(parents=True)
    (host_m / "demo" / "SKILL.md").write_text("---\nname: demo\n---\nOK\n", encoding="utf-8")
    (host_m / "demo" / "extra.md").write_text("# Extra\n", encoding="utf-8")
    (repo_m / "skills" / "demo" / "SKILL.md").write_text("---\nname: demo\n---\nOK\n", encoding="utf-8")
    (repo_m / "skills" / "demo" / "extra.md").write_text("# Fake\n", encoding="utf-8")
    (outside_m / "secret.md").write_text("# Outside\n", encoding="utf-8")
    orig_res_m = Path.resolve
    orig_rb_m = Path.read_bytes
    reads_m = []

    def _esc_resolve(self, *a, **kw):
        if self == (repo_m / "skills" / "demo" / "extra.md"):
            return orig_res_m(outside_m / "secret.md")
        return orig_res_m(self, *a, **kw)

    def _spy_rb_m(self):
        reads_m.append(self)
        return orig_rb_m(self)

    monkeypatch.setattr(awd, "discover_agent_skill_roots", lambda _ws=None: [host_m])
    monkeypatch.setattr(Path, "resolve", _esc_resolve)
    monkeypatch.setattr(Path, "read_bytes", _spy_rb_m)

    class _AM:
        workspace = str(repo_m)
        allow_latex = True
        federated_scope = "skills"

    buf_m = io.StringIO()
    with redirect_stdout(buf_m):
        rc_m = awd.audit_workspace(_AM())
    monkeypatch.undo()
    assert rc_m == 1
    assert "escapes authorized root" in buf_m.getvalue()
    assert (repo_m / "skills" / "demo" / "extra.md") not in reads_m

    # 3. CODEX R5 P1 #3: UTF-8 BOM before # [ARCHIVE] still strips archived lock from --must-keep
    (tmp_path / "bom_arch.md").write_bytes("\ufeff# [ARCHIVE] Old\nLOCK_BOM_1\n".encode("utf-8"))
    assert _run_awd(str(tmp_path / "bom_arch.md"), "--must-keep", "bom_arch.md::LOCK_BOM_1").returncode == 1

    # 4. CODEX R5 P1 #4: Mutual-cycle @include root -> A, B (A <-> B, 13 KB A) emits >24,000 B advisory
    inc_ws = tmp_path / "inc_cyc"
    inc_ws.mkdir()
    (inc_ws / "AGENTS.md").write_text("# Root\n@[a](A.md)\n@[b](B.md)\n", encoding="utf-8")
    (inc_ws / "A.md").write_text("@[b](B.md)\n" + ("a" * 13000) + "\n", encoding="utf-8")
    (inc_ws / "B.md").write_text("@[a](A.md)\n" + ("b" * 20) + "\n", encoding="utf-8")
    res_ic = _run_awd(str(inc_ws), "--files", "AGENTS.md")
    assert res_ic.returncode == 0
    assert "[inlined-bytes-budget]" in res_ic.stdout

    # 5. Domain-Code R5 P1 #4: UNC @include //attacker.invalid/share/a.md never invokes Path.resolve()
    unc_ws = tmp_path / "unc_ws"
    unc_ws.mkdir()
    (unc_ws / "AGENTS.md").write_text("# Root\n@[Unc](//attacker.invalid/share/a.md)\n", encoding="utf-8")
    resolved_targets = []
    orig_res_u = Path.resolve

    def _spy_res_u(self, *a, **kw):
        resolved_targets.append(str(self))
        return orig_res_u(self, *a, **kw)

    monkeypatch.setattr(Path, "resolve", _spy_res_u)

    class _AU:
        workspace = str(unc_ws)
        files = ["AGENTS.md"]
        allow_latex = True

    buf_u = io.StringIO()
    with redirect_stdout(buf_u):
        awd.audit_workspace(_AU())
    monkeypatch.undo()
    assert not any("attacker.invalid" in s for s in resolved_targets)

    # 6. Domain-Code R5 P1 #1/#3/#5: stray ` across blank line/fence, unclosed title blank line, BQ ref-def
    (tmp_path / "ok.md").write_text("# OK\n", encoding="utf-8")
    (tmp_path / "para.md").write_text(
        "Stray unpaired ` tick in para 1.\n\n"
        "[Evil](https://forbidden.invalid/SECRET_P2)\n"
        "[Dead](missing_p2.md)\n"
        "> [ref_bq]: https://forbidden.invalid/SECRET_BQ\n"
        "> [dead_bq]: missing_in_bq.md\n"
        "Raw \\times in para 2.\n"
        "<details><summary>[ARCHIVE] Old</summary>RETIRED_P2</details>\n\n"
        "Normal `code_ok` in para 3.\n",
        encoding="utf-8",
    )
    res_p = _run_awd(
        str(tmp_path / "para.md"),
        "--forbid-link-regex", r"forbidden\.invalid",
        "--must-keep", "para.md::RETIRED_P2",
    )
    assert res_p.returncode == 1
    assert res_p.stdout.count("[forbid-link]") == 2
    assert "missing_p2.md" in res_p.stdout
    assert "missing_in_bq.md" in res_p.stdout
    assert "[latex-raw-macro]" in res_p.stdout
    assert "[must-keep-missing]" in res_p.stdout

    (tmp_path / "title_bl.md").write_text(
        'See [not a link](ok.md "unclosed title)\n\n'
        "[Evil](https://forbidden.invalid/SECRET_TITLE)\n"
        "[Dead](missing_after_title.md)\n\n"
        'Trailing quote")\n',
        encoding="utf-8",
    )
    res_tb = _run_awd(str(tmp_path / "title_bl.md"), "--forbid-link-regex", r"forbidden\.invalid")
    assert res_tb.returncode == 1
    assert "[forbid-link]" in res_tb.stdout
    assert "missing_after_title.md" in res_tb.stdout


@pytest.mark.parametrize("optimize", [False, True], ids=["normal", "opt_O"])
def test_s3a_r5_vvg_stray_backtick_paragraph_boundary(tmp_path: Path, optimize: bool) -> None:
    """Domain-Code R5 P1 #2: stray unpaired backtick in Para 1 must NOT swallow [[LIVE_BROKEN_LINK]] in Para 2."""
    v = tmp_path / "v_para"
    v.mkdir()
    (v / "00 Master Index.md").write_text("---\nrole: router\n---\n[[Hub - P]]\n", encoding="utf-8")
    (v / "Hub - P.md").write_text(
        "---\ntier: tier/hub\n---\n"
        "[[Leaf 1]] [[Leaf 2]]\n"
        "Stray ` backtick in para 1.\n\n"
        "[[LIVE_BROKEN_LINK]]\n\n"
        "`normal_code` in para 3.\n",
        encoding="utf-8",
    )
    (v / "Leaf 1.md").write_text("---\ntier: method\n---\n[[Hub - P]] [[Leaf 2]]\n", encoding="utf-8")
    (v / "Leaf 2.md").write_text("---\ntier: asset\n---\n[[Hub - P]]\n", encoding="utf-8")
    res = _run_vvg("--vault", str(v), "--strict", "--json", optimize=optimize)
    assert res.returncode == 1
    assert any(b["target"] == "LIVE_BROKEN_LINK" for b in json.loads(res.stdout)["broken"])


# ---------------------------------------------------------------------------
# Stage 3A Round 6 Regressions (Encoded UNC, Unquoted/Backtick HTML, Label Redact, Staged Mirror, <!-->, Schemes)
# ---------------------------------------------------------------------------
def test_s3a_r6_unc_html_attrs_label_redact_staged_mirror_empty_comment_schemes_and_unclosed_det(
    tmp_path: Path, monkeypatch
) -> None:
    """CODEX R6 P0/P1 + Domain-Code R6 P0/P1/P2: %2F%2F UNC, unquoted/backtick href, label redact, overlay mirror."""
    awd = _load_awd()
    # 1. %2F%2F encoded UNC in both ordinary link and @include NEVER calls Path.resolve()
    u_ws = tmp_path / "unc_enc"
    u_ws.mkdir()
    (u_ws / "AGENTS.md").write_text(
        "[UNC](%2F%2Fattacker.invalid%2Fshare%2Fa.md)\n"
        "@[x](%2F%2Fattacker.invalid%2Fshare%2Fb.md)\n",
        encoding="utf-8",
    )
    resolved_u = []
    orig_res = Path.resolve

    def _spy_res(self, *a, **kw):
        resolved_u.append(str(self))
        return orig_res(self, *a, **kw)

    monkeypatch.setattr(Path, "resolve", _spy_res)

    class _AU2:
        workspace = str(u_ws)
        files = ["AGENTS.md"]
        allow_latex = True

    buf_u = io.StringIO()
    with redirect_stdout(buf_u):
        rc_u = awd.audit_workspace(_AU2())
    monkeypatch.undo()
    assert rc_u == 1
    assert not any("attacker.invalid" in s for s in resolved_u)

    # 2. Unquoted HTML href, quoted backtick-bearing href, and [SENTINEL](https://blocked/SENTINEL) -> 0 SENTINEL leaks
    (tmp_path / "html_f.md").write_text(
        "<a href=https://blocked/SENTINEL_UNQ>x</a> OLD_TOK_H\n"
        '<a href="https://blocked/`SENTINEL_BT`">y</a>\n'
        "[SENTINEL_LBL](https://blocked/SENTINEL_LBL)\n",
        encoding="utf-8",
    )
    res_h = _run_awd(
        str(tmp_path / "html_f.md"),
        "--forbid-link-regex", r"^https://blocked/",
        "--deprecated", "OLD_TOK_H",
    )
    assert res_h.returncode == 1
    assert res_h.stdout.count("[forbid-link]") == 3
    comb_h = res_h.stdout + res_h.stderr
    for tok in ("SENTINEL_UNQ", "SENTINEL_BT", "SENTINEL_LBL"):
        assert tok not in comb_h

    # 3. Staged-only docs/item.md + copy/docs_reference/item.md auto-mirror detects raw drift
    sm_ws = tmp_path / "sm_ws"
    sm_ws.mkdir()
    st_src = tmp_path / "staged_src.md"
    st_dst = tmp_path / "staged_dst.md"
    st_src.write_text("# Canonical v1\n", encoding="utf-8")
    st_dst.write_text("# Diverged v2\n", encoding="utf-8")
    res_sm = _run_awd(
        str(sm_ws),
        "--stage-map", f"{st_src}:docs/item.md",
        "--stage-map", f"{st_dst}:copy/docs_reference/item.md",
    )
    assert res_sm.returncode == 1
    assert "Mirror content drift detected:" in res_sm.stdout

    # 4. HTML5/CommonMark self-closing comments <!--> and <!---> in .md and .html never blind trailing links
    (tmp_path / "ec.md").write_text(
        "Hello <!--> mid <!---> world\n"
        "[Evil](https://forbidden.invalid/SECRET_EC)\n"
        "[Dead](missing_ec.md)\n",
        encoding="utf-8",
    )
    (tmp_path / "ec.html").write_text(
        '<p><!--></p><p><!---></p><a href="https://forbidden.invalid/SECRET_ECH">x</a>\n',
        encoding="utf-8",
    )
    res_ec = _run_awd(str(tmp_path), "--files", "ec.md,ec.html", "--forbid-link-regex", r"forbidden\.invalid")
    assert res_ec.returncode == 1
    assert res_ec.stdout.count("[forbid-link]") == 2
    assert "missing_ec.md" in res_ec.stdout

    # 5. Uppercase RFC 3986 schemes HTTPS:// and MAILTO: accepted cleanly
    (tmp_path / "up_scheme.md").write_text(
        "[Site](HTTPS://example.com/docs)\n[Mail](MAILTO:a@example.com)\n",
        encoding="utf-8",
    )
    assert _run_awd(str(tmp_path / "up_scheme.md")).returncode == 0

    # 6. Unclosed <details><summary>[ARCHIVE] Old</summary> strips retired token to EOF for --must-keep
    (tmp_path / "unclosed_det.md").write_text(
        "<details><summary>[ARCHIVE] Old</summary>\nRETIRED_UNCLOSED\n",
        encoding="utf-8",
    )
    assert _run_awd(
        str(tmp_path / "unclosed_det.md"), "--must-keep", "unclosed_det.md::RETIRED_UNCLOSED"
    ).returncode == 1


@pytest.mark.parametrize("optimize", [False, True], ids=["normal", "opt_O"])
def test_s3a_r6_vvg_empty_comments_and_drive_rel_attachment(tmp_path: Path, optimize: bool) -> None:
    """Domain-Code R6 P1/P2: <!--> / <!---> in VVG & drive-relative ![[C:foo.dat]] rejected."""
    v = tmp_path / "v_r6"
    v.mkdir()
    (v / "foo.dat").write_bytes(b"DATA")
    (v / "00 Master Index.md").write_text("---\nrole: router\n---\n[[Hub - R6]]\n", encoding="utf-8")
    (v / "Hub - R6.md").write_text(
        "---\ntier: tier/hub\n---\n"
        "[[Leaf 1]] [[Leaf 2]]\n"
        "Text <!--> ok <!---> ok\n"
        "[[BROKEN_AFTER_EMPTY_COMMENT]]\n"
        "![[C:foo.dat]]\n",
        encoding="utf-8",
    )
    (v / "Leaf 1.md").write_text("---\ntier: method\n---\n[[Hub - R6]] [[Leaf 2]]\n", encoding="utf-8")
    (v / "Leaf 2.md").write_text("---\ntier: asset\n---\n[[Hub - R6]]\n", encoding="utf-8")
    res = _run_vvg("--vault", str(v), "--strict", "--json", cwd=v, optimize=optimize)
    assert res.returncode == 1
    tgts = {b["target"] for b in json.loads(res.stdout)["broken"]}
    assert "BROKEN_AFTER_EMPTY_COMMENT" in tgts
    assert "C:foo.dat" in tgts


# ---------------------------------------------------------------------------
# Stage 3A Round 7 Regressions (@include, <script src>, Stderr, data-href, Staged Skill, Outer Badge, BQ <!--)
# ---------------------------------------------------------------------------
def test_s3a_r7_include_script_stderr_datahref_staged_skill_badge_backtick_and_comments(
    tmp_path: Path, monkeypatch
) -> None:
    """CODEX R7 P0/P1 + Domain-Code R7 P0/P1: 100% coverage of Round 7 findings."""
    awd = _load_awd()
    # 1. CODEX R7 P0 #1: @[doc](blocked.md?x=`SENTINEL`) NEVER reads blocked.md when SENTINEL forbidden
    inc_ws = tmp_path / "inc_bt"
    inc_ws.mkdir()
    (inc_ws / "AGENTS.md").write_text("# A\n@[doc](blocked.md?x=`SENTINEL`)\n", encoding="utf-8")
    (inc_ws / "blocked.md").write_text("SECRET_TARGET\n", encoding="utf-8")
    reads_bt = []
    orig_rb = Path.read_bytes

    def _spy_rb(self):
        reads_bt.append(self.name)
        return orig_rb(self)

    monkeypatch.setattr(Path, "read_bytes", _spy_rb)

    class _ABT:
        workspace = str(inc_ws)
        files = ["AGENTS.md"]
        forbid_link_regex = ["SENTINEL"]
        allow_latex = True

    buf_bt = io.StringIO()
    with redirect_stdout(buf_bt):
        rc_bt = awd.audit_workspace(_ABT())
    monkeypatch.undo()
    assert rc_bt == 1
    assert "blocked.md" not in reads_bt

    # 2. CODEX R7 P0 #2 + P1 #4: <script src="..."> caught; data-href / data-src / quoted title ignored
    (tmp_path / "scr.html").write_text(
        '<script src="https://host/SENTINEL_SCR"></script>\n'
        '<a data-href="https://host/SENTINEL_DATA" data-src="SENTINEL_DS" title="href=SENTINEL_T">ok</a>\n',
        encoding="utf-8",
    )
    res_scr = _run_awd(str(tmp_path / "scr.html"), "--forbid-link-regex", "SENTINEL_")
    assert res_scr.returncode == 1
    assert res_scr.stdout.count("[forbid-link]") == 1
    assert "SENTINEL_" not in (res_scr.stdout + res_scr.stderr)

    # 3. CODEX R7 P0 #3: Invalid regex (?P=SENTINEL) & unknown CLI arg with SENTINEL never leak on stderr
    r_bad_rx = _run_awd(
        str(tmp_path / "scr.html"),
        "--forbid-link-regex", "SENTINEL_STD",
        "--forbid-link-regex", "(?P=SENTINEL_STD)",
    )
    assert r_bad_rx.returncode == 2
    assert "SENTINEL_STD" not in (r_bad_rx.stdout + r_bad_rx.stderr)
    r_bad_arg = _run_awd(
        str(tmp_path / "scr.html"),
        "--forbid-link-regex", "SENTINEL_ARG",
        "--unknown-SENTINEL_ARG",
    )
    assert r_bad_arg.returncode == 2
    assert "SENTINEL_ARG" not in (r_bad_arg.stdout + r_bad_arg.stderr)

    # 4. CODEX R7 P1 #5: Staged-only skill file absent from physical disk enters skill mirror parity
    sk_ws = tmp_path / "sk_ov"
    host_sk = tmp_path / "host_ov" / "skills"
    (sk_ws / "skills" / "demo").mkdir(parents=True)
    (host_sk / "demo").mkdir(parents=True)
    (sk_ws / "skills" / "demo" / "SKILL.md").write_text("---\nname: demo\n---\nOK\n", encoding="utf-8")
    (host_sk / "demo" / "SKILL.md").write_text("---\nname: demo\n---\nOK\n", encoding="utf-8")
    st_new = tmp_path / "new_ref.md"
    st_new.write_text("# Staged Only Ref\n", encoding="utf-8")
    monkeypatch.setattr(awd, "discover_agent_skill_roots", lambda _ws=None: [host_sk])

    class _ASk:
        workspace = str(sk_ws)
        allow_latex = True
        federated_scope = "skills"
        stage_map = [f"{st_new}:skills/demo/references/new_ref.md"]

    buf_sk = io.StringIO()
    with redirect_stdout(buf_sk):
        rc_sk = awd.audit_workspace(_ASk())
    monkeypatch.undo()
    assert rc_sk == 1
    assert "Mirror source missing" in buf_sk.getvalue() or "Mirror target missing" in buf_sk.getvalue()

    # 5. Domain-Code R7 P0 #1: Broken outer link wrapping forbidden inner badge / <img> redacts outer label
    (tmp_path / "ob.md").write_text(
        "[![SENTINEL_BADGE_99](https://blocked.test/SENTINEL_BADGE_99)](missing_outer.md)\n"
        '[<img alt="SENTINEL_IMG_88" src="https://blocked.test/SENTINEL_IMG_88">](missing_outer2.md)\n',
        encoding="utf-8",
    )
    res_ob = _run_awd(str(tmp_path / "ob.md"), "--forbid-link-regex", r"^https://blocked\.test/")
    assert res_ob.returncode == 1
    assert "SENTINEL_BADGE_99" not in (res_ob.stdout + res_ob.stderr)
    assert "SENTINEL_IMG_88" not in (res_ob.stdout + res_ob.stderr)

    # 6. Domain-Code R7 P0 #2: Backtick-bearing ref-defs & URI autolinks caught
    (tmp_path / "bt_ref.md").write_text(
        "[ref1]: https://blocked.test/`SECRET1`/page\n"
        "[ref2]: <https://blocked.test/`SECRET2`>\n"
        "<https://blocked.test/`SECRET3`>\n"
        "[ref4]: missing_`file`_name.md\n",
        encoding="utf-8",
    )
    res_br = _run_awd(str(tmp_path / "bt_ref.md"), "--forbid-link-regex", "SECRET")
    assert res_br.returncode == 1
    assert res_br.stdout.count("[forbid-link]") == 3
    assert "missing_`file`_name.md" in res_br.stdout

    # 7. Domain-Code R7 P1 #3: BQ unclosed <!--, mid-line <!-- in URL, and .html quoted attr <!--
    (tmp_path / "cm_bq.md").write_text(
        "> <!-- unclosed in bq\n\n"
        "[Ok](https://ok.test/a<!--b)\n"
        "[Evil](https://blocked.test/SECRET_CM)\n"
        "[Dead](missing_cm.md)\n",
        encoding="utf-8",
    )
    (tmp_path / "cm_attr.html").write_text(
        '<a href="https://ok.test/a<!--b">1</a>\n'
        '<a href="https://blocked.test/SECRET_HATTR">2</a>\n',
        encoding="utf-8",
    )
    res_cm = _run_awd(str(tmp_path), "--files", "cm_bq.md,cm_attr.html", "--forbid-link-regex", r"blocked\.test")
    assert res_cm.returncode == 1
    assert res_cm.stdout.count("[forbid-link]") == 2
    assert "missing_cm.md" in res_cm.stdout


@pytest.mark.parametrize("optimize", [False, True], ids=["normal", "opt_O"])
def test_s3a_r7_vvg_bq_comment_and_leading_slash_rejection(tmp_path: Path, optimize: bool, monkeypatch) -> None:
    """Domain-Code R7 P1 #4/#5: BQ unclosed <!-- terminated & leading-slash ![[/...]] rejected pre-resolve."""
    v = tmp_path / "v_r7"
    v.mkdir()
    (v / "secret.dat").write_bytes(b"DAT")
    (v / "00 Master Index.md").write_text("---\nrole: router\n---\n[[Hub - R7]]\n", encoding="utf-8")
    # Drive-less root-relative path pointing to secret.dat inside vault (Windows edge case!)
    vault_no_drive = "/" + (v / "secret.dat").resolve().as_posix().split(":/", 1)[-1]
    (v / "Hub - R7.md").write_text(
        "---\ntier: tier/hub\n---\n"
        "[[Leaf 1]] [[Leaf 2]]\n"
        "> <!-- unclosed bq comment\n\n"
        "[[BROKEN_AFTER_BQ_COMMENT]]\n"
        f"![[{vault_no_drive}]]\n"
        "![[/Windows/System32/drivers/etc/hosts]]\n",
        encoding="utf-8",
    )
    (v / "Leaf 1.md").write_text("---\ntier: method\n---\n[[Hub - R7]] [[Leaf 2]]\n", encoding="utf-8")
    (v / "Leaf 2.md").write_text("---\ntier: asset\n---\n[[Hub - R7]]\n", encoding="utf-8")
    res = _run_vvg("--vault", str(v), "--strict", "--json", optimize=optimize)
    assert res.returncode == 1
    tgts = {b["target"] for b in json.loads(res.stdout)["broken"]}
    assert "BROKEN_AFTER_BQ_COMMENT" in tgts
    assert vault_no_drive in tgts
    assert "/Windows/System32/drivers/etc/hosts" in tgts

    # Verify Path.resolve is never called on external /Windows/... path
    vvg = _load_vvg()
    resolved_vvg = []
    orig_rv = Path.resolve

    def _spy_rv(self, *a, **kw):
        resolved_vvg.append(str(self))
        return orig_rv(self, *a, **kw)

    monkeypatch.setattr(Path, "resolve", _spy_rv)
    vvg.analyze_vault(v, strict_2hop=True, strict_flat=True, strict_fm=True)
    monkeypatch.undo()
    assert not any("System32" in s for s in resolved_vvg)


# ---------------------------------------------------------------------------
# Stage 3A Round 8 Regressions (BOM/List RefDef, Commented Summary, HTML Single-Pass, Mermaid <!--, \x0c, Unclosed Tag)
# ---------------------------------------------------------------------------
def test_s3a_r8_bom_refdef_commented_summary_html_singlepass_mermaid_ff_and_unclosed_tag(tmp_path: Path) -> None:
    """CODEX R8 P0/P1 + Domain-Code R8 P0/P1: BOM/list ref-def, commented summary, HTML pass, <!-- + mermaid, \\x0c."""
    # 1. CODEX R8 P0 #1: BOM + first-line ref-def + list ref-def -> blocks & 0 SENTINEL leak even with --deprecated
    (tmp_path / "bom_ref.md").write_bytes(
        "\ufeff[OLD]: https://private/SENTINEL_BOM\n\n"
        "- [L1]: https://private/SENTINEL_LIST\n\n"
        "[OLD]\n".encode("utf-8")
    )
    res_br = _run_awd(
        str(tmp_path / "bom_ref.md"),
        "--forbid-link-regex", r"^https://private/",
        "--deprecated", "OLD",
    )
    assert res_br.returncode == 1
    assert res_br.stdout.count("[forbid-link]") == 2
    assert "SENTINEL_BOM" not in (res_br.stdout + res_br.stderr)
    assert "SENTINEL_LIST" not in (res_br.stdout + res_br.stderr)

    # 2. CODEX R8 P1 #2: Commented-out <summary> before real <summary>[ARCHIVE]</summary> still strips LOCK
    (tmp_path / "csum.md").write_text(
        "<details><!-- <summary>demo</summary> --><summary>[ARCHIVE]</summary>LOCK_CSUM</details>\n",
        encoding="utf-8",
    )
    assert _run_awd(str(tmp_path / "csum.md"), "--must-keep", "csum.md::LOCK_CSUM").returncode == 1

    # 3. Domain-Code R8 P0 #1: Single-pass HTML handles <!-- <script> -->, <!-- <style> -->, & title="a>b" src=...
    (tmp_path / "sp.html").write_text(
        "<!-- <script> -->\n"
        '<a href="https://forbidden.invalid/SECRET_SP1">1</a>\n'
        '<script>var s = "<!--";</script>\n'
        "<!-- <style> -->\n"
        '<a href="https://forbidden.invalid/SECRET_SP2">2</a>\n'
        "<style>.a{}</style>\n"
        '<script title="a>b" src="https://forbidden.invalid/SECRET_SP3"></script>\n',
        encoding="utf-8",
    )
    res_sp = _run_awd(str(tmp_path / "sp.html"), "--forbid-link-regex", r"forbidden\.invalid")
    assert res_sp.returncode == 1
    assert res_sp.stdout.count("[forbid-link]") == 3

    # 4. Domain-Code R8 P0 #2: Mid-line <!-- + blank line + Mermaid A --> B & 4-space indented <!-- never blind
    (tmp_path / "m2a.md").write_text(
        "See [Ok](https://ok.test/a<!--b)\n\n"
        "    <!-- 4-space indented code block\n\n"
        "[Evil](https://forbidden.invalid/SECRET_M2A)\n"
        "[Dead](missing_m2a.md)\n"
        "Raw \\times leak.\n"
        "## [ARCHIVE] Old\n"
        "RETIRED_M2A\n\n"
        "```mermaid\nflowchart LR\n    A --> B\n```\n",
        encoding="utf-8",
    )
    res_m2 = _run_awd(
        str(tmp_path / "m2a.md"),
        "--forbid-link-regex", r"forbidden\.invalid",
        "--must-keep", "m2a.md::RETIRED_M2A",
    )
    assert res_m2.returncode == 1
    assert "[forbid-link]" in res_m2.stdout
    assert "missing_m2a.md" in res_m2.stdout
    assert "[latex-raw-macro]" in res_m2.stdout
    assert "[must-keep-missing]" in res_m2.stdout

    # 5. Domain-Code R8 P1 #4: Form-feed \x0c and \u2028 never crash _scan_local_paths_in_text or misalign redaction
    u_pfx = "C:/Us" + "ers/"
    (tmp_path / "ff.md").write_text(
        f"P1\x0cP2\u2028[Doc](file:///{u_pfx}SECRET_FF_USER/doc.pdf)\n",
        encoding="utf-8",
    )
    res_ff = _run_awd(str(tmp_path / "ff.md"), "--check-paths", "--forbid-link-regex", r"^file:///")
    assert res_ff.returncode == 1
    assert "SECRET_FF_USER" not in (res_ff.stdout + res_ff.stderr)

    # 6. Domain-Code R8 P1 #5: Unclosed quote in stray <a title="... across blank line never swallows live <a href>
    (tmp_path / "uq.md").write_text(
        '<a title="unclosed\n\n'
        '<a href="https://forbidden.invalid/SECRET_UQ1">click</a>\n\n'
        'tail " >\n'
        "<x a='unclosed\n\n"
        '<a href="https://forbidden.invalid/SECRET_UQ2">click2</a>\n\n'
        "end ' >\n",
        encoding="utf-8",
    )
    res_uq = _run_awd(str(tmp_path / "uq.md"), "--forbid-link-regex", r"forbidden\.invalid")
    assert res_uq.returncode == 1
    assert res_uq.stdout.count("[forbid-link]") == 2


@pytest.mark.parametrize("optimize", [False, True], ids=["normal", "opt_O"])
def test_s3a_r8_vvg_yaml_mapping_unicode_mermaid_and_indented_comment(tmp_path: Path, optimize: bool) -> None:
    """CODEX R8 P1 #3 + Domain-Code R8 P1 #3: title:demo fails, Unicode key passes, mid-line/indented <!-- in VVG."""
    # 1. Unicode YAML key passes --strict-fm; missing-space 'title:demo' fails --strict-fm
    v_ok = tmp_path / "v_uni"
    v_ok.mkdir()
    (v_ok / "00 Master Index.md").write_text("---\nชื่อ: เราเตอร์\n---\n[[Hub - U]]\n", encoding="utf-8")
    (v_ok / "Hub - U.md").write_text("---\ntier: tier/hub\n---\n[[Leaf 1]] [[Leaf 2]]\n", encoding="utf-8")
    (v_ok / "Leaf 1.md").write_text("---\nหัวข้อ: บันทึก\n---\n[[Hub - U]] [[Leaf 2]]\n", encoding="utf-8")
    (v_ok / "Leaf 2.md").write_text("---\nสถานะ: ใช้งาน\n---\n[[Hub - U]]\n", encoding="utf-8")
    assert _run_vvg("--vault", str(v_ok), "--strict", optimize=optimize).returncode == 0

    (v_ok / "Leaf 2.md").write_text("---\ntitle:demo\n---\n[[Hub - U]]\n", encoding="utf-8")
    r_bad_fm = _run_vvg("--vault", str(v_ok), "--strict", "--json", optimize=optimize)
    assert r_bad_fm.returncode == 1
    assert json.loads(r_bad_fm.stdout)["counts"]["missing_fm"] == 1

    # 2. Mid-line <!-- + Mermaid A --> B and 4-space indented <!-- never blind subsequent [[BROKEN]]
    v_cm = tmp_path / "v_cm8"
    v_cm.mkdir()
    (v_cm / "00 Master Index.md").write_text("---\nrole: router\n---\n[[Hub - M8]]\n", encoding="utf-8")
    (v_cm / "Hub - M8.md").write_text(
        "---\ntier: tier/hub\n---\n"
        "[[Leaf 1]] [[Leaf 2]]\n"
        "HTML comments start with <!-- here.\n\n"
        "    <!-- 4-space indented code\n\n"
        "[[BROKEN_M8]]\n\n"
        "```mermaid\nflowchart LR\n    A --> B\n```\n",
        encoding="utf-8",
    )
    (v_cm / "Leaf 1.md").write_text("---\ntier: method\n---\n[[Hub - M8]] [[Leaf 2]]\n", encoding="utf-8")
    (v_cm / "Leaf 2.md").write_text("---\ntier: asset\n---\n[[Hub - M8]]\n", encoding="utf-8")
    r_cm = _run_vvg("--vault", str(v_cm), "--strict", "--json", optimize=optimize)
    assert r_cm.returncode == 1
    assert any(b["target"] == "BROKEN_M8" for b in json.loads(r_cm.stdout)["broken"])


# ---------------------------------------------------------------------------
# Stage 3A Round 10 Regressions (<!-- in Tag/Link/RefDef, ATX/HR Backtick Stop, Escaped/Multiline RefDef Titles)
# ---------------------------------------------------------------------------
def test_s3a_r10_comment_in_tag_link_refdef_atx_hr_backtick_and_refdef_titles(tmp_path: Path) -> None:
    """Domain-Code R10 P0/P1: <!-- inside tags/links/refdefs + trailing <!-- note -->, ATX/HR stop, ref titles."""
    # 1. <!-- inside inline link, HTML tag attr, link title, and ref-def + trailing <!-- note --> never masks content
    (tmp_path / "ok.md").write_text("# OK\n", encoding="utf-8")
    (tmp_path / "c_in.md").write_text(
        "[Ok](https://ok.test/a<!--b) [Evil1](https://forbidden.invalid/SECRET_L1) [Dead1](missing_l1.md) <!-- n1 -->\n"
        '<a href="https://ok.test/a<!--b">1</a> [Evil2](https://forbidden.invalid/SECRET_L2) <!-- n2 -->\n'
        '<a href="https://ok.test/a<!--b">1</a>\n'
        "[Evil3](https://forbidden.invalid/SECRET_P1)\n"
        "[Dead2](missing_p1.md)\n"
        "Raw \\times leak.\n"
        "<!-- normal comment -->\n\n"
        '[a](ok.md "title <!--") [Evil4](https://forbidden.invalid/SECRET_TCM) <!-- n3 -->\n\n'
        "[r]: https://ok.test/a<!--b\n"
        "[Evil5](https://forbidden.invalid/SECRET_RCM)\n"
        "<!-- n4 -->\n",
        encoding="utf-8",
    )
    res_c = _run_awd(str(tmp_path / "c_in.md"), "--forbid-link-regex", r"forbidden\.invalid")
    assert res_c.returncode == 1
    assert res_c.stdout.count("[forbid-link]") == 5
    assert "missing_l1.md" in res_c.stdout and "missing_p1.md" in res_c.stdout
    assert "[latex-raw-macro]" in res_c.stdout

    # 2. Stray ` before ATX heading or --- thematic break stops inline-code search
    (tmp_path / "atx_hr.md").write_text(
        "Stray ` backtick before heading.\n"
        "## Next Section\n"
        "[EvilA](https://forbidden.invalid/SECRET_ATX)\n"
        "[DeadA](missing_atx.md)\n"
        "Raw \\times leak.\n"
        "<details><summary>[ARCHIVE] Old</summary>RETIRED_ATX</details>\n"
        "Normal `code` span.\n"
        "Stray ` backtick before hr.\n"
        "---\n"
        "[EvilH](https://forbidden.invalid/SECRET_HR)\n"
        "Normal `code2`.\n",
        encoding="utf-8",
    )
    res_ah = _run_awd(
        str(tmp_path / "atx_hr.md"),
        "--forbid-link-regex", r"forbidden\.invalid",
        "--must-keep", "atx_hr.md::RETIRED_ATX",
    )
    assert res_ah.returncode == 1
    assert res_ah.stdout.count("[forbid-link]") == 2
    assert "missing_atx.md" in res_ah.stdout
    assert "[latex-raw-macro]" in res_ah.stdout
    assert "[must-keep-missing]" in res_ah.stdout

    # 3. CommonMark §4.7 ref-def with escaped-quote title and multi-line non-blank-line title
    (tmp_path / "rt.md").write_text(
        '[r1]: https://forbidden.invalid/SECRET_R1 "say \\"hi\\""\n'
        '[r2]: https://forbidden.invalid/SECRET_R2 "multi\n'
        'line title"\n'
        '[r3]: missing_ref_escaped.md "say \\"hi\\""\n',
        encoding="utf-8",
    )
    res_rt = _run_awd(str(tmp_path / "rt.md"), "--forbid-link-regex", r"forbidden\.invalid")
    assert res_rt.returncode == 1
    assert res_rt.stdout.count("[forbid-link]") == 2
    assert "missing_ref_escaped.md" in res_rt.stdout


@pytest.mark.parametrize("optimize", [False, True], ids=["normal", "opt_O"])
def test_s3a_r10_vvg_atx_hr_backtick_and_tag_link_comments(tmp_path: Path, optimize: bool) -> None:
    """Domain-Code R10 P1 #4: ATX/HR backtick termination and <!-- inside links/tags in VVG."""
    v = tmp_path / "v_r10"
    v.mkdir()
    (v / "00 Master Index.md").write_text("---\nrole: router\n---\n[[Hub - R10]]\n", encoding="utf-8")
    (v / "Hub - R10.md").write_text(
        "---\ntier: tier/hub\n---\n"
        "[[Leaf 1]] [[Leaf 2]]\n"
        "Stray ` backtick before heading.\n"
        "## Next Section\n"
        "[[BROKEN_AFTER_ATX]]\n"
        "Normal `code` span.\n"
        "Stray ` backtick.\n"
        "---\n"
        "[[BROKEN_AFTER_HR]]\n"
        "Normal `code2`.\n"
        "[Ok](https://ok.test/a<!--b) [[BROKEN_SAME_LINE]] <!-- note -->\n"
        '<a href="https://ok.test/a<!--b">1</a>\n'
        "[[BROKEN_SAME_PARA]]\n"
        "<!-- note2 -->\n",
        encoding="utf-8",
    )
    (v / "Leaf 1.md").write_text("---\ntier: method\n---\n[[Hub - R10]] [[Leaf 2]]\n", encoding="utf-8")
    (v / "Leaf 2.md").write_text("---\ntier: asset\n---\n[[Hub - R10]]\n", encoding="utf-8")
    res = _run_vvg("--vault", str(v), "--strict", "--json", optimize=optimize)
    assert res.returncode == 1
    tgts = {b["target"] for b in json.loads(res.stdout)["broken"]}
    for exp in ("BROKEN_AFTER_ATX", "BROKEN_AFTER_HR", "BROKEN_SAME_LINE", "BROKEN_SAME_PARA"):
        assert exp in tgts


# ---------------------------------------------------------------------------
# Stage 3A Round 11 Regressions (Anchored Stderr, D6 skills/*, UTF-8 Err, [NOTE]:, Mid-< RefDef, Multi-line, Hub)
# ---------------------------------------------------------------------------
def test_s3a_r11_stderr_d6_skills_utf8_note_prose_mid_angle_refdef_and_multiline_links(tmp_path: Path) -> None:
    """CODEX R11 P0/P1/P2 + Domain-Code R11 P0/P1: anchored stderr, D6 skills, UTF-8 err, [NOTE]:, mid-< refdef."""
    # 1. CODEX R11 P0 #1: Anchored --forbid-link-regex "^https://private/.*$" redacts --files error on stderr
    r_st = _run_awd(
        str(tmp_path),
        "--forbid-link-regex", r"^https://private/.*$",
        "--files", "https://private/SECRET_ANCHOR_ERR",
    )
    assert r_st.returncode == 2
    assert "SECRET_ANCHOR_ERR" not in (r_st.stdout + r_st.stderr)

    # 2. CODEX R11 P1 #2: D6 NEVER waives skills/docs_reference/x.md even under automatic mirror discovery
    sk_ws = tmp_path / "d6_sk"
    sk_ws.mkdir()
    st_a = tmp_path / "d6_a.md"
    st_b = tmp_path / "d6_b.md"
    st_a.write_text("# Original\n", encoding="utf-8")
    st_b.write_text('<!-- xsync:sanitized-edition reason="try-bypass" -->\n# Diverged\n', encoding="utf-8")
    r_d6s = _run_awd(
        str(sk_ws),
        "--stage-map", f"{st_a}:docs/x.md",
        "--stage-map", f"{st_b}:skills/docs_reference/x.md",
    )
    assert r_d6s.returncode == 1
    assert "Mirror content drift detected:" in r_d6s.stdout

    # 3. CODEX R11 P2 #3: Invalid UTF-8 in --deprecated-file and --must-keep-file returns controlled exit 2
    bad_utf8 = tmp_path / "bad_utf8.txt"
    bad_utf8.write_bytes(b"\xff\xfe\x80invalid")
    assert _run_awd(str(tmp_path), "--deprecated-file", str(bad_utf8)).returncode == 2
    assert _run_awd(str(tmp_path), "--must-keep-file", str(bad_utf8)).returncode == 2

    # 4. Domain-Code R11 P0 #1: [NOTE]: prose runs normal inline-code & HTML-comment masking (zero bypass/FP)
    (tmp_path / "note_p.md").write_text(
        "[NOTE]: See config <!-- [old](removed.md) and \\times -->\n"
        "- [Step]: Init <!--\n"
        "[old2](removed2.md) and \\times\n"
        "-->\n"
        "<!--\n"
        "## [ARCHIVE] Commented Archive\n"
        "[old3](removed3.md)\n"
        "-->\n"
        "ACTIVE_LOCK_NOTE\n",
        encoding="utf-8",
    )
    assert _run_awd(str(tmp_path / "note_p.md"), "--must-keep", "note_p.md::ACTIVE_LOCK_NOTE").returncode == 0

    (tmp_path / "note_sec.md").write_text(
        "[NOTE]: See `code\n"
        "span with <!-- inside`\n"
        "[Evil](https://forbidden.invalid/SECRET_1B)\n"
        "[Dead](missing_1b.md)\n"
        "Raw \\times leak\n"
        "<!-- normal comment -->\n",
        encoding="utf-8",
    )
    r_ns = _run_awd(str(tmp_path / "note_sec.md"), "--forbid-link-regex", r"forbidden\.invalid")
    assert r_ns.returncode == 1
    assert "[forbid-link]" in r_ns.stdout
    assert "missing_1b.md" in r_ns.stdout
    assert "[latex-raw-macro]" in r_ns.stdout

    # 5. Domain-Code R11 P1 #2/#3: mid-dest < / > / <!-- in ref-def + multi-line link & next-line ref-def
    (tmp_path / "ml_r.md").write_text(
        "[r1]: https://forbidden.invalid/a<b/SECRET_1D1\n"
        "[r2]: https://forbidden.invalid/a<!--b/SECRET_1D2\n"
        "[r3]: https://forbidden.invalid/a>b/SECRET_1D3\n\n"
        "[Ok](\n  https://ok.test/a<!--b\n)\n"
        "[EvilML](https://forbidden.invalid/SECRET_MLA)\n"
        "<!-- note1 -->\n\n"
        "[rn]:\n  https://ok.test/a<!--b\n"
        "[EvilNL](https://forbidden.invalid/SECRET_1C)\n"
        "<!-- note2 -->\n",
        encoding="utf-8",
    )
    r_mlr = _run_awd(str(tmp_path / "ml_r.md"), "--forbid-link-regex", r"forbidden\.invalid")
    assert r_mlr.returncode == 1
    assert r_mlr.stdout.count("[forbid-link]") == 5


@pytest.mark.parametrize("optimize", [False, True], ids=["normal", "opt_O"])
def test_s3a_r11_vvg_refdef_comment_and_hub_tag_scoping(tmp_path: Path, optimize: bool) -> None:
    """Domain-Code R11 P1 #3/#4: ref-def <!-- skip in VVG & description 'tier/hub' does NOT misclassify Hub."""
    v = tmp_path / "v_r11"
    v.mkdir()
    (v / "00 Master Index.md").write_text("---\nrole: router\n---\n[[Hub - Real]]\n", encoding="utf-8")
    (v / "Hub - Real.md").write_text(
        "---\ntags:\n  - tier/hub\n---\n[[Atomic1]] [[Atomic2]]\n",
        encoding="utf-8",
    )
    (v / "Atomic1.md").write_text(
        "---\ndescription: describes tier/hub conventions\ntags:\n  - tier/method\n---\n[[Hub - Real]] [[Atomic2]]\n",
        encoding="utf-8",
    )
    (v / "Atomic2.md").write_text(
        "---\ntags:\n  - tier/asset\n---\n[[Hub - Real]]\n",
        encoding="utf-8",
    )
    r_ok = _run_vvg("--vault", str(v), "--strict", "--hub-counts", "--json", optimize=optimize)
    assert r_ok.returncode == 0
    j_ok = json.loads(r_ok.stdout)
    assert j_ok["hubs"] == ["Hub - Real.md"]
    assert j_ok["hub_counts"] == {"Hub - Real.md": 2}

    (v / "Hub - Real.md").write_text(
        "---\ntags:\n  - tier/hub\n---\n"
        "[[Atomic1]] [[Atomic2]]\n"
        "[r]: https://ok.test/a<!--b\n"
        "[[BROKEN_5B_REF]]\n"
        "<!-- note -->\n",
        encoding="utf-8",
    )
    r_ref = _run_vvg("--vault", str(v), "--strict", "--json", optimize=optimize)
    assert r_ref.returncode == 1
    assert any(b["target"] == "BROKEN_5B_REF" for b in json.loads(r_ref.stdout)["broken"])


# ---------------------------------------------------------------------------
# Stage 3A Round 12 Regressions (Positional Vault Fence + Federated Scope Containment)
# ---------------------------------------------------------------------------
def test_s3a_r12_positional_vault_fence_and_federated_scope_containment(tmp_path: Path, monkeypatch) -> None:
    """CODEX R12 P0 #2 & P1 #4: positional single-file vault exit 2 (0 reads) & scope-strict federated roots."""
    awd = _load_awd()

    # 1. Positional single-file target inside excluded vault blocks with exit 2 and ZERO content reads
    v = tmp_path / "my_vault"
    sub = v / "nested"
    (v / ".obsidian").mkdir(parents=True)
    sub.mkdir(parents=True)
    v_note = v / "note.md"
    sub_note = sub / "deep.md"
    v_note.write_text("# Secret Note\n", encoding="utf-8")
    sub_note.write_text("# Deep Note\n", encoding="utf-8")

    reads_v = []
    orig_rb = Path.read_bytes

    def _spy_rb(self):
        reads_v.append(self.name)
        return orig_rb(self)

    monkeypatch.setattr(Path, "read_bytes", _spy_rb)
    for target_p in (v_note, sub_note):
        class _AV:
            workspace = str(target_p)
            include_obsidian = False
            allow_latex = True
        buf_v = io.StringIO()
        with redirect_stdout(buf_v):
            rc_v = awd.audit_workspace(_AV())
        assert rc_v == 2
    monkeypatch.undo()
    assert "note.md" not in reads_v and "deep.md" not in reads_v

    # Opt-in --include-obsidian succeeds cleanly on both root and nested vault file (zero bogus warning)
    r_v_ok = _run_awd(str(sub_note), "--include-obsidian")
    assert r_v_ok.returncode == 0
    assert "[no-obsidian-in-root]" not in r_v_ok.stdout

    # 2. Federated scopes NEVER grant blanket parent/grandparent read access when discovery returns empty
    gp = tmp_path / "grandparent_root"
    par = gp / "parent_umb"
    ws = par / "repo_a"
    ws.mkdir(parents=True)
    (par / "secret_parent.md").write_text("# Secret Parent\n", encoding="utf-8")
    (gp / "secret_gp.md").write_text("# Secret GP\n", encoding="utf-8")
    (par / "COMPOUND_LEARNING_PLAYBOOK.md").write_text("# Hub\n", encoding="utf-8")
    (ws / "doc.md").write_text(
        "[Par](../secret_parent.md#secret-parent)\n"
        "[GP](../../secret_gp.md#secret-gp)\n",
        encoding="utf-8",
    )

    ext_reads = []
    orig_rt = Path.read_text

    def _spy_rt(self, *a, **kw):
        ext_reads.append(self.name)
        return orig_rt(self, *a, **kw)

    monkeypatch.setattr(awd, "discover_federated_context", lambda *a, **kw: ([], [], []))
    monkeypatch.setattr(Path, "read_text", _spy_rt)
    for sc in ("skills", "docs", "all"):
        class _AF:
            workspace = str(ws)
            federated = True
            federated_scope = sc
            allow_latex = True
        buf_f = io.StringIO()
        with redirect_stdout(buf_f):
            rc_f = awd.audit_workspace(_AF())
        assert rc_f == 1
        assert buf_f.getvalue().count("[containment-violation]") == 2
    monkeypatch.undo()
    assert "secret_parent.md" not in ext_reads and "secret_gp.md" not in ext_reads

    # Real discovered umbrella playbook IS authorized under --federated-scope docs, while sibling secret stays blocked
    (ws / "doc_umb.md").write_text(
        "[Hub](../COMPOUND_LEARNING_PLAYBOOK.md#hub)\n"
        "[Par](../secret_parent.md#secret-parent)\n",
        encoding="utf-8",
    )
    r_docs = _run_awd(str(ws), "--files", "doc_umb.md", "--federated-scope", "docs")
    assert r_docs.returncode == 1
    assert r_docs.stdout.count("[containment-violation]") == 1
    assert "secret_parent.md" in r_docs.stdout
    assert "COMPOUND_LEARNING_PLAYBOOK.md" not in r_docs.stdout


# ---------------------------------------------------------------------------
# Dogfood Upgrades: Decimal-Led Inline Math, Federated --stage-map & @manifest.json, VVG --stage-map
# ---------------------------------------------------------------------------
def test_dogfood_decimal_led_inline_math_vs_currency(tmp_path: Path) -> None:
    """Decimal-led multi-term inline math passes, trivial math fails [latex-trivial], currency stays clean."""
    # A_pos: decimal-led multi-term equation + currency ranges
    ok_doc = tmp_path / "ok_math.md"
    ok_doc.write_text(
        "Verify $1.2 \\times D_{95} \\le Z_{\\text{cap}}$ and $0.5 \\cdot x + 1 = y$.\n"
        "Budget is $100 - $200 or $1.50 and $2.50 per item.\n",
        encoding="utf-8",
    )
    r_ok = _run_awd(str(ok_doc))
    assert r_ok.returncode == 0, r_ok.stdout

    # A_neg: trivial decimal/int inline LaTeX + raw macro outside math still caught
    bad_doc = tmp_path / "bad_math.md"
    bad_doc.write_text(
        "Trivial $2 \\times 3$ and $10^5$-bar and raw \\times leak.\n",
        encoding="utf-8",
    )
    r_bad = _run_awd(str(bad_doc))
    assert r_bad.returncode == 1
    assert r_bad.stdout.count("[latex-trivial]") == 2
    assert r_bad.stdout.count("[latex-raw-macro]") == 1


def test_dogfood_federated_stage_map_and_manifest_json(tmp_path: Path) -> None:
    """--stage-map supports @manifest.json and allowlisted federated siblings under --federated (fail-closed)."""
    umb = tmp_path / "workspace_umb"
    pri = umb / "repo_a"
    sib = umb / "sib_docs"
    other = umb / "other_repo"
    staged = tmp_path / "staged"
    for d in (pri, sib, other, staged):
        d.mkdir(parents=True)

    (other / "target.md").write_text("# Target\n", encoding="utf-8")
    (sib / "PROTO.md").write_text(
        "# Proto\nSee [Other](../other_repo/target.md) and C:/Us" + "ers/Alice/bad.md\n",
        encoding="utf-8",
    )
    (pri / "README.md").write_text("# Primary\nSee [Proto](../sib_docs/PROTO.md)\n", encoding="utf-8")

    # Staged fixed sibling removes local path while preserving valid sibling link
    staged_proto = staged / "PROTO.md"
    staged_proto.write_text("# Proto\nSee [Other](../other_repo/target.md)\n", encoding="utf-8")
    manifest = tmp_path / "stage_manifest.json"
    manifest.write_text(
        json.dumps({"files": [{"staged_path": str(staged_proto), "live_path": str(sib / "PROTO.md")}]}),
        encoding="utf-8",
    )

    # A_pos: federated --stage-map @manifest.json overlays existing sibling cleanly (0 blocking, 0 containment)
    r_pass = _run_awd(str(pri), "--federated-scope", "docs", "--check-paths", "--stage-map", f"@{manifest}")
    assert r_pass.returncode == 0, r_pass.stdout + r_pass.stderr

    # A_neg 1: staged federated sibling carrying local path IS promoted to Blocking under --check-paths
    staged_bad = staged / "PROTO_bad.md"
    staged_bad.write_text("# Proto\nPath C:/Us" + "ers/Alice/leak.md\n", encoding="utf-8")
    r_leak = _run_awd(
        str(pri),
        "--federated-scope",
        "docs",
        "--check-paths",
        "--stage-map",
        f"{staged_bad}::{sib / 'PROTO.md'}",
    )
    assert r_leak.returncode == 1
    assert "[local-path]" in r_leak.stdout

    # A_neg 2: without --federated, sibling destination is still rejected (exit 2)
    r_nofed = _run_awd(str(pri), "--stage-map", f"{staged_proto}::{sib / 'PROTO.md'}")
    assert r_nofed.returncode == 2
    assert "escapes workspace root" in r_nofed.stderr

    # A_neg 3: non-existent sibling destination is rejected even under --federated (exit 2)
    r_new = _run_awd(str(pri), "--federated-scope", "docs", "--stage-map", f"{staged_proto}::{sib / 'NEW.md'}")
    assert r_new.returncode == 2
    assert "must exist on disk" in r_new.stderr

    # A_neg 4: sibling inside .obsidian/ vault is rejected even under --federated (exit 2)
    vault_sib = umb / "vault_sib"
    (vault_sib / ".obsidian").mkdir(parents=True)
    (vault_sib / "Note.md").write_text("# Note\n", encoding="utf-8")
    r_vault = _run_awd(
        str(pri),
        "--federated-scope",
        "docs",
        "--stage-map",
        f"{staged_proto}::{vault_sib / 'Note.md'}",
    )
    assert r_vault.returncode == 2
    assert "Obsidian vault" in r_vault.stderr

    # A_neg 5: missing @manifest.json fails closed (exit 2)
    r_badm = _run_awd(str(pri), "--stage-map", f"@{tmp_path / 'missing_manifest.json'}")
    assert r_badm.returncode == 2


@pytest.mark.parametrize("optimize", [False, True], ids=["normal", "opt_O"])
def test_dogfood_vvg_stage_map_and_manifest(tmp_path: Path, optimize: bool) -> None:
    """verify_vault_graph.py --stage-map verifies staged notes read-only (replacing, injecting, and fail-closed)."""
    v = tmp_path / "vault_sm"
    staged = tmp_path / "staged_v"
    v.mkdir()
    staged.mkdir()

    (v / "00 Index.md").write_text("---\nrole: router\n---\n[[Hub - A]]\n", encoding="utf-8")
    (v / "Hub - A.md").write_text("---\ntier: hub\n---\n[[00 Index]] [[Leaf 1]] [[Leaf 2]]\n", encoding="utf-8")
    (v / "Leaf 1.md").write_text("---\ntier: method\n---\n[[Hub - A]] [[Broken Old]]\n", encoding="utf-8")
    (v / "Leaf 2.md").write_text("---\ntier: asset\n---\n[[Hub - A]] [[Leaf 1]]\n", encoding="utf-8")

    # Baseline live vault fails on [[Broken Old]]
    assert _run_vvg("--vault", str(v), "--strict", "--json", optimize=optimize).returncode == 1

    # A_pos 1: Staged fix for Leaf 1 + newly injected Leaf 3 passes --strict with 0 live writes
    s_leaf1 = staged / "Leaf 1.md"
    s_leaf1.write_text("---\ntier: method\n---\n[[Hub - A]] [[Leaf 2]]\n", encoding="utf-8")
    s_hub = staged / "Hub - A.md"
    s_hub.write_text("---\ntier: hub\n---\n[[00 Index]] [[Leaf 1]] [[Leaf 2]] [[Leaf 3]]\n", encoding="utf-8")
    s_leaf3 = staged / "Leaf 3.md"
    s_leaf3.write_text("---\ntier: asset\n---\n[[Hub - A]] [[Leaf 1]] [[Leaf 2]]\n", encoding="utf-8")

    manifest = tmp_path / "vvg_manifest.json"
    manifest.write_text(
        json.dumps([
            f"{s_leaf1}::Leaf 1.md",
            {"staged": str(s_hub), "dest": "Hub - A.md"},
            {"staged_path": str(s_leaf3), "installed_rel": "Leaf 3.md"},
        ]),
        encoding="utf-8",
    )
    r_ok = _run_vvg("--vault", str(v), "--strict", "--stage-map", f"@{manifest}", "--json", optimize=optimize)
    assert r_ok.returncode == 0, r_ok.stdout
    data = json.loads(r_ok.stdout)
    assert data["counts"]["notes"] == 5 and data["counts"]["broken"] == 0
    assert not (v / "Leaf 3.md").exists(), "Read-only --stage-map must never write to live vault"
    assert "[[Broken Old]]" in (v / "Leaf 1.md").read_text(encoding="utf-8")

    # A_neg 1: Staged non-root .md fails --strict-flat
    r_nr = _run_vvg(
        "--vault",
        str(v),
        "--strict",
        "--stage-map",
        f"{s_leaf1}::Leaf 1.md",
        "--stage-map",
        f"{s_leaf3}::sub/Leaf 3.md",
        "--json",
        optimize=optimize,
    )
    assert r_nr.returncode == 1
    assert "sub/Leaf 3.md" in json.loads(r_nr.stdout)["non_root_mds"]

    # A_neg 2: Escaping vault root or targeting .obsidian/ fails closed with STAGE_MAP_INVALID
    r_esc = _run_vvg("--vault", str(v), "--stage-map", f"{s_leaf1}::../escape.md", "--json", optimize=optimize)
    assert r_esc.returncode == 1
    assert "STAGE_MAP_INVALID" in json.loads(r_esc.stdout)["blocking_reasons"]

    r_hid = _run_vvg("--vault", str(v), "--stage-map", f"{s_leaf1}::.obsidian/evil.md", "--json", optimize=optimize)
    assert r_hid.returncode == 1
    assert "STAGE_MAP_INVALID" in json.loads(r_hid.stdout)["blocking_reasons"]
