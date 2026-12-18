"""Dynamic contract tests for the agent-skills repository (stdlib + pytest only).

Every check discovers its inputs from disk, so adding, renaming, or removing a skill
never requires editing an allowlist here. Run: python -m pytest -q tests
"""
import sys

sys.dont_write_bytecode = True

import py_compile  # noqa: E402
import re  # noqa: E402
from pathlib import Path  # noqa: E402
from urllib.parse import unquote  # noqa: E402

import pytest  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SKILLS_DIR = ROOT / "skills"
DOCS_DIR = ROOT / "docs"
BODY_CAP_BYTES = 24_000  # host preloaded-body limit after frontmatter
SKILL_DIRS = sorted(p for p in SKILLS_DIR.iterdir() if (p / "SKILL.md").is_file())
SKIP_LINK_PREFIXES = ("http://", "https://", "mailto:", "#", "file://", "data:", "javascript:", "vscode:", "/")
MD_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")


def _read(path: Path) -> str:
    return path.read_bytes().decode("utf-8")  # strict: a cp1252-saved file fails here, not on a user's machine


def _split_frontmatter(text: str):
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        return None, text
    for idx, line in enumerate(lines[1:], 1):
        if line.strip() == "---":
            return "".join(lines[1:idx]), "".join(lines[idx + 1:])
    return None, text


def _strip_code(text: str) -> str:
    text = re.sub(r"(`{3,}|~{3,})[\s\S]*?\1", "", text)
    text = re.sub(r"\[`([^`\n]+)`\]\(", r"[\1](", text)
    return re.sub(r"`[^`\n]+`", "", text)


def test_skills_discovered():
    assert SKILL_DIRS, "no skills/*/SKILL.md found"


@pytest.mark.parametrize("skill_dir", SKILL_DIRS, ids=lambda p: p.name)
def test_skill_frontmatter_and_size(skill_dir):
    text = _read(skill_dir / "SKILL.md")
    frontmatter, body = _split_frontmatter(text)
    assert frontmatter is not None, "missing YAML frontmatter delimiters"
    name = re.search(r"^name:\s*(\S+)\s*$", frontmatter, re.M)
    assert name and name.group(1) == skill_dir.name, f"frontmatter name must equal folder name {skill_dir.name!r}"
    desc = re.search(r"^description:\s*(.*?)(?=^\S[\w-]*:|\Z)", frontmatter, re.M | re.S)
    assert desc, "missing description"
    desc_text = " ".join(desc.group(1).replace(">", " ").replace("|", " ").split())
    assert len(desc_text) <= 1024, f"description is {len(desc_text)} chars (> 1024)"
    body_bytes = len(body.encode("utf-8"))
    assert body_bytes <= BODY_CAP_BYTES, f"body is {body_bytes:,} B (> {BODY_CAP_BYTES:,} B; host truncates)"
    assert text.count("\n") <= 500, "SKILL.md exceeds 500 lines"


def _markdown_files():
    return sorted(list(SKILLS_DIR.rglob("*.md")) + list(DOCS_DIR.rglob("*.md")) + [ROOT / "README.md"])


@pytest.mark.parametrize("md_path", _markdown_files(), ids=lambda p: p.relative_to(ROOT).as_posix())
def test_markdown_utf8_lf_and_relative_links(md_path):
    raw = md_path.read_bytes()
    assert b"\r\n" not in raw, "CRLF line endings (use LF)"
    text = raw.decode("utf-8")
    broken = []
    for match in MD_LINK_RE.finditer(_strip_code(text)):
        token = match.group(2).strip().split()[0].strip("<>") if match.group(2).strip() else ""
        if not token or token.startswith(SKIP_LINK_PREFIXES) or re.search(r"<[^>\s/\\]+>", token):
            continue
        rel = unquote(token.split("#")[0].split("?")[0])
        assert "\\" not in rel, f"backslash in link {token!r}"
        if rel and not (md_path.parent / rel).exists():
            broken.append(token)
    assert not broken, f"broken relative links: {broken}"


@pytest.mark.parametrize("py_path", sorted(SKILLS_DIR.rglob("*.py")), ids=lambda p: p.relative_to(ROOT).as_posix())
def test_python_scripts_compile_and_decode(py_path, tmp_path):
    _read(py_path)
    py_compile.compile(str(py_path), cfile=str(tmp_path / "check.pyc"), doraise=True)


def test_roster_counts_match_disk():
    n_skills = len(SKILL_DIRS)
    readme = _read(ROOT / "README.md")
    llms = _read(ROOT / "llms.txt")
    install_ps1 = _read(ROOT / "scripts" / "install.ps1")
    install_sh = _read(ROOT / "scripts" / "install.sh")
    claims = {
        "README suite heading": re.findall(r"The (\d+)-Skill Suite", readme),
        "README badge": re.findall(r"Suite-(\d+)_Composable", readme),
        "README live-E2E claim": re.findall(r"across all (\d+) `/x\*` skills", readme),
        "README installer prompt": re.findall(r"all (\d+) /x\* skills", readme),
        "README installer note": re.findall(r"installing the (\d+) `/x\*` skills", readme),
        "llms.txt summary": re.findall(r"Production (\d+)-skill", llms),
        "llms.txt installer": re.findall(r"install all (\d+) /x\* skills", llms),
        "install.ps1 suite comment": re.findall(r"(\d+)-skill XBoost", install_ps1),
        "install.ps1 completion": re.findall(r"All (\d+) /x\* skills ready", install_ps1),
        "install.sh suite comment": re.findall(r"(\d+)-skill XBoost", install_sh),
        "install.sh completion": re.findall(r"All (\d+) /x\* skills ready", install_sh),
    }
    missing = [k for k, v in claims.items() if not v]
    assert not missing, f"missing expected skill-count claims: {missing}"
    mismatched = {k: v for k, v in claims.items() if any(int(x) != n_skills for x in v)}
    assert not mismatched, f"skill-count claims disagree with {n_skills} skills on disk: {mismatched}"
    on_disk = {p.name for p in SKILL_DIRS}
    for label, text in (("llms.txt", llms), ("README.md", readme)):
        linked = set(re.findall(r"skills/([a-z0-9-]+)/SKILL\.md", text))
        assert linked == on_disk, f"{label} roster drift: missing={on_disk - linked}, stale={linked - on_disk}"


