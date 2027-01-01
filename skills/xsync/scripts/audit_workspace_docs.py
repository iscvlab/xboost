#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Universal Workspace Documentation & Cross-File Consistency Auditor (/xsync).
Repository-agnostic, strictly read-only deterministic verifier for Markdown (.md) and HTML (.html):
  1. Balanced Relative Markdown Link, Anchor & Pre-Exclusion Forbidden-Link Verification
  2. Hybrid Unicode + KaTeX Typography Policy (non-destructive math masking, exact line:col)
  3. Unicode/Thai-Safe Zero-Stale Deprecated Value Sweep (--deprecated / -regex / -file)
  4. Policy Gates: File-Scoped --must-keep, Primary Instruction Byte Budgets, Local Path Detection
  5. Virtual Installation Overlay (--stage-map) & Drive-Safe Raw SHA-256 Mirror Parity (--federated)
  6. Opt-In Delegation to Repo-Local Auditor (--run-repo-audit, workspace-contained)
"""

import argparse
import bisect
import fnmatch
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
HISTORICAL_EXACT_NAMES = {"changelog.md", "history.md", "changes.md", "releases.md"}
INSTRUCTION_FILE_NAMES = {"AGENTS.md", "CLAUDE.md", "GEMINI.md"}
INSTR_ADV_BYTES = 16384
INSTR_BLK_BYTES = 24000
INCLUDE_MAX_DEPTH = 8
INCLUDE_MAX_WORK_BYTES = 200000

LATEX_CMD_RE = re.compile(r"\\(?:rightarrow|leftarrow|leftrightarrow|times|approx|pm|leq|geq)\b")
DISPLAY_DOLLAR_RE = re.compile(r"(?<!\\)\$\$[\s\S]*?(?<!\\)\$\$")
DECIMAL_LED_INLINE_MATH_RE = re.compile(
    r"(?<![\\`\w\$])\$(?=\d[\d,.]*(?:\s*\\[A-Za-z]+|\s*[=<>^_]))([^$\n`|]{1,120}?)(?<!\s|\\)\$(?![\w`\$])"
)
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
MD_HEADING_RE = re.compile(r"^ {0,3}(?:>[ \t]?)*#{1,6}[ \t]+(.+?)(?:[ \t]+#+)?[ \t]*$")
ATX_LEVEL_RE = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+?)(?:[ \t]+#+)?[ \t]*$")
SETEXT_RE = re.compile(r"^ {0,3}((?:>[ \t]?)*)(?:=+|-+)[ \t]*$")
BQ_PREFIX_RE = re.compile(r"^ {0,3}((?:>[ \t]?)*)(.*)$")
NON_SETEXT_PREV_RE = re.compile(r"^(?:[-*+][ \t]|\d+[.)][ \t]|\||<!--|<|#{1,6}[ \t])")
HTML_ANCHOR_RE = re.compile(
    r"<[a-zA-Z][\w:-]*\s[^>]*?\bid\s*=\s*[\"']([^\"']+)[\"']"
    r"|<a\s[^>]*?\bname\s*=\s*[\"']([^\"']+)[\"']",
    re.IGNORECASE,
)
LINE_ANCHOR_RE = re.compile(r"^L\d+(?:-L?\d+)?$")
FENCE_LINE_RE = re.compile(r"^ {0,3}((?:>[ \t]?)*)(`{3,}|~{3,})(.*)$")
REF_DEF_HEAD_RE = re.compile(
    r"^(\ufeff? {0,3}(?:>[ \t]?)*(?:(?:[-*+]|\d{1,9}[.)])[ \t]+)?)\[(?!\^)([^\]\n]+)\]:[ \t]*"
)
BLOCK_COMMENT_PREFIX_RE = re.compile(r"^(?: {0,3}>(?:[ \t]? {0,3}>)*[ \t]?)? {0,3}$")
ATX_ANY_RE = re.compile(r"^ {0,3}#{1,6}(?:[ \t]|$)")
THEMATIC_OR_SETEXT_RE = re.compile(
    r"^ {0,3}(?:(?:-[ \t]*){3,}|(?:\*[ \t]*){3,}|(?:_[ \t]*){3,}|=+[ \t]*)$"
)
URI_AUTOLINK_RE = re.compile(r"<((?:https?|file|obsidian|mailto|ftp|ssh|smb):[^\s<>]+)>", re.IGNORECASE)
HTML_HREF_SRC_RE = re.compile(
    r"\b(?:href|src)\s*=\s*(?:\"([^\"]+)\"|'([^']+)'|([^\s\"'=<>`]+))",
    re.IGNORECASE,
)
AT_INCLUDE_RE = re.compile(r"@\[([^\]]*)\]\(([^)\n]+)\)")
ARCHIVE_TAG_RE = re.compile(r"\[(?:ARCHIVE(?:\s*[—\-–:]\s*SUPERSEDED)?|SUPERSEDED)\]", re.IGNORECASE)
SANITIZED_MARKER_RE = re.compile(
    r"^[ \t]*<!--\s*xsync:sanitized-edition\b[^>]*\breason\s*=\s*(?:\"([^\"]+)\"|'([^']+)')[^>]*-->[ \t]*$",
    re.IGNORECASE | re.MULTILINE,
)
CSV_DEP_SPLIT_RE = re.compile(r"(?<!\d),|,(?!\d{3}(?!\d))")
DRIVE_REL_WIN_RE = re.compile(r"^[A-Za-z]:(?![/\\])")
MD_ESCAPE_RE = re.compile(r"\\([!\"#$%&'()*+,\-./:;<=>?@\[\\\]^_`{|}~])")
AUDIT_IGNORE_PAT_RE = re.compile(r"#\s*audit:ignore-pattern\b", re.IGNORECASE)

# Combining-mark-safe Unicode token class (rejects regex metacharacters like [^/\s]+)
_UTOK = r"(?:%[0-9A-Fa-f]{2}|[^\s/\\<>\[\](){}*?^$|\"'`:;,=+%@])+"
_WIN_PATH_RE = re.compile(
    rf"(?i)((?:\b[a-z](?::|%3a)(?P<usep>[/\\]{{1,4}}))users(?P=usep)(?!<)"
    rf"(?P<user>{_UTOK}(?:[ ]{_UTOK}){{0,2}}(?=(?P=usep))|{_UTOK}))"
)
_WSL_PATH_RE = re.compile(
    rf"(?i)((?:/mnt/[a-z]/)users/(?!<)"
    rf"(?P<user>{_UTOK}(?:[ ]{_UTOK}){{0,2}}(?=/)|{_UTOK}))"
)
_MAC_PATH_RE = re.compile(
    rf"(?:^|file://|[\s\"'`=:(,\[{{])(?<![a-zA-Z]:)(?<!%3[aA])"
    rf"(/Users/(?!<)(?P<user>{_UTOK}(?:[ ]{_UTOK}){{0,2}}(?=/)|{_UTOK}))"
)
_LINUX_PATH_RE = re.compile(
    rf"(?:^|file://|[\s\"'`=:(,\[{{])"
    rf"(/home/(?!<)(?P<user>{_UTOK}(?:[ ]{_UTOK}){{0,2}}(?=/)|{_UTOK}))"
)
LOCAL_PATH_PATTERNS = [
    ("Windows Absolute User Path", _WIN_PATH_RE),
    ("WSL Absolute User Path", _WSL_PATH_RE),
    ("macOS Absolute User Path", _MAC_PATH_RE),
    ("Linux Absolute Home Path", _LINUX_PATH_RE),
]
EXACT_USER_ALLOWLIST = {
    "default",
    "default user",
    "public",
    "shared",
    "runner",
    "runneradmin",
    "username",
    "your_username",
    "yourname",
}
HTTP_URL_SPAN_RE = re.compile(r"https?://[^\s\"'<>`)\]}]+", re.IGNORECASE)

LEGACY_GHOST_SKILLS = {
    "xpublish-audit", "xpublish-qgis", "boostx", "briefx", "contextx",
    "create-skillx", "deep-researchx", "kickoffx", "layax", "learnx",
    "mousex", "obsidianx", "ocrx", "planx", "publishx-audit",
    "publishx-qgis", "researchx", "syncx", "ultrax", "unlimited-ocr",
    "xlaya",
}
MIRROR_PRIORITY = {"auto_doc": 1, "skill": 2, "explicit": 3}


def _norm_key(path: Path) -> str:
    return os.path.normcase(os.path.abspath(str(path)))


def _mask_keep_newlines(seg: str) -> str:
    return re.sub(r"[^\n]", " ", seg)


def _compute_line_starts(text: str) -> list:
    starts = [0]
    for m in re.finditer("\n", text):
        starts.append(m.end())
    return starts


def _pos_to_line_col(line_starts: list, pos: int) -> tuple:
    idx = bisect.bisect_right(line_starts, pos) - 1
    if idx < 0:
        idx = 0
    return idx + 1, (pos - line_starts[idx]) + 1


def _spans_overlap(a_start: int, a_end: int, spans: list) -> bool:
    """Return True if half-open interval [a_start, a_end) overlaps any span in spans."""
    return any(fs < a_end and a_start < fe for fs, fe in spans)


def _line_snippet(
    scan_text: str,
    line_starts: list,
    line_no: int,
    max_len: int = 100,
    forbid_res: list = None,
    redaction_tokens: set = None,
    forbidden_spans: list = None,
) -> str:
    idx = line_no - 1
    if idx < 0 or idx >= len(line_starts):
        return ""
    start = line_starts[idx]
    end = line_starts[idx + 1] - 1 if idx + 1 < len(line_starts) else len(scan_text)
    if forbidden_spans:
        clipped = sorted(
            (max(start, fs), min(end, fe))
            for fs, fe in forbidden_spans
            if fs < end and start < fe
        )
        if clipped:
            merged = [clipped[0]]
            for cs, ce in clipped[1:]:
                if cs <= merged[-1][1]:
                    merged[-1] = (merged[-1][0], max(merged[-1][1], ce))
                else:
                    merged.append((cs, ce))
            parts = []
            cur = start
            for ms, me in merged:
                parts.append(scan_text[cur:ms])
                parts.append("<REDACTED>")
                cur = me
            parts.append(scan_text[cur:end])
            snip = "".join(parts).strip()
        else:
            snip = scan_text[start:end].strip()
    else:
        snip = scan_text[start:end].strip()
    if forbid_res or redaction_tokens:
        snip = _redact_diagnostic(snip, forbid_res or [], redaction_tokens or set())
    if len(snip) > max_len:
        return snip[:max_len - 3] + "..."
    return snip


def parse_pair_spec(raw: str, flag_name: str) -> tuple:
    """Drive-safe pair parser for --mirror and --stage-map (supports '::' or non-drive ':')."""
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError(f"{flag_name} requires a non-empty 'SRC:DST' or 'SRC::DST' pair")
    text = raw.strip()
    if "::" in text:
        if text.count("::") != 1:
            raise ValueError(f"{flag_name} has ambiguous '::' separators: {raw!r}")
        lhs, rhs = text.split("::", 1)
    else:
        if DRIVE_REL_WIN_RE.match(text):
            raise ValueError(f"{flag_name} rejects ambiguous drive-relative Windows path: {raw!r}")
        splits = []
        n = len(text)
        for i, ch in enumerate(text):
            if ch != ":":
                continue
            is_lhs_drive = i == 1 and text[0].isalpha() and i + 1 < n and text[i + 1] in ("/", "\\")
            is_rhs_drive = (
                i >= 3
                and text[i - 2] == ":"
                and text[i - 1].isalpha()
                and i + 1 < n
                and text[i + 1] in ("/", "\\")
            )
            if not is_lhs_drive and not is_rhs_drive:
                splits.append(i)
        if len(splits) != 1:
            raise ValueError(f"{flag_name} must contain exactly one separator ':' or '::': {raw!r}")
        lhs, rhs = text[:splits[0]], text[splits[0] + 1:]
    lhs, rhs = lhs.strip(), rhs.strip()
    if not lhs or not rhs:
        raise ValueError(f"{flag_name} has empty source or destination: {raw!r}")
    if DRIVE_REL_WIN_RE.match(lhs) or DRIVE_REL_WIN_RE.match(rhs):
        raise ValueError(f"{flag_name} rejects ambiguous drive-relative Windows path: {raw!r}")
    return lhs, rhs


def _split_lf_keepends(text: str) -> list:
    """Split LF-normalized text strictly on '\\n' (never on \\x0c/\\u2028/\\u2029), keeping '\\n'."""
    if not text:
        return []
    return re.findall(r"[^\n]*\n|[^\n]+", text)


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


def _has_closing_comment_ahead(lines: list, start_l: int, base_bq: int) -> bool:
    """Return True if '-->' exists within the SAME paragraph (stop at blank line, BQ change, fence, ATX heading)."""
    for nxt in lines[start_l + 1:]:
        st = nxt.rstrip("\r\n")
        m_bq = BQ_PREFIX_RE.match(st)
        cur_bq = m_bq.group(1).count(">") if m_bq else 0
        if cur_bq != base_bq:
            return False
        after_bq = m_bq.group(2) if m_bq else st
        if not after_bq.strip():
            return False
        mf = FENCE_LINE_RE.match(st)
        if mf:
            tok, info = mf.group(2), mf.group(3)
            if not (tok[0] == "`" and "`" in info):
                return False
        if ATX_ANY_RE.match(after_bq):
            return False
        if _line_has_unmasked_comment_close(after_bq):
            return True
    return False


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
    """If line[start:] begins an inline Markdown link/image [...](...) on this line, return end idx else -1."""
    n = len(line)
    is_img = line[start] == "!" and start + 1 < n and line[start + 1] == "["
    if not (is_img or line[start] == "["):
        return -1
    br_start = start + 1 if is_img else start
    close_br = _find_matching_bracket(line, br_start)
    if close_br != -1 and close_br + 1 < n and line[close_br + 1] == "(":
        dest, after_end, _ang = _parse_paren_dest(line, close_br + 1)
        if dest is not None:
            return after_end
    return -1


def _find_md_inline_link_end(lines: list, start_l: int, start_c: int, line_bq: int):
    """Find end (end_l, end_c) of a single- or multi-line inline Markdown link [...](...) in the same paragraph."""
    same = _skip_md_inline_link_on_line(lines[start_l], start_c)
    if same != -1:
        return start_l, same
    line0 = lines[start_l]
    is_img = line0[start_c] == "!" and start_c + 1 < len(line0) and line0[start_c + 1] == "["
    if not (is_img or line0[start_c] == "["):
        return None
    chunk_lines = [line0]
    for l_idx in range(start_l + 1, min(len(lines), start_l + 12)):
        ln = lines[l_idx]
        st = ln.rstrip("\r\n")
        m_bq = BQ_PREFIX_RE.match(st)
        cur_bq = m_bq.group(1).count(">") if m_bq else 0
        if cur_bq != line_bq:
            break
        after_bq = m_bq.group(2) if m_bq else st
        if not after_bq.strip():
            break
        mf = FENCE_LINE_RE.match(st)
        if mf:
            tok, info = mf.group(2), mf.group(3)
            if not (tok[0] == "`" and "`" in info):
                break
        if ATX_ANY_RE.match(after_bq) or THEMATIC_OR_SETEXT_RE.match(after_bq):
            break
        chunk_lines.append(ln)
    if len(chunk_lines) <= 1:
        return None
    chunk = "".join(chunk_lines)
    br_start = start_c + 1 if is_img else start_c
    close_br = _find_matching_bracket(chunk, br_start)
    if close_br == -1 or close_br + 1 >= len(chunk) or chunk[close_br + 1] != "(":
        return None
    dest, after_end, _ang = _parse_paren_dest(chunk, close_br + 1)
    if dest is None:
        return None
    rem = after_end
    for off, cln in enumerate(chunk_lines):
        if rem <= len(cln):
            return start_l + off, rem
        rem -= len(cln)
    return start_l + len(chunk_lines) - 1, len(chunk_lines[-1])


def _match_validated_ref_def_lines(lines: list, start_l: int) -> int:
    """Return number of lines (>=1) if lines[start_l:] starts a VALID CommonMark §4.7 ref-def, else 0."""
    if not REF_DEF_HEAD_RE.match(lines[start_l].rstrip("\r\n")):
        return 0
    chunk_lines = [lines[start_l]]
    for l_idx in range(start_l + 1, min(len(lines), start_l + 10)):
        ln = lines[l_idx]
        if not ln.strip():
            break
        chunk_lines.append(ln)
    chunk = "".join(chunk_lines)
    defs = _scan_ref_defs(chunk, [], [])
    if not defs or defs[0]["pos"] != 0:
        return 0
    end_off = defs[0]["end"]
    return min(len(chunk_lines), chunk[:end_off].count("\n") + 1)


def _find_inline_code_end(lines: list, start_l: int, start_c: int, ticks: int, line_bq: int):
    """Find matching closing backtick run of exact length `ticks` within the same paragraph (multi-line safe)."""
    delim = "`" * ticks
    for l_idx in range(start_l, len(lines)):
        ln = lines[l_idx]
        if l_idx > start_l:
            st = ln.rstrip("\r\n")
            m_bq = BQ_PREFIX_RE.match(st)
            cur_bq = m_bq.group(1).count(">") if m_bq else 0
            if cur_bq != line_bq:
                return None
            after_bq = m_bq.group(2) if m_bq else st
            if not after_bq.strip():
                return None
            mf = FENCE_LINE_RE.match(st)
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


def _mask_comments_and_fences(scan_text: str) -> tuple:
    """Integrated HTML-comment + CommonMark fence + blockquote-termination + multiline inline-code masker.

    Returns (fenced_masked, comments_and_fences_masked), both exact same length & newlines as scan_text.
    """
    lines = _split_lf_keepends(scan_text)
    fenced_out = []
    both_out = []
    fence_char = ""
    fence_len = 0
    fence_bq = 0
    in_comment = False
    comment_bq = 0
    code_end = None  # (end_line_idx, end_col_idx) when inside a multi-line inline code or link span
    skip_ref_until = 0

    for l_idx, line in enumerate(lines):
        if l_idx < skip_ref_until:
            fenced_out.append(line)
            both_out.append(line)
            continue
        if code_end is not None:
            end_l, end_c = code_end
            if l_idx < end_l:
                fenced_out.append(line)
                both_out.append(line)
                continue
            code_end = None
            c_parts = [line[:end_c]]
            i = end_c
            n = len(line)
            m_bq_l = BQ_PREFIX_RE.match(line.rstrip("\r\n"))
            line_bq = m_bq_l.group(1).count(">") if m_bq_l else 0
            while i < n:
                if in_comment:
                    end = line.find("-->", i)
                    if end == -1:
                        c_parts.append(_mask_keep_newlines(line[i:]))
                        i = n
                    else:
                        c_parts.append(_mask_keep_newlines(line[i:end + 3]))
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
                            c_parts.append(_mask_keep_newlines(line[i:c_end]))
                            i = c_end
                        elif _has_closing_comment_ahead(lines, l_idx, line_bq):
                            c_parts.append(_mask_keep_newlines(line[i:]))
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
                        lnk_pos = _find_md_inline_link_end(lines, l_idx, i, line_bq)
                        if lnk_pos is not None:
                            if lnk_pos[0] == l_idx:
                                c_parts.append(line[i:lnk_pos[1]])
                                i = lnk_pos[1]
                            else:
                                code_end = lnk_pos
                                c_parts.append(line[i:])
                                i = n
                            continue
                    c_parts.append(ch)
                    i += 1
            fenced_out.append(line)
            both_out.append("".join(c_parts))
            continue

        stripped = line.rstrip("\r\n")
        m_bq_cur = BQ_PREFIX_RE.match(stripped)
        line_bq = m_bq_cur.group(1).count(">") if m_bq_cur else 0

        if in_comment and comment_bq > 0 and line_bq < comment_bq:
            in_comment = False
            comment_bq = 0

        if fence_char:
            if fence_bq > 0 and line_bq < fence_bq:
                # Blockquote ended: terminate quoted fence before processing this line
                fence_char = ""
                fence_len = 0
                fence_bq = 0
            else:
                mf = FENCE_LINE_RE.match(stripped)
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
                masked_l = _mask_keep_newlines(line)
                fenced_out.append(masked_l)
                both_out.append(masked_l)
                continue

        # Not inside a fence: if not inside a comment, check CommonMark fence opener FIRST (CODEX-01/06)
        started_in_comment = in_comment
        if not started_in_comment:
            mf = FENCE_LINE_RE.match(stripped)
            if mf:
                bq_str, tok, info = mf.group(1), mf.group(2), mf.group(3)
                if not (tok[0] == "`" and "`" in info):
                    fence_char = tok[0]
                    fence_len = len(tok)
                    fence_bq = bq_str.count(">")
                    masked_l = _mask_keep_newlines(line)
                    fenced_out.append(masked_l)
                    both_out.append(masked_l)
                    continue

        # Preserve ONLY validated CommonMark §4.7 ref-defs outside comments/fences (never [NOTE]: prose!)
        if not started_in_comment:
            ref_n = _match_validated_ref_def_lines(lines, l_idx)
            if ref_n > 0:
                skip_ref_until = l_idx + ref_n
                fenced_out.append(line)
                both_out.append(line)
                continue

        # Not a fence opener: track HTML comments while respecting escapes, tags, links, and inline code spans
        c_parts = []
        i = 0
        n = len(line)
        while i < n:
            if in_comment:
                end = line.find("-->", i)
                if end == -1:
                    c_parts.append(_mask_keep_newlines(line[i:]))
                    i = n
                else:
                    c_parts.append(_mask_keep_newlines(line[i:end + 3]))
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
                        c_parts.append(_mask_keep_newlines(line[i:c_end]))
                        i = c_end
                    else:
                        is_block_start = bool(BLOCK_COMMENT_PREFIX_RE.match(line[:i]))
                        if is_block_start or _has_closing_comment_ahead(lines, l_idx, line_bq):
                            c_parts.append(_mask_keep_newlines(line[i:]))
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
                    lnk_pos = _find_md_inline_link_end(lines, l_idx, i, line_bq)
                    if lnk_pos is not None:
                        if lnk_pos[0] == l_idx:
                            c_parts.append(line[i:lnk_pos[1]])
                            i = lnk_pos[1]
                        else:
                            code_end = lnk_pos
                            c_parts.append(line[i:])
                            i = n
                        continue
                c_parts.append(ch)
                i += 1
        c_line = "".join(c_parts)

        fenced_out.append(line)
        both_out.append(c_line)

    return "".join(fenced_out), "".join(both_out)


def _mask_fenced_blocks(scan_text: str) -> str:
    """CommonMark line-state fenced code masker (comment-aware, BQ-aware, EOF unclosed)."""
    return _mask_comments_and_fences(scan_text)[0]


def _mask_html_comments(text: str) -> str:
    """Mask HTML5 comments (tag/quote-aware so <!-- inside quoted attribute values is preserved)."""
    out = []
    i = 0
    n = len(text)
    while i < n:
        if text[i] == "<":
            if text.startswith("<!--", i):
                c_end = _find_html_comment_end(text, i)
                if c_end == -1:
                    out.append(_mask_keep_newlines(text[i:]))
                    break
                out.append(_mask_keep_newlines(text[i:c_end]))
                i = c_end
                continue
            if i + 1 < n and text[i + 1].isalpha():
                k = i + 2
                q = ""
                closed_tag = False
                while k < n:
                    ck = text[k]
                    if q:
                        if ck == q:
                            q = ""
                    else:
                        if ck in ("\"", "'"):
                            q = ck
                        elif ck == ">":
                            out.append(text[i:k + 1])
                            i = k + 1
                            closed_tag = True
                            break
                    k += 1
                if closed_tag:
                    continue
        out.append(text[i])
        i += 1
    return "".join(out)


def _mask_nested_details(text: str) -> str:
    """Mask arbitrarily nested <details>...</details> blocks with newline-preserving spaces."""
    tag_re = re.compile(r"<(/?)details\b[^>]*>", re.IGNORECASE)
    out = []
    depth = 0
    last = 0
    block_start = 0
    for m in tag_re.finditer(text):
        is_close = bool(m.group(1))
        if not is_close:
            if depth == 0:
                out.append(text[last:m.start()])
                block_start = m.start()
            depth += 1
        else:
            if depth > 0:
                depth -= 1
                if depth == 0:
                    out.append(_mask_keep_newlines(text[block_start:m.end()]))
                    last = m.end()
    if depth > 0:
        out.append(_mask_keep_newlines(text[block_start:]))
    else:
        out.append(text[last:])
    return "".join(out)


def _skip_inline_code(text: str, idx: int) -> int:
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

    # Restrict closing-backtick search strictly to the current paragraph (stop at blank/masked-fence/BQ/fence)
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
        after_bq = m_bq.group(2) if m_bq else nxt_line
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


def _mask_inline_code_spans(text: str) -> str:
    """Mask CommonMark paragraph-bounded n-backtick inline code spans preserving newlines & escaped backticks."""
    out = []
    i = 0
    n = len(text)
    while i < n:
        if text[i] == "\\" and i + 1 < n:
            out.append(text[i:i + 2])
            i += 2
            continue
        if text[i] == "`":
            j = i
            while j < n and text[j] == "`":
                j += 1
            end_ic = _skip_inline_code(text, i)
            if end_ic > j:
                out.append(_mask_keep_newlines(text[i:end_ic]))
                i = end_ic
                continue
            out.append(text[i:j])
            i = j
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def _mask_html_doc(scan_text: str) -> tuple:
    """Single-pass, left-to-right quote-aware HTML scanner returning (active_inline, link_view).

    Processes <!--...-->, <script ...>...</script>, and <style ...>...</style> strictly in document order:
    - Preserves opening <script>/<style> tags (quote-aware on '>' inside attributes) in both views.
    - Masks <script>/<style> bodies in BOTH active_inline and link_view.
    - Masks real HTML comments in link_view while preserving '<!--' inside quoted HTML attribute values.
    """
    act_parts = []
    lnk_parts = []
    i = 0
    n = len(scan_text)
    end_script_re = re.compile(r"</script\s*>", re.IGNORECASE)
    end_style_re = re.compile(r"</style\s*>", re.IGNORECASE)

    while i < n:
        if scan_text[i] == "<":
            if scan_text.startswith("<!--", i):
                c_end = _find_html_comment_end(scan_text, i)
                seg = scan_text[i:] if c_end == -1 else scan_text[i:c_end]
                act_parts.append(seg)
                lnk_parts.append(_mask_keep_newlines(seg))
                i = n if c_end == -1 else c_end
                continue
            if i + 1 < n and scan_text[i + 1].isalpha():
                j = i + 2
                while j < n and (scan_text[j].isalnum() or scan_text[j] in ":-"):
                    j += 1
                tag_name = scan_text[i + 1:j].lower()
                if j < n and scan_text[j] in " \t\n\r/>":
                    k = j
                    q = ""
                    tag_close = -1
                    while k < n:
                        ck = scan_text[k]
                        if q:
                            if ck == q:
                                q = ""
                        else:
                            if ck in ("\"", "'"):
                                q = ck
                            elif ck == ">":
                                tag_close = k
                                break
                        k += 1
                    if tag_close != -1:
                        open_tag = scan_text[i:tag_close + 1]
                        act_parts.append(open_tag)
                        lnk_parts.append(open_tag)
                        i = tag_close + 1
                        if tag_name in ("script", "style") and not open_tag.rstrip().endswith("/>"):
                            end_re = end_script_re if tag_name == "script" else end_style_re
                            m_end = end_re.search(scan_text, i)
                            if m_end:
                                body_masked = _mask_keep_newlines(scan_text[i:m_end.start()])
                                close_tag = scan_text[m_end.start():m_end.end()]
                                act_parts.append(body_masked)
                                act_parts.append(close_tag)
                                lnk_parts.append(body_masked)
                                lnk_parts.append(close_tag)
                                i = m_end.end()
                            else:
                                body_masked = _mask_keep_newlines(scan_text[i:])
                                act_parts.append(body_masked)
                                lnk_parts.append(body_masked)
                                i = n
                        continue
        act_parts.append(scan_text[i])
        lnk_parts.append(scan_text[i])
        i += 1
    return "".join(act_parts), "".join(lnk_parts)


def build_scan_views(raw_text: str, suffix: str) -> dict:
    """Build 3 newline-preserving scan views (raw, active_inline, prose) plus link_view."""
    scan_text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    line_starts = _compute_line_starts(scan_text)
    if suffix == ".md":
        active_inline, link_view = _mask_comments_and_fences(scan_text)
        prose = _mask_nested_details(_mask_inline_code_spans(link_view))
    elif suffix == ".html":
        active_inline, link_view = _mask_html_doc(scan_text)
        prose = re.sub(
            r"<pre\b[^>]*>[\s\S]*?</pre>",
            lambda m: _mask_keep_newlines(m.group(0)),
            link_view,
            flags=re.IGNORECASE,
        )
        prose = re.sub(
            r"<code\b[^>]*>[\s\S]*?</code>",
            lambda m: _mask_keep_newlines(m.group(0)),
            prose,
            flags=re.IGNORECASE,
        )
    else:
        active_inline = scan_text
        link_view = scan_text
        prose = scan_text
    return {
        "raw": scan_text,
        "active_inline": active_inline,
        "link_view": link_view,
        "prose": prose,
        "line_starts": line_starts,
    }


def strip_code_regions(text: str, suffix: str) -> str:
    """Backwards-compatible prose view helper preserving newlines."""
    return build_scan_views(text, suffix)["prose"]


def _parse_paren_dest(text: str, open_paren: int) -> tuple:
    """Parse Markdown (...) link destination supporting <...>, balanced parens, escapes, titles (no blank lines).

    Returns (raw_dest_or_None, after_end, is_angle_bracketed).
    """
    n = len(text)
    i = open_paren + 1
    ws_start = i
    while i < n and text[i] in " \t\n":
        i += 1
    if i >= n or re.search(r"\n[ \t]*\n", text[ws_start:i]):
        return None, open_paren, False
    dest_start = i
    is_angle = False
    if text[i] == "<":
        is_angle = True
        i += 1
        d_start = i
        while i < n:
            if text[i] == "\\" and i + 1 < n:
                i += 2
                continue
            if text[i] == "\n":
                return None, open_paren, False
            if text[i] == ">":
                raw_dest = text[d_start:i]
                i += 1
                break
            i += 1
        else:
            return None, open_paren, False
    else:
        depth = 0
        while i < n:
            ch = text[i]
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch in " \t\n":
                break
            if ch == "(":
                depth += 1
            elif ch == ")":
                if depth == 0:
                    break
                depth -= 1
            i += 1
        raw_dest = text[dest_start:i]

    # Skip optional whitespace and title ("...", '...', (...)) until closing ')' — abort on blank lines (§6.3)
    ws_mid = i
    while i < n and text[i] in " \t\n":
        i += 1
    if re.search(r"\n[ \t]*\n", text[ws_mid:i]):
        return None, open_paren, False
    if i < n and text[i] in ("\"", "'", "("):
        q = ")" if text[i] == "(" else text[i]
        i += 1
        t_start = i
        closed_title = False
        while i < n:
            if text[i] == "\\" and i + 1 < n:
                i += 2
                continue
            if text[i] == q:
                if re.search(r"\n[ \t]*\n", text[t_start:i]):
                    return None, open_paren, False
                i += 1
                closed_title = True
                break
            i += 1
        if not closed_title:
            return None, open_paren, False
        ws_end = i
        while i < n and text[i] in " \t\n":
            i += 1
        if re.search(r"\n[ \t]*\n", text[ws_end:i]):
            return None, open_paren, False
    if i < n and text[i] == ")":
        return raw_dest, i + 1, is_angle
    return None, open_paren, False


def _find_matching_bracket(text: str, open_br: int) -> int:
    """Find matching ']' for '[' at open_br, respecting escapes, inline code spans, and nested brackets."""
    n = len(text)
    depth = 1
    i = open_br + 1
    while i < n:
        ch = text[i]
        if ch == "\\" and i + 1 < n:
            i += 2
            continue
        if ch == "`":
            i = _skip_inline_code(text, i)
            continue
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def _strip_balanced_links_for_slug(raw_text: str) -> str:
    """Replace balanced Markdown links/images [label](dest) with visible label text for heading slugification."""
    out = []
    i = 0
    n = len(raw_text)
    while i < n:
        if raw_text[i] == "\\" and i + 1 < n:
            out.append(raw_text[i:i + 2])
            i += 2
            continue
        is_img = raw_text[i] == "!" and i + 1 < n and raw_text[i + 1] == "["
        if is_img or raw_text[i] == "[":
            br_start = i + 1 if is_img else i
            close_br = _find_matching_bracket(raw_text, br_start)
            if close_br != -1 and close_br + 1 < n:
                label = raw_text[br_start + 1:close_br]
                if raw_text[close_br + 1] == "(":
                    dest, after_end, _is_ang = _parse_paren_dest(raw_text, close_br + 1)
                    if dest is not None:
                        out.append(_strip_balanced_links_for_slug(label))
                        i = after_end
                        continue
                elif raw_text[close_br + 1] == "[":
                    close_ref = _find_matching_bracket(raw_text, close_br + 1)
                    if close_ref != -1:
                        out.append(_strip_balanced_links_for_slug(label))
                        i = close_ref + 1
                        continue
        out.append(raw_text[i])
        i += 1
    return "".join(out)


def _tokenize_html_tag_href_src(text: str, tag_start: int, tag_end: int) -> list:
    """Parse exact HTML5 attribute names inside text[tag_start:tag_end], emitting only exact href/src."""
    found = []
    # Advance past '<tagName'
    p = tag_start + 1
    while p < tag_end and (text[p].isalnum() or text[p] in ":-"):
        p += 1
    while p < tag_end:
        while p < tag_end and text[p] in " \t\n\r/":
            p += 1
        if p >= tag_end or text[p] == ">":
            break
        name_start = p
        while p < tag_end and text[p] not in " \t\n\r=/>\"'`":
            p += 1
        if p == name_start:
            p += 1
            continue
        attr_name = text[name_start:p]
        while p < tag_end and text[p] in " \t\n\r":
            p += 1
        if p >= tag_end or text[p] != "=":
            continue
        p += 1
        while p < tag_end and text[p] in " \t\n\r":
            p += 1
        if p >= tag_end:
            break
        if text[p] in ("\"", "'"):
            q = text[p]
            p += 1
            val_start = p
            while p < tag_end and text[p] != q:
                p += 1
            val = text[val_start:p]
            if p < tag_end and text[p] == q:
                p += 1
            attr_end = p
        else:
            val_start = p
            while p < tag_end and text[p] not in " \t\n\r>":
                p += 1
            val = text[val_start:p]
            attr_end = p
        if attr_name.lower() in ("href", "src") and val.strip():
            found.append({
                "kind": "html_attr",
                "label": "html",
                "raw_dest": val.strip(),
                "angle_bracketed": False,
                "pos": name_start,
                "end": attr_end,
            })
    return found


def _scan_html_tag_attrs(text: str, respect_inline_code: bool) -> list:
    """Extract exact href/src attributes (quoted or unquoted) from real HTML tags before inline-code masking."""
    attrs = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if respect_inline_code:
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == "`":
                i = _skip_inline_code(text, i)
                continue
        if ch == "<" and i + 1 < n and text[i + 1].isalpha():
            j = i + 2
            while j < n and (text[j].isalnum() or text[j] in ":-"):
                j += 1
            if j < n and text[j] in " \t\n\r/>":
                k = j
                q = ""
                closed_tag = False
                while k < n:
                    ck = text[k]
                    if ck == "\n":
                        # Abort candidate tag on blank line so unclosed quote cannot swallow later live tags
                        if re.match(r"[ \t]*\n", text[k + 1:]):
                            break
                    if q:
                        if ck == q:
                            q = ""
                    else:
                        if ck in ("\"", "'"):
                            q = ck
                        elif ck == "<":
                            break
                        elif ck == ">":
                            attrs.extend(_tokenize_html_tag_href_src(text, i, k))
                            i = k + 1
                            closed_tag = True
                            break
                    k += 1
                if not closed_tag:
                    i += 1
                continue
        i += 1
    return attrs


def _find_inline_code_spans(text: str) -> list:
    """Return sorted (start, end) intervals of closed CommonMark inline code spans in text."""
    spans = []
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
            end_ic = _skip_inline_code(text, i)
            if end_ic > j:
                spans.append((i, end_ic))
                i = end_ic
            else:
                i = j
            continue
        i += 1
    return spans


def _scan_uri_autolinks(text: str, consumed_dest_spans: list) -> list:
    """Scan CommonMark §6.5 URI autolinks directly on link_view (preserving backticks inside <scheme:...>)."""
    autolinks = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "\\" and i + 1 < n:
            i += 2
            continue
        if ch == "`":
            i = _skip_inline_code(text, i)
            continue
        if ch == "<":
            m = URI_AUTOLINK_RE.match(text, i)
            if m:
                if not any(cs <= m.start() and m.end() <= ce for cs, ce in consumed_dest_spans):
                    autolinks.append({
                        "kind": "autolink",
                        "label": m.group(1),
                        "raw_dest": m.group(1),
                        "angle_bracketed": True,
                        "pos": m.start(),
                        "end": m.end(),
                    })
                i = m.end()
                continue
        i += 1
    return autolinks


def _scan_ref_defs(link_view: str, ic_spans: list, consumed_dest_spans: list, raw_check: str = None) -> list:
    """Balanced O(N) CommonMark §4.7 link reference definition scanner (escaped quotes & multi-line titles)."""
    defs = []
    n = len(link_view)
    pos = 0
    while pos < n:
        nl = link_view.find("\n", pos)
        line_end = n if nl == -1 else nl
        next_pos = n if nl == -1 else nl + 1
        line_str = link_view[pos:line_end]
        m = REF_DEF_HEAD_RE.match(line_str)
        if not m or any(cs < pos < ce for cs, ce in ic_spans):
            pos = next_pos
            continue
        label = m.group(2).strip()
        p = pos + m.end()
        # Optional single newline + optional blockquote prefix before destination
        if p < n and link_view[p] == "\n":
            p += 1
            m_bq = re.match(r" {0,3}(?:>[ \t]?)*[ \t]*", link_view[p:])
            if m_bq:
                p += m_bq.end()
        if p >= n or link_view[p] == "\n":
            pos = next_pos
            continue
        dest_start = p
        is_angle = False
        if link_view[p] == "<":
            is_angle = True
            p += 1
            d_in = p
            closed_a = False
            while p < n:
                if link_view[p] == "\\" and p + 1 < n:
                    p += 2
                    continue
                if link_view[p] in ("\n", "<"):
                    break
                if link_view[p] == ">":
                    raw_d = link_view[d_in:p]
                    p += 1
                    closed_a = True
                    break
                p += 1
            if not closed_a:
                pos = next_pos
                continue
        else:
            pdepth = 0
            while p < n and ord(link_view[p]) > 32 and ord(link_view[p]) != 127:
                if link_view[p] == "\\" and p + 1 < n:
                    p += 2
                    continue
                if link_view[p] == "(":
                    pdepth += 1
                elif link_view[p] == ")":
                    if pdepth == 0:
                        break
                    pdepth -= 1
                p += 1
            raw_d = link_view[dest_start:p]
        dest_end = p
        if not raw_d.strip():
            pos = next_pos
            continue

        # Inspect optional title on same line or next non-blank line; reject unquoted prose on same line
        def_end = dest_end
        ws_same = p
        while ws_same < n and link_view[ws_same] in " \t":
            ws_same += 1
        same_line_done = ws_same >= n or link_view[ws_same] == "\n"
        t_start = ws_same
        if same_line_done:
            def_end = ws_same
            if ws_same < n and link_view[ws_same] == "\n":
                cand = ws_same + 1
                m_bq2 = re.match(r" {0,3}(?:>[ \t]?)*[ \t]*", link_view[cand:])
                if m_bq2:
                    cand += m_bq2.end()
                if cand < n and link_view[cand] in ("\"", "'", "("):
                    t_start = cand
        elif ws_same == dest_end:
            # No whitespace between destination and trailing text on same line -> invalid
            pos = next_pos
            continue

        valid = same_line_done
        if t_start < n and link_view[t_start] in ("\"", "'", "(") and (not same_line_done or t_start > ws_same):
            q = ")" if link_view[t_start] == "(" else link_view[t_start]
            tp = t_start + 1
            t_closed = False
            while tp < n:
                if link_view[tp] == "\\" and tp + 1 < n:
                    tp += 2
                    continue
                if link_view[tp] == "\n" and re.match(r"[ \t]*\n", link_view[tp + 1:]):
                    break
                if link_view[tp] == q:
                    tp += 1
                    t_closed = True
                    break
                tp += 1
            if t_closed:
                while tp < n and link_view[tp] in " \t":
                    tp += 1
                if tp >= n or link_view[tp] == "\n":
                    def_end = tp
                    valid = True
        if not valid:
            pos = next_pos
            continue
        if raw_check is not None:
            if same_line_done:
                raw_d_nl = raw_check.find("\n", dest_end)
                raw_d_tail = raw_check[dest_end:] if raw_d_nl == -1 else raw_check[dest_end:raw_d_nl]
                if raw_d_tail.strip():
                    pos = next_pos
                    continue
            if def_end > dest_end:
                raw_e_nl = raw_check.find("\n", def_end)
                raw_e_tail = raw_check[def_end:] if raw_e_nl == -1 else raw_check[def_end:raw_e_nl]
                if raw_e_tail.strip():
                    pos = next_pos
                    continue

        consumed_dest_spans.append((dest_start, dest_end))
        defs.append({
            "kind": "ref_def",
            "label": label,
            "raw_dest": raw_d.strip(),
            "angle_bracketed": is_angle,
            "pos": pos,
            "end": def_end,
        })
        nl_after = link_view.find("\n", def_end)
        pos = n if nl_after == -1 else nl_after + 1
    return defs


def extract_markdown_links(link_view: str, suffix: str, raw_check: str = None) -> list:
    """Extract inline/image links (recursively in badges), ref-defs, URI autolinks, and HTML href/src."""
    found = []
    consumed_dest_spans = []

    def _scan_inline(segment: str, base_offset: int) -> None:
        i = 0
        n = len(segment)
        while i < n:
            ch = segment[i]
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == "`":
                i = _skip_inline_code(segment, i)
                continue
            is_img = ch == "!" and i + 1 < n and segment[i + 1] == "["
            if is_img or ch == "[":
                br_start = i + 1 if is_img else i
                close_br = _find_matching_bracket(segment, br_start)
                if close_br != -1 and close_br + 1 < n and segment[close_br + 1] == "(":
                    raw_dest, after_end, is_angle = _parse_paren_dest(segment, close_br + 1)
                    if raw_dest is not None:
                        label = segment[br_start + 1:close_br]
                        consumed_dest_spans.append((base_offset + close_br + 1, base_offset + after_end))
                        found.append({
                            "kind": "image" if is_img else "inline",
                            "label": label,
                            "raw_dest": raw_dest.strip(),
                            "angle_bracketed": is_angle,
                            "pos": base_offset + i,
                            "end": base_offset + after_end,
                        })
                        # Recursively scan inside label for nested badge images [![alt](img)](dst)
                        if "[" in label and "](" in label:
                            _scan_inline(label, base_offset + br_start + 1)
                        i = after_end
                        continue
            i += 1

    if suffix == ".md":
        _scan_inline(link_view, 0)
        ic_spans = _find_inline_code_spans(link_view)
        found.extend(_scan_ref_defs(link_view, ic_spans, consumed_dest_spans, raw_check=raw_check))
        found.extend(_scan_uri_autolinks(link_view, consumed_dest_spans))
        found.extend(_scan_html_tag_attrs(link_view, respect_inline_code=True))
    elif suffix == ".html":
        found.extend(_scan_html_tag_attrs(link_view, respect_inline_code=False))

    found.sort(key=lambda x: x["pos"])
    return found


def _slugify_heading(raw_text: str) -> str:
    """Convert raw Markdown heading text to a GitHub-style slug using the balanced link stripper."""
    text = _strip_balanced_links_for_slug(raw_text)
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text)
    text = text.replace("`", "").replace("*", "")
    text = re.sub(r"(?<!\w)(_{1,3})(?=\S)(.+?)(?<=\S)\1(?!\w)", r"\2", text)
    return "".join(
        ch for ch in text.lower()
        if ch in " -" or unicodedata.category(ch)[0] in "LMN" or unicodedata.category(ch) == "Pc"
    ).replace(" ", "-")


def github_heading_slugs(md_text: str) -> set:
    """GitHub-style heading anchors (frontmatter-safe, shared fences + HTML comments, ATX/Setext/BQ)."""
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

    norm = md_text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    lines_raw = norm.split("\n")
    start_idx = 0
    if lines_raw and lines_raw[0].strip() == "---":
        for i in range(1, len(lines_raw)):
            if lines_raw[i].strip() in ("---", "..."):
                start_idx = i + 1
                break
    body_text = "\n".join(lines_raw[start_idx:])
    _, masked_body = _mask_comments_and_fences(body_text)

    prev_bq = None
    prev_text = None
    for line in masked_body.split("\n"):
        if not line.strip():
            prev_bq = prev_text = None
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


def sha256_raw_bytes(data: bytes) -> str:
    """Compute exact raw-byte SHA-256 hex digest from bytes."""
    return hashlib.sha256(data).hexdigest()


def sha256_lf_normalized_bytes(data: bytes) -> str:
    """Compute LF-normalized SHA-256 hex digest from bytes strictly for CRLF-vs-LF diagnostics."""
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def sha256_raw(path: Path) -> str:
    """Compute exact raw-byte SHA-256 hex digest (zero CRLF normalization)."""
    return sha256_raw_bytes(path.read_bytes())


def sha256_lf_normalized(path: Path) -> str:
    """Compute LF-normalized SHA-256 hex digest strictly for CRLF-vs-LF drift diagnostics."""
    return sha256_lf_normalized_bytes(path.read_bytes())


def sha256_bytes(path: Path) -> str:
    """Exact raw-byte SHA-256 hex digest (preserved name for compatibility)."""
    return sha256_raw(path)


def _is_inside_obsidian_vault(path: Path, stop_root: Path = None) -> bool:
    """Return True if path resides inside any directory containing '.obsidian/' up to stop_root."""
    try:
        cur = path.resolve()
    except OSError:
        return False
    stop_res = stop_root.resolve() if stop_root is not None else None
    if cur.is_file():
        cur = cur.parent
    while True:
        if (cur / ".obsidian").is_dir():
            return True
        if stop_res is not None and cur == stop_res:
            return False
        if cur == cur.parent:
            return False
        cur = cur.parent


def _is_within_any(path: Path, roots: list) -> bool:
    try:
        rp = path.resolve()
    except OSError:
        return False
    for r in roots:
        try:
            rr = r.resolve()
            if rp == rr or rp.is_relative_to(rr):
                return True
        except OSError:
            continue
    return False


def _is_authorized_path(path: Path, allowed_roots: list, allow_obsidian: bool = False) -> bool:
    """Unified resolved-root & vault-boundary predicate (CODEX-04/19)."""
    try:
        probe = path if path.exists() else path.parent
        rp = probe.resolve()
    except OSError:
        return False
    containing = None
    for root in allowed_roots:
        try:
            rr = root.resolve()
            if rp == rr or rp.is_relative_to(rr):
                containing = rr
                break
        except OSError:
            continue
    if containing is None:
        return False
    if not allow_obsidian and _is_inside_obsidian_vault(rp, stop_root=containing):
        return False
    return True


def _count_obsidian_dirs(workspace_root: Path) -> int:
    """Count .obsidian directories inside workspace_root (respecting EXCLUDED_DIRS & nested .git)."""
    ws_resolved = workspace_root.resolve()
    count = 1 if (ws_resolved / ".obsidian").is_dir() else 0
    seen_dirs = {_norm_key(ws_resolved)}
    for root, dirs, _files in os.walk(workspace_root):
        root_path = Path(root)
        r_res = root_path.resolve()
        if r_res != ws_resolved and (root_path / ".git").exists():
            dirs[:] = []
            continue
        if r_res != ws_resolved and (root_path / ".obsidian").is_dir():
            count += 1
            dirs[:] = []
            continue
        kept = []
        for d in dirs:
            if d in EXCLUDED_DIRS or d.startswith("_audit") or d.lower() == "scratch":
                continue
            cand = root_path / d
            if (cand / ".git").exists():
                continue
            ck = _norm_key(cand.resolve())
            if ck in seen_dirs:
                continue
            seen_dirs.add(ck)
            kept.append(d)
        dirs[:] = kept
    return count


def discover_doc_files(workspace_root: Path, include_obsidian: bool = False) -> list:
    """Discover active .md and .html files in workspace, respecting /xsync exclusions & cycle guards."""
    docs = []
    ws_resolved = workspace_root.resolve()
    seen_dirs = {_norm_key(ws_resolved)}
    for root, dirs, files in os.walk(workspace_root):
        root_path = Path(root)
        r_res = root_path.resolve()
        if r_res != ws_resolved and (root_path / ".git").exists():
            dirs[:] = []
            continue
        if not include_obsidian and (root_path / ".obsidian").is_dir():
            dirs[:] = []
            continue
        kept = []
        for d in dirs:
            if d in EXCLUDED_DIRS or d.startswith("_audit") or d.lower() == "scratch":
                continue
            cand = root_path / d
            if (cand / ".git").exists():
                continue
            if not include_obsidian and (cand / ".obsidian").is_dir():
                continue
            try:
                c_res = cand.resolve()
                if c_res != ws_resolved and not c_res.is_relative_to(ws_resolved):
                    continue
                if not include_obsidian and _is_inside_obsidian_vault(c_res, stop_root=ws_resolved):
                    continue
                ck = _norm_key(c_res)
            except OSError:
                continue
            if ck in seen_dirs:
                continue
            seen_dirs.add(ck)
            kept.append(d)
        dirs[:] = kept
        for fname in files:
            fpath = root_path / fname
            if fpath.suffix.lower() not in {".md", ".html"}:
                continue
            try:
                f_res = fpath.resolve()
                if f_res != ws_resolved and not f_res.is_relative_to(ws_resolved):
                    continue
                if not include_obsidian and _is_inside_obsidian_vault(f_res, stop_root=ws_resolved):
                    continue
            except OSError:
                continue
            docs.append(fpath)
    return sorted(docs)


def discover_agent_skill_roots(ws_root: Path = None) -> list:
    """Discover installed global AI agent skill roots on the host machine (excluding active ws_root skills)."""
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


def _collect_dir_rel_files(base_dir: Path, stage_overlay: dict = None) -> set:
    """Collect relative file paths inside a skill dir (union of physical disk + stage_overlay logical files)."""
    base_res = base_dir.resolve()
    out = set()
    if base_dir.is_dir():
        for f in base_dir.rglob("*"):
            if not f.is_file() or "__pycache__" in f.parts or f.suffix == ".pyc":
                continue
            try:
                f_res = f.resolve()
                if f_res != base_res and not f_res.is_relative_to(base_res):
                    continue
                if _is_inside_obsidian_vault(f_res, stop_root=base_res):
                    continue
            except OSError:
                continue
            out.add(f.relative_to(base_dir))
    if stage_overlay:
        for ov in stage_overlay.values():
            ov_log = ov["logical"]
            if "__pycache__" in ov_log.parts or ov_log.suffix == ".pyc":
                continue
            try:
                ov_res = ov_log.resolve()
                if ov_res != base_res and ov_res.is_relative_to(base_res):
                    if not _is_inside_obsidian_vault(ov_res, stop_root=base_res):
                        out.add(ov_res.relative_to(base_res))
            except OSError:
                continue
    return out


def _dedup_typed_mirrors(typed_mirrors: list) -> list:
    """Deduplicate mirrors keeping highest provenance priority (explicit > skill > auto_doc) & authorized roots."""
    best = {}
    order = []
    for item in typed_mirrors:
        if len(item) == 5:
            src_m, dst_m, kind, src_r, dst_r = item
        else:
            src_m, dst_m, kind = item
            src_r, dst_r = None, None
        key_m = (_norm_key(src_m), _norm_key(dst_m))
        if key_m not in best:
            best[key_m] = (src_m, dst_m, kind, src_r, dst_r)
            order.append(key_m)
        else:
            prev = best[key_m]
            if MIRROR_PRIORITY.get(kind, 0) > MIRROR_PRIORITY.get(prev[2], 0):
                best[key_m] = (src_m, dst_m, kind, src_r, dst_r)
    return [best[k] for k in order]


def discover_federated_context(
    ws_root: Path,
    include_obsidian: bool = False,
    scope: str = "all",
    return_typed: bool = False,
    stage_overlay: dict = None,
) -> tuple:
    """Discover up-tree sibling skill/protocol/profile mirrors & multi-agent skill roots (hermetic vault fence)."""
    if scope == "primary":
        return ([], [], [])

    want_skills = scope in ("all", "skills")
    want_docs = scope in ("all", "docs")
    extra_docs = []
    typed_mirrors = []
    ghost_errors = []
    script_root = Path(__file__).resolve().parents[2]
    agent_roots = discover_agent_skill_roots(ws_root) if want_skills else []
    primary_host_root = agent_roots[0] if agent_roots else (Path.home() / ".gemini" / "config" / "skills")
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
        if want_skills and (primary_host_root / "xpublish" / "references" / "github_readme_protocol.md").is_file()
        else (script_root / "xpublish" / "references" / "github_readme_protocol.md")
        if (script_root / "xpublish" / "references" / "github_readme_protocol.md").is_file()
        else (ws_root / "skills" / "xpublish" / "references" / "github_readme_protocol.md")
    )

    if want_skills:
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
            and not (cur_anc / ".obsidian").is_dir()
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

    fed_allowed_roots = [ws_root.resolve()] + [a.resolve() for a in umbrella_roots]
    if proto_master.is_file():
        fed_allowed_roots.append(proto_master.resolve().parent)

    def _fed_ok(path_obj: Path, roots: list = None) -> bool:
        return _is_authorized_path(path_obj, roots or fed_allowed_roots, allow_obsidian=False)

    candidates = [ws_root]
    seen_candidates = {ws_root.resolve()}
    for anc in umbrella_roots:
        if want_docs:
            for pfile in sorted(anc.glob("*.md")):
                if (
                    pfile.is_file()
                    and _fed_ok(pfile, [anc.resolve()])
                    and any(k in pfile.name.upper() for k in ("PLAYBOOK", "PROTOCOL", "PLAN", "PORTFOLIO", "STANDARD"))
                ):
                    extra_docs.append(pfile)
                    if pfile.name == "GITHUB_PUBLISHING_PROTOCOL.md" and proto_master.is_file():
                        if pfile.resolve() != proto_master.resolve() and _fed_ok(proto_master):
                            typed_mirrors.append(
                                (proto_master, pfile, "auto_doc", proto_master.resolve().parent, anc.resolve())
                            )
            pb_dir = anc / "playbooks"
            if pb_dir.is_dir() and _fed_ok(pb_dir, [anc.resolve()]):
                extra_docs.extend(
                    sorted(p for p in pb_dir.glob("*.md") if p.is_file() and _fed_ok(p, [anc.resolve()]))
                )
        for sib in sorted(anc.iterdir()):
            if (
                not sib.is_dir()
                or sib.name.startswith(".")
                or sib.name.startswith("_audit")
                or sib.name.lower() == "scratch"
                or sib.name in EXCLUDED_DIRS
                or (sib / ".obsidian").is_dir()
                or not _fed_ok(sib, [anc.resolve()])
            ):
                continue
            try:
                sib_res = sib.resolve()
            except OSError:
                continue
            if sib_res in seen_candidates:
                continue
            seen_candidates.add(sib_res)
            candidates.append(sib)

    org_profile_docs = []
    org_profile_mirrors = []

    for cand in candidates:
        # 1. Skill Tree Mirrors (CODEX-15 + CODEX-04 reparse-point containment)
        cand_res = cand.resolve()
        skills_sub = cand / "skills"
        if want_skills and skills_sub.is_dir() and _fed_ok(skills_sub, [cand_res]):
            cand_skills = [
                sdir for sdir in sorted(skills_sub.iterdir())
                if sdir.is_dir() and not sdir.name.startswith(".") and _fed_ok(sdir, [cand_res])
            ]
            if cand != ws_root and cand_skills:
                # Hermetic vault exclusion (H-HOS-04 / CODEX-19): NEVER include sibling vaults!
                if scope == "skills":
                    extra_docs.extend(
                        p for p in discover_doc_files(skills_sub, include_obsidian=False)
                        if _fed_ok(p, [cand_res])
                    )
                else:
                    extra_docs.extend(
                        p for p in discover_doc_files(cand, include_obsidian=False)
                        if _fed_ok(p, [cand_res])
                    )
            for sdir in cand_skills:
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
                elif dormant_skill_dir.is_dir():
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
                    canon_rel = _collect_dir_rel_files(canon_dir, stage_overlay=stage_overlay)
                    for tdir in mirror_targets:
                        tdir_res = tdir.resolve()
                        rel_files = canon_rel | _collect_dir_rel_files(tdir, stage_overlay=stage_overlay)
                        for rel_f in sorted(rel_files):
                            typed_mirrors.append((canon_dir / rel_f, tdir / rel_f, "skill", canon_res, tdir_res))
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
                sdir_res = sdir.resolve()
                sdir_rel = _collect_dir_rel_files(sdir, stage_overlay=stage_overlay)
                for hdir in installed_host_dirs:
                    hdir_res = hdir.resolve()
                    if hdir_res == sdir_res:
                        continue
                    rel_files = sdir_rel | _collect_dir_rel_files(hdir, stage_overlay=stage_overlay)
                    for rel_f in sorted(rel_files):
                        typed_mirrors.append((sdir / rel_f, hdir / rel_f, "skill", sdir_res, hdir_res))

        if not want_docs:
            continue

        # 2. Canonical Root Protocol Mirrors (GITHUB_PUBLISHING_PROTOCOL.md)
        cand_proto = cand / "GITHUB_PUBLISHING_PROTOCOL.md"
        if cand_proto.is_file() and _fed_ok(cand_proto, [cand.resolve()]):
            if cand != ws_root:
                extra_docs.append(cand_proto)
            if proto_master.is_file() and cand_proto.resolve() != proto_master.resolve() and _fed_ok(proto_master):
                typed_mirrors.append(
                    (proto_master, cand_proto, "auto_doc", proto_master.resolve().parent, cand.resolve())
                )

        # 2b. Compound Learning Playbooks, Shards, Protocols & Standards across sibling workspaces
        for s_dir in (cand, cand / "docs"):
            if s_dir.is_dir() and _fed_ok(s_dir, [cand.resolve()]):
                for md_f in sorted(s_dir.glob("*.md")):
                    if (
                        md_f.is_file()
                        and _fed_ok(md_f, [cand.resolve()])
                        and any(k in md_f.name.upper() for k in ("PLAYBOOK", "PROTOCOL", "STANDARD"))
                    ):
                        extra_docs.append(md_f)
        for shard_dir in (cand / "playbooks", cand / "docs" / "playbooks"):
            if shard_dir.is_dir() and _fed_ok(shard_dir, [cand.resolve()]):
                extra_docs.extend(
                    sorted(p for p in shard_dir.glob("*.md") if p.is_file() and _fed_ok(p, [cand.resolve()]))
                )

        # 3. Organization Profile README Mirrors
        doc_prof = cand / "docs" / "GITHUB_ORG_PROFILE_README.md"
        if doc_prof.is_file() and _fed_ok(doc_prof, [cand.resolve()]):
            org_profile_docs.append(doc_prof)
        for prof_readme in cand.glob("*/profile/README.md"):
            if prof_readme.is_file() and _fed_ok(prof_readme, [cand.resolve()]):
                org_profile_mirrors.append(prof_readme)

        # 4. First-Party Sister Git Repo Root READMEs
        readme_p = cand / "README.md"
        if cand != ws_root and (cand / ".git").exists() and readme_p.is_file() and _fed_ok(readme_p, [cand.resolve()]):
            try:
                rtxt = readme_p.read_text(encoding="utf-8", errors="ignore")
                if any(k in rtxt for k in ("xboost", "boostx", "mcp-bridges", "/xpublish")):
                    extra_docs.append(readme_p)
            except OSError:
                pass

    # 2c. Umbrella L1 Playbook & L2 Shards <-> Repo docs/ Bidirectional Union Mirrors
    if want_docs:
        for umb in umbrella_roots:
            umb_l1 = umb / "COMPOUND_LEARNING_PLAYBOOK.md"
            if not umb_l1.is_file() or not _fed_ok(umb_l1, [umb.resolve()]):
                continue
            umb_pb = umb / "playbooks"
            umb_pb_ok = umb_pb.is_dir() and _fed_ok(umb_pb, [umb.resolve()])
            for cand in candidates:
                if cand.resolve() == umb.resolve():
                    continue
                cand_l1 = cand / "docs" / "COMPOUND_LEARNING_PLAYBOOK.md"
                cand_pb = cand / "docs" / "playbooks"
                cand_l1_ok = cand_l1.is_file() and _fed_ok(cand_l1, [cand.resolve()])
                cand_pb_ok = cand_pb.is_dir() and _fed_ok(cand_pb, [cand.resolve()])
                if not (cand_l1_ok or cand_pb_ok):
                    continue
                if _fed_ok(cand_l1, [cand.resolve()]):
                    typed_mirrors.append((umb_l1, cand_l1, "auto_doc", umb.resolve(), cand.resolve()))
                if umb_pb_ok or cand_pb_ok:
                    umb_names = (
                        {p.name for p in umb_pb.glob("*.md") if p.is_file() and _fed_ok(p, [umb.resolve()])}
                        if umb_pb_ok
                        else set()
                    )
                    doc_names = (
                        {p.name for p in cand_pb.glob("*.md") if p.is_file() and _fed_ok(p, [cand.resolve()])}
                        if cand_pb_ok
                        else set()
                    )
                    for sname in sorted(umb_names | doc_names):
                        src_s = umb_pb / sname
                        dst_s = cand_pb / sname
                        if _fed_ok(src_s, [umb.resolve()]) and _fed_ok(dst_s, [cand.resolve()]):
                            typed_mirrors.append((src_s, dst_s, "auto_doc", umb.resolve(), cand.resolve()))

        for src_prof in org_profile_docs:
            for dst_prof in org_profile_mirrors:
                typed_mirrors.append(
                    (src_prof, dst_prof, "auto_doc", src_prof.resolve().parent, dst_prof.resolve().parent)
                )
                extra_docs.append(src_prof)
                extra_docs.append(dst_prof)

    dedup_typed = _dedup_typed_mirrors(typed_mirrors)
    dedup_docs = sorted({p.resolve(): p for p in extra_docs}.values())
    if return_typed:
        return dedup_docs, dedup_typed, ghost_errors
    return dedup_docs, [(s, d) for s, d, _k, _sr, _dr in dedup_typed], ghost_errors


def _compile_deprecated_literal(term: str) -> re.Pattern:
    """Compile Unicode/Thai/decimal/thousands-safe boundary regex for a literal deprecated term."""
    first, last = term[0], term[-1]
    left = ""
    if first.isascii() and (first.isalpha() or first == "_"):
        left = r"(?<![A-Za-z0-9_])"
    elif first.isascii() and first.isdigit():
        left = r"(?<![A-Za-z0-9_])(?<!\d[.,])"
    right = ""
    if last.isascii() and (last.isalpha() or last == "_"):
        right = r"(?![A-Za-z0-9_])"
    elif last.isascii() and last.isdigit():
        right = r"(?![A-Za-z0-9_])(?!\.\d)(?!,\d{3}(?!\d))"
    return re.compile(f"{left}{re.escape(term)}{right}")


def _strip_archived_sections(raw_text: str) -> str:
    """Strip [ARCHIVE]/[SUPERSEDED] ATX heading subtrees and nested <details><summary> blocks (BOM-safe)."""
    norm = raw_text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    # 1. Strip <details> blocks (at EVERY nesting level) whose own leading <summary> has [ARCHIVE]/[SUPERSEDED].
    # Scan tags on inline-code + fence masked view (exact same string length!) so backticked `<details>` is ignored.
    _, cm_view = _mask_comments_and_fences(norm)
    tag_scan = _mask_inline_code_spans(cm_view)
    tag_re = re.compile(r"<(/?)details\b[^>]*>", re.IGNORECASE)
    summary_re = re.compile(r"<summary\b[^>]*>([\s\S]*?)</summary>", re.IGNORECASE)
    open_details_re = re.compile(r"<details\b[^>]*>", re.IGNORECASE)
    raw_spans = []
    stack = []
    for m in tag_re.finditer(tag_scan):
        if not m.group(1):
            stack.append((m.start(), m.end()))
        elif stack:
            st, open_end = stack.pop()
            # Inspect ONLY the leading prefix before any nested <details> for this block's own <summary>
            inner_scan = tag_scan[open_end:m.start()]
            nested_m = open_details_re.search(inner_scan)
            lead_end = open_end + (nested_m.start() if nested_m else len(inner_scan))
            sm = summary_re.search(tag_scan[open_end:lead_end])
            if sm and ARCHIVE_TAG_RE.search(sm.group(1)):
                raw_spans.append((st, m.end()))
    # Drain any unclosed <details> blocks to EOF (consistent with _mask_nested_details)
    while stack:
        st, open_end = stack.pop()
        inner_scan = tag_scan[open_end:]
        nested_m = open_details_re.search(inner_scan)
        lead_end = open_end + (nested_m.start() if nested_m else len(inner_scan))
        sm = summary_re.search(tag_scan[open_end:lead_end])
        if sm and ARCHIVE_TAG_RE.search(sm.group(1)):
            raw_spans.append((st, len(norm)))
    if raw_spans:
        raw_spans.sort()
        merged = []
        for st, en in raw_spans:
            if merged and st <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(merged[-1][1], en))
            else:
                merged.append((st, en))
        parts = []
        last = 0
        for st, en in merged:
            parts.append(norm[last:st])
            parts.append(_mask_keep_newlines(norm[st:en]))
            last = en
        parts.append(norm[last:])
        norm = "".join(parts)

    # 2. Comment/fence-aware ATX heading hierarchy stripping (preserving outer archive skip_level!)
    lines = _split_lf_keepends(norm)
    _, masked_lines_text = _mask_comments_and_fences(norm)
    m_lines = _split_lf_keepends(masked_lines_text)
    out = []
    skip_level = None
    for idx, line in enumerate(lines):
        m_stripped = m_lines[idx].rstrip("\r\n") if idx < len(m_lines) else ""
        mh = ATX_LEVEL_RE.match(m_stripped)
        if mh:
            lvl = len(mh.group(1))
            title = mh.group(2)
            if skip_level is not None and lvl <= skip_level:
                skip_level = None
            if ARCHIVE_TAG_RE.search(title):
                if skip_level is None:
                    skip_level = lvl
                out.append(_mask_keep_newlines(line))
                continue
        out.append(_mask_keep_newlines(line) if skip_level is not None else line)
    return "".join(out)


def _strip_rel_prefix(path_str: str) -> str:
    s = path_str.strip().replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    return s.lstrip("/")


def _match_posix_glob(rel_posix: str, pattern: str) -> bool:
    """Segment-aware POSIX glob matcher ('*' never crosses '/', '**' matches 0+ segments, keeps leading '.')."""
    pat = _strip_rel_prefix(pattern)
    rel = _strip_rel_prefix(rel_posix)
    if not pat:
        return False
    p_parts = [p for p in pat.split("/") if p]
    r_parts = [r for r in rel.split("/") if r]
    memo = {}

    def _dp(ri: int, pi: int) -> bool:
        key = (ri, pi)
        if key in memo:
            return memo[key]
        if pi == len(p_parts):
            ans = ri == len(r_parts)
        elif p_parts[pi] == "**":
            ans = _dp(ri, pi + 1) or (ri < len(r_parts) and _dp(ri + 1, pi))
        elif ri < len(r_parts) and fnmatch.fnmatchcase(r_parts[ri], p_parts[pi]):
            ans = _dp(ri + 1, pi + 1)
        else:
            ans = False
        memo[key] = ans
        return ans

    return _dp(0, 0)


def _detect_sanitized_edition(text: str) -> str:
    """Return non-empty reason if lines 1..25 contain a standalone xsync:sanitized-edition comment outside code."""
    clean = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    head_lines = clean.splitlines()[:25]
    head = _mask_inline_code_spans(_mask_fenced_blocks("\n".join(head_lines)))
    m = SANITIZED_MARKER_RE.search(head)
    if not m:
        return ""
    reason = (m.group(1) if m.group(1) is not None else m.group(2) or "").strip()
    return reason


def _is_allowlisted_user(raw_user: str) -> bool:
    u = unquote(raw_user).strip().rstrip(".").lower()
    if not u or set(u) == {"."}:
        return True
    if u.startswith("<") and u.endswith(">"):
        return True
    return u in EXACT_USER_ALLOWLIST


def _is_complete_username_segment(raw_line: str, m_start: int, m_end: int) -> bool:
    """Return True strictly when matched user segment ends at a genuine path/delimiter boundary (CODEX-18)."""
    tail = raw_line[m_end:]
    if not tail:
        return True
    ch = tail[0]
    if ch in ("/", "\\", "\"", "'", "`", ")", "]", "}", ",", ";", ":"):
        return True
    if ch not in (" ", "\t"):
        return False
    if m_start > 0 and raw_line[m_start - 1] in ("\"", "'", "`"):
        q = raw_line[m_start - 1]
        close_q = tail.find(q)
        if close_q > 0 and tail[:close_q].strip():
            return False
    if re.match(r"^(?:[ ]+[^\s/\\<>\"'`:;,=+%@()\[\]{}]+)+[/\\]", tail):
        return False
    if raw_line[:m_start].strip().lower() in ("", "-", "*", "path:", "dir:", "root:"):
        if re.match(r"^(?:[ ]+[^\s/\\<>\"'`:;,=+%@()\[\]{}]+)+[ \t]*$", tail):
            return False
    return True


def _scan_local_paths_in_text(scan_text: str, rel_doc: str) -> list:
    """Scan unstripped raw lines (strict '\\n' split aligned 1:1 with line_starts) for hardcoded user paths."""
    hits = []
    for line_no, raw_line in enumerate(scan_text.split("\n"), 1):
        if not raw_line.strip():
            continue
        if AUDIT_IGNORE_PAT_RE.search(raw_line):
            continue
        if "re.compile(" in raw_line and rel_doc.endswith(("audit_workspace_docs.py", "audit_engine.py")):
            continue
        http_spans = [(m.start(), m.end()) for m in HTTP_URL_SPAN_RE.finditer(raw_line)]
        for label, pat in LOCAL_PATH_PATTERNS:
            for m in pat.finditer(raw_line):
                m_start = m.start(1)
                m_end = m.end(1)
                if any(hs <= m_start < he for hs, he in http_spans):
                    continue
                if _is_complete_username_segment(raw_line, m_start, m_end) and _is_allowlisted_user(m.group("user")):
                    continue
                hits.append({
                    "line": line_no,
                    "col": m_start + 1,
                    "label": label,
                    "matched": m.group(1),
                })
    hits.sort(key=lambda x: (x["line"], x["col"]))
    return hits


def _destination_forbid_match(raw_dest: str, forbid_res: list) -> tuple:
    """Check raw, unescaped, and bounded URL-decoded destination against forbid_res pre-exclusion."""
    unesc = html.unescape(MD_ESCAPE_RE.sub(r"\1", raw_dest))
    dec1 = unquote(unesc)
    dec2 = unquote(dec1)
    for ridx, pat in enumerate(forbid_res, 1):
        if pat.search(raw_dest) or pat.search(unesc) or pat.search(dec1) or pat.search(dec2):
            return ridx, (raw_dest, unesc, dec1, dec2)
    return None, (raw_dest, unesc, dec1, dec2)


def _extract_at_includes(link_view: str) -> list:
    """Balanced @[label](dest) extractor preserving raw destination bytes (skipping inline code outside links)."""
    found = []
    i = 0
    n = len(link_view)
    while i < n:
        ch = link_view[i]
        if ch == "\\" and i + 1 < n:
            i += 2
            continue
        if ch == "`":
            i = _skip_inline_code(link_view, i)
            continue
        if ch == "@" and i + 1 < n and link_view[i + 1] == "[":
            close_br = _find_matching_bracket(link_view, i + 1)
            if close_br != -1 and close_br + 1 < n and link_view[close_br + 1] == "(":
                raw_dest, after_end, _is_ang = _parse_paren_dest(link_view, close_br + 1)
                if raw_dest is not None:
                    found.append((i, raw_dest.strip()))
                    i = after_end
                    continue
        i += 1
    return found


def _compute_at_include_bytes(
    logical_doc: Path,
    ws_root: Path,
    read_overlay_bytes,
    include_obsidian: bool,
    raw_bytes: int,
    forbid_res: list = None,
) -> tuple:
    """Recursively measure local @[label](path) inlined bytes (pre-read forbid, UNC-safe, stack-independent cache)."""
    parsed_cache = {}  # key -> (file_size, line_starts, extracted_includes) or None
    cycles = []
    refs = []
    work_used = [0]
    capped = [False]
    f_res = forbid_res or []
    ws_res = ws_root.resolve()

    def _load_parsed(cur_logical: Path):
        ck = _norm_key(cur_logical)
        if ck not in parsed_cache:
            raw_b = read_overlay_bytes(cur_logical)
            if raw_b is None:
                parsed_cache[ck] = None
            else:
                txt = raw_b.decode("utf-8", errors="replace")
                views = build_scan_views(txt, cur_logical.suffix.lower())
                parsed_cache[ck] = (len(raw_b), views["line_starts"], _extract_at_includes(views["link_view"]))
        return parsed_cache[ck]

    def _walk(cur_logical: Path, stack: list, depth: int) -> int:
        if depth > INCLUDE_MAX_DEPTH or work_used[0] >= INCLUDE_MAX_WORK_BYTES:
            capped[0] = True
            return 0
        parsed = _load_parsed(cur_logical)
        if parsed is None:
            return 0
        _cur_len, cur_line_starts, inc_list = parsed
        total = 0
        for pos, raw_dest in inc_list:
            if not raw_dest:
                continue
            # Pre-read forbidden-destination & control-char policy check on raw/unescaped/decoded forms (CODEX P0 #1)
            f_idx, d_forms = _destination_forbid_match(raw_dest, f_res)
            if f_idx is not None:
                continue
            if any(("\x00" in df or any(ord(c) < 32 or ord(c) == 127 for c in df)) for df in d_forms):
                continue
            unesc = d_forms[1].strip()
            if not unesc or unesc.lower().startswith(("http://", "https://", "file://", "mailto:", "#")):
                continue
            rel_part = unquote(unesc.split("#")[0].split("?")[0].strip())
            if not rel_part:
                continue
            # Reject UNC, absolute, backslash, and Windows drive targets BEFORE Path.resolve() (prevent SMB probe!)
            if (
                rel_part.lstrip().startswith(("/", "\\"))
                or "\\" in rel_part
                or Path(rel_part).is_absolute()
                or bool(Path(rel_part).drive)
                or DRIVE_REL_WIN_RE.match(rel_part)
                or re.match(r"^[A-Za-z]:[/\\]", rel_part)
            ):
                continue
            tgt_logical = Path(os.path.normpath(str(cur_logical.parent / rel_part)))
            try:
                tgt_res = tgt_logical.resolve()
                if tgt_res != ws_res and not tgt_res.is_relative_to(ws_res):
                    continue
            except OSError:
                continue
            if not include_obsidian and _is_inside_obsidian_vault(tgt_res, stop_root=ws_res):
                continue
            tk = _norm_key(tgt_logical)
            if depth == 0:
                ln, cl = _pos_to_line_col(cur_line_starts, pos)
                refs.append(f"{ln}:{cl}->{rel_part}")
            if tk in stack:
                cycles.append(f"{cur_logical.name}->{rel_part}")
                continue
            tgt_parsed = _load_parsed(tgt_logical)
            if tgt_parsed is None:
                continue
            t_len = tgt_parsed[0]
            work_used[0] += t_len
            total += t_len
            if work_used[0] >= INCLUDE_MAX_WORK_BYTES:
                capped[0] = True
                break
            total += _walk(tgt_logical, stack + [tk], depth + 1)
            if raw_bytes + total > INCLUDE_MAX_WORK_BYTES:
                capped[0] = True
                break
        return total

    added = _walk(logical_doc, [_norm_key(logical_doc)], 0)
    return added, refs, cycles, capped[0]


def _redact_diagnostic(msg: str, forbid_res: list, tokens: set) -> str:
    """Centralized diagnostic redaction ensuring 0 sensitive destination leaks across stdout/stderr."""
    out = msg
    for tok in sorted(tokens, key=len, reverse=True):
        if tok and tok in out:
            out = out.replace(tok, "<REDACTED>")
    for pat in forbid_res:
        if pat.search(out):
            out = pat.sub("<REDACTED>", out)
    return out


def _resolve_workspace_target(args) -> tuple:
    """Resolve positional workspace and --root/--workspace aliases fail-closed; support single file."""
    pos = getattr(args, "workspace", None)
    roots = list(getattr(args, "root", None) or [])
    wspaces = list(getattr(args, "workspace_opt", None) or [])
    supplied = [x for x in ([pos] if pos else []) + roots + wspaces if isinstance(x, str) and x.strip()]
    if not supplied:
        target = Path(".").resolve()
        return target, None, None
    resolved_map = {}
    for raw in supplied:
        rp = Path(raw).resolve()
        resolved_map[_norm_key(rp)] = rp
    if len(resolved_map) > 1:
        return None, None, (
            f"Conflicting workspace arguments supplied: {supplied} "
            "(pass a single consistent workspace via positional, --root, or --workspace)"
        )
    target = next(iter(resolved_map.values()))
    if target.is_file():
        if target.suffix.lower() not in {".md", ".html"}:
            return None, None, f"Single-file target must be .md or .html: {target}"
        return target.parent.resolve(), target, None
    if not target.is_dir():
        return None, None, f"Workspace directory not found: {target}"
    return target, None, None


def _parse_deprecated_inputs(args) -> tuple:
    """Collect appendable/str --deprecated literals, --deprecated-file literals, and --deprecated-regex."""
    literals = []
    raw_dep = getattr(args, "deprecated", None)
    if isinstance(raw_dep, str):
        raw_list = [raw_dep] if raw_dep.strip() else []
    elif isinstance(raw_dep, list):
        raw_list = raw_dep
    else:
        raw_list = []

    for item in raw_list:
        if not isinstance(item, str) or not item.strip():
            return [], [], "Empty --deprecated value supplied"
        raw_parts = CSV_DEP_SPLIT_RE.split(item)
        if any(not p.strip() for p in raw_parts):
            return [], [], f"Malformed --deprecated comma list with empty component: {item!r}"
        parts = [p.strip() for p in raw_parts]
        literals.extend(parts)

    for df_path in list(getattr(args, "deprecated_file", None) or []):
        p = Path(df_path)
        if not p.is_file():
            return [], [], f"--deprecated-file not found: {df_path}"
        try:
            content = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            return [], [], f"Unable to read --deprecated-file {df_path}: {exc}"
        for line in content.splitlines():
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            literals.append(s)

    regexes = []
    for rx in list(getattr(args, "deprecated_regex", None) or []):
        if not isinstance(rx, str) or not rx.strip():
            return [], [], "Empty --deprecated-regex pattern"
        try:
            regexes.append((rx, re.compile(rx)))
        except re.error as exc:
            return [], [], f"Invalid --deprecated-regex {rx!r}: {exc}"

    dedup_lits = list(dict.fromkeys(literals))
    return dedup_lits, regexes, None


def _parse_must_keep_inputs(args) -> tuple:
    """Parse --must-keep and --must-keep-file into list of (glob_pattern, literal)."""
    rules = []
    raw_items = list(getattr(args, "must_keep", None) or [])
    for mf in list(getattr(args, "must_keep_file", None) or []):
        p = Path(mf)
        if not p.is_file():
            return [], f"--must-keep-file not found: {mf}"
        try:
            txt = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            return [], f"Unable to read --must-keep-file {mf}: {exc}"
        for line in txt.splitlines():
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            raw_items.append(s)

    for raw in raw_items:
        if "::" not in raw:
            return [], f"--must-keep requires 'PATH_GLOB::LITERAL' format: {raw!r}"
        glob_pat, lit = raw.split("::", 1)
        glob_pat = glob_pat.strip()
        if not glob_pat or not lit:
            return [], f"--must-keep has empty glob or literal: {raw!r}"
        rules.append((glob_pat, lit))
    return rules, None


def _parse_max_bytes_inputs(args, ws_root: Path) -> tuple:
    """Parse repeatable --max-bytes 'PATH=BYTES' using rsplit('=', 1)."""
    overrides = {}
    for raw in list(getattr(args, "max_bytes", None) or []):
        if "=" not in raw:
            return {}, f"--max-bytes requires 'PATH=BYTES' format: {raw!r}"
        path_part, bytes_part = raw.rsplit("=", 1)
        path_part = path_part.strip()
        bytes_part = bytes_part.strip()
        if not path_part or not bytes_part:
            return {}, f"--max-bytes has empty path or byte count: {raw!r}"
        try:
            limit = int(bytes_part)
        except ValueError:
            return {}, f"--max-bytes byte count must be integer > 0: {raw!r}"
        if limit <= 0:
            return {}, f"--max-bytes byte count must be > 0: {raw!r}"
        cand = Path(path_part)
        logical = cand if cand.is_absolute() else (ws_root / path_part)
        logical = Path(os.path.normpath(str(logical)))
        try:
            rel_p = logical.resolve().relative_to(ws_root.resolve()).as_posix()
        except ValueError:
            return {}, f"--max-bytes target escapes workspace root: {raw!r}"
        overrides[_norm_key(logical)] = (rel_p, limit)
    return overrides, None


def _safe_umbrella_ancestors(ws_root: Path) -> list:
    """Return bounded 2-level safe parent/grandparent umbrella roots (excluding unsafe names & vaults)."""
    out = []
    cur = ws_root.parent
    for _ in range(2):
        if (
            cur != ws_root
            and cur != cur.parent
            and cur != Path.home()
            and cur.name.lower() not in UNSAFE_PARENT_NAMES
            and not (cur / ".obsidian").is_dir()
        ):
            out.append(cur.resolve())
            cur = cur.parent
        else:
            break
    return out


def _expand_stage_map_specs(raw_specs: list) -> tuple:
    """Expand repeatable --stage-map entries, loading @manifest.json files fail-closed."""
    expanded = []
    for raw in raw_specs:
        if not isinstance(raw, str) or not raw.strip():
            return [], "--stage-map received empty argument"
        s = raw.strip()
        if s.startswith("@"):
            m_str = s[1:].strip()
            if not m_str:
                return [], "--stage-map @manifest path is empty"
            mp = Path(m_str)
            if not mp.is_absolute():
                mp = (Path.cwd() / mp).resolve()
            else:
                mp = mp.resolve()
            if not mp.is_file():
                return [], f"--stage-map manifest file missing: {mp}"
            try:
                data = json.loads(mp.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
                return [], f"--stage-map invalid manifest JSON ({mp}): {exc}"
            entries = data.get("files") if isinstance(data, dict) else data
            if not isinstance(entries, list) or not entries:
                return [], f"--stage-map manifest must be a non-empty JSON list or {{'files': [...]}}: {mp}"
            for item in entries:
                if isinstance(item, str) and item.strip():
                    expanded.append(item.strip())
                elif isinstance(item, dict):
                    st = item.get("staged") or item.get("staged_path") or item.get("src")
                    ds = item.get("dest") or item.get("live_path") or item.get("installed_rel") or item.get("dst")
                    if not isinstance(st, str) or not st.strip() or not isinstance(ds, str) or not ds.strip():
                        return [], f"--stage-map manifest entry missing staged/dest keys: {item!r}"
                    expanded.append(f"{st.strip()}::{ds.strip()}")
                else:
                    return [], f"--stage-map manifest entry unsupported type: {item!r}"
        else:
            expanded.append(s)
    return expanded, None


def _parse_stage_map(args, ws_root: Path, include_obsidian: bool = False, fed_enabled: bool = False) -> tuple:
    """Parse repeatable --stage-map 'STAGED_PHYS:INSTALLED_REL' (or @manifest.json) into logical overlay dict."""
    overlay = {}
    ws_res = ws_root.resolve()
    fed_ancestors = _safe_umbrella_ancestors(ws_root) if fed_enabled else []
    specs, exp_err = _expand_stage_map_specs(list(getattr(args, "stage_map", None) or []))
    if exp_err:
        return {}, exp_err
    for raw in specs:
        try:
            src_s, dst_s = parse_pair_spec(raw, "--stage-map")
        except ValueError as exc:
            return {}, str(exc)
        phys = Path(src_s)
        if not phys.is_absolute():
            phys = (Path.cwd() / phys).resolve()
        else:
            phys = phys.resolve()
        if not phys.is_file():
            return {}, f"--stage-map staged source missing or not a file: {phys}"
        try:
            _ = phys.read_bytes()
        except OSError as exc:
            return {}, f"--stage-map staged source unreadable ({phys}): {exc}"
        dst_p = Path(dst_s)
        if dst_p.is_absolute():
            logical = Path(os.path.normpath(str(dst_p)))
        else:
            logical = Path(os.path.normpath(str(ws_res / dst_s)))
        fed_staged = False
        fed_owner = None
        try:
            logical_res = logical.resolve()
            in_ws = logical_res == ws_res or logical_res.is_relative_to(ws_res)
            if in_ws:
                if not include_obsidian and _is_inside_obsidian_vault(logical_res, stop_root=ws_res):
                    return {}, f"--stage-map destination lies inside an excluded Obsidian vault: {dst_s!r}"
                rel_lbl = logical_res.relative_to(ws_res).as_posix()
            else:
                if not fed_enabled or not fed_ancestors:
                    return {}, f"--stage-map destination escapes workspace root: {dst_s!r}"
                owner = next((anc for anc in fed_ancestors if logical_res.is_relative_to(anc)), None)
                if owner is None:
                    return {}, f"--stage-map destination escapes authorized federated umbrella: {dst_s!r}"
                if _is_inside_obsidian_vault(logical_res, stop_root=owner):
                    return {}, f"--stage-map destination lies inside an excluded Obsidian vault: {dst_s!r}"
                if not logical_res.is_file():
                    return {}, f"--stage-map federated sibling destination must exist on disk: {dst_s!r}"
                fed_staged = True
                fed_owner = owner
                rel_lbl = logical_res.relative_to(owner).as_posix()
        except OSError as exc:
            return {}, f"--stage-map invalid destination {dst_s!r}: {exc}"
        k = _norm_key(logical)
        if k in overlay:
            return {}, f"--stage-map duplicate logical destination: {dst_s!r}"
        overlay[k] = {
            "logical": logical,
            "physical": phys,
            "rel": rel_lbl,
            "federated_staged": fed_staged,
            "fed_owner": fed_owner,
        }
    return overlay, None


def _parse_explicit_files(args, ws_root: Path, stage_overlay: dict, include_obsidian: bool = False) -> tuple:
    """Parse repeatable/CSV --files resolving against disk + virtual --stage-map overlay (fail-closed)."""
    raw_items = list(getattr(args, "files", None) or [])
    if not raw_items:
        return None, None
    tokens = []
    for raw in raw_items:
        if not isinstance(raw, str) or not raw.strip():
            return None, "--files received empty argument"
        for part in raw.split(","):
            s = part.strip()
            if not s:
                return None, f"--files contains empty comma component: {raw!r}"
            tokens.append(s)
    ws_res = ws_root.resolve()
    selected = []
    seen = set()
    for tok in tokens:
        p = Path(tok)
        logical = Path(os.path.normpath(str(p if p.is_absolute() else (ws_root / p))))
        k = _norm_key(logical)
        if k in stage_overlay:
            if k not in seen:
                seen.add(k)
                selected.append(stage_overlay[k]["logical"])
            continue
        if logical.is_dir():
            return None, f"--files entry is a directory, expected file: {tok!r}"
        if not logical.is_file():
            return None, f"--files target not found on disk or in --stage-map: {tok!r}"
        try:
            res = logical.resolve()
        except OSError as exc:
            return None, f"--files target cannot be resolved: {tok!r} ({exc})"
        if res != ws_res and not res.is_relative_to(ws_res):
            return None, f"--files target escapes workspace root: {tok!r}"
        if not include_obsidian and _is_inside_obsidian_vault(res, stop_root=ws_res):
            return None, (
                f"--files target lies inside an excluded Obsidian vault "
                f"(pass --include-obsidian on the vault root): {tok!r}"
            )
        if k not in seen:
            seen.add(k)
            selected.append(logical)
    return selected, None


def audit_workspace(args) -> int:
    # Initialize forbidden-link redaction FIRST so even configuration/CLI errors on stderr never leak sentinels!
    forbid_res = []
    redaction_tokens = set()
    for ridx, rx in enumerate(list(getattr(args, "forbid_link_regex", None) or []), 1):
        if not isinstance(rx, str) or not rx.strip():
            print("ERROR: Empty --forbid-link-regex pattern", file=sys.stderr)
            return 2
        try:
            forbid_res.append(re.compile(rx))
        except re.error:
            print(f"ERROR: Invalid --forbid-link-regex at rule #{ridx} (syntax error)", file=sys.stderr)
            return 2

    def _seed_cli_redaction_tokens() -> None:
        if not forbid_res:
            return
        arg_attrs = (
            "workspace", "root", "workspace_opt", "files", "exclude_glob",
            "deprecated", "deprecated_regex", "deprecated_file",
            "must_keep", "must_keep_file", "max_bytes", "stage_map", "mirror",
        )
        for attr in arg_attrs:
            val = getattr(args, attr, None)
            vals = [val] if isinstance(val, str) else (list(val) if isinstance(val, list) else [])
            for raw_v in vals:
                if not isinstance(raw_v, str) or not raw_v:
                    continue
                for cand in [raw_v] + [p.strip() for p in raw_v.split(",") if p.strip()]:
                    m_f, forms = _destination_forbid_match(cand, forbid_res)
                    if m_f is not None:
                        redaction_tokens.add(cand)
                        redaction_tokens.add(repr(cand))
                        for fm in forms:
                            if fm:
                                redaction_tokens.add(fm)

    _seed_cli_redaction_tokens()

    def _err_stderr(msg: str) -> None:
        safe = _redact_diagnostic(msg, forbid_res, redaction_tokens)
        if forbid_res:
            # Also redact any single/double-quoted token matching anchored forbid_res on its inner value
            def _scrub_q(m):
                inner = m.group(2)
                if _destination_forbid_match(inner, forbid_res)[0] is not None:
                    return f"{m.group(1)}<REDACTED>{m.group(1)}"
                return m.group(0)
            safe = re.sub(r"(['\"])([^'\"]+)\1", _scrub_q, safe)
        print(f"ERROR: {safe}", file=sys.stderr)

    ws_root, single_file, ws_err = _resolve_workspace_target(args)
    if ws_err:
        _err_stderr(ws_err)
        return 2 if "Conflicting" in ws_err else 1

    dep_literals, dep_regexes, dep_err = _parse_deprecated_inputs(args)
    if dep_err:
        _err_stderr(dep_err)
        return 2

    must_keep_rules, mk_err = _parse_must_keep_inputs(args)
    if mk_err:
        _err_stderr(mk_err)
        return 2

    max_bytes_overrides, mb_err = _parse_max_bytes_inputs(args, ws_root)
    if mb_err:
        _err_stderr(mb_err)
        return 2

    include_obsidian = bool(getattr(args, "include_obsidian", False))
    if single_file is not None and not include_obsidian and _is_inside_obsidian_vault(single_file.resolve()):
        _err_stderr(
            f"Target file lies inside an excluded Obsidian vault "
            f"(pass --include-obsidian): {single_file.name!r}"
        )
        return 2

    exclude_globs = list(getattr(args, "exclude_glob", None) or [])
    include_fenced = bool(getattr(args, "include_fenced", False))
    check_paths = bool(getattr(args, "check_paths", False))
    fed_flag = bool(getattr(args, "federated", False))
    fed_scope_arg = getattr(args, "federated_scope", None)

    if fed_scope_arg is not None:
        eff_scope = fed_scope_arg
        fed_enabled = fed_scope_arg != "primary"
    elif fed_flag:
        eff_scope = "all"
        fed_enabled = True
    else:
        eff_scope = "primary"
        fed_enabled = False

    stage_overlay, sm_err = _parse_stage_map(
        args, ws_root, include_obsidian=include_obsidian, fed_enabled=fed_enabled
    )
    if sm_err:
        _err_stderr(sm_err)
        return 2

    explicit_files, fl_err = _parse_explicit_files(
        args, ws_root, stage_overlay, include_obsidian=include_obsidian
    )
    if fl_err:
        _err_stderr(fl_err)
        return 2

    errors = []
    warnings = []
    passes = []

    # Check --include-obsidian advisory when 0 .obsidian dirs exist under ws_root
    if (
        include_obsidian
        and _count_obsidian_dirs(ws_root) == 0
        and not (single_file is not None and _is_inside_obsidian_vault(single_file.resolve()))
    ):
        warnings.append(
            f"{ws_root.name} [no-obsidian-in-root] --include-obsidian passed, "
            "but 0 .obsidian/ directories found under workspace; pass resolved <VAULT_ROOT> directly."
        )

    # Build origin-tagged discovery set
    doc_records = []  # list of dicts: logical, physical, origin, rel_doc
    seen_keys = set()

    def _rel_label(logical: Path) -> str:
        try:
            return logical.resolve().relative_to(ws_root.resolve()).as_posix()
        except ValueError:
            try:
                return logical.resolve().relative_to(ws_root.parent.resolve()).as_posix()
            except ValueError:
                return logical.as_posix()

    def _add_doc(logical: Path, origin: str) -> None:
        k = _norm_key(logical)
        if k in seen_keys:
            return
        seen_keys.add(k)
        if k in stage_overlay:
            phys = stage_overlay[k]["physical"]
            orig = "staged_federated" if stage_overlay[k].get("federated_staged") else "staged"
            rel = stage_overlay[k]["rel"]
        else:
            phys = logical
            orig = origin
            rel = _rel_label(logical)
        doc_records.append({"logical": logical, "physical": phys, "origin": orig, "rel": rel, "key": k})

    excluded_count = 0
    if single_file is not None and explicit_files is not None:
        _err_stderr("Conflicting selection modes: cannot combine a single-file workspace target with --files")
        return 2
    if single_file is not None:
        _add_doc(single_file, "primary")
    elif explicit_files is not None:
        for ef in explicit_files:
            rel_ef = _rel_label(ef)
            if any(_match_posix_glob(rel_ef, g) for g in exclude_globs):
                _err_stderr(f"Explicitly requested --files target excluded by --exclude-glob: {rel_ef}")
                return 2
            _add_doc(ef, "primary")
    else:
        for d in discover_doc_files(ws_root, include_obsidian=include_obsidian):
            rel_d = _rel_label(d)
            if any(_match_posix_glob(rel_d, g) for g in exclude_globs):
                excluded_count += 1
                continue
            _add_doc(d, "primary")
        # Inject newly staged .md/.html files not yet on disk into primary discovery
        for _k, ov in sorted(stage_overlay.items(), key=lambda kv: kv[1]["rel"]):
            if ov.get("federated_staged"):
                continue
            if ov["logical"].suffix.lower() in {".md", ".html"}:
                if any(_match_posix_glob(ov["rel"], g) for g in exclude_globs):
                    excluded_count += 1
                    continue
                _add_doc(ov["logical"], "staged")

    extra_docs, fed_typed_mirrors, fed_errors = (
        discover_federated_context(
            ws_root, include_obsidian=False, scope=eff_scope, return_typed=True, stage_overlay=stage_overlay
        )
        if fed_enabled
        else ([], [], [])
    )
    errors.extend(fed_errors)
    if single_file is None and explicit_files is None:
        for ed in extra_docs:
            rel_ed = _rel_label(ed)
            if any(_match_posix_glob(rel_ed, g) for g in exclude_globs):
                excluded_count += 1
                continue
            _add_doc(ed, "federated")
        # Inject federated sibling --stage-map overlays into doc_records
        for _k, ov in sorted(stage_overlay.items(), key=lambda kv: kv[1]["rel"]):
            if not ov.get("federated_staged"):
                continue
            if ov["logical"].suffix.lower() in {".md", ".html"}:
                if any(_match_posix_glob(ov["rel"], g) for g in exclude_globs):
                    excluded_count += 1
                    continue
                _add_doc(ov["logical"], "staged_federated")
        # Guarantee every authorized auto_doc mirror destination enters doc_records for D6 content checks
        for _src_m, dst_m, m_k, _sr, _dr in fed_typed_mirrors:
            if m_k == "auto_doc" and dst_m.suffix.lower() in {".md", ".html"} and dst_m.is_file():
                rel_dm = _rel_label(dst_m)
                if any(_match_posix_glob(rel_dm, g) for g in exclude_globs):
                    continue
                _add_doc(dst_m, "federated")

    # Build scope-specific authorized read roots + exact umbrella files (NEVER blanket parent/grandparent admission!)
    ws_res = ws_root.resolve()
    authorized_read_roots = [ws_res]
    authorized_exact_files = set()
    fed_doc_umbrella_roots = []
    if fed_enabled:
        anc_candidates = []
        envelope = [ws_res]
        cur_anc_r = ws_root.parent
        for _ in range(2):
            if (
                cur_anc_r != ws_root
                and cur_anc_r != cur_anc_r.parent
                and cur_anc_r != Path.home()
                and cur_anc_r.name.lower() not in UNSAFE_PARENT_NAMES
                and not (cur_anc_r / ".obsidian").is_dir()
            ):
                anc_res = cur_anc_r.resolve()
                anc_candidates.append(anc_res)
                envelope.append(anc_res)
                cur_anc_r = cur_anc_r.parent
            else:
                break
        if eff_scope in ("all", "skills"):
            host_roots = discover_agent_skill_roots(ws_root)
            for ar in host_roots:
                envelope.append(ar.resolve())
            if host_roots:
                p_host = host_roots[0]
                for sub_n in ("skills_dormant", "plugins"):
                    for cand_p in (p_host.parent / sub_n, p_host.resolve().parent / sub_n):
                        if cand_p.is_dir():
                            envelope.append(cand_p.resolve())

        def _admit_fed_dir(cand_dir: Path) -> None:
            try:
                cd_res = cand_dir.resolve()
            except OSError:
                return
            if cd_res == ws_res or ws_res.is_relative_to(cd_res):
                return
            if _is_within_any(cd_res, envelope) and not _is_inside_obsidian_vault(cd_res):
                if cd_res not in authorized_read_roots:
                    authorized_read_roots.append(cd_res)

        for ed in extra_docs:
            try:
                ed_res = ed.resolve()
            except OSError:
                continue
            if not _is_within_any(ed_res, envelope) or _is_inside_obsidian_vault(ed_res):
                continue
            authorized_exact_files.add(ed_res)
            if eff_scope == "skills":
                for anc_p in ed_res.parents:
                    if anc_p.name.lower() in ("skills", "skills_dormant"):
                        _admit_fed_dir(anc_p)
                        break
            else:
                _admit_fed_dir(ed_res.parent)
                # Admit nearest owning umbrella root strictly for federated sibling docs (never primary docs!)
                for anc_c in anc_candidates:
                    if ed_res.is_relative_to(anc_c) and not ed_res.is_relative_to(ws_res):
                        if anc_c not in fed_doc_umbrella_roots:
                            fed_doc_umbrella_roots.append(anc_c)
                        break

        for _k, ov in stage_overlay.items():
            if ov.get("federated_staged"):
                try:
                    ov_res = ov["logical"].resolve()
                except OSError:
                    continue
                authorized_exact_files.add(ov_res)
                _admit_fed_dir(ov_res.parent)
                fed_owner = ov.get("fed_owner")
                if fed_owner is not None and fed_owner not in fed_doc_umbrella_roots:
                    fed_doc_umbrella_roots.append(fed_owner)

        for src_m, dst_m, m_k, src_r, dst_r in fed_typed_mirrors:
            for ep, ep_root in ((src_m, src_r), (dst_m, dst_r)):
                try:
                    if ep.exists():
                        ep_res = ep.resolve()
                        if _is_within_any(ep_res, envelope) and not _is_inside_obsidian_vault(ep_res):
                            authorized_exact_files.add(ep_res)
                except OSError:
                    pass
                if m_k == "skill" and ep_root is not None:
                    _admit_fed_dir(ep_root)
                    if ep_root.parent.name.lower() in ("skills", "skills_dormant"):
                        _admit_fed_dir(ep_root.parent)

    def _read_overlay_bytes(logical_path: Path):
        k = _norm_key(logical_path)
        if k in stage_overlay:
            try:
                return stage_overlay[k]["physical"].read_bytes()
            except OSError:
                return None
        try:
            if not logical_path.is_file():
                return None
            return logical_path.read_bytes()
        except OSError:
            return None

    def _read_overlay_text(logical_path: Path):
        raw_b = _read_overlay_bytes(logical_path)
        if raw_b is None:
            return None
        return raw_b.decode("utf-8", errors="replace")

    # Validate --max-bytes overrides match an active primary/staged file (fail-closed on typos)
    primary_keys = {r["key"] for r in doc_records if r["origin"] in ("primary", "staged")}
    for ov_key, (ov_rel, _ov_lim) in max_bytes_overrides.items():
        if ov_key not in primary_keys:
            errors.append(f"{ov_rel} [max-bytes-unmatched] --max-bytes target not found in primary/staged workspace")

    # Pre-compile deprecated literal regexes
    compiled_dep_lits = [(t, _compile_deprecated_literal(t)) for t in dep_literals]
    slug_cache = {}
    scanned_count = 0
    unreadable_count = 0
    broken_links = 0
    total_link_occurrences = 0
    unique_local_links = set()
    latex_hits = 0
    deprecated_hits = 0
    local_path_hits = 0
    forbid_link_hits = 0
    primary_text_by_key = {}
    unreadable_primary_records = []
    scanned_doc_keys = set()

    for rec in doc_records:
        logical_doc = rec["logical"]
        phys_doc = rec["physical"]
        rel_doc = rec["rel"]
        origin = rec["origin"]
        is_primary_like = origin in ("primary", "staged")

        try:
            raw_bytes = phys_doc.read_bytes()
            text = raw_bytes.decode("utf-8", errors="replace")
        except OSError as exc:
            unreadable_count += 1
            if is_primary_like:
                unreadable_primary_records.append((rel_doc, logical_doc.name))
            msg = f"{rel_doc} [unreadable] Unable to read file: {exc}"
            if explicit_files is not None or single_file is not None or origin == "staged":
                errors.append(msg)
            else:
                warnings.append(msg)
            continue

        scanned_count += 1
        scanned_doc_keys.add(rec["key"])
        suffix = logical_doc.suffix.lower()
        views = build_scan_views(text, suffix)
        scan_text = views["raw"]
        active_inline = views["active_inline"]
        link_view = views["link_view"]
        prose = views["prose"]
        line_starts = views["line_starts"]

        if is_primary_like:
            primary_text_by_key[rec["key"]] = (rel_doc, logical_doc.name, scan_text)

        # 0. Primary-Only Instruction-File Raw Byte Budgets + Explicit --max-bytes + @[label](path) Advisory
        if is_primary_like and (logical_doc.name in INSTRUCTION_FILE_NAMES or rec["key"] in max_bytes_overrides):
            raw_size = len(raw_bytes)
            if rec["key"] in max_bytes_overrides:
                blk_cap = max_bytes_overrides[rec["key"]][1]
                adv_cap = min(INSTR_ADV_BYTES, int(blk_cap * 0.8)) if blk_cap < INSTR_ADV_BYTES else INSTR_ADV_BYTES
            else:
                adv_cap, blk_cap = INSTR_ADV_BYTES, INSTR_BLK_BYTES
            if raw_size > blk_cap:
                errors.append(
                    f"{rel_doc} [byte-budget] {raw_size:,} B > {blk_cap:,} B blocking ceiling "
                    "(slim to pointer-only architecture or override with scoped --max-bytes)"
                )
            elif raw_size > adv_cap:
                warnings.append(
                    f"{rel_doc} [byte-budget] {raw_size:,} B > {adv_cap:,} B advisory ceiling"
                )
            if logical_doc.name in INSTRUCTION_FILE_NAMES:
                inlined_b, inc_refs, inc_cycles, inc_capped = _compute_at_include_bytes(
                    logical_doc, ws_root, _read_overlay_bytes, include_obsidian, raw_size, forbid_res=forbid_res
                )
                if inc_cycles:
                    warnings.append(
                        f"{rel_doc} [inlined-bytes-cycle] Cyclic @include detected: {', '.join(inc_cycles[:5])}"
                    )
                eff_b = raw_size + inlined_b
                if inlined_b > 0 and eff_b > INSTR_BLK_BYTES:
                    cap_note = " (work cap reached)" if inc_capped else ""
                    warnings.append(
                        f"{rel_doc} [inlined-bytes-budget] effective {eff_b:,} B "
                        f"(raw {raw_size:,} B + @include {inlined_b:,} B > {INSTR_BLK_BYTES:,} B{cap_note}; "
                        f"refs: {', '.join(inc_refs[:5])})"
                    )

        # 1. Pre-Exclusion Forbidden Links + Pre-Exclusion Control Chars + Balanced Relative Links
        # Pre-pass registers EVERY forbidden destination/span BEFORE emitting any diagnostic (nested-badge safe!)
        forbidden_spans = []
        extracted = extract_markdown_links(link_view, suffix, raw_check=active_inline)
        eval_links = []
        for lk in extracted:
            m_idx, d_forms = _destination_forbid_match(lk["raw_dest"], forbid_res)
            if m_idx is not None:
                forbidden_spans.append((lk["pos"], lk["end"]))
                for tok in d_forms:
                    if tok:
                        redaction_tokens.add(tok)
            eval_links.append((lk, m_idx, d_forms))

        for lk, matched_forbid_idx, dest_forms in eval_links:
            raw_dest = lk["raw_dest"]
            label = lk["label"]
            diag_label = "<REDACTED>" if _spans_overlap(lk["pos"], lk["end"], forbidden_spans) else label
            ln, cl = _pos_to_line_col(line_starts, lk["pos"])
            unesc = dest_forms[1]

            # 1a. Pre-exclusion --forbid-link-regex (CODEX-01/03/11 — unconditionally suppress label to prevent leaks)
            if matched_forbid_idx is not None:
                forbid_link_hits += 1
                errors.append(
                    f"{rel_doc}:{ln}:{cl} [forbid-link] [<REDACTED>](<REDACTED>) matched rule #{matched_forbid_idx}"
                )
                continue

            # 1b. Pre-exclusion NUL / control-character rejection across all decoded forms
            if any(("\x00" in df or any(ord(c) < 32 or ord(c) == 127 for c in df)) for df in dest_forms):
                broken_links += 1
                errors.append(f"{rel_doc}:{ln}:{cl} [broken-link] Control char in link destination")
                continue

            # Only Markdown inline/image/ref_def undergo relative local link & anchor resolution
            if suffix != ".md" or lk["kind"] in ("autolink", "html_attr"):
                continue

            target_url = unesc.strip()
            if not target_url:
                continue

            # Check RFC 3986 case-insensitive scheme / external / placeholder exclusions BEFORE disk access
            if target_url.lower().startswith((
                "http://", "https://", "mailto:", "file://", "conversation://",
                "data:", "javascript:", "vscode:", "obsidian://", "/",
            )):
                continue
            if lk.get("angle_bracketed") and re.fullmatch(r"[^\s/\\.:]+", target_url):
                continue
            if re.search(r"<[^>\s/\\]+>", raw_dest) or ("<" in target_url and ">" in target_url):
                continue

            # Intra-file anchor (#heading)
            if target_url.startswith("#"):
                frag = unquote(target_url[1:]).strip()
                if frag and not LINE_ANCHOR_RE.match(frag):
                    sk_key = rec["key"]
                    if sk_key not in slug_cache:
                        slug_cache[sk_key] = github_heading_slugs(scan_text)
                    if frag.lower() not in slug_cache[sk_key]:
                        warnings.append(
                            f"{rel_doc}:{ln}:{cl} [broken-anchor] Heading anchor not found: "
                            f"`[{diag_label}]({target_url})`"
                        )
                continue

            path_part, has_hash, frag_raw = target_url.partition("#")
            frag = unquote(frag_raw).strip() if has_hash else ""
            clean_rel = unquote(path_part.split("?")[0].strip())
            if not clean_rel:
                continue
            if "\x00" in clean_rel or any(ord(c) < 32 for c in clean_rel):
                broken_links += 1
                errors.append(f"{rel_doc}:{ln}:{cl} [broken-link] Control char in link destination")
                continue
            if "\\" in clean_rel:
                broken_links += 1
                errors.append(
                    f"{rel_doc}:{ln}:{cl} [backslash-link] Backslash in relative link (use POSIX `/`): "
                    f"`[{diag_label}]({target_url})`"
                )
                continue
            if (
                clean_rel.lstrip().startswith(("/", "\\"))
                or Path(clean_rel).is_absolute()
                or bool(Path(clean_rel).drive)
                or DRIVE_REL_WIN_RE.match(clean_rel)
                or re.match(r"^[A-Za-z]:[/\\]", clean_rel)
            ):
                broken_links += 1
                errors.append(
                    f"{rel_doc}:{ln}:{cl} [broken-link] Absolute/UNC/drive path in relative link: "
                    f"`[{diag_label}]({target_url})`"
                )
                continue

            logical_target = Path(os.path.normpath(str(logical_doc.parent / clean_rel)))
            tgt_key = _norm_key(logical_target)
            total_link_occurrences += 1
            unique_local_links.add((rec["key"], tgt_key))

            # Consult virtual --stage-map overlay FIRST (CODEX-13)
            if tgt_key in stage_overlay:
                if frag and not LINE_ANCHOR_RE.match(frag) and logical_target.suffix.lower() == ".md":
                    if tgt_key not in slug_cache:
                        st_txt = _read_overlay_text(logical_target) or ""
                        slug_cache[tgt_key] = github_heading_slugs(st_txt)
                    if frag.lower() not in slug_cache[tgt_key]:
                        warnings.append(
                            f"{rel_doc}:{ln}:{cl} [broken-anchor] Staged heading anchor not found: "
                            f"`[{diag_label}]({target_url})`"
                        )
                continue

            # Containment check BEFORE any disk read (CODEX-01 / CODEX-04 / CODEX-19)
            try:
                resolved = logical_target.resolve()
            except OSError:
                broken_links += 1
                errors.append(
                    f"{rel_doc}:{ln}:{cl} [broken-link] Unresolvable relative link target: "
                    f"`[{diag_label}]({target_url})`"
                )
                continue
            doc_roots = (
                authorized_read_roots
                if is_primary_like
                else (authorized_read_roots + fed_doc_umbrella_roots)
            )
            if resolved not in authorized_exact_files and not _is_within_any(resolved, doc_roots):
                broken_links += 1
                errors.append(
                    f"{rel_doc}:{ln}:{cl} [containment-violation] Relative link escapes authorized workspace root: "
                    f"`[{diag_label}]({target_url})`"
                )
                continue
            in_ws_root = _is_within_any(resolved, [ws_root.resolve()])
            if (not include_obsidian or not in_ws_root) and _is_inside_obsidian_vault(
                resolved, stop_root=ws_root if in_ws_root else None
            ):
                broken_links += 1
                errors.append(
                    f"{rel_doc}:{ln}:{cl} [vault-boundary] Relative link targets excluded Obsidian vault: "
                    f"`[{diag_label}]({target_url})`"
                )
                continue
            if not resolved.exists():
                broken_links += 1
                hint = ""
                if ".agents" in logical_doc.parts:
                    alt_target = Path(os.path.normpath(str(ws_root / clean_rel)))
                    try:
                        alt_res = alt_target.resolve()
                        alt_ok = _is_within_any(alt_res, [ws_root.resolve()]) and (
                            include_obsidian or not _is_inside_obsidian_vault(alt_res, stop_root=ws_root)
                        )
                    except OSError:
                        alt_ok = False
                    if _norm_key(alt_target) in stage_overlay or (alt_ok and alt_res.exists()):
                        hint = " (hint: inside .agents/, prefix relative path with '../')"
                errors.append(
                    f"{rel_doc}:{ln}:{cl} [broken-link] Broken relative link: `[{diag_label}]({target_url})`{hint}"
                )
                continue
            if frag and not LINE_ANCHOR_RE.match(frag) and resolved.suffix.lower() == ".md" and resolved.is_file():
                if tgt_key not in slug_cache:
                    try:
                        slug_cache[tgt_key] = github_heading_slugs(
                            resolved.read_text(encoding="utf-8", errors="replace")
                        )
                    except OSError:
                        slug_cache[tgt_key] = None
                if slug_cache[tgt_key] is not None and frag.lower() not in slug_cache[tgt_key]:
                    warnings.append(
                        f"{rel_doc}:{ln}:{cl} [broken-anchor] Heading anchor not found: `[{diag_label}]({target_url})`"
                    )

        # 2. Hybrid Unicode + KaTeX Typography Check (non-destructive math masking -> exact line:col)
        if not getattr(args, "allow_latex", False):
            strict_zero = bool(getattr(args, "strict_zero_latex", False))
            if strict_zero:
                for m in LATEX_CMD_RE.finditer(prose):
                    latex_hits += 1
                    ln, cl = _pos_to_line_col(line_starts, m.start())
                    shown_cmd = (
                        "<REDACTED>"
                        if _spans_overlap(m.start(), m.end(), forbidden_spans)
                        else f"`{m.group(0)}`"
                    )
                    errors.append(
                        f"{rel_doc}:{ln}:{cl} [latex-strict] LaTeX command {shown_cmd} detected "
                        "(use native Unicode symbols)."
                    )
                if suffix == ".md":
                    seen_spans = set()
                    for rx_in in (DECIMAL_LED_INLINE_MATH_RE, INLINE_DOLLAR_RE):
                        for m in rx_in.finditer(prose):
                            if (m.start(), m.end()) in seen_spans:
                                continue
                            seen_spans.add((m.start(), m.end()))
                            inner = m.group(1)
                            if any(op in inner for op in ("\\", "^", "_", "=", "\\times", "\\rightarrow")):
                                latex_hits += 1
                                ln, cl = _pos_to_line_col(line_starts, m.start())
                                shown_in = (
                                    "<REDACTED>"
                                    if _spans_overlap(m.start(), m.end(), forbidden_spans)
                                    else f"`${inner}$`"
                                )
                                errors.append(
                                    f"{rel_doc}:{ln}:{cl} [latex-strict] Inline LaTeX math {shown_in} detected "
                                    "(use native Unicode)."
                                )
            else:
                math_prose = (
                    DISPLAY_DOLLAR_RE.sub(lambda m: _mask_keep_newlines(m.group(0)), prose)
                    if suffix == ".md"
                    else prose
                )
                if suffix == ".md":
                    def _check_inline(match):
                        nonlocal latex_hits
                        inner = match.group(1).strip()
                        if MULTI_TERM_MATH_RE.search(inner):
                            return _mask_keep_newlines(match.group(0))
                        if LATEX_CMD_RE.search(inner) or TRIVIAL_UNIT_POW_RE.fullmatch(inner):
                            latex_hits += 1
                            ln, cl = _pos_to_line_col(line_starts, match.start())
                            shown_in = (
                                "<REDACTED>"
                                if _spans_overlap(match.start(), match.end(), forbidden_spans)
                                else f"`${inner}$`"
                            )
                            errors.append(
                                f"{rel_doc}:{ln}:{cl} [latex-trivial] Trivial inline LaTeX {shown_in} detected "
                                "(use direct native Unicode symbols; reserve KaTeX for multi-term equations)."
                            )
                        return _mask_keep_newlines(match.group(0))

                    math_prose = DECIMAL_LED_INLINE_MATH_RE.sub(_check_inline, math_prose)
                    math_prose = INLINE_DOLLAR_RE.sub(_check_inline, math_prose)
                for m in LATEX_CMD_RE.finditer(math_prose):
                    latex_hits += 1
                    ln, cl = _pos_to_line_col(line_starts, m.start())
                    shown_cmd = (
                        "<REDACTED>"
                        if _spans_overlap(m.start(), m.end(), forbidden_spans)
                        else f"`{m.group(0)}`"
                    )
                    errors.append(
                        f"{rel_doc}:{ln}:{cl} [latex-raw-macro] Raw LaTeX symbol macro {shown_cmd} "
                        "outside math block (use native Unicode symbols)."
                    )

        # 3. Deprecated Term & Regex Zero-Hit Sweep (occurrence-level file:line:col; skip exact historical files)
        is_historical = logical_doc.name.lower() in HISTORICAL_EXACT_NAMES
        if (compiled_dep_lits or dep_regexes) and not is_historical:
            dep_view = scan_text if (include_fenced and suffix == ".md") else active_inline
            for term, pat in compiled_dep_lits:
                for m in pat.finditer(dep_view):
                    deprecated_hits += 1
                    ln, cl = _pos_to_line_col(line_starts, m.start())
                    snip = _line_snippet(
                        scan_text,
                        line_starts,
                        ln,
                        forbid_res=forbid_res,
                        redaction_tokens=redaction_tokens,
                        forbidden_spans=forbidden_spans,
                    )
                    shown_term = "<REDACTED>" if _spans_overlap(m.start(), m.end(), forbidden_spans) else f"`{term}`"
                    errors.append(f"{rel_doc}:{ln}:{cl} [deprecated-term] {shown_term} | {snip}")
            for rx_src, pat in dep_regexes:
                for m in pat.finditer(dep_view):
                    deprecated_hits += 1
                    ln, cl = _pos_to_line_col(line_starts, m.start())
                    snip = _line_snippet(
                        scan_text,
                        line_starts,
                        ln,
                        forbid_res=forbid_res,
                        redaction_tokens=redaction_tokens,
                        forbidden_spans=forbidden_spans,
                    )
                    overlaps_forbid = _spans_overlap(m.start(), m.end(), forbidden_spans)
                    shown_rx = (
                        "<REDACTED>"
                        if overlaps_forbid
                        else f"`{_redact_diagnostic(rx_src, forbid_res, redaction_tokens)}`"
                    )
                    matched_txt = "<REDACTED>" if overlaps_forbid else f"`{m.group(0)}`"
                    errors.append(
                        f"{rel_doc}:{ln}:{cl} [deprecated-regex] {shown_rx} matched {matched_txt} | {snip}"
                    )

        # 4. Standalone Local User-Path Detection (Advisory default; --check-paths blocks on primary/staged/skills)
        path_hits = _scan_local_paths_in_text(scan_text, rel_doc)
        promote_paths = check_paths and (is_primary_like or origin == "staged_federated" or eff_scope == "skills")
        for ph in path_hits:
            local_path_hits += 1
            abs_start = line_starts[ph["line"] - 1] + ph["col"] - 1
            abs_end = abs_start + len(ph["matched"])
            is_forbid_hit = _spans_overlap(abs_start, abs_end, forbidden_spans) or any(
                ph["matched"] in tok for tok in redaction_tokens
            )
            shown_match = "<REDACTED>" if is_forbid_hit else f"`{ph['matched']}`"
            msg = (
                f"{rel_doc}:{ph['line']}:{ph['col']} [local-path] "
                f"Hardcoded {ph['label']}: {shown_match}"
            )
            if promote_paths:
                errors.append(msg)
            else:
                warnings.append(msg)

    # 5. File-Scoped --must-keep Verification (active non-archived raw text, block unreadable matches)
    if must_keep_rules:
        mk_failures = 0
        for glob_pat, literal in must_keep_rules:
            matched_unreadable = [
                rel_u for rel_u, fname_u in unreadable_primary_records
                if fname_u.lower() not in HISTORICAL_EXACT_NAMES and _match_posix_glob(rel_u, glob_pat)
            ]
            for rel_u in matched_unreadable:
                mk_failures += 1
                errors.append(
                    f"{rel_u} [must-keep-unreadable] Matched target file unreadable while verifying `{literal}`"
                )
            matched_records = [
                (rel_d, fname, raw_t)
                for _k, (rel_d, fname, raw_t) in sorted(primary_text_by_key.items())
                if fname.lower() not in HISTORICAL_EXACT_NAMES and _match_posix_glob(rel_d, glob_pat)
            ]
            if not matched_records and not matched_unreadable:
                mk_failures += 1
                errors.append(
                    f"{glob_pat} [must-keep-unmatched] Glob matched 0 active readable files for `{literal}`"
                )
                continue
            for rel_d, _fname, raw_t in matched_records:
                active_t = _strip_archived_sections(raw_t)
                if literal not in active_t:
                    mk_failures += 1
                    errors.append(
                        f"{rel_d} [must-keep-missing] Required active invariant not found: `{literal}`"
                    )
        if mk_failures == 0:
            passes.append(f"File-scoped --must-keep invariants verified ({len(must_keep_rules)} rules).")

    if broken_links == 0:
        passes.append(
            f"Relative Markdown links verified across {scanned_count} files "
            f"({total_link_occurrences} occurrences / {len(unique_local_links)} unique, 0 broken)."
        )
    if not getattr(args, "allow_latex", False) and latex_hits == 0:
        label = (
            "Zero-LaTeX Math Policy"
            if getattr(args, "strict_zero_latex", False)
            else "Hybrid Unicode + KaTeX Typography"
        )
        passes.append(f"{label} verified (0 raw symbol LaTeX leaks).")
    if (compiled_dep_lits or dep_regexes) and deprecated_hits == 0:
        passes.append(
            f"Deprecated value sweep clean (0 hits for {len(compiled_dep_lits)} literal / "
            f"{len(dep_regexes)} regex rules)."
        )
    if forbid_res and forbid_link_hits == 0:
        passes.append(f"Pre-exclusion forbidden link sweep clean ({len(forbid_res)} rules, 0 hits).")
    if check_paths and local_path_hits == 0:
        passes.append("Local user-path hygiene verified (0 hits under --check-paths).")

    # 6. Exact Raw SHA-256 Distribution Mirror Parity (LOCK_CONCERN-01 + D6 provenance priority)
    raw_typed_mirrors = list(fed_typed_mirrors)
    for pair_str in list(getattr(args, "mirror", None) or []):
        try:
            src_s, dst_s = parse_pair_spec(pair_str, "--mirror")
        except ValueError as exc:
            errors.append(f"--mirror [invalid-pair] {exc}")
            continue
        src_p = Path(src_s) if Path(src_s).is_absolute() else (ws_root / src_s)
        dst_p = Path(dst_s) if Path(dst_s).is_absolute() else (ws_root / dst_s)
        raw_typed_mirrors.append((src_p, dst_p, "explicit", None, None))

    # Auto-detect docs/ -> */docs_reference/ mirrors from UNION of physical disk & --stage-map overlay
    docs_dir = ws_root / "docs"
    ws_res = ws_root.resolve()
    docs_by_name = {}
    if docs_dir.is_dir() and _is_authorized_path(docs_dir, [ws_res], allow_obsidian=include_obsidian):
        for pf in sorted(docs_dir.iterdir()):
            if pf.is_file() and _is_authorized_path(pf, [ws_res], allow_obsidian=include_obsidian):
                docs_by_name[pf.name] = pf
    for _k, ov in sorted(stage_overlay.items(), key=lambda kv: kv[1]["rel"]):
        ov_parts = Path(ov["rel"]).parts
        if len(ov_parts) == 2 and ov_parts[0] == "docs":
            if _is_authorized_path(ov["logical"], [ws_res], allow_obsidian=include_obsidian):
                docs_by_name[ov_parts[1]] = ov["logical"]

    ref_candidates = {}
    for ref_dir in sorted(ws_root.glob("*/docs_reference")):
        if not ref_dir.is_dir() or not _is_authorized_path(ref_dir, [ws_res], allow_obsidian=include_obsidian):
            continue
        for mf in sorted(ref_dir.iterdir()):
            if mf.is_file() and _is_authorized_path(mf, [ws_res], allow_obsidian=include_obsidian):
                ref_candidates[_norm_key(mf)] = (mf.name, mf)
    for _k, ov in sorted(stage_overlay.items(), key=lambda kv: kv[1]["rel"]):
        ov_parts = Path(ov["rel"]).parts
        if len(ov_parts) == 3 and ov_parts[1] == "docs_reference":
            if _is_authorized_path(ov["logical"], [ws_res], allow_obsidian=include_obsidian):
                ref_candidates[_norm_key(ov["logical"])] = (ov_parts[2], ov["logical"])

    for _rk, (m_name, m_logical) in sorted(ref_candidates.items()):
        primary_file = docs_by_name.get(m_name)
        if primary_file is not None:
            raw_typed_mirrors.append((primary_file, m_logical, "auto_doc", ws_res, ws_res))

    mirror_entries = _dedup_typed_mirrors(raw_typed_mirrors)
    mirrors_verified = 0

    for src_p, dst_p, m_kind, src_root, dst_root in mirror_entries:
        if m_kind != "explicit":
            # Pre-read root containment + vault boundary fence for every automatic/skill mirror endpoint
            blocked_escape = False
            skip_vault = False
            for ep, ep_root in ((src_p, src_root), (dst_p, dst_root)):
                try:
                    ep_probe = ep if (ep.exists() or ep.is_symlink()) else ep.parent
                    ep_res = ep_probe.resolve()
                except OSError:
                    errors.append(f"Mirror endpoint resolution failed (blocked): {_rel_label(ep)}")
                    blocked_escape = True
                    break
                if ep_root is not None and ep_res != ep_root and not ep_res.is_relative_to(ep_root):
                    errors.append(f"Mirror endpoint escapes authorized root (blocked): {_rel_label(ep)}")
                    blocked_escape = True
                    break
                in_primary = ep_res == ws_res or ep_res.is_relative_to(ws_res)
                allow_obs_ep = include_obsidian and in_primary
                if not allow_obs_ep and _is_inside_obsidian_vault(ep_res, stop_root=(ws_res if in_primary else None)):
                    skip_vault = True
                    break
            if blocked_escape or skip_vault:
                continue
        src_bytes = _read_overlay_bytes(src_p)
        dst_bytes = _read_overlay_bytes(dst_p)
        if src_bytes is None:
            errors.append(f"Mirror source missing: {src_p}")
            continue
        if dst_bytes is None:
            errors.append(f"Mirror target missing: {dst_p}")
            continue
        mirrors_verified += 1
        src_hash = sha256_raw_bytes(src_bytes)
        dst_hash = sha256_raw_bytes(dst_bytes)
        rel_src = _rel_label(src_p)
        rel_dst = _rel_label(dst_p)
        if src_hash == dst_hash:
            passes.append(f"Mirror SHA-256 parity verified: `{rel_src}` == `{rel_dst}`")
        else:
            rel_dst_parts = {pt.lower() for pt in Path(rel_dst).parts}
            rel_src_parts = {pt.lower() for pt in Path(rel_src).parts}
            in_skill_tree = bool((rel_dst_parts | rel_src_parts) & {"skills", "skills_dormant"})
            if m_kind == "auto_doc" and not in_skill_tree:
                reason = _detect_sanitized_edition(dst_bytes.decode("utf-8", errors="replace"))
                dst_checked = dst_p.suffix.lower() not in {".md", ".html"} or _norm_key(dst_p) in scanned_doc_keys
                if reason and dst_checked:
                    warnings.append(
                        f"{rel_dst} [sanitized-edition-drift] Auto-federated mirror hash drift waived "
                        f"(reason: {reason}): `{rel_src}` ({src_hash[:8]}) != `{rel_dst}` ({dst_hash[:8]})"
                    )
                    continue
            lf_note = ""
            if sha256_lf_normalized_bytes(src_bytes) == sha256_lf_normalized_bytes(dst_bytes):
                lf_note = " (line-ending CRLF vs LF drift)"
            errors.append(
                f"Mirror content drift detected: `{rel_src}` ({src_hash[:8]}) != "
                f"`{rel_dst}` ({dst_hash[:8]}){lf_note}"
            )

    # 7. Opt-In Delegation to Repo-Local scripts/audit_docs.py (workspace-contained, R-14 + CODEX-02)
    local_auditor = ws_root / "scripts" / "audit_docs.py"
    if local_auditor.is_file() and local_auditor.resolve() != Path(__file__).resolve():
        if not getattr(args, "run_repo_audit", False):
            warnings.append(
                "Skipped repo-local `scripts/audit_docs.py` by default "
                "(pass `--run-repo-audit` to execute trusted repo-local auditor)."
            )
        elif not _is_within_any(local_auditor.resolve(), [ws_root.resolve()]):
            errors.append("Repo-local `scripts/audit_docs.py` resolves outside workspace root (blocked).")
        elif os.environ.get("XSYNC_DELEGATED") == "1":
            passes.append(
                "Skipped repo-local `scripts/audit_docs.py` (`XSYNC_DELEGATED=1` recursion guard active)."
            )
        else:
            delegated_env = {**os.environ, "XSYNC_DELEGATED": "1"}
            try:
                proc = subprocess.run(
                    [sys.executable, "-B", str(local_auditor), str(ws_root)],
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

    # Apply centralized redaction to every emitted line & header (CODEX-03)
    ws_disp = str(ws_root)
    if forbid_res or redaction_tokens:
        ws_disp = _redact_diagnostic(ws_disp, forbid_res, redaction_tokens)
        errors = [_redact_diagnostic(e, forbid_res, redaction_tokens) for e in errors]
        warnings = [_redact_diagnostic(w, forbid_res, redaction_tokens) for w in warnings]
        passes = [_redact_diagnostic(p, forbid_res, redaction_tokens) for p in passes]

    print("=" * 70)
    print("XSYNC WORKSPACE DOCUMENTATION AUDIT SCORECARD")
    print("=" * 70)
    print(f"Workspace: {ws_disp}")
    print(f"Scope:     {eff_scope} ({mirrors_verified} mirrors verified)")
    print(
        f"Files:     {len(doc_records)} discovered / {scanned_count} scanned / "
        f"{excluded_count} excluded / {unreadable_count} unreadable (.md / .html)"
    )
    print(f"Links:     {total_link_occurrences} occurrences / {len(unique_local_links)} unique local")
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


class _SafeArgumentParser(argparse.ArgumentParser):
    """ArgumentParser subclass that suppresses raw CLI arg echoes on stderr when --forbid-link-regex is active."""

    def error(self, message):
        has_forbid = any(
            a == "--forbid-link-regex" or a.startswith("--forbid-link-regex=")
            for a in sys.argv[1:]
        )
        if has_forbid:
            self.exit(2, "ERROR: Invalid or unrecognized CLI arguments (run with --help for usage).\n")
        super().error(message)


def main():
    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = _SafeArgumentParser(
        description="Universal Strictly Read-Only Workspace Documentation Auditor (/xsync)"
    )
    parser.add_argument("workspace", nargs="?", default=None, help="Target workspace dir or single .md/.html file")
    parser.add_argument("--root", action="append", default=[], help="Alias for workspace directory or file")
    parser.add_argument(
        "--workspace", dest="workspace_opt", action="append", default=[], help="Alias for workspace directory or file"
    )
    parser.add_argument(
        "--files",
        action="append",
        default=[],
        help="Repeatable or comma-separated explicit files to audit (fail-closed if missing)",
    )
    parser.add_argument(
        "--exclude-glob",
        action="append",
        default=[],
        help="Repeatable workspace-relative POSIX glob to exclude from discovery",
    )
    parser.add_argument(
        "--deprecated",
        action="append",
        default=[],
        help="Repeatable/comma-separated deprecated literals that must have 0 hits (Unicode/Thai-safe)",
    )
    parser.add_argument(
        "--deprecated-regex",
        action="append",
        default=[],
        help="Repeatable Python regex patterns that must have 0 hits",
    )
    parser.add_argument(
        "--deprecated-file",
        action="append",
        default=[],
        help="UTF-8 file with one literal deprecated term per line (# comments ignored, no CSV split)",
    )
    parser.add_argument(
        "--include-fenced",
        action="store_true",
        default=False,
        help="Include fenced code blocks during --deprecated / --deprecated-regex / --deprecated-file checks",
    )
    parser.add_argument(
        "--must-keep",
        action="append",
        default=[],
        help="Repeatable file-scoped active invariant requirement: 'PATH_GLOB::LITERAL'",
    )
    parser.add_argument(
        "--must-keep-file",
        action="append",
        default=[],
        help="UTF-8 file with one 'PATH_GLOB::LITERAL' rule per line (# comments ignored)",
    )
    parser.add_argument(
        "--max-bytes",
        action="append",
        default=[],
        help="Repeatable primary instruction-file byte budget override: 'PATH=BYTES'",
    )
    parser.add_argument(
        "--check-paths",
        action="store_true",
        default=False,
        help="Promote local user-path findings to Blocking on primary/--files/--stage-map/skills targets",
    )
    parser.add_argument(
        "--forbid-link-regex",
        action="append",
        default=[],
        help="Repeatable pre-exclusion regex checked against raw & URL-decoded link destinations (redacted)",
    )
    parser.add_argument(
        "--stage-map",
        action="append",
        default=[],
        help=(
            "Read-only virtual overlay 'STAGED_PATH:INSTALLED_REL' (or '::', or '@manifest.json'; "
            "supports allowlisted federated siblings under --federated)"
        ),
    )
    parser.add_argument(
        "--mirror",
        action="append",
        default=[],
        help="Explicit drive-safe mirror pair 'SRC:DST' (or '::') for exact raw SHA-256 parity",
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
        help="Include directories containing .obsidian/ inside ws_root (only when /xsync /xobsidian is active)",
    )
    parser.add_argument(
        "--federated",
        action="store_true",
        help="Enable 3-Signal Bounded Up-Tree & Cross-Repo Mirror Federation across sibling repos and global skills",
    )
    parser.add_argument(
        "--federated-scope",
        choices=("all", "skills", "docs", "primary"),
        default=None,
        help="Scope federation to all|skills|docs|primary (explicit all|skills|docs auto-enables federation)",
    )
    parser.add_argument(
        "--run-repo-audit",
        action="store_true",
        default=False,
        help="Opt in to execute trusted workspace-contained scripts/audit_docs.py (timeout 60s, XSYNC_DELEGATED=1)",
    )
    args = parser.parse_args()
    sys.exit(audit_workspace(args))


if __name__ == "__main__":
    main()
