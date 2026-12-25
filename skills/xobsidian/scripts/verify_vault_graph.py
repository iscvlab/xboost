#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Obsidian Flat-Root 2-Hop Small-World Knowledge Graph Verifier (/xobsidian).

Stdlib-only deterministic verifier for AI-first Obsidian Second Brain vaults:
  - Hardened 2-Tier Dynamic Vault Resolver (workspace-first deterministic ranking + obsidian.json)
  - Deduplicated Hop-0 Router discovery (explicit ROUTER=NONE / ROUTER=AMBIGUOUS handling)
  - CommonMark fenced-code, inline-code, and HTML-comment stripping before wikilink extraction
  - Table-pipe-safe [[Note|Alias]] & [[Note\\|Alias]], non-media ![[Note]] validation,
    and expanded media/attachment + existing non-.md disk file skipping
  - NFC canonical stem identity, unique case-insensitive fallback, and case-collision detection
  - Separate directed out_adj (2-Hop BFS from selected router) vs undirected adj (orphans & dupes)
  - Hidden-dot-directory-pruned flat-root check (NON_ROOT_MDS)
  - BOM-safe paired YAML frontmatter validation (MISSING_FM)
  - Deterministic Hub detection and --hub-counts cardinality table
  - Explicit sys.exit(1) enforcement (zero runtime assert statements; identical under -B and -B -O)