@pytest.mark.parametrize(
    "skill, pointer",
    [
        ("xboost", "references/deep_audit_protocol.md"),
        ("xcreate-skill", "references/universal_law_gates.md"),
        ("xdeep-research", "references/research_harnesses.md"),
    ],
)
def test_canonical_pointers_present(skill, pointer):
    skill_md = SKILLS_DIR / skill / "SKILL.md"
    if not skill_md.is_file():
        pytest.skip(f"{skill} not packaged")
    assert pointer in _read(skill_md), f"{skill}/SKILL.md no longer points at {pointer}"
    assert (SKILLS_DIR / skill / pointer).is_file(), f"{skill}/{pointer} missing"


def test_playbook_header_counts_match_rows():
    l1_path = DOCS_DIR / "COMPOUND_LEARNING_PLAYBOOK.md"
    if not l1_path.is_file():
        pytest.skip("no L1 playbook in docs/")
    header = "\n".join(_read(l1_path).splitlines()[:6])
    shards = {p.name[:11]: _read(p) for p in sorted((DOCS_DIR / "playbooks").glob("PLAYBOOK_1*.md"))}

    def rows(prefixes, shard_keys):
        pat = re.compile(r"^\| \*\*`(?:" + "|".join(prefixes) + r")-", re.M)
        return sum(len(pat.findall(shards[k])) for k in shard_keys if k in shards)

    pat_claim = re.search(r"`(\d+)` ?`?PAT-\*/OPT-\*", header) or re.search(r"(\d+) PAT-\*/OPT-\*", header)
    fals_claim = re.search(r"FALS-01\.\.(\d+)", header)
    gov_claim = re.search(r"GOV-01\.\.(\d+)", header)
    assert pat_claim and fals_claim and gov_claim, "L1 header lost its PAT/FALS/GOV count markers"
    found = {
        "PAT/OPT": (
            int(pat_claim.group(1)),
            rows(["PAT", "OPT"], ["PLAYBOOK_1A", "PLAYBOOK_1B", "PLAYBOOK_1C", "PLAYBOOK_1D", "PLAYBOOK_1E"]),
        ),
        "FALS": (int(fals_claim.group(1)), rows(["FALS"], ["PLAYBOOK_1D"])),
        "GOV": (int(gov_claim.group(1)), rows(["GOV"], ["PLAYBOOK_1D"])),
    }
    drift = {k: v for k, v in found.items() if v[0] != v[1]}
    assert not drift, f"L1 header (claimed, actual rows) drift: {drift}"


PRIVATE_MARKER_RE = re.compile(
    r"CAREER_PORTFOLIO|PR_PLAN\.md|napattan-vault|00 Napattan Index",
    re.IGNORECASE,
)


def test_public_docs_have_no_private_markers():
    """Guard public repo docs against accidentally mirroring private-edition playbook references."""
    hits = []
    targets = sorted(DOCS_DIR.rglob("*.md")) + [ROOT / "README.md", ROOT / "llms.txt"]
    for path in targets:
        if not path.is_file():
            continue
        rel = path.relative_to(ROOT).as_posix()
        for lineno, line in enumerate(_read(path).splitlines(), 1):
            m = PRIVATE_MARKER_RE.search(line)
            if m:
                hits.append(f"{rel}#L{lineno}: {m.group(0)}")
    assert not hits, (
        "private-edition workspace/vault markers leaked into public docs "
        f"(re-sanitize to Public-Safe Edition before commit/push): {hits[:10]}"
    )


def test_llms_txt_playbook_counts_match_l1():
    """Keep llms.txt playbook PAT/FALS/GOV counts synchronized with docs/COMPOUND_LEARNING_PLAYBOOK.md."""
    l1_path = DOCS_DIR / "COMPOUND_LEARNING_PLAYBOOK.md"
    llms_path = ROOT / "llms.txt"
    if not l1_path.is_file() or not llms_path.is_file():
        pytest.skip("L1 playbook or llms.txt missing")
    l1_header = "\n".join(_read(l1_path).splitlines()[:6])
    llms_text = _read(llms_path)

    def _extract_counts(text: str):
        pat = re.search(r"`(\d+)` ?`?PAT-\*/OPT-\*", text) or re.search(r"`?(\d+) PAT-\*/OPT-\*", text)
        fals = re.search(r"FALS-01\.\.(\d+)", text)
        gov = re.search(r"GOV-01\.\.(\d+)", text)
        return (
            int(pat.group(1)) if pat else None,
            int(fals.group(1)) if fals else None,
            int(gov.group(1)) if gov else None,
        )

    l1_counts = _extract_counts(l1_header)
    llms_counts = _extract_counts(llms_text)
    assert all(x is not None for x in l1_counts), f"L1 header missing PAT/FALS/GOV counts: {l1_counts}"
    assert all(x is not None for x in llms_counts), f"llms.txt missing PAT/FALS/GOV counts: {llms_counts}"
    assert llms_counts == l1_counts, f"llms.txt counts {llms_counts} != L1 playbook counts {l1_counts}"
