#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Universal Workspace Documentation & Cross-File Consistency Auditor (/xsync).
Repository-agnostic deterministic verifier for Markdown (.md) and HTML (.html) suites:
  1. Relative Markdown Link Integrity (verifies local targets exist on disk)
  2. Hybrid Unicode + KaTeX Typography Policy (flags raw symbol macros & trivial single-symbol
     $...$ abuse while permitting genuine multi-term KaTeX; --strict-zero-latex for legacy mode)
  3. Zero-Stale Deprecated Value Sweep (--deprecated "old_term_1,old_term_2")
  4. Exact SHA-256 Distribution Mirror Parity (--mirror "src:dst" + auto docs_reference/ detection)
  5. Optional Delegation to Repo-Local Auditor (scripts/audit_docs.py)
"""

import argparse
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path
from urllib.parse import unquote

sys.dont_write_bytecode = True

EXCLUDED_DIRS = {
    ".git",
    "node_modules",
    "dist",
    "build",
    "__pycache__",
    ".venv",
    "venv",
    ".idea",
    ".vscode",
    ".pytest_cache",
}
UNSAFE_PARENT_NAMES = {"desktop", "documents", "downloads", "users", "home", "temp", "tmp", ""}

LATEX_CMD_RE = re.compile(r"\\(?:rightarrow|leftarrow|leftrightarrow|times|approx|pm|leq|geq)\b")
DISPLAY_DOLLAR_RE = re.compile(r"(?<!\\)\$\$[\s\S]*?(?<!\\)\$\$")
INLINE_DOLLAR_RE = re.compile(
    r"(?<![\\`\w\$])\$(?!\$|\s|\d[\d,.]*(?:\s|$|[),.;:|]))([^$\n`|]{1,120}?)(?<!\s|\\)\$(?![\w`\$])"
)
MULTI_TERM_MATH_RE = re.compile(
    r"\\(?:frac|dfrac|tfrac|sum|int|iint|prod|sqrt|lim|partial|nabla|begin|left|right|"
    r"log|ln|exp|sin|cos|tan|min|max|arg|hat|bar|tilde|vec|mathbf|mathrm|text|mathbb|mathcal|"
    r"alpha|beta|gamma|delta|epsilon|theta|lambda|mu|sigma|tau|phi|omega|Delta|Sigma|Omega|Pi)\b"
    r"|[=].*[+\-*/()]|[+\-*/].*[=]"
)
TRIVIAL_UNIT_POW_RE = re.compile(r"^[A-Za-z0-9]+\^(?:\{?[0-9+\-]+\}?)$")
MD_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
MD_HEADING_RE = re.compile(r"^ {0,3}(?:>[ \t]?)*#{1,6}[ \t]+(.+?)(?:[ \t]+#+)?[ \t]*$")
SETEXT_RE = re.compile(r"^ {0,3}((?:>[ \t]?)*)(?:=+|-+)[ \t]*$")
BQ_PREFIX_RE = re.compile(r"^ {0,3}((?:>[ \t]?)*)(.*)$")
NON_SETEXT_PREV_RE = re.compile(r"^(?:[-*+][ \t]|\d+[.)][ \t]|\||<!--|<|#{1,6}[ \t])")
HTML_ANCHOR_RE = re.compile(
    r"<[a-zA-Z][\w:-]*\s[^>]*?\bid\s*=\s*[\"']([^\"']+)[\"']"
    r"|<a\s[^>]*?\bname\s*=\s*[\"']([^\"']+)[\"']",
    re.IGNORECASE,
)
LINE_ANCHOR_RE = re.compile(r"^L\d+(?:-L?\d+)?$")


def _slugify_heading(raw_text: str) -> str:
    """Convert raw Markdown heading text to a GitHub-style slug (github-slugger rules)."""
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", raw_text)
    text = re.sub(r"!?\[([^\]]+)\]\[[^\]]*\]", r"\1", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text)
    text = text.replace("`", "").replace("*", "")
    text = re.sub(r"(?<!\w)(_{1,3})(?=\S)(.+?)(?<=\S)\1(?!\w)", r"\2", text)
    return "".join(
        ch for ch in text.lower()
        if ch in " -" or unicodedata.category(ch)[0] in "LMN" or unicodedata.category(ch) == "Pc"
    ).replace(" ", "-")


def github_heading_slugs(md_text: str) -> set:
    """GitHub-style heading anchors (frontmatter-safe, CommonMark fences, ATX/Setext/BQ, HTML id/name)."""
    slugs, counts = set(), {}

    def _register(slug: str) -> None:
        if not slug:
            return
        if slug not in slugs:
            slugs.add(slug)
            counts[slug] = 1
            return
        n = counts.get(slug, 1)
        cand = f"{slug}-{n}"
        while cand in slugs:
            n += 1
            cand = f"{slug}-{n}"
        counts[slug] = n + 1
        slugs.add(cand)

    lines = md_text.splitlines()
    start_idx = 0
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() in ("---", "..."):
                start_idx = i + 1
                break

    fence = ""
    prev_bq = None
    prev_text = None
    for line in lines[start_idx:]:
        m_fence = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", line)
        if m_fence:
            tok, info = m_fence.group(1), m_fence.group(2)
            if not fence:
                if not (tok[0] == "`" and "`" in info):
                    fence = tok
                    prev_bq = prev_text = None
                    continue
            elif tok[0] == fence[0] and len(tok) >= len(fence) and not info.strip():
                fence = ""
                prev_bq = prev_text = None
                continue
        if fence:
            continue
        if line.startswith("    ") or line.startswith("\t"):
            prev_bq = prev_text = None
            continue
        for id_val, name_val in HTML_ANCHOR_RE.findall(line):
            anchor = (id_val or name_val).strip().lower()
            if anchor:
                slugs.add(anchor)
                if anchor.startswith("user-content-"):
                    slugs.add(anchor[len("user-content-"):])
        m_head = MD_HEADING_RE.match(line)
        if m_head:
            _register(_slugify_heading(m_head.group(1)))
            prev_bq = prev_text = None
            continue
        m_setext = SETEXT_RE.match(line)
        if m_setext and prev_text is not None and m_setext.group(1).count(">") == prev_bq:
            _register(_slugify_heading(prev_text))
            prev_bq = prev_text = None
            continue
        m_bq = BQ_PREFIX_RE.match(line)
        bq_depth = m_bq.group(1).count(">") if m_bq else 0
        body = m_bq.group(2) if m_bq else line
        if body.strip() and not body.startswith("    ") and not NON_SETEXT_PREV_RE.match(body.lstrip()):
            prev_bq, prev_text = bq_depth, body.strip()
        else:
            prev_bq = prev_text = None
    return slugs


def sha256_bytes(path: Path) -> str:
    """Compute SHA-256 hex digest of file bytes (normalizing CRLF to LF for cross-OS parity)."""
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(raw).hexdigest()


def strip_code_regions(text: str, suffix: str) -> str:
    """Strip fenced code blocks, inline code spans, and HTML script/style blocks before prose scanning."""
    cleaned = text
    if suffix == ".md":
        # Strip collapsible <details>...</details> academic LaTeX citation blocks
        cleaned = re.sub(r"<details\b[^>]*>[\s\S]*?</details>", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"(`{3,}|~{3,})[\s\S]*?\1", "", cleaned)
        cleaned = re.sub(r"``[^\n]+?``", "", cleaned)
        cleaned = re.sub(r"\[`([^`\n]+)`\]\(", r"[\1](", cleaned)
        cleaned = re.sub(r"`[^`\n]+`", "", cleaned)
    elif suffix == ".html":
        cleaned = re.sub(r"<script\b[^>]*>[\s\S]*?</script>", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"<style\b[^>]*>[\s\S]*?</style>", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"<code\b[^>]*>[\s\S]*?</code>", "", cleaned, flags=re.IGNORECASE)
    return cleaned


def discover_doc_files(workspace_root: Path, include_obsidian: bool = False) -> list:
    """Discover active .md and .html files in workspace, respecting /xsync exclusion boundaries."""
    docs = []
    ws_resolved = workspace_root.resolve()
    for root, dirs, files in os.walk(workspace_root):
        root_path = Path(root)
        if root_path.resolve() != ws_resolved and (root_path / ".git").exists():
            dirs[:] = []
            continue
        # Skip Obsidian vaults unless --include-obsidian is explicitly enabled
        if not include_obsidian and (root_path / ".obsidian").is_dir():
            dirs[:] = []
            continue
        dirs[:] = [
            d for d in dirs
            if d not in EXCLUDED_DIRS
            and not d.startswith("_audit")
            and d.lower() != "scratch"
            and not (root_path / d / ".git").exists()
            and (include_obsidian or not (root_path / d / ".obsidian").is_dir())
        ]
        for fname in files:
            fpath = root_path / fname
            if fpath.suffix.lower() in {".md", ".html"}:
                docs.append(fpath)
    return sorted(docs)


LEGACY_GHOST_SKILLS = {
    "xpublish-audit", "xpublish-qgis", "boostx", "briefx", "contextx",
    "create-skillx", "deep-researchx", "kickoffx", "layax", "learnx",
    "mousex", "obsidianx", "ocrx", "planx", "publishx-audit",
    "publishx-qgis", "researchx", "syncx", "ultrax", "unlimited-ocr",
}


def discover_agent_skill_roots(ws_root: Path = None) -> list:
    """Discover all installed global AI agent skill roots on the host machine (excluding active ws_root skills)."""
    home = Path.home()
    env_root = os.environ.get("AGENT_SKILLS_DIR", "").strip()
    candidates = []
    if env_root:
        candidates.append(Path(env_root))
    candidates.extend([
        home / ".gemini" / "config" / "skills",
        home / ".agents" / "skills",
        home / ".claude" / "skills",
        home / ".codex" / "skills",
        home / ".cursor" / "skills",
        home / ".grok" / "skills",
    ])
    for dot_dir in sorted(home.glob(".*")):
        if dot_dir.is_dir():
            if (dot_dir / "skills").is_dir():
                candidates.append(dot_dir / "skills")
            if (dot_dir / "config" / "skills").is_dir():
                candidates.append(dot_dir / "config" / "skills")
    ws_skills_resolved = (
        (ws_root / "skills").resolve()
        if ws_root is not None and (ws_root / ".git").exists() and (ws_root / "skills").is_dir()
        else None
    )
    roots = []
    seen = set()
    for c in candidates:
        if c.is_dir():
            rp = c.resolve()
            if ws_skills_resolved and rp == ws_skills_resolved:
                continue
            if (
                (c.parent / ".git").exists()
                and (c.parent / "llms.txt").is_file()
                and not (c.parent / "skills.json").is_file()
                and not (c.parent / "config.json").is_file()
            ):
                continue
            if rp not in seen:
                seen.add(rp)
                roots.append(c)
    return roots


def _load_optional_excluded_skills(host_root: Path) -> set:
    """Load optional excluded skill names from sibling `skills.json` if present."""
    for base in (host_root.parent, host_root.resolve().parent):
        skills_json = base / "skills.json"
        if skills_json.is_file():
            try:
                data = json.loads(skills_json.read_text(encoding="utf-8", errors="replace"))
            except (OSError, ValueError):
                return set()
            if not isinstance(data, dict):
                return set()
            raw_excl = data.get("exclude", [])
            if not isinstance(raw_excl, list):
                return set()
            return {str(item).strip() for item in raw_excl if isinstance(item, str) and str(item).strip()}
    return set()


def _collect_dir_rel_files(base_dir: Path) -> set:
    """Collect relative file paths inside a skill directory, excluding bytecode cache files."""
    return {
        f.relative_to(base_dir)
        for f in base_dir.rglob("*")
        if f.is_file() and "__pycache__" not in f.parts and f.suffix != ".pyc"
    }


def discover_federated_context(ws_root: Path, include_obsidian: bool = False) -> tuple:
    """Discover up-tree sibling skill/protocol/profile mirrors and multi-agent skill roots (--federated)."""
    extra_docs = []
    auto_mirrors = []
    ghost_errors = []
    script_root = Path(__file__).resolve().parents[2]
    agent_roots = discover_agent_skill_roots(ws_root)
    primary_host_root = agent_roots[0] if agent_roots else (Path.home() / ".gemini" / "config" / "skills")
    excluded_skills = _load_optional_excluded_skills(primary_host_root)
    dormant_root = (
        primary_host_root.parent / "skills_dormant"
        if (primary_host_root.parent / "skills_dormant").is_dir()
        else primary_host_root.resolve().parent / "skills_dormant"
    )
    plugins_root = (
        primary_host_root.parent / "plugins"
        if (primary_host_root.parent / "plugins").is_dir()
        else primary_host_root.resolve().parent / "plugins"
    )
    proto_master = (
        (primary_host_root / "xpublish" / "references" / "github_readme_protocol.md")
        if (primary_host_root / "xpublish" / "references" / "github_readme_protocol.md").is_file()
        else (script_root / "xpublish" / "references" / "github_readme_protocol.md")
        if (script_root / "xpublish" / "references" / "github_readme_protocol.md").is_file()
        else (ws_root / "skills" / "xpublish" / "references" / "github_readme_protocol.md")
    )

    # Check all installed local agent skill roots for legacy deprecated skill directories
    for aroot in agent_roots:
        for sdir in sorted(aroot.iterdir()):
            if not sdir.is_dir() or sdir.name.startswith("."):
                continue
            if sdir.name in LEGACY_GHOST_SKILLS:
                ghost_errors.append(
                    f"[{aroot}/{sdir.name}] Legacy deprecated skill directory still present"
                )

    ancestors = []
    cur_anc = ws_root.parent
    for _ in range(2):
        if (
            cur_anc != ws_root
            and cur_anc != cur_anc.parent
            and cur_anc != Path.home()
            and cur_anc.name.lower() not in UNSAFE_PARENT_NAMES
        ):
            ancestors.append(cur_anc)
            cur_anc = cur_anc.parent
        else:
            break

    umbrella_roots = list(ancestors)
    if (ws_root / "COMPOUND_LEARNING_PLAYBOOK.md").is_file() and ws_root.resolve() not in {
        a.resolve() for a in umbrella_roots
    }:
        umbrella_roots.insert(0, ws_root)

    candidates = [ws_root]
    seen_candidates = {ws_root.resolve()}
    for anc in umbrella_roots:
        for pfile in sorted(anc.glob("*.md")):
            if pfile.is_file() and any(
                k in pfile.name.upper() for k in ("PLAYBOOK", "PROTOCOL", "PLAN", "PORTFOLIO", "STANDARD")
            ):
                extra_docs.append(pfile)
                if pfile.name == "GITHUB_PUBLISHING_PROTOCOL.md" and proto_master.is_file():
                    if pfile.resolve() != proto_master.resolve():
                        auto_mirrors.append((proto_master, pfile))
        pb_dir = anc / "playbooks"
        if pb_dir.is_dir():
            extra_docs.extend(sorted(p for p in pb_dir.glob("*.md") if p.is_file()))
        for sib in sorted(anc.iterdir()):
            if (
                not sib.is_dir()
                or sib.resolve() in seen_candidates
                or sib.name.startswith(".")
                or sib.name.startswith("_audit")
                or sib.name.lower() == "scratch"
                or sib.name in EXCLUDED_DIRS
            ):
                continue
            if not include_obsidian and (sib / ".obsidian").is_dir():
                continue
            seen_candidates.add(sib.resolve())
            candidates.append(sib)

    org_profile_docs = []
    org_profile_mirrors = []
    seen_skill_names = set()

    for cand in candidates:
        # 1. Skill Tree Mirrors (skills/<name>/** <-> matching installed host agent skill roots)
        skills_sub = cand / "skills"
        if skills_sub.is_dir():
            unclaimed_skills = [
                sdir for sdir in sorted(skills_sub.iterdir())
                if sdir.is_dir() and not sdir.name.startswith(".") and sdir.name not in seen_skill_names
            ]
            if cand != ws_root and unclaimed_skills:
                extra_docs.extend(discover_doc_files(cand, include_obsidian=include_obsidian))
            for sdir in unclaimed_skills:
                seen_skill_names.add(sdir.name)
                if sdir.name in LEGACY_GHOST_SKILLS:
                    ghost_errors.append(
                        f"[{cand.name}/skills/{sdir.name}] Legacy deprecated skill directory still present"
                    )
                    continue
                installed_host_dirs = [
                    aroot / sdir.name for aroot in agent_roots if (aroot / sdir.name).is_dir()
                ]
                primary_skill_dir = primary_host_root / sdir.name
                dormant_skill_dir = dormant_root / sdir.name
                canon_dir = None
                if primary_skill_dir.is_dir():
                    canon_dir = primary_skill_dir
                elif sdir.name in excluded_skills and dormant_skill_dir.is_dir():
                    canon_dir = dormant_skill_dir
                elif plugins_root.is_dir():
                    direct_plugin_skill = plugins_root / cand.name / "skills" / sdir.name
                    if direct_plugin_skill.is_dir():
                        canon_dir = direct_plugin_skill
                    else:
                        canon_dir = next(
                            (p for p in sorted(plugins_root.glob(f"*/skills/{sdir.name}")) if p.is_dir()),
                            None,
                        )

                if canon_dir is not None:
                    canon_res = canon_dir.resolve()
                    mirror_targets = []
                    seen_target_res = {canon_res}
                    for tdir in [sdir, *installed_host_dirs]:
                        tres = tdir.resolve()
                        if tres not in seen_target_res:
                            seen_target_res.add(tres)
                            mirror_targets.append(tdir)
                    canon_rel = _collect_dir_rel_files(canon_dir)
                    for tdir in mirror_targets:
                        rel_files = canon_rel | _collect_dir_rel_files(tdir)
                        for rel_f in sorted(rel_files):
                            auto_mirrors.append((canon_dir / rel_f, tdir / rel_f))
                    continue

                if (
                    cand == ws_root
                    and primary_host_root.is_dir()
                    and primary_host_root.resolve() != skills_sub.resolve()
                ):
                    ghost_errors.append(
                        f"[{cand.name}/skills/{sdir.name}] Skill directory not installed in primary host root"
                    )
                    continue
                if not installed_host_dirs and agent_roots:
                    ghost_errors.append(
                        f"[{cand.name}/skills/{sdir.name}] Ghost skill directory not present in any host skills root"
                    )
                    continue
                sdir_rel = _collect_dir_rel_files(sdir)
                for hdir in installed_host_dirs:
                    if hdir.resolve() == sdir.resolve():
                        continue
                    rel_files = sdir_rel | _collect_dir_rel_files(hdir)
                    for rel_f in sorted(rel_files):
                        auto_mirrors.append((sdir / rel_f, hdir / rel_f))

        # 2. Canonical Root Protocol Mirrors (GITHUB_PUBLISHING_PROTOCOL.md)
        cand_proto = cand / "GITHUB_PUBLISHING_PROTOCOL.md"
        if cand_proto.is_file():
            if cand != ws_root:
                extra_docs.append(cand_proto)
            if proto_master.is_file() and cand_proto.resolve() != proto_master.resolve():
                auto_mirrors.append((proto_master, cand_proto))

        # 2b. Compound Learning Playbooks, Shards, Protocols & Standards across sibling workspaces
        playbook_scan_dirs = [
            cand,
            cand / "docs",
        ]
        for s_dir in playbook_scan_dirs:
            if s_dir.is_dir():
                for md_f in sorted(s_dir.glob("*.md")):
                    if (
                        md_f.is_file()
                        and any(k in md_f.name.upper() for k in ("PLAYBOOK", "PROTOCOL", "STANDARD"))
                    ):
                        extra_docs.append(md_f)
        for shard_dir in (cand / "playbooks", cand / "docs" / "playbooks"):
            if shard_dir.is_dir():
                extra_docs.extend(sorted(p for p in shard_dir.glob("*.md") if p.is_file()))

        # 3. Organization Profile README Mirrors (docs/GITHUB_ORG_PROFILE_README.md <-> */profile/README.md)
        doc_prof = cand / "docs" / "GITHUB_ORG_PROFILE_README.md"
        if doc_prof.is_file():
            org_profile_docs.append(doc_prof)
        for prof_readme in cand.glob("*/profile/README.md"):
            if prof_readme.is_file():
                org_profile_mirrors.append(prof_readme)

        # 4. First-Party Sister Git Repo Root READMEs referencing shared skill/bridge ecosystems
        readme_p = cand / "README.md"
        if cand != ws_root and (cand / ".git").exists() and readme_p.is_file():
            try:
                rtxt = readme_p.read_text(encoding="utf-8", errors="ignore")
                if any(k in rtxt for k in ("xboost", "boostx", "mcp-bridges", "/xpublish")):
                    extra_docs.append(readme_p)
            except OSError:
                pass

    # 2c. Umbrella L1 Playbook & L2 Shards <-> Repo docs/ Bidirectional Union Mirrors
    for umb in umbrella_roots:
        umb_l1 = umb / "COMPOUND_LEARNING_PLAYBOOK.md"
        if not umb_l1.is_file():
            continue
        umb_pb = umb / "playbooks"
        for cand in candidates:
            if cand.resolve() == umb.resolve():
                continue
            cand_l1 = cand / "docs" / "COMPOUND_LEARNING_PLAYBOOK.md"
            cand_pb = cand / "docs" / "playbooks"
            if not (cand_l1.is_file() or cand_pb.is_dir()):
                continue
            auto_mirrors.append((umb_l1, cand_l1))
            if umb_pb.is_dir() or cand_pb.is_dir():
                umb_names = {p.name for p in umb_pb.glob("*.md") if p.is_file()} if umb_pb.is_dir() else set()
                doc_names = {p.name for p in cand_pb.glob("*.md") if p.is_file()} if cand_pb.is_dir() else set()
                for sname in sorted(umb_names | doc_names):
                    auto_mirrors.append((umb_pb / sname, cand_pb / sname))

    for src_prof in org_profile_docs:
        for dst_prof in org_profile_mirrors:
            auto_mirrors.append((src_prof, dst_prof))

    dedup_mirrors = []
    seen_mirrors = set()
    for src_m, dst_m in auto_mirrors:
        key_m = (os.path.normcase(os.path.abspath(src_m)), os.path.normcase(os.path.abspath(dst_m)))
        if key_m not in seen_mirrors:
            seen_mirrors.add(key_m)
            dedup_mirrors.append((src_m, dst_m))

    dedup_docs = sorted({p.resolve(): p for p in extra_docs}.values())
    return dedup_docs, dedup_mirrors, ghost_errors


def audit_workspace(args) -> int:
    ws_root = Path(args.workspace).resolve()
    if not ws_root.is_dir():
        print(f"ERROR: Workspace directory not found: {ws_root}", file=sys.stderr)
        return 1

    docs = discover_doc_files(ws_root, include_obsidian=args.include_obsidian)
    extra_docs, fed_mirrors, fed_errors = (
        discover_federated_context(ws_root, include_obsidian=args.include_obsidian)
        if getattr(args, "federated", False)
        else ([], [], [])
    )
    seen_paths = {p.resolve() for p in docs}
    for ed in extra_docs:
        if ed.resolve() not in seen_paths:
            docs.append(ed)
            seen_paths.add(ed.resolve())

    deprecated_terms = [t.strip() for t in re.split(r"(?<!\d),|,(?!\d{3}\b)", args.deprecated) if t.strip()]

    errors = list(fed_errors)
    warnings = []
    passes = []

    broken_links = 0
    latex_hits = 0
    deprecated_hits = 0

    for doc in docs:
        rel_doc = (
            doc.relative_to(ws_root).as_posix()
            if doc.is_relative_to(ws_root)
            else doc.relative_to(ws_root.parent).as_posix()
            if doc.is_relative_to(ws_root.parent)
            else doc.as_posix()
        )
        try:
            text = doc.read_text(encoding="utf-8", errors="replace")
        except Exception as e:
            warnings.append(f"[{rel_doc}] Unable to read file: {e}")
            continue

        suffix = doc.suffix.lower()
        prose = strip_code_regions(text, suffix)

        # 1. Relative Markdown Link Verification
        if suffix == ".md":
            for m in MD_LINK_RE.finditer(prose):
                label, raw_target = m.group(1), m.group(2).strip()
                raw_token = raw_target.split()[0] if raw_target else ""
                target_url = raw_token.strip("<>")
                # Advisory GitHub-style heading-anchor check (intra-file `#x` and relative `file.md#x`)
                if "#" in target_url and not target_url.startswith(("http://", "https://", "file://", "mailto:")):
                    path_part, _, frag = target_url.partition("#")
                    frag = unquote(frag).strip()
                    path_part = unquote(path_part.split("?")[0].strip())
                    anchor_doc = doc if not path_part else (doc.resolve().parent / path_part)
                    if frag and not LINE_ANCHOR_RE.match(frag) and anchor_doc.suffix.lower() == ".md":
                        try:
                            anchor_text = anchor_doc.read_text(encoding="utf-8", errors="replace")
                        except OSError:
                            anchor_text = None
                        if anchor_text is not None and frag.lower() not in github_heading_slugs(anchor_text):
                            warnings.append(
                                f"[{rel_doc}] Heading anchor not found (advisory, GitHub-style slug): "
                                f"`[{label}]({target_url})`"
                            )
                if not target_url or target_url.startswith(
                    (
                        "http://",
                        "https://",
                        "mailto:",
                        "#",
                        "file://",
                        "conversation://",
                        "data:",
                        "javascript:",
                        "vscode:",
                        "obsidian://",
                        "/",
                    )
                ):
                    continue
                if re.search(r"<[^>\s/\\]+>", raw_token) or ("<" in target_url and ">" in target_url):
                    continue
                clean_rel = unquote(target_url.split("#")[0].split("?")[0].strip())
                if not clean_rel:
                    continue
                if "\\" in clean_rel:
                    broken_links += 1
                    errors.append(
                        f"[{rel_doc}] Backslash in relative link (use POSIX `/`): `[{label}]({target_url})`"
                    )
                    continue
                resolved = (doc.resolve().parent / clean_rel).resolve()
                if not resolved.exists():
                    broken_links += 1
                    errors.append(f"[{rel_doc}] Broken relative link: `[{label}]({target_url})`")

        # 2. Hybrid Unicode + KaTeX Typography Check (or --strict-zero-latex)
        if not args.allow_latex:
            strict_zero = getattr(args, "strict_zero_latex", False)
            if strict_zero:
                for m in LATEX_CMD_RE.finditer(prose):
                    latex_hits += 1
                    errors.append(f"[{rel_doc}] LaTeX command `{m.group(0)}` detected (use native Unicode symbols).")
                if suffix == ".md":
                    for m in INLINE_DOLLAR_RE.finditer(prose):
                        inner = m.group(1)
                        if any(op in inner for op in ("\\", "^", "_", "=", "\\times", "\\rightarrow")):
                            latex_hits += 1
                            errors.append(f"[{rel_doc}] Inline LaTeX math `${inner}$` detected (use native Unicode).")
            else:
                # Hybrid 2A: allow display $$...$$ and genuine multi-term inline KaTeX equations,
                # while flagging bare raw symbol macros and trivial single-symbol/unit $...$ abuse.
                math_prose = DISPLAY_DOLLAR_RE.sub("", prose) if suffix == ".md" else prose
                if suffix == ".md":
                    def _check_inline(match):
                        nonlocal latex_hits
                        inner = match.group(1).strip()
                        if MULTI_TERM_MATH_RE.search(inner):
                            return ""
                        if LATEX_CMD_RE.search(inner) or TRIVIAL_UNIT_POW_RE.fullmatch(inner):
                            latex_hits += 1
                            errors.append(
                                f"[{rel_doc}] Trivial inline LaTeX `${inner}$` detected "
                                "(use direct native Unicode symbols; reserve KaTeX for multi-term equations)."
                            )
                        return ""

                    math_prose = INLINE_DOLLAR_RE.sub(_check_inline, math_prose)
                for m in LATEX_CMD_RE.finditer(math_prose):
                    latex_hits += 1
                    errors.append(
                        f"[{rel_doc}] Raw LaTeX symbol macro `{m.group(0)}` outside math block "
                        "(use native Unicode symbols)."
                    )

        # 3. Deprecated Term Zero-Hit Sweep (skip immutable changelogs)
        is_historical = "changelog" in doc.name.lower() or "history" in doc.name.lower()
        if deprecated_terms and not is_historical:
            for term in deprecated_terms:
                if term[0].isalnum() and term[-1].isalnum():
                    matched = bool(re.search(rf"(?<!\w){re.escape(term)}(?!\w)", prose))
                else:
                    matched = term in prose
                if matched:
                    deprecated_hits += 1
                    errors.append(f"[{rel_doc}] Deprecated value still present: `{term}`")

    if broken_links == 0:
        passes.append(f"Relative Markdown links verified across {len(docs)} files (0 broken links).")
    if not args.allow_latex and latex_hits == 0:
        label = (
            "Zero-LaTeX Math Policy"
            if getattr(args, "strict_zero_latex", False)
            else "Hybrid Unicode + KaTeX Typography"
        )
        passes.append(f"{label} verified (0 raw symbol LaTeX leaks).")
    if deprecated_terms and deprecated_hits == 0:
        passes.append(f"Deprecated value sweep clean (0 hits for {deprecated_terms}).")

    # 4. Exact Content / SHA-256 Distribution Mirror Parity
    mirror_pairs = list(fed_mirrors)
    for pair_str in args.mirror:
        if ":" in pair_str:
            src_s, dst_s = pair_str.split(":", 1)
            mirror_pairs.append((ws_root / src_s.strip(), ws_root / dst_s.strip()))

    # Auto-detect docs/ -> */docs_reference/ mirrors if present in workspace
    docs_dir = ws_root / "docs"
    if docs_dir.is_dir():
        for ref_dir in ws_root.glob("*/docs_reference"):
            if ref_dir.is_dir():
                for mirrored_file in ref_dir.iterdir():
                    primary_file = docs_dir / mirrored_file.name
                    if mirrored_file.is_file() and primary_file.is_file():
                        mirror_pairs.append((primary_file, mirrored_file))

    for src_p, dst_p in mirror_pairs:
        if not src_p.is_file():
            errors.append(f"Mirror source missing: {src_p}")
            continue
        if not dst_p.is_file():
            errors.append(f"Mirror target missing: {dst_p}")
            continue
        src_hash = sha256_bytes(src_p)
        dst_hash = sha256_bytes(dst_p)
        rel_src = src_p.relative_to(ws_root).as_posix() if src_p.is_relative_to(ws_root) else src_p.as_posix()
        rel_dst = dst_p.relative_to(ws_root).as_posix() if dst_p.is_relative_to(ws_root) else dst_p.as_posix()
        if src_hash == dst_hash:
            passes.append(f"Mirror SHA-256 parity verified: `{rel_src}` == `{rel_dst}`")
        else:
            errors.append(
                f"Mirror content drift detected: `{rel_src}` ({src_hash[:8]}) != `{rel_dst}` ({dst_hash[:8]})"
            )

    # 5. Opt-In Delegation to Repo-Local scripts/audit_docs.py (R-14: never auto-execute untrusted repo scripts)
    local_auditor = ws_root / "scripts" / "audit_docs.py"
    if local_auditor.is_file() and local_auditor.resolve() != Path(__file__).resolve():
        if not getattr(args, "run_repo_audit", False):
            warnings.append(
                "Skipped repo-local `scripts/audit_docs.py` by default "
                "(pass `--run-repo-audit` to execute trusted repo-local auditor)."
            )
        elif os.environ.get("XSYNC_DELEGATED") == "1":
            passes.append(
                "Skipped repo-local `scripts/audit_docs.py` (`XSYNC_DELEGATED=1` recursion guard active)."
            )
        else:
            delegated_env = {**os.environ, "XSYNC_DELEGATED": "1"}
            try:
                proc = subprocess.run(
                    [sys.executable, "-B", str(local_auditor), str(ws_root)],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    env=delegated_env,
                    timeout=60,
                    check=False,
                )
                if proc.returncode == 2 and "unrecognized arguments" in (proc.stderr or ""):
                    proc = subprocess.run(
                        [sys.executable, "-B", str(local_auditor)],
                        cwd=str(ws_root),
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        env=delegated_env,
                        timeout=60,
                        check=False,
                    )
                if proc.returncode == 0:
                    passes.append("Repo-local `scripts/audit_docs.py` passed (exit code 0).")
                else:
                    errors.append(f"Repo-local `scripts/audit_docs.py` failed:\n{proc.stdout}\n{proc.stderr}")
            except subprocess.TimeoutExpired:
                errors.append("Repo-local `scripts/audit_docs.py` timed out after 60s.")

    print("=" * 70)
    print("XSYNC WORKSPACE DOCUMENTATION AUDIT SCORECARD")
    print("=" * 70)
    print(f"Workspace: {ws_root}")
    print(f"Files:     {len(docs)} (.md / .html)")
    print(f"Blocking:  {len(errors)}")
    print(f"Advisory:  {len(warnings)}")
    print("-" * 70)

    for p in passes:
        print(f"  ✓ {p}")
    for w in warnings:
        print(f"  ! {w}")
    for err in errors:
        print(f"  ✗ {err}")

    if errors:
        print("\n❌ VERDICT: FAIL (Resolve synchronization errors above)")
        return 1

    print("\n✅ VERDICT: PASS (100% Workspace Sync Invariants Verified)")
    return 0


def main():
    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Universal Workspace Documentation Auditor (/xsync)")
    parser.add_argument("workspace", nargs="?", default=".", help="Target workspace root directory (default: .)")
    parser.add_argument(
        "--deprecated",
        type=str,
        default="",
        help="Comma-separated list of deprecated values/counts that must have 0 hits",
    )
    parser.add_argument(
        "--mirror",
        action="append",
        default=[],
        help="Explicit mirror pair 'src_rel_path:dst_rel_path' for SHA-256 content parity check",
    )
    parser.add_argument("--allow-latex", action="store_true", help="Disable all LaTeX typography checks")
    parser.add_argument(
        "--strict-zero-latex",
        action="store_true",
        help="Enforce strict legacy zero-LaTeX mode (flag all inline $...$ formulas)",
    )
    parser.add_argument(
        "--include-obsidian",
        action="store_true",
        help="Include directories containing .obsidian/ (use only when /xsync /xobsidian is active)",
    )
    parser.add_argument(
        "--federated",
        action="store_true",
        help="Enable 3-Signal Bounded Up-Tree & Cross-Repo Mirror Federation across sibling repos and global skills",
    )
    parser.add_argument(
        "--run-repo-audit",
        action="store_true",
        default=False,
        help="Opt in to execute repo-local scripts/audit_docs.py (timeout 60s, guarded by XSYNC_DELEGATED=1)",
    )
    args = parser.parse_args()
    sys.exit(audit_workspace(args))


if __name__ == "__main__":
    main()