"""

import argparse
import collections
import json
import os
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

sys.dont_write_bytecode = True

MEDIA_EXTS: Set[str] = {
    ".png",
    ".jpg",
    ".jpeg",
    ".svg",
    ".gif",
    ".webp",
    ".avif",
    ".bmp",
    ".heic",
    ".tif",
    ".tiff",
    ".pdf",
    ".mp4",
    ".mov",
    ".webm",
    ".mkv",
    ".mp3",
    ".wav",
    ".m4a",
    ".ogg",
    ".flac",
    ".csv",
    ".tsv",
    ".xlsx",
    ".xls",
    ".docx",
    ".pptx",
    ".zip",
    ".canvas",
    ".excalidraw",
    ".json",
}

FENCE_LINE_RE = re.compile(r"^ {0,3}((?:>[ \t]?)*)(`{3,}|~{3,})(.*)$")
BQ_PREFIX_RE = re.compile(r"^ {0,3}((?:>[ \t]?)+)")
BLOCK_COMMENT_PREFIX_RE = re.compile(r"^(?: {0,3}>(?:[ \t]? {0,3}>)*[ \t]?)? {0,3}$")
ATX_ANY_RE = re.compile(r"^ {0,3}#{1,6}(?:[ \t]|$)")
THEMATIC_OR_SETEXT_RE = re.compile(
    r"^ {0,3}(?:(?:-[ \t]*){3,}|(?:\*[ \t]*){3,}|(?:_[ \t]*){3,}|=+[ \t]*)$"
)
REF_DEF_HEAD_RE = re.compile(
    r"^(\ufeff? {0,3}(?:>[ \t]?)*(?:(?:[-*+]|\d{1,9}[.)])[ \t]+)?)\[(?!\^)([^\]\n]+)\]:[ \t]*"
)
FM_TOP_KEY_RE = re.compile(r"^([^:#\s][^:\r\n]*):(.*)$")
ROUTER_NAME_RE = re.compile(r"^00(?: .*index.*|_.*)\.md$", re.IGNORECASE)
WIKILINK_RE = re.compile(r"(!?)\[\[([^\[\]\n]+)\]\]")
ALIAS_SPLIT_RE = re.compile(r"\\?\|")
YAML_INLINE_KV_RE = re.compile(r"^(?![-#:\s])[^:\r\n]+:[ \t]+(.+)$")
YAML_BLOCK_KEY_RE = re.compile(r"^(?![-#:\s])[^:\r\n]+:[ \t]*(?:#.*)?$")
FM_TIER_HUB_TAG_RE = re.compile(r"(?<![A-Za-z0-9_/-])#?tier/hub(?![A-Za-z0-9_/-])", re.IGNORECASE)
FM_TIER_HUB_KEY_RE = re.compile(r"^tier[ \t]*:[ \t]*['\"]?(?:tier/)?hub['\"]?[ \t]*(?:#.*)?$", re.IGNORECASE)


def _norm_key(path: Path) -> str:
    """Return a platform-normalized deduplication key for a resolved Path."""
    return os.path.normcase(str(path))


def _is_reparse_or_symlink(path: Path) -> bool:
    """Return True if path is a symlink or Windows directory junction."""
    if path.is_symlink():
        return True
    isjunction = getattr(os.path, "isjunction", None)
    if callable(isjunction):
        try:
            if isjunction(str(path)):
                return True
        except OSError:
            return True
    return False


def _is_within_root(target: Path, root_resolved: Path) -> bool:
    """Return True strictly when target resolves inside root_resolved."""
    try:
        resolved = target.resolve()
        resolved.relative_to(root_resolved)
        return True
    except (OSError, ValueError):
        return False


def _list_root_md_files(vault_dir: Path) -> List[Path]:
    """Return sorted direct root *.md files inside vault_dir (excluding escaping symlinks)."""
    try:
        root_resolved = vault_dir.resolve()
        entries = list(vault_dir.iterdir())
    except OSError:
        return []
    result: List[Path] = []
    for entry in entries:
        if not entry.name.lower().endswith(".md"):
            continue
        try:
            if _is_reparse_or_symlink(entry) and not _is_within_root(entry, root_resolved):
                continue
            if entry.is_file():
                result.append(entry)
        except OSError:
            continue
    result.sort(key=lambda p: (unicodedata.normalize("NFC", p.name).casefold(), p.name))
    return result


def _find_router_files(root_mds: Sequence[Path]) -> List[Path]:
    """Deduplicate and deterministically sort Hop-0 router files (00 *Index*.md / 00_*Index*.md / 00_*.md)."""
    seen: Set[str] = set()
    routers: List[Path] = []
    for md in root_mds:
        if ROUTER_NAME_RE.match(md.name):
            key = _norm_key(md)
            if key not in seen:
                seen.add(key)
                routers.append(md)
    routers.sort(key=lambda p: (unicodedata.normalize("NFC", p.name).casefold(), p.name))
    return routers


def _default_obsidian_config_paths() -> List[Path]:
    """Return OS-native obsidian.json candidate paths."""
    candidates: List[Path] = []
    appdata = os.environ.get("APPDATA", "").strip()
    if appdata:
        candidates.append(Path(appdata) / "obsidian" / "obsidian.json")
    xdg_config = os.environ.get("XDG_CONFIG_HOME", "").strip()
    if xdg_config:
        candidates.append(Path(xdg_config) / "obsidian" / "obsidian.json")
    home = Path.home()
    candidates.append(home / "Library" / "Application Support" / "obsidian" / "obsidian.json")
    candidates.append(home / ".config" / "obsidian" / "obsidian.json")
    deduped: List[Path] = []
    seen: Set[str] = set()
    for cand in candidates:
        k = _norm_key(cand)
        if k not in seen:
            seen.add(k)
            deduped.append(cand)
    return deduped


def _load_obsidian_registry(
    config_paths: Optional[Sequence[Path]] = None,
) -> List[Tuple[Path, bool, float]]:
    """Load valid existing vault entries from obsidian.json, rejecting blank/whitespace paths."""
    paths = list(config_paths) if config_paths is not None else _default_obsidian_config_paths()
    entries_by_key: Dict[str, Tuple[Path, bool, float]] = {}

    for cfg in paths:
        try:
            if not cfg.is_file():
                continue
            raw_data = json.loads(cfg.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError):
            continue
        if not isinstance(raw_data, dict):
            continue
        vaults_map = raw_data.get("vaults")
        if not isinstance(vaults_map, dict):
            continue
        for item in vaults_map.values():
            if not isinstance(item, dict):
                continue
            raw_path = item.get("path")
            if not isinstance(raw_path, str) or not raw_path.strip():
                continue
            try:
                cand = Path(raw_path.strip()).expanduser()
                if not cand.is_dir():
                    continue
                resolved = cand.resolve()
                if not resolved.is_dir():
                    continue
            except OSError:
                continue
            is_open = bool(item.get("open", False))
            raw_ts = item.get("ts", 0)
            try:
                ts_val = float(raw_ts) if raw_ts is not None and not isinstance(raw_ts, bool) else 0.0
            except (TypeError, ValueError):
                ts_val = 0.0
            key = _norm_key(resolved)
            prev = entries_by_key.get(key)
            if prev is None or (is_open, ts_val) > (prev[1], prev[2]):
                entries_by_key[key] = (resolved, is_open, ts_val)

    ranked = sorted(
        entries_by_key.values(),
        key=lambda rec: (-int(rec[1]), -rec[2], rec[0].as_posix().lower()),
    )
    return ranked


def resolve_vault(
    vault_arg: Optional[str] = None,
    cwd: Optional[Path] = None,
    config_paths: Optional[Sequence[Path]] = None,
) -> Tuple[Optional[Path], Optional[str]]:
    """Resolve VAULT_ROOT explicitly or via the hardened 2-Tier Dynamic Resolver.

    Returns (resolved_vault_path, error_message).
    """
    if vault_arg is not None:
        cleaned = vault_arg.strip()
        if not cleaned:
            return None, "Provided --vault path is empty or whitespace."
        try:
            cand = Path(cleaned).expanduser()
            if not cand.exists():
                return None, f"Vault path does not exist: {cleaned}"
            if not cand.is_dir():
                return None, f"Vault path is not a directory: {cleaned}"
            resolved = cand.resolve()
            list(resolved.iterdir())
            return resolved, None
        except OSError as exc:
            return None, f"Vault directory is unreadable ({cleaned}): {exc}"

    registry = _load_obsidian_registry(config_paths=config_paths)
    open_keys = {_norm_key(p) for p, is_open, _ in registry if is_open}

    base_cwd = (cwd if cwd is not None else Path.cwd()).resolve()
    search_bases = [base_cwd, *base_cwd.parents[:2]]
    tier1_map: Dict[str, Path] = {}

    for base in search_bases:
        try:
            if (base / ".obsidian").is_dir():
                res = base.resolve()
                tier1_map[_norm_key(res)] = res
        except OSError:
            pass
        try:
            children = list(base.iterdir())
        except OSError:
            continue
        for child in children:
            try:
                if child.is_dir() and (child / ".obsidian").is_dir():
                    res = child.resolve()
                    tier1_map[_norm_key(res)] = res
            except OSError:
                continue

    if tier1_map:
        scored: List[Tuple[Tuple[int, int, int, str], Path]] = []
        for cand in tier1_map.values():
            try:
                list(cand.iterdir())
            except OSError:
                continue
            root_mds = _list_root_md_files(cand)
            has_router = bool(_find_router_files(root_mds))
            is_open = _norm_key(cand) in open_keys
            rank_key = (-int(has_router), -int(is_open), -len(root_mds), cand.as_posix().lower())
            scored.append((rank_key, cand))
        if scored:
            scored.sort(key=lambda pair: pair[0])
            return scored[0][1], None

    if registry:
        for cand, _, _ in registry:
            try:
                list(cand.iterdir())
                return cand, None
            except OSError:
                continue

    return None, "No Obsidian vault found via Tier-1 workspace scan or Tier-2 obsidian.json registry."


def _find_html_comment_end(text: str, start: int) -> int:
    """Return end index (exclusive) of HTML5/CommonMark comment starting with '<!--' at start, or -1 if unclosed."""
    if text.startswith("<!-->", start):
        return start + 5
    if text.startswith("<!--->", start):
        return start + 6
    end = text.find("-->", start + 4)
    return -1 if end == -1 else end + 3


def _line_has_unmasked_comment_close(text: str) -> bool:
    """Return True if text contains '-->' outside backslash escapes and single-line inline code spans."""
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "\\" and i + 1 < n:
            i += 2
            continue
        if ch == "`":
            j = i
            while j < n and text[j] == "`":
                j += 1
            ticks = j - i
            delim = "`" * ticks
            pos = j
            closed = -1
            while pos < n:
                f = text.find(delim, pos)
                if f == -1:
                    break
                if (f == 0 or text[f - 1] != "`") and (f + ticks >= n or text[f + ticks] != "`"):
                    closed = f + ticks
                    break
                pos = f + 1
            i = closed if closed != -1 else j
            continue
        if text.startswith("-->", i):
            return True
        i += 1
    return False


def _has_closing_comment_ahead(lines: Sequence[str], start_l: int, base_bq: int) -> bool:
    """Return True if '-->' exists within the SAME paragraph (stop at blank line, BQ change, fence, ATX heading)."""
    for nxt in lines[start_l + 1:]:
        m_bq = BQ_PREFIX_RE.match(nxt)
        cur_bq = m_bq.group(1).count(">") if m_bq else 0
        if cur_bq != base_bq:
            return False
        after_bq = nxt[m_bq.end():] if m_bq else nxt
        if not after_bq.strip():
            return False
        mf = FENCE_LINE_RE.match(nxt)
        if mf:
            tok, info = mf.group(2), mf.group(3)
            if not (tok[0] == "`" and "`" in info):
                return False
        if ATX_ANY_RE.match(after_bq):
            return False
        if _line_has_unmasked_comment_close(after_bq):
            return True
    return False


def _skip_inline_code_run(text: str, idx: int) -> int:
    """CommonMark paragraph-bounded n-backtick inline code skipper (returns idx+run if unclosed)."""
    n = len(text)
    j = idx
    while j < n and text[j] == "`":
        j += 1
    ticks = j - idx
    delim = "`" * ticks
    line_start = text.rfind("\n", 0, idx) + 1
    m_bq0 = BQ_PREFIX_RE.match(text[line_start:idx])
    base_bq = m_bq0.group(1).count(">") if m_bq0 else 0

    para_end = n
    cur = text.find("\n", j)
    while cur != -1:
        nxt_start = cur + 1
        nxt_nl = text.find("\n", nxt_start)
        nxt_line = text[nxt_start:] if nxt_nl == -1 else text[nxt_start:nxt_nl]
        if not nxt_line.strip():
            para_end = cur
            break
        m_bq = BQ_PREFIX_RE.match(nxt_line)
        cur_bq = m_bq.group(1).count(">") if m_bq else 0
        if cur_bq != base_bq:
            para_end = cur
            break
        after_bq = nxt_line[m_bq.end():] if m_bq else nxt_line
        if not after_bq.strip():
            para_end = cur
            break
        mf = FENCE_LINE_RE.match(nxt_line)
        if mf:
            tok, info = mf.group(2), mf.group(3)
            if not (tok[0] == "`" and "`" in info):
                para_end = cur
                break
        if ATX_ANY_RE.match(after_bq) or THEMATIC_OR_SETEXT_RE.match(after_bq):
            para_end = cur
            break
        if nxt_nl == -1:
            para_end = n
            break
        cur = nxt_nl

    k = j
    while k < para_end:
        pos = text.find(delim, k, para_end)
        if pos == -1:
            return j
        before_ok = pos == 0 or text[pos - 1] != "`"
        after_pos = pos + ticks
        after_ok = after_pos >= n or text[after_pos] != "`"
        if before_ok and after_ok:
            return after_pos
        k = pos + 1
    return j


def _skip_html_open_tag_on_line(line: str, start: int) -> int:
    """If line[start:] begins an HTML open tag <tagName ...>, return end idx (exclusive) quote-aware, else -1."""
    n = len(line)
    if start + 2 >= n or line[start] != "<" or not line[start + 1].isalpha():
        return -1
    j = start + 2
    while j < n and (line[j].isalnum() or line[j] in ":-"):
        j += 1
    if j >= n or line[j] not in " \t\n\r/>":
        return -1
    k = j
    q = ""
    while k < n:
        ck = line[k]
        if q:
            if ck == q:
                q = ""
        else:
            if ck in ("\"", "'"):
                q = ck
            elif ck == "<":
                return -1
            elif ck == ">":
                return k + 1
        k += 1
    return -1


def _skip_md_inline_link_on_line(line: str, start: int) -> int:
    """If line[start:] begins an inline Markdown link/image [...](...) (never [[wikilink]]), return end idx else -1."""
    n = len(line)
    if line.startswith("[[", start) or line.startswith("![[", start):
        return -1
    is_img = line[start] == "!" and start + 1 < n and line[start + 1] == "["
    if not (is_img or line[start] == "["):
        return -1
    p = (start + 2) if is_img else (start + 1)
    depth = 1
    while p < n:
        ch = line[p]
        if ch == "\\" and p + 1 < n:
            p += 2
            continue
        if ch == "`":
            p = _skip_inline_code_run(line, p)
            continue
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
            if depth == 0:
                break
        p += 1
    if depth != 0 or p + 1 >= n or line[p + 1] != "(":
        return -1
    k = p + 2
    pdepth = 0
    q = ""
    while k < n:
        ck = line[k]
        if ck == "\\" and k + 1 < n:
            k += 2
            continue
        if q:
            if ck == q:
                q = ""
        else:
            if ck in ("\"", "'"):
                q = ck
            elif ck == "(":
                pdepth += 1
            elif ck == ")":
                if pdepth == 0:
                    return k + 1
                pdepth -= 1
        k += 1
    return -1


def _match_validated_ref_def_lines_vvg(lines: Sequence[str], start_l: int) -> int:
    """Return number of lines (>=1) if lines[start_l:] starts a VALID CommonMark §4.7 ref-def, else 0."""
    line0 = lines[start_l]
    m = REF_DEF_HEAD_RE.match(line0)
    if not m:
        return 0
    chunk_lines = [line0]
    for l_idx in range(start_l + 1, min(len(lines), start_l + 6)):
        if not lines[l_idx].strip():
            break
        chunk_lines.append(lines[l_idx])
    chunk = "\n".join(chunk_lines)
    n = len(chunk)
    p = m.end()
    if p < n and chunk[p] == "\n":
        p += 1
        m_bq = re.match(r" {0,3}(?:>[ \t]?)*[ \t]*", chunk[p:])
        if m_bq:
            p += m_bq.end()
    if p >= n or chunk[p] == "\n":
        return 0
    if chunk[p] == "<":
        p += 1
        closed = False
        while p < n:
            if chunk[p] == "\\" and p + 1 < n:
                p += 2
                continue
            if chunk[p] in ("\n", "<"):
                break
            if chunk[p] == ">":
                p += 1
                closed = True
                break
            p += 1
        if not closed:
            return 0
    else:
        d_start = p
        pdepth = 0
        while p < n and ord(chunk[p]) > 32 and ord(chunk[p]) != 127:
            if chunk[p] == "\\" and p + 1 < n:
                p += 2
                continue
            if chunk[p] == "(":
                pdepth += 1
            elif chunk[p] == ")":
                if pdepth == 0:
                    break
                pdepth -= 1
            p += 1
        if p == d_start:
            return 0
    ws = p
    while ws < n and chunk[ws] in " \t":
        ws += 1
    if ws >= n or chunk[ws] == "\n":
        return min(len(chunk_lines), chunk[:ws].count("\n") + 1)
    if ws > p and chunk[ws] in ("\"", "'", "("):
        q = ")" if chunk[ws] == "(" else chunk[ws]
        tp = ws + 1
        while tp < n:
            if chunk[tp] == "\\" and tp + 1 < n:
                tp += 2
                continue
            if chunk[tp] == q:
                tp += 1
                while tp < n and chunk[tp] in " \t":
                    tp += 1
                if tp >= n or chunk[tp] == "\n":
                    return min(len(chunk_lines), chunk[:tp].count("\n") + 1)
                return 0
            tp += 1
    return 0


def _find_inline_code_end(
    lines: Sequence[str], start_l: int, start_c: int, ticks: int, line_bq: int
) -> Optional[Tuple[int, int]]:
    """Find matching closing backtick run of exact length `ticks` within the same paragraph (multi-line safe)."""
    delim = "`" * ticks
    for l_idx in range(start_l, len(lines)):
        ln = lines[l_idx]
        if l_idx > start_l:
            m_bq = BQ_PREFIX_RE.match(ln)
            cur_bq = m_bq.group(1).count(">") if m_bq else 0
            if cur_bq != line_bq:
                return None
            after_bq = ln[m_bq.end():] if m_bq else ln
            if not after_bq.strip():
                return None
            mf = FENCE_LINE_RE.match(ln)
            if mf:
                tok, info = mf.group(2), mf.group(3)
                if not (tok[0] == "`" and "`" in info):
                    return None
            if ATX_ANY_RE.match(after_bq) or THEMATIC_OR_SETEXT_RE.match(after_bq):
                return None
        pos = start_c + ticks if l_idx == start_l else 0
        n_ln = len(ln)
        while pos < n_ln:
            found = ln.find(delim, pos)
            if found == -1:
                break
            before_ok = found == 0 or ln[found - 1] != "`"
            after_pos = found + ticks
            after_ok = after_pos >= n_ln or ln[after_pos] != "`"
            if before_ok and after_ok:
                return l_idx, after_pos
            pos = found + 1
    return None


def strip_code_and_comments(text: str) -> str:
    """Strip CommonMark fenced code blocks (comment & BQ aware), HTML comments, and multi-line inline code spans."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = normalized.split("\n")
    out_lines: List[str] = []
    fence_char = ""
    fence_len = 0
    fence_bq = 0
    in_comment = False
    comment_bq = 0
    code_end: Optional[Tuple[int, int]] = None
    skip_ref_until = 0

    for l_idx, line in enumerate(lines):
        if l_idx < skip_ref_until:
            out_lines.append(line)
            continue
        if code_end is not None:
            end_l, end_c = code_end
            if l_idx < end_l:
                out_lines.append(line)
                continue
            code_end = None
            c_parts: List[str] = [line[:end_c]]
            i = end_c
            n = len(line)
            m_bq_l = BQ_PREFIX_RE.match(line)
            line_bq = m_bq_l.group(1).count(">") if m_bq_l else 0
            while i < n:
                if in_comment:
                    end = line.find("-->", i)
                    if end == -1:
                        c_parts.append(" " * (n - i))
                        i = n
                    else:
                        c_parts.append(" " * (end + 3 - i))
                        in_comment = False
                        comment_bq = 0
                        i = end + 3
                else:
                    ch = line[i]
                    if ch == "\\" and i + 1 < n:
                        c_parts.append(line[i:i + 2])
                        i += 2
                        continue
                    if ch == "`":
                        j = i
                        while j < n and line[j] == "`":
                            j += 1
                        ticks = j - i
                        found_c = _find_inline_code_end(lines, l_idx, i, ticks, line_bq)
                        if found_c is None:
                            c_parts.append(line[i:j])
                            i = j
                        elif found_c[0] == l_idx:
                            c_parts.append(line[i:found_c[1]])
                            i = found_c[1]
                        else:
                            code_end = found_c
                            c_parts.append(line[i:])
                            i = n
                        continue
                    if ch == "<" and line.startswith("<!--", i):
                        c_end = _find_html_comment_end(line, i)
                        if c_end != -1:
                            c_parts.append(" " * (c_end - i))
                            i = c_end
                        elif _has_closing_comment_ahead(lines, l_idx, line_bq):
                            c_parts.append(" " * (n - i))
                            in_comment = True
                            comment_bq = line_bq
                            i = n
                        else:
                            c_parts.append("<!--")
                            i += 4
                        continue
                    if ch == "<":
                        tag_end = _skip_html_open_tag_on_line(line, i)
                        if tag_end != -1:
                            c_parts.append(line[i:tag_end])
                            i = tag_end
                            continue
                    if ch in ("[", "!"):
                        lnk_end = _skip_md_inline_link_on_line(line, i)
                        if lnk_end != -1:
                            c_parts.append(line[i:lnk_end])
                            i = lnk_end
                            continue
                    c_parts.append(ch)
                    i += 1
            out_lines.append("".join(c_parts))
            continue

        m_bq_cur = BQ_PREFIX_RE.match(line)
        line_bq = m_bq_cur.group(1).count(">") if m_bq_cur else 0
        if in_comment and comment_bq > 0 and line_bq < comment_bq:
            in_comment = False
            comment_bq = 0

        if fence_char:
            if fence_bq > 0 and line_bq < fence_bq:
                fence_char = ""
                fence_len = 0
                fence_bq = 0
            else:
                mf = FENCE_LINE_RE.match(line)
                if mf:
                    bq_str, tok, info = mf.group(1), mf.group(2), mf.group(3)
                    if (
                        tok[0] == fence_char
                        and len(tok) >= fence_len
                        and not info.strip()
                        and bq_str.count(">") == fence_bq
                    ):
                        fence_char = ""
                        fence_len = 0
                        fence_bq = 0
                out_lines.append("")
                continue

        # Not inside a fence: if not inside a comment, check CommonMark fence opener FIRST (CODEX-01/06)
        started_in_comment = in_comment
        if not started_in_comment:
            mf = FENCE_LINE_RE.match(line)
            if mf:
                bq_str, tok, info = mf.group(1), mf.group(2), mf.group(3)
                if not (tok[0] == "`" and "`" in info):
                    fence_char = tok[0]
                    fence_len = len(tok)
                    fence_bq = bq_str.count(">")
                    out_lines.append("")
                    continue
            ref_n = _match_validated_ref_def_lines_vvg(lines, l_idx)
            if ref_n > 0:
                skip_ref_until = l_idx + ref_n
                out_lines.append(line)
                continue

        # Not a fence opener: strip HTML comments while respecting escapes and multi-line inline code spans
        c_parts = []
        i = 0
        n = len(line)
        while i < n:
            if in_comment:
                end = line.find("-->", i)
                if end == -1:
                    c_parts.append(" " * (n - i))
                    i = n
                else:
                    c_parts.append(" " * (end + 3 - i))
                    in_comment = False
                    comment_bq = 0
                    i = end + 3
            else:
                ch = line[i]
                if ch == "\\" and i + 1 < n:
                    c_parts.append(line[i:i + 2])
                    i += 2
                    continue
                if ch == "`":
                    j = i
                    while j < n and line[j] == "`":
                        j += 1
                    ticks = j - i
                    found_c = _find_inline_code_end(lines, l_idx, i, ticks, line_bq)
                    if found_c is None:
                        c_parts.append(line[i:j])
                        i = j
                    elif found_c[0] == l_idx:
                        c_parts.append(line[i:found_c[1]])
                        i = found_c[1]
                    else:
                        code_end = found_c
                        c_parts.append(line[i:])
                        i = n
                    continue
                if ch == "<" and line.startswith("<!--", i):
                    c_end = _find_html_comment_end(line, i)
                    if c_end != -1:
                        c_parts.append(" " * (c_end - i))
                        i = c_end
                    else:
                        is_block_start = bool(BLOCK_COMMENT_PREFIX_RE.match(line[:i]))
                        if is_block_start or _has_closing_comment_ahead(lines, l_idx, line_bq):
                            c_parts.append(" " * (n - i))
                            in_comment = True
                            comment_bq = line_bq
                            i = n
                        else:
                            c_parts.append("<!--")
                            i += 4
                    continue
                if ch == "<":
                    tag_end = _skip_html_open_tag_on_line(line, i)
                    if tag_end != -1:
                        c_parts.append(line[i:tag_end])
                        i = tag_end
                        continue
                if ch in ("[", "!"):
                    lnk_end = _skip_md_inline_link_on_line(line, i)
                    if lnk_end != -1:
                        c_parts.append(line[i:lnk_end])
                        i = lnk_end
                        continue
                c_parts.append(ch)
                i += 1

        out_lines.append("".join(c_parts))

    fence_and_comment_stripped = "\n".join(out_lines)
    result_chars: List[str] = []
    i = 0
    n = len(fence_and_comment_stripped)
    while i < n:
        ch = fence_and_comment_stripped[i]
        if ch == "`":
            bs_count = 0
            j = i - 1
            while j >= 0 and fence_and_comment_stripped[j] == "\\":
                bs_count += 1
                j -= 1
            if bs_count % 2 == 0:
                end_ic = _skip_inline_code_run(fence_and_comment_stripped, i)
                if end_ic > i and fence_and_comment_stripped[end_ic - 1] == "`":
                    # Check if span actually closed (vs unclosed backtick run)
                    run_len = 0
                    while i + run_len < n and fence_and_comment_stripped[i + run_len] == "`":
                        run_len += 1
                    if end_ic > i + run_len:
                        seg = fence_and_comment_stripped[i:end_ic]
                        result_chars.append("\n" * seg.count("\n") if "\n" in seg else " ")
                        i = end_ic
                        continue
                result_chars.append(fence_and_comment_stripped[i:end_ic])
                i = end_ic
                continue
        result_chars.append(ch)
        i += 1
    return "".join(result_chars)


def extract_wikilinks(text: str) -> List[Tuple[bool, str]]:
    """Extract (is_embed, raw_inner) pairs from code- and comment-stripped Markdown text."""
    cleaned = strip_code_and_comments(text)
    links: List[Tuple[bool, str]] = []
    for match in WIKILINK_RE.finditer(cleaned):
        start = match.start()
        bs_count = 0
        pos = start - 1
        while pos >= 0 and cleaned[pos] == "\\":
            bs_count += 1
            pos -= 1
        if bs_count % 2 == 1:
            continue
        links.append((bool(match.group(1)), match.group(2)))
    return links


def parse_frontmatter(text: str) -> Tuple[bool, List[str]]:
    """Validate BOM-safe paired YAML frontmatter with >= 1 non-empty key: value entry.

    Returns (is_valid, frontmatter_lines).
    """
    if text.startswith("\ufeff"):
        text = text[1:]
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = normalized.split("\n")
    if not lines or lines[0].rstrip(" \t") != "---":
        return False, []

    close_idx = -1
    for idx in range(1, len(lines)):
        if lines[idx].rstrip(" \t") in ("---", "..."):
            close_idx = idx
            break
    if close_idx == -1:
        return False, []

    fm_lines = lines[1:close_idx]
    has_kv = False
    for idx, ln in enumerate(fm_lines):
        stripped = ln.strip()
        if not stripped or stripped.startswith("#"):
            continue
        m_inline = YAML_INLINE_KV_RE.match(ln)
        if m_inline:
            val_part = m_inline.group(1).strip()
            if val_part and not val_part.startswith("#"):
                has_kv = True
                break
        if YAML_BLOCK_KEY_RE.match(ln):
            for nxt in fm_lines[idx + 1:]:
                nxt_stripped = nxt.strip()
                if not nxt_stripped or nxt_stripped.startswith("#"):
                    continue
                if nxt[0] in (" ", "\t") or nxt.startswith("- ") or nxt_stripped == "-":
                    has_kv = True
                break
            if has_kv:
                break

    return has_kv, fm_lines


def is_hub_note(stem_nfc: str, fm_valid: bool, fm_lines: Sequence[str]) -> bool:
    """Return True if a note is a Constellation Hub (Hub - *.md or frontmatter tier:/tags: tier/hub)."""
    if stem_nfc.casefold().startswith("hub - "):
        return True
    if not fm_valid:
        return False
    in_tags = False
    for ln in fm_lines:
        stripped = ln.strip()
        if not stripped or stripped.startswith("#"):
            continue
        is_indented = ln[0] in (" ", "\t")
        is_seq_item = ln.startswith("- ") or stripped == "-"
        if not is_indented and not is_seq_item:
            m_key = FM_TOP_KEY_RE.match(ln)
            if m_key:
                k_low = m_key.group(1).strip().lower()
                rest = m_key.group(2).strip()
                if k_low == "tier":
                    in_tags = False
                    if FM_TIER_HUB_KEY_RE.match(stripped):
                        return True
                elif k_low in ("tags", "tag"):
                    if rest and not rest.startswith("#"):
                        in_tags = False
                        if FM_TIER_HUB_TAG_RE.search(rest):
                            return True
                    else:
                        in_tags = True
                else:
                    in_tags = False
            else:
                in_tags = False
        elif in_tags:
            if FM_TIER_HUB_TAG_RE.search(stripped):
                return True
    return False


def _scan_subdirectories(vault_root: Path) -> Tuple[List[str], Set[str], Set[str]]:
    """Walk non-hidden subdirectories of vault_root without following symlinks/junctions.

    Returns (non_root_mds, non_md_rel_paths_lower, non_md_basenames_lower).
    """
    root_resolved = vault_root.resolve()
    non_root_mds: List[str] = []
    non_md_rel_paths: Set[str] = set()
    non_md_basenames: Set[str] = set()

    for dirpath, dirnames, filenames in os.walk(str(root_resolved), topdown=True, followlinks=False):
        cur_dir = Path(dirpath)
        kept_dirs: List[str] = []
        for dname in sorted(dirnames):
            if dname.startswith("."):
                continue
            cand_dir = cur_dir / dname
            if _is_reparse_or_symlink(cand_dir):
                continue
            if not _is_within_root(cand_dir, root_resolved):
                continue
            kept_dirs.append(dname)
        dirnames[:] = kept_dirs

        is_root = cur_dir == root_resolved
        for fname in sorted(filenames):
            fpath = cur_dir / fname
            if _is_reparse_or_symlink(fpath) and not _is_within_root(fpath, root_resolved):
                continue
            try:
                rel_posix = fpath.relative_to(root_resolved).as_posix()
            except ValueError:
                continue
            rel_nfc = unicodedata.normalize("NFC", rel_posix)
            fname_nfc = unicodedata.normalize("NFC", fname)
            if fname_nfc.casefold().endswith(".md"):
                if not is_root:
                    non_root_mds.append(rel_nfc)
            else:
                non_md_rel_paths.add(rel_nfc.casefold())
                non_md_basenames.add(fname_nfc.casefold())

    non_root_mds.sort(key=lambda s: (s.casefold(), s))
    return non_root_mds, non_md_rel_paths, non_md_basenames


def _is_existing_non_md_target(
    dest_nfc: str,
    vault_root: Path,
    non_md_rel_paths: Set[str],
    non_md_basenames: Set[str],
) -> bool:
    """Return True if dest_nfc resolves to an existing non-.md file strictly inside vault_root."""
    posix_dest = dest_nfc.replace("\\", "/")
    while posix_dest.startswith("./"):
        posix_dest = posix_dest[2:]
    if not posix_dest:
        return False
    parts = Path(posix_dest).parts
    if (
        ".." in parts
        or posix_dest.startswith("/")
        or bool(Path(posix_dest).root)
        or Path(posix_dest).is_absolute()
        or bool(Path(posix_dest).drive)
        or bool(re.match(r"^[A-Za-z]:", posix_dest))
    ):
        return False
    folded = posix_dest.casefold()
    if folded in non_md_rel_paths:
        return True
    if "/" not in posix_dest and folded in non_md_basenames:
        return True
    root_resolved = vault_root.resolve()
    cand = root_resolved / posix_dest
    if _is_within_root(cand, root_resolved):
        try:
            if cand.is_file() and cand.suffix.lower() != ".md":
                return True
        except OSError:
            return False
    return False


def _match_explicit_router(
    router_arg: str,
    notes_by_nfc: Dict[str, str],
    fold_index: Dict[str, List[str]],
    stem_to_filename: Dict[str, str],
) -> Tuple[Optional[str], Optional[str]]:
    """Resolve an explicit --router argument against root notes."""
    cleaned = router_arg.strip()
    if not cleaned:
        return None, "Explicit --router value is empty."
    name_only = Path(cleaned).name
    cand_nfc = unicodedata.normalize("NFC", name_only)
    if cand_nfc.casefold().endswith(".md"):
        cand_stem = cand_nfc[:-3]
    else:
        cand_stem = cand_nfc

    if cand_stem in notes_by_nfc:
        return cand_stem, None
    matches = fold_index.get(cand_stem.casefold(), [])
    if len(matches) == 1:
        return matches[0], None
    if len(matches) > 1:
        cand_files = [stem_to_filename[m] for m in matches]
        return None, f"Explicit --router '{router_arg}' is case-ambiguous: {cand_files}"
    return None, f"Explicit --router '{router_arg}' not found among root vault notes."


def _parse_stage_pair(spec: str) -> Tuple[str, str]:
    """Split a drive-safe 'STAGED_PATH::REL_PATH' or 'STAGED_PATH:REL_PATH' specification."""
    if not isinstance(spec, str) or not spec.strip():
        raise ValueError("--stage-map received empty argument.")
    if "::" in spec:
        left, right = spec.split("::", 1)
    else:
        idx = -1
        for i, ch in enumerate(spec):
            if ch != ":":
                continue
            if i == 1 and spec[0].isalpha() and i + 1 < len(spec) and spec[i + 1] in ("/", "\\"):
                continue
            idx = i
            break
        if idx < 0:
            raise ValueError(f"--stage-map requires 'STAGED_PATH::REL_PATH' or 'STAGED_PATH:REL_PATH': {spec!r}")
        left, right = spec[:idx], spec[idx + 1:]
    left_s, right_s = left.strip(), right.strip()
    if not left_s or not right_s:
        raise ValueError(f"--stage-map has empty source or destination: {spec!r}")
    return left_s, right_s


def _parse_stage_map(
    raw_specs: Sequence[str], vault_root: Path
) -> Tuple[Dict[str, Path], Optional[str]]:
    """Parse repeatable --stage-map pairs (and @manifest.json) into {vault_rel_posix: staged_phys_path}."""
    expanded: List[str] = []
    for raw in raw_specs:
        if not isinstance(raw, str) or not raw.strip():
            return {}, "--stage-map received empty argument."
        s = raw.strip()
        if s.startswith("@"):
            m_str = s[1:].strip()
            if not m_str:
                return {}, "--stage-map @manifest path is empty."
            mp = Path(m_str)
            mp = mp.resolve() if mp.is_absolute() else (Path.cwd() / mp).resolve()
            if not mp.is_file():
                return {}, f"--stage-map manifest file missing: {mp}"
            try:
                data = json.loads(mp.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
                return {}, f"--stage-map invalid manifest JSON ({mp}): {exc}"
            entries = data.get("files") if isinstance(data, dict) else data
            if not isinstance(entries, list) or not entries:
                return {}, f"--stage-map manifest must be a non-empty JSON list or {{'files': [...]}}: {mp}"
            for item in entries:
                if isinstance(item, str) and item.strip():
                    expanded.append(item.strip())
                elif isinstance(item, dict):
                    st = item.get("staged") or item.get("staged_path") or item.get("src")
                    ds = item.get("dest") or item.get("installed_rel") or item.get("live_path") or item.get("dst")
                    if not isinstance(st, str) or not st.strip() or not isinstance(ds, str) or not ds.strip():
                        return {}, f"--stage-map manifest entry missing staged/dest keys: {item!r}"
                    expanded.append(f"{st.strip()}::{ds.strip()}")
                else:
                    return {}, f"--stage-map manifest entry unsupported type: {item!r}"
        else:
            expanded.append(s)

    root_res = vault_root.resolve()
    overlay: Dict[str, Path] = {}
    for spec in expanded:
        try:
            src_s, dst_s = _parse_stage_pair(spec)
        except ValueError as exc:
            return {}, str(exc)
        phys = Path(src_s)
        phys = phys.resolve() if phys.is_absolute() else (Path.cwd() / phys).resolve()
        if not phys.is_file():
            return {}, f"--stage-map staged source missing or not a file: {phys}"
        try:
            _ = phys.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            return {}, f"--stage-map staged source unreadable ({phys}): {exc}"
        dst_p = Path(dst_s)
        logical = Path(os.path.normpath(str(dst_p if dst_p.is_absolute() else (root_res / dst_p))))
        try:
            logical_res = logical.resolve()
            rel_p = logical_res.relative_to(root_res)
        except (OSError, ValueError):
            return {}, f"--stage-map destination escapes vault root: {dst_s!r}"
        if any(part.startswith(".") for part in rel_p.parts):
            return {}, f"--stage-map destination targets hidden directory: {dst_s!r}"
        rel_posix = rel_p.as_posix()
        if not rel_posix.casefold().endswith(".md"):
            return {}, f"--stage-map destination must be a .md note: {dst_s!r}"
        if rel_posix in overlay:
            return {}, f"--stage-map duplicate logical destination: {rel_posix!r}"
        overlay[rel_posix] = phys
    return overlay, None


def analyze_vault(
    vault_root: Path,
    *,
    router_override: Optional[str] = None,
    strict_2hop: bool = False,
    strict_flat: bool = False,
    strict_fm: bool = False,
    stage_map: Optional[Dict[str, Path]] = None,
) -> Dict[str, Any]:
    """Run full flat-root 2-hop graph verification on vault_root and return structured report."""
    root_resolved = vault_root.resolve()
    root_mds = _list_root_md_files(root_resolved)
    non_root_mds, non_md_rel_paths, non_md_basenames = _scan_subdirectories(root_resolved)

    staged_root_phys: Dict[str, Path] = {}
    if stage_map:
        existing_root_names = {p.name for p in root_mds}
        non_root_set = set(non_root_mds)
        for rel_posix, phys_p in sorted(stage_map.items()):
            rel_parts = Path(rel_posix).parts
            if len(rel_parts) == 1:
                staged_root_phys[rel_parts[0]] = phys_p
                if rel_parts[0] not in existing_root_names:
                    root_mds.append(root_resolved / rel_parts[0])
                    existing_root_names.add(rel_parts[0])
            else:
                if rel_posix not in non_root_set:
                    non_root_mds.append(rel_posix)
                    non_root_set.add(rel_posix)
        root_mds.sort(key=lambda p: (p.name.casefold(), p.name))
        non_root_mds.sort(key=lambda s: (s.casefold(), s))

    notes_by_nfc: Dict[str, str] = {}
    stem_to_filename: Dict[str, str] = {}
    nfc_buckets: Dict[str, List[str]] = collections.defaultdict(list)
    read_errors: List[str] = []

    for md_path in root_mds:
        stem_nfc = unicodedata.normalize("NFC", md_path.stem)
        nfc_buckets[stem_nfc].append(md_path.name)
        read_target = staged_root_phys.get(md_path.name, md_path)
        try:
            content = read_target.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            read_errors.append(f"Failed to read '{md_path.name}': {exc}")
            continue
        if stem_nfc not in notes_by_nfc:
            notes_by_nfc[stem_nfc] = content
            stem_to_filename[stem_nfc] = md_path.name

    fold_index: Dict[str, List[str]] = collections.defaultdict(list)
    for stem_nfc in sorted(notes_by_nfc.keys(), key=lambda s: (s.casefold(), s)):
        fold_index[stem_nfc.casefold()].append(stem_nfc)

    case_collisions: List[List[str]] = []
    for _, names in sorted(nfc_buckets.items(), key=lambda kv: kv[0].casefold()):
        if len(names) > 1:
            case_collisions.append(sorted(names))
    for _, stems in sorted(fold_index.items()):
        if len(stems) > 1:
            case_collisions.append([stem_to_filename[s] for s in stems])

    # Router discovery
    detected_routers = _find_router_files(root_mds)
    detected_router_names = [r.name for r in detected_routers]
    detected_router_stems = {unicodedata.normalize("NFC", r.stem) for r in detected_routers}

    selected_router: Optional[str] = None
    router_status = "NONE"
    router_error: Optional[str] = None

    if router_override is not None:
        matched_stem, err = _match_explicit_router(
            router_override, notes_by_nfc, fold_index, stem_to_filename
        )
        if err is not None:
            router_status = "INVALID"
            router_error = err
        else:
            selected_router = matched_stem
            router_status = "SELECTED"
    else:
        if len(detected_routers) == 0:
            router_status = "NONE"
        elif len(detected_routers) == 1:
            selected_router = unicodedata.normalize("NFC", detected_routers[0].stem)
            router_status = "OK"
        else:
            router_status = "AMBIGUOUS"

    # Frontmatter & Hub detection
    router_exclusions = {selected_router} if selected_router is not None else detected_router_stems
    missing_fm: List[str] = []
    hubs: List[str] = []
    for stem_nfc, content in sorted(notes_by_nfc.items(), key=lambda kv: (kv[0].casefold(), kv[0])):
        fm_valid, fm_lines = parse_frontmatter(content)
        if not fm_valid:
            missing_fm.append(stem_to_filename[stem_nfc])
        if stem_nfc not in router_exclusions and is_hub_note(stem_nfc, fm_valid, fm_lines):
            hubs.append(stem_nfc)

    # Directed & undirected adjacency construction
    out_adj: Dict[str, Set[str]] = {k: set() for k in notes_by_nfc}
    adj: Dict[str, Set[str]] = {k: set() for k in notes_by_nfc}
    broken: List[Dict[str, str]] = []
    ambiguous_links: List[Dict[str, Any]] = []

    for src, content in sorted(notes_by_nfc.items(), key=lambda kv: (kv[0].casefold(), kv[0])):
        for is_embed, raw_inner in extract_wikilinks(content):
            target_part = ALIAS_SPLIT_RE.split(raw_inner, maxsplit=1)[0]
            dest_raw = target_part.split("#", 1)[0].strip()
            dest_nfc = unicodedata.normalize("NFC", dest_raw)
            if not dest_nfc:
                continue

            has_md_ext = dest_nfc.casefold().endswith(".md")
            stem_cand = dest_nfc[:-3] if has_md_ext else dest_nfc
            if not stem_cand:
                continue

            if is_embed and not has_md_ext:
                suffix = Path(dest_nfc.casefold()).suffix
                if suffix in MEDIA_EXTS:
                    continue
                if _is_existing_non_md_target(
                    dest_nfc, root_resolved, non_md_rel_paths, non_md_basenames
                ):
                    continue

            resolved_dst: Optional[str] = None
            if stem_cand in notes_by_nfc:
                if len(nfc_buckets.get(stem_cand, [])) > 1:
                    ambiguous_links.append(
                        {
                            "source": stem_to_filename[src],
                            "target": dest_nfc,
                            "candidates": sorted(nfc_buckets[stem_cand]),
                        }
                    )
                    continue
                resolved_dst = stem_cand
            else:
                fold_matches = fold_index.get(stem_cand.casefold(), [])
                if len(fold_matches) == 1:
                    resolved_dst = fold_matches[0]
                elif len(fold_matches) > 1:
                    ambiguous_links.append(
                        {
                            "source": stem_to_filename[src],
                            "target": dest_nfc,
                            "candidates": [stem_to_filename[m] for m in fold_matches],
                        }
                    )
                    continue
                else:
                    broken.append({"source": stem_to_filename[src], "target": dest_nfc})
                    continue

            if resolved_dst != src:
                out_adj[src].add(resolved_dst)
                adj[src].add(resolved_dst)
                adj[resolved_dst].add(src)

    # Undirected metrics: ORPHANS and DUP_NEIGHBOR_GROUPS
    orphans = sorted(
        (stem_to_filename[k] for k, nb in adj.items() if not nb),
        key=lambda s: (s.casefold(), s),
    )
    sig_groups: Dict[frozenset, List[str]] = collections.defaultdict(list)
    for k, nb in adj.items():
        sig_groups[frozenset(nb)].append(k)

    dup_neighbor_groups: List[Dict[str, List[str]]] = []
    for sig, members in sig_groups.items():
        if len(members) >= 2:
            dup_neighbor_groups.append(
                {
                    "notes": sorted(
                        (stem_to_filename[m] for m in members),
                        key=lambda s: (s.casefold(), s),
                    ),
                    "neighbors": sorted(
                        (stem_to_filename[n] for n in sig),
                        key=lambda s: (s.casefold(), s),
                    ),
                }
            )
    dup_neighbor_groups.sort(key=lambda g: (g["notes"][0].casefold(), g["notes"]))

    # Directed 2-Hop BFS strictly from selected_router
    unreachable_2hop: Optional[List[str]] = None
    if selected_router is not None and selected_router in out_adj:
        dist: Dict[str, int] = {selected_router: 0}
        queue: collections.deque = collections.deque([selected_router])
        while queue:
            cur = queue.popleft()
            cur_d = dist[cur]
            if cur_d >= 2:
                continue
            for nxt in sorted(out_adj[cur], key=lambda s: (s.casefold(), s)):
                if nxt not in dist:
                    dist[nxt] = cur_d + 1
                    queue.append(nxt)
        unreachable_2hop = sorted(
            (stem_to_filename[k] for k in notes_by_nfc if k not in dist),
            key=lambda s: (s.casefold(), s),
        )

    # Hub atomic destination counts (excluding self, router(s), and other hubs)
    hub_set = set(hubs)
    excluded_for_hub = hub_set | detected_router_stems
    if selected_router is not None:
        excluded_for_hub.add(selected_router)

    hub_counts: Dict[str, int] = {}
    for hub in sorted(hubs, key=lambda s: (s.casefold(), s)):
        atomic_dests = {d for d in out_adj[hub] if d != hub and d not in excluded_for_hub}
        hub_counts[stem_to_filename[hub]] = len(atomic_dests)

    # Blocking vs Advisory classification
    blocking_reasons: List[str] = []
    advisories: List[str] = []

    if read_errors:
        blocking_reasons.append(f"READ_ERRORS={len(read_errors)}")
    if len(notes_by_nfc) == 0:
        blocking_reasons.append("NOTES=0")
    if broken:
        blocking_reasons.append(f"BROKEN={len(broken)}")
    if ambiguous_links:
        blocking_reasons.append(f"AMBIGUOUS_LINKS={len(ambiguous_links)}")
    if case_collisions:
        blocking_reasons.append(f"CASE_COLLISIONS={len(case_collisions)}")
    if orphans:
        blocking_reasons.append(f"ORPHANS={len(orphans)}")
    if dup_neighbor_groups:
        blocking_reasons.append(f"DUP_NEIGHBOR_GROUPS={len(dup_neighbor_groups)}")

    if router_status == "INVALID":
        blocking_reasons.append("ROUTER=INVALID")
    elif router_status in ("NONE", "AMBIGUOUS"):
        msg = f"ROUTER={router_status}"
        if strict_2hop:
            blocking_reasons.append(msg)
        else:
            advisories.append(msg)
    elif unreachable_2hop:
        msg = f"UNREACHABLE_2HOP={len(unreachable_2hop)}"
        if strict_2hop:
            blocking_reasons.append(msg)
        else:
            advisories.append(msg)

    if non_root_mds:
        msg = f"NON_ROOT_MDS={len(non_root_mds)}"
        if strict_flat:
            blocking_reasons.append(msg)
        else:
            advisories.append(msg)

    if missing_fm:
        msg = f"MISSING_FM={len(missing_fm)}"
        if strict_fm:
            blocking_reasons.append(msg)
        else:
            advisories.append(msg)

    exit_code = 1 if blocking_reasons else 0

    return {
        "status": "PASS" if exit_code == 0 else "FAIL",
        "exit_code": exit_code,
        "vault_root": root_resolved.as_posix(),
        "router_status": router_status,
        "router": stem_to_filename[selected_router] if selected_router is not None else None,
        "router_candidates": detected_router_names,
        "strict_flags": {
            "strict_2hop": strict_2hop,
            "strict_flat": strict_flat,
            "strict_fm": strict_fm,
        },
        "counts": {
            "notes": len(notes_by_nfc),
            "hubs": len(hubs),
            "broken": len(broken),
            "ambiguous_links": len(ambiguous_links),
            "case_collisions": len(case_collisions),
            "orphans": len(orphans),
            "dup_neighbor_groups": len(dup_neighbor_groups),
            "unreachable_2hop": len(unreachable_2hop) if unreachable_2hop is not None else None,
            "non_root_mds": len(non_root_mds),
            "missing_fm": len(missing_fm),
        },
        "hubs": [stem_to_filename[h] for h in sorted(hubs, key=lambda s: (s.casefold(), s))],
        "hub_counts": hub_counts,
        "broken": broken,
        "ambiguous_links": ambiguous_links,
        "case_collisions": case_collisions,
        "orphans": orphans,
        "dup_neighbor_groups": dup_neighbor_groups,
        "unreachable_2hop": unreachable_2hop,
        "non_root_mds": non_root_mds,
        "missing_fm": missing_fm,
        "blocking_reasons": blocking_reasons,
        "advisories": advisories,
        "errors": ([router_error] if router_error else []) + read_errors,
    }


def _render_text_report(report: Dict[str, Any], *, show_hub_counts: bool = False) -> str:
    """Format a deterministic human-readable verification report."""
    lines: List[str] = []
    vault_root = report.get("vault_root")
    if vault_root:
        lines.append(f"VAULT_ROOT: {vault_root}")

    counts = report["counts"]
    router_status = report["router_status"]
    router_val = report["router"] if router_status in ("OK", "SELECTED") and report["router"] else router_status
    u2_val = "N/A" if counts["unreachable_2hop"] is None else str(counts["unreachable_2hop"])

    summary = (
        f"NOTES={counts['notes']} | HUBS={counts['hubs']} | BROKEN={counts['broken']} | "
        f"AMBIGUOUS_LINKS={counts['ambiguous_links']} | ORPHANS={counts['orphans']} | "
        f"DUP_NEIGHBOR_GROUPS={counts['dup_neighbor_groups']} | UNREACHABLE_2HOP={u2_val} | "
        f"NON_ROOT_MDS={counts['non_root_mds']} | MISSING_FM={counts['missing_fm']} | "
        f"ROUTER={router_val}"
    )
    lines.append(summary)

    for err in report.get("errors", []):
        lines.append(f"  ✗ ERROR: {err}")

    if counts["notes"] == 0:
        lines.append("  ✗ EMPTY_VAULT: 0 root .md notes found.")

    if router_status == "NONE":
        mark = "✗" if report["strict_flags"]["strict_2hop"] else "!"
        lines.append(f"  {mark} ROUTER=NONE: no root Hop-0 index router (00 *Index*.md / 00_*.md) found.")
    elif router_status == "AMBIGUOUS":
        mark = "✗" if report["strict_flags"]["strict_2hop"] else "!"
        cands = ", ".join(report["router_candidates"])
        lines.append(
            f"  {mark} ROUTER=AMBIGUOUS: multiple Hop-0 routers found ({cands}); pass --router <filename>."
        )

    for grp in report.get("case_collisions", []):
        lines.append(f"  ✗ CASE_COLLISION: {', '.join(grp)}")

    for item in report.get("broken", []):
        lines.append(f"  ✗ BROKEN: {item['source']} → [[{item['target']}]]")

    for item in report.get("ambiguous_links", []):
        cands = ", ".join(item["candidates"])
        lines.append(f"  ✗ AMBIGUOUS_LINK: {item['source']} → [[{item['target']}]] (matches: {cands})")

    for orphan in report.get("orphans", []):
        lines.append(f"  ✗ ORPHAN: {orphan}")

    for grp in report.get("dup_neighbor_groups", []):
        notes_s = ", ".join(grp["notes"])
        nb_s = ", ".join(grp["neighbors"]) if grp["neighbors"] else "<empty>"
        lines.append(f"  ✗ DUP_NEIGHBOR_GROUP: [{notes_s}] share neighbors {{{nb_s}}}")

    if report.get("unreachable_2hop"):
        mark = "✗" if report["strict_flags"]["strict_2hop"] else "!"
        for note in report["unreachable_2hop"]:
            lines.append(f"  {mark} UNREACHABLE_2HOP: {note}")

    if report.get("non_root_mds"):
        mark = "✗" if report["strict_flags"]["strict_flat"] else "!"
        for rel in report["non_root_mds"]:
            lines.append(f"  {mark} NON_ROOT_MD: {rel}")

    if report.get("missing_fm"):
        mark = "✗" if report["strict_flags"]["strict_fm"] else "!"
        for note in report["missing_fm"]:
            lines.append(f"  {mark} MISSING_FM: {note}")

    if show_hub_counts:
        lines.append("HUB_COUNTS:")
        hub_counts = report.get("hub_counts", {})
        if not hub_counts:
            lines.append("  (none)")
        else:
            for hub_name, cnt in hub_counts.items():
                lines.append(f"  {hub_name}: {cnt}")

    if report["exit_code"] == 0:
        adv = report.get("advisories", [])
        adv_suffix = f" (advisories: {', '.join(adv)})" if adv else ""
        lines.append(f"✓ PASS{adv_suffix}")
    else:
        lines.append(f"✗ FAIL ({', '.join(report['blocking_reasons'])})")

    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    """Construct CLI argument parser."""
    parser = argparse.ArgumentParser(
        description="Verify Flat-Root 2-Hop Small-World GraphRAG integrity for an Obsidian vault."
    )
    parser.add_argument(
        "--vault",
        default=None,
        help="Path to the Obsidian vault root (omit to run the 2-Tier Dynamic Resolver).",
    )
    parser.add_argument(
        "--router",
        default=None,
        help="Explicit Hop-0 router filename override when multiple 00 *Index*.md routers exist.",
    )
    parser.add_argument(
        "--strict-2hop",
        action="store_true",
        default=False,
        help="Promote UNREACHABLE_2HOP and missing/ambiguous router to blocking (exit 1).",
    )
    parser.add_argument(
        "--strict-flat",
        action="store_true",
        default=False,
        help="Promote NON_ROOT_MDS to blocking (exit 1).",
    )
    parser.add_argument(
        "--strict-fm",
        action="store_true",
        default=False,
        help="Promote MISSING_FM to blocking (exit 1).",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        default=False,
        help="Enable --strict-2hop, --strict-flat, and --strict-fm together.",
    )
    parser.add_argument(
        "--hub-counts",
        action="store_true",
        default=False,
        help="Print deterministic per-Hub outgoing unique atomic destination count table.",
    )
    parser.add_argument(
        "--stage-map",
        action="append",
        default=[],
        help=(
            "Read-only virtual overlay 'STAGED_PATH::NOTE.md' (or ':', or '@manifest.json') "
            "to verify staged notes without copying the vault."
        ),
    )
    parser.add_argument(
        "--json",
        action="store_true",
        default=False,
        help="Emit structured machine-readable JSON report to stdout.",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entrypoint."""
    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if sys.stderr and hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    parser = build_parser()
    args = parser.parse_args(argv)

    strict_2hop = bool(args.strict or args.strict_2hop)
    strict_flat = bool(args.strict or args.strict_flat)
    strict_fm = bool(args.strict or args.strict_fm)

    vault_path, err = resolve_vault(args.vault)
    if err is not None or vault_path is None:
        fatal_report: Dict[str, Any] = {
            "status": "FAIL",
            "exit_code": 1,
            "vault_root": None,
            "router_status": "NONE",
            "router": None,
            "router_candidates": [],
            "strict_flags": {
                "strict_2hop": strict_2hop,
                "strict_flat": strict_flat,
                "strict_fm": strict_fm,
            },
            "counts": {
                "notes": 0,
                "hubs": 0,
                "broken": 0,
                "ambiguous_links": 0,
                "case_collisions": 0,
                "orphans": 0,
                "dup_neighbor_groups": 0,
                "unreachable_2hop": None,
                "non_root_mds": 0,
                "missing_fm": 0,
            },
            "hubs": [],
            "hub_counts": {},
            "broken": [],
            "ambiguous_links": [],
            "case_collisions": [],
            "orphans": [],
            "dup_neighbor_groups": [],
            "unreachable_2hop": None,
            "non_root_mds": [],
            "missing_fm": [],
            "blocking_reasons": ["VAULT_UNRESOLVED"],
            "advisories": [],
            "errors": [err or "Unable to resolve Obsidian vault."],
        }
        if args.json:
            print(json.dumps(fatal_report, ensure_ascii=False, indent=2))
        else:
            print(f"✗ FAIL: {err or 'Unable to resolve Obsidian vault.'}")
        return 1

    stage_overlay, sm_err = _parse_stage_map(list(args.stage_map or []), vault_path)
    if sm_err is not None:
        sm_report: Dict[str, Any] = {
            "status": "FAIL",
            "exit_code": 1,
            "vault_root": vault_path.resolve().as_posix(),
            "router_status": "NONE",
            "router": None,
            "router_candidates": [],
            "strict_flags": {
                "strict_2hop": strict_2hop,
                "strict_flat": strict_flat,
                "strict_fm": strict_fm,
            },
            "counts": {
                "notes": 0,
                "hubs": 0,
                "broken": 0,
                "ambiguous_links": 0,
                "case_collisions": 0,
                "orphans": 0,
                "dup_neighbor_groups": 0,
                "unreachable_2hop": None,
                "non_root_mds": 0,
                "missing_fm": 0,
            },
            "hubs": [],
            "hub_counts": {},
            "broken": [],
            "ambiguous_links": [],
            "case_collisions": [],
            "orphans": [],
            "dup_neighbor_groups": [],
            "unreachable_2hop": None,
            "non_root_mds": [],
            "missing_fm": [],
            "blocking_reasons": ["STAGE_MAP_INVALID"],
            "advisories": [],
            "errors": [sm_err],
        }
        if args.json:
            print(json.dumps(sm_report, ensure_ascii=False, indent=2))
        else:
            print(f"✗ FAIL: {sm_err}")
        return 1

    report = analyze_vault(
        vault_path,
        router_override=args.router,
        strict_2hop=strict_2hop,
        strict_flat=strict_flat,
        strict_fm=strict_fm,
        stage_map=stage_overlay,
    )

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(_render_text_report(report, show_hub_counts=bool(args.hub_counts)))

    return int(report["exit_code"])


if __name__ == "__main__":
    sys.exit(main())
