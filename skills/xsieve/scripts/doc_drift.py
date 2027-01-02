#!/usr/bin/env python3
"""XSieve v3.0 Tier 0 doc auditor: deterministic doc-vs-code drift and spec-readiness signals.

Zero model calls (`output_tokens: 0`), stdlib only. Two modes:

* ``doc_drift``      Extract checkable claims from Markdown (backticked file paths, script ``--flags``,
                     and ``symbol()`` references) and verify each against the live tree and Python AST.
* ``spec_readiness`` Score structural readiness signals of a spec/plan (non-goals, concrete file
                     targets, failure conditions, verification, decisions, undefined acronyms).

Anything that cannot be decided deterministically is reported as ``unresolved`` so a caller can
escalate only those spans to ``laya_triage.py --mode contradiction`` or a System 2 reviewer.
"""
import sys

sys.dont_write_bytecode = True

import argparse  # noqa: E402
import ast  # noqa: E402
import builtins  # noqa: E402
import difflib  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
import tempfile  # noqa: E402
from pathlib import Path  # noqa: E402

__version__ = "3.1.0"

SKIP_DIRS = {".git", ".pytest_cache", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".obsidian"}
FILE_EXTS = "py|md|json|jsonl|ps1|sh|cs|toml|yaml|yml|txt|js|ts|csv|cfg|ini|html"
FILE_RE = re.compile(r"^(?!https?://)[\w.\-/]*[\w\-]\.(?:" + FILE_EXTS + r")$")
MD_LINK_PY_RE = re.compile(r"\[[^\]]*\]\(([^)\s#?]+\.py)(?:[#?][^)]*)?\)")
FLAG_RE = re.compile(r"(?<![\w-])--[a-z][a-z0-9-]*")
SYMBOL_RE = re.compile(r"^([A-Za-z_][\w.]*)\(")
CODE_SPAN_RE = re.compile(r"`([^`\n]+)`")
LEADING_DOTSLASH_RE = re.compile(r"^(?:\./)+")
COMMON_ACRONYMS = {
    "API", "URL", "CLI", "JSON", "HTTP", "HTTPS", "CSV", "PDF", "UI", "OS", "GPU", "CPU", "SQL", "ID", "MD",
    "LF", "CRLF", "UTF", "RAM", "VRAM", "PR", "CI", "SSOT", "TODO", "README", "YAML", "HTML", "CSS", "MCP",
    "GUI", "IDE", "SDK", "KB", "MB", "GB",
}
# Basenames too generic to infer a move from (a match elsewhere says nothing about this claim).
GENERIC_BASENAMES = {
    "readme.md", "skill.md", "index.md", "changelog.md", "license", "license.md", "__init__.py", "main.py",
    "setup.py", "metadata.txt", "config.json", "package.json", "requirements.txt", "pyproject.toml",
}
# Historical release logs permanently cite retired paths/flags; excluded by default unless --include-history.
HISTORY_FILENAMES = {"changelog.md", "history.md", "release_notes.md"}
BLOCKING_STATUSES = ("missing", "moved", "renamed")


def _iter_files(root: Path, suffixes):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            if name.lower().endswith(suffixes):
                yield Path(dirpath) / name


def _strip_fences(text: str) -> str:
    return re.sub(r"(`{3,}|~{3,})[\s\S]*?\1", lambda m: "\n" * m.group(0).count("\n"), text)


def _extract_script_flags(src: str, tree: ast.AST) -> set:
    """Extract CLI --flags from string literals plus argparse --help and BooleanOptionalAction --no-*."""
    flags = set(re.findall(r"[\"'](--[a-z][a-z0-9-]*)[\"']", src))
    uses_argparse = "ArgumentParser" in src or "argparse" in src
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func_name = node.func.attr if isinstance(node.func, ast.Attribute) else (
            node.func.id if isinstance(node.func, ast.Name) else ""
        )
        if func_name == "ArgumentParser":
            uses_argparse = True
        if func_name != "add_argument":
            continue
        uses_argparse = True
        is_bool_opt = False
        for kw in node.keywords:
            if kw.arg == "action":
                val = kw.value
                act_name = val.attr if isinstance(val, ast.Attribute) else (
                    val.id if isinstance(val, ast.Name) else ""
                )
                if act_name == "BooleanOptionalAction":
                    is_bool_opt = True
        if is_bool_opt:
            for arg in node.args:
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    if arg.value.startswith("--") and not arg.value.startswith("--no-"):
                        flags.add(arg.value)
                        flags.add("--no-" + arg.value[2:])
    if uses_argparse:
        flags.add("--help")
    return flags


def build_index(root: Path) -> dict:
    """Index repo files by relative path and basename, plus Python symbols and CLI flags per script."""
    rel_paths, basenames, symbols, modules, script_flags = set(), {}, set(), set(), {}
    for path in _iter_files(root, tuple("." + e for e in FILE_EXTS.split("|"))):
        rel = path.relative_to(root).as_posix()
        rel_paths.add(rel)
        basenames.setdefault(path.name, []).append(rel)
        if path.suffix != ".py":
            continue
        modules.add(path.stem)
        try:
            src = path.read_text(encoding="utf-8", errors="replace")
            tree = ast.parse(src)
        except (OSError, SyntaxError, ValueError, RecursionError, MemoryError):
            continue
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                symbols.add(node.name)
        script_flags[rel] = _extract_script_flags(src, tree)
    for k in basenames:
        basenames[k].sort()
    symbols_by_len = {}
    for sym in sorted(symbols):
        symbols_by_len.setdefault(len(sym), []).append(sym)
    return {"rel_paths": rel_paths, "basenames": basenames, "symbols": symbols,
            "symbols_by_len": symbols_by_len, "modules": modules, "script_flags": script_flags}


def _resolve_file(token: str, doc: Path, root: Path, index: dict):
    """Return (status, resolved_rel) for a file-path claim."""
    clean = LEADING_DOTSLASH_RE.sub("", token)
    for base in (doc.parent, root):
        try:
            candidate = (base / token).resolve()
            if candidate.is_file():
                try:
                    return "ok", candidate.relative_to(root.resolve()).as_posix()
                except ValueError:
                    return "ok", candidate.as_posix()
        except OSError:
            continue
    hits = sorted(
        r for r in index["rel_paths"]
        if r == clean or r.endswith("/" + clean) or ("/" in r and clean.endswith("/" + r))
    )
    if hits:
        return "ok", hits[0]
    moved = index["basenames"].get(Path(clean).name)
    if moved and Path(clean).name.lower() not in GENERIC_BASENAMES:
        return "moved", moved[0]
    return "unresolved", None


def _flag_finding(doc_rel, lineno, flag, scripts, index, ambiguous):
    uniq_scripts = list(dict.fromkeys(scripts))
    known = set().union(*(index["script_flags"].get(s, set()) for s in uniq_scripts)) if uniq_scripts else set()
    if flag in known:
        status = "ok"
    else:
        status = "unresolved" if ambiguous or not uniq_scripts else "missing"
    return {"doc": doc_rel, "line": lineno, "kind": "flag", "claim": f"{flag} ({', '.join(uniq_scripts) or '?'})",
            "status": status, "resolved": None}


def _near_symbol(name: str, index: dict, cache: dict):
    """Cached length-bounded difflib lookup for deterministic rename hints."""
    if name in cache:
        return cache[name]
    lo = max(1, int(len(name) * 0.72))
    hi = int(len(name) * 1.38) + 1
    cands = []
    for length in range(lo, hi + 1):
        cands.extend(index["symbols_by_len"].get(length, ()))
    near = difflib.get_close_matches(name, cands, n=1, cutoff=0.85)
    cache[name] = near[0] if near else None
    return cache[name]


def audit_doc_drift(root: Path, docs) -> list:
    index = build_index(root)
    findings = []
    builtin_names = set(dir(builtins))
    near_cache = {}
    for doc in docs:
        doc_rel = doc.relative_to(root).as_posix()
        try:
            raw_text = doc.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            findings.append({"doc": doc_rel, "line": 0, "kind": "doc", "claim": doc_rel,
                             "status": "unresolved", "resolved": f"unreadable: {exc}"})
            continue
        text = _strip_fences(raw_text)
        for lineno, line in enumerate(text.splitlines(), 1):
            spans = CODE_SPAN_RE.findall(line)
            line_scripts, line_unresolved_script = [], False
            bare_flags, detached_multi_flags = set(), set()
            # Include Markdown-linked .py scripts on the same line so bare flags aren't misattributed.
            for link_target in MD_LINK_PY_RE.findall(line):
                st, res = _resolve_file(link_target, doc, root, index)
                if st == "ok" and res:
                    line_scripts.append(res)
                else:
                    line_unresolved_script = True
            for span in spans:
                parts = span.split()
                if not parts:
                    continue
                if len(parts) > 1:
                    # Command span: flags belong to the script named in it, or to a foreign tool (skip).
                    cmd_scripts = [p for p in parts if p.endswith(".py") and FILE_RE.match(p) and "<" not in p]
                    if cmd_scripts:
                        resolved_scripts = []
                        for token in cmd_scripts:
                            status, resolved = _resolve_file(token, doc, root, index)
                            if status == "ok" and resolved:
                                resolved_scripts.append(resolved)
                                line_scripts.append(resolved)
                            else:
                                line_unresolved_script = True
                        for flag in sorted(set(FLAG_RE.findall(span))):
                            findings.append(_flag_finding(doc_rel, lineno, flag, resolved_scripts, index,
                                                          len(resolved_scripts) != len(cmd_scripts)))
                    elif parts[0].startswith("--"):
                        # Multi-token flag-only span (e.g. `--mode x --profile auto`) without a script in the span:
                        # verify if known on line scripts, otherwise keep unresolved instead of false-blaming.
                        detached_multi_flags.update(FLAG_RE.findall(span))
                    continue
                token = parts[0]
                if "<" in token:
                    continue
                if token.startswith("--"):
                    bare_flags.update(FLAG_RE.findall(token))
                    continue
                if FILE_RE.match(token):
                    status, resolved = _resolve_file(token, doc, root, index)
                    findings.append({"doc": doc_rel, "line": lineno, "kind": "file",
                                     "claim": token, "status": status, "resolved": resolved})
                    if token.endswith(".py"):
                        if status == "ok" and resolved:
                            line_scripts.append(resolved)
                        else:
                            line_unresolved_script = True
                    continue
                m_sym = SYMBOL_RE.match(token)
                if m_sym:
                    sym_parts = m_sym.group(1).split(".")
                    name, head = sym_parts[-1], sym_parts[0]
                    if len(sym_parts) > 1 and head not in index["modules"]:
                        continue  # external module (stdlib or third-party): not ours to verify
                    if len(sym_parts) == 1 and name in builtin_names:
                        continue
                    if name in index["symbols"]:
                        status, hint = "ok", None
                    else:
                        near = _near_symbol(name, index, near_cache)
                        # A near-identical repo symbol suggests a rename; otherwise it may be a host/external API.
                        status, hint = ("renamed", near) if near else ("unresolved", None)
                    findings.append({"doc": doc_rel, "line": lineno, "kind": "symbol",
                                     "claim": token, "status": status, "resolved": hint})
            # Bare `--flag` spans are only attributable when exactly one unique resolved script sits on the line.
            uniq_line_scripts = list(dict.fromkeys(line_scripts))
            ambiguous = line_unresolved_script or len(uniq_line_scripts) != 1
            for flag in sorted(bare_flags):
                findings.append(_flag_finding(doc_rel, lineno, flag, uniq_line_scripts, index, ambiguous))
            for flag in sorted(detached_multi_flags - bare_flags):
                findings.append(_flag_finding(doc_rel, lineno, flag, uniq_line_scripts, index, ambiguous=True))
    return findings


def score_spec_readiness(doc: Path) -> dict:
    try:
        raw = doc.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return {"doc": doc.name, "score": 0.0, "signals": {}, "missing": ["unreadable"],
                "undefined_acronyms": [], "undefined_acronyms_per_1k_words": 0.0, "error": str(exc)}
    prose = CODE_SPAN_RE.sub(" ", _strip_fences(raw))
    headings = "\n".join(re.findall(r"^#{1,6}\s+(.+)$", raw, re.M))
    signals = {
        "non_goals": bool(re.search(r"non-?goals|out of scope|not in scope", headings + prose, re.I)),
        "file_targets": any(FILE_RE.match(s.strip()) for s in CODE_SPAN_RE.findall(raw)),
        "failure_conditions": bool(re.search(r"fails? (?:if|when)|failure condition|re-?plan if|abort if|rollback",
                                             raw, re.I)),
        "verification": bool(re.search(r"verification|acceptance criteria|red\s*(?:→|->)\s*green|test plan",
                                       raw, re.I)),
        "decisions": bool(re.search(r"decision|trade-?offs?|alternatives? considered", raw, re.I)),
    }
    words = max(1, len(re.findall(r"\w+", prose)))
    acronyms = set(re.findall(r"\b[A-Z][A-Z0-9]{1,5}\b", prose)) - COMMON_ACRONYMS
    undefined = sorted(a for a in acronyms
                       if not re.search(r"\(\s*" + re.escape(a) + r"\s*\)|\*\*" + re.escape(a) + r"\*\*|^"
                                        + re.escape(a) + r"\s*[:—-]", raw, re.M))
    density = round(1000 * len(undefined) / words, 2)
    base = sum(signals.values()) / len(signals)
    score = round(max(0.0, base - min(0.2, density / 50)), 3)
    return {"doc": doc.name, "score": score, "signals": signals, "missing": [k for k, v in signals.items() if not v],
            "undefined_acronyms": undefined[:20], "undefined_acronyms_per_1k_words": density}


def _collect_docs(root: Path, pattern: str, include_history: bool = False):
    if root.is_file():
        return [root]
    return sorted(
        p for p in root.glob(pattern)
        if p.is_file()
        and not (SKIP_DIRS & set(p.parts))
        and (include_history or p.name.lower() not in HISTORY_FILENAMES)
    )


def run_self_test() -> bool:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "scripts").mkdir()
        (root / ".github" / "workflows").mkdir(parents=True)
        (root / ".github" / "workflows" / "ci.yml").write_text("name: ci\n", encoding="utf-8")
        (root / "scripts" / "tool.py").write_text(
            "import argparse\n\ndef run_job():\n    pass\n\nclass Engine:\n    pass\n\n"
            "p = argparse.ArgumentParser()\np.add_argument('--profile')\n"
            "p.add_argument('--cache', action=argparse.BooleanOptionalAction)\n", encoding="utf-8")
        (root / "scripts" / "other.py").write_text("FLAGS = ['--mode']\n", encoding="utf-8")
        (root / "docs").mkdir()
        (root / "docs" / "guide.md").write_text(
            "# Guide\nRun `scripts/tool.py` with `--profile`, `--help`, `--no-cache`, and `--ghost`.\n"
            "Call `run_job()`, `run_jobb()`, and host `parallel()`; `os.replace()` and `len()` are external.\n"
            "See `tool.py`, `old/tool.py`, `nowhere.md`, `profile/README.md`, `repo/scripts/tool.py`, "
            "`.github/workflows/ci.yml`.\n"
            "Both `scripts/tool.py` and `scripts/other.py` accept `--mode`.\n"
            "`scripts/tool.py` with `ext/unknown.py` takes `--weird`.\n"
            "Search with `rg --hidden`; run `tool.py --profile fast --nope` too.\n"
            "Detached `--mode fast --foreign auto` alongside `scripts/tool.py` stays unresolved.\n"
            "Command `scripts/other.py RUN` plus `scripts/tool.py` and `--unowned` is ambiguous.\n"
            "Linked [other.py](../scripts/other.py) plus `scripts/tool.py` and `--mode` is ok.\n"
            "```\n`scripts/fenced_only.py`\n```\n",
            encoding="utf-8")
        (root / "README.md").write_text("# Root\n", encoding="utf-8")
        (root / "CHANGELOG.md").write_text("# Changelog\nRetired `old/tool.py`.\n", encoding="utf-8")
        assert all(p.name != "CHANGELOG.md" for p in _collect_docs(root, "**/*.md")), "CHANGELOG not skipped"
        assert any(p.name == "CHANGELOG.md" for p in _collect_docs(root, "**/*.md", include_history=True))

        found = {(f["kind"], f["claim"]): f["status"] for f in audit_doc_drift(root, [root / "docs" / "guide.md"])}
        expect = {
            ("file", "scripts/tool.py"): "ok", ("flag", "--profile (scripts/tool.py)"): "ok",
            ("flag", "--help (scripts/tool.py)"): "ok", ("flag", "--no-cache (scripts/tool.py)"): "ok",
            ("flag", "--ghost (scripts/tool.py)"): "missing", ("symbol", "run_job()"): "ok",
            ("symbol", "run_jobb()"): "renamed", ("symbol", "parallel()"): "unresolved",
            ("file", "tool.py"): "ok", ("file", "old/tool.py"): "moved", ("file", "nowhere.md"): "unresolved",
            ("file", "profile/README.md"): "unresolved", ("file", "repo/scripts/tool.py"): "ok",
            ("file", ".github/workflows/ci.yml"): "ok",
            ("flag", "--mode (scripts/tool.py, scripts/other.py)"): "ok",
            ("flag", "--weird (scripts/tool.py)"): "unresolved",
            ("flag", "--nope (scripts/tool.py)"): "missing",
            ("flag", "--foreign (scripts/tool.py)"): "unresolved",
            ("flag", "--unowned (scripts/other.py, scripts/tool.py)"): "unresolved",
            ("flag", "--mode (scripts/other.py, scripts/tool.py)"): "ok",
        }
        assert not any(k[1].startswith("--hidden") for k in found), "foreign-command flag attributed"
        for key, status in expect.items():
            assert found.get(key) == status, f"doc_drift {key}: expected {status}, got {found.get(key)}"
        assert ("symbol", "os.replace()") not in found and ("symbol", "len()") not in found, "external FP"
        assert ("file", "scripts/fenced_only.py") not in found, "fenced code leaked into claims"

        (root / "good.md").write_text(
            "# Plan\n## Non-Goals\nNone.\n## Decision Log\nTrade-offs listed.\nTargets: `scripts/tool.py`.\n"
            "Re-plan if the probe fails.\n## Verification\nRun tests. The **SLA** stays fixed.\n", encoding="utf-8")
        (root / "thin.md").write_text("# Idea\nWe should improve the QZX pipeline with BRV.\n", encoding="utf-8")
        good, thin = score_spec_readiness(root / "good.md"), score_spec_readiness(root / "thin.md")
        assert good["score"] == 1.0 and not good["missing"], good
        assert thin["score"] < 0.2 and {"QZX", "BRV"} <= set(thin["undefined_acronyms"]), thin
    print(f"doc_drift.py v{__version__} --self-test: ALL PASSED (file/moved/unresolved, .github dot-prefix, "
          "help/BooleanOptionalAction, multi-flag/link/cmd ambiguity, history skip, fences, spec_readiness)")
    return True


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="XSieve v3.0 Tier 0 doc-vs-code drift and spec-readiness auditor")
    parser.add_argument("root", nargs="?", default=".", help="Repository root (or a single .md file)")
    parser.add_argument("--mode", choices=["doc_drift", "spec_readiness"], default="doc_drift")
    parser.add_argument("--docs", default="**/*.md", help="Glob (relative to root) selecting Markdown docs")
    parser.add_argument("--include-history", action="store_true",
                        help="Also scan CHANGELOG.md / HISTORY.md / RELEASE_NOTES.md (skipped by default)")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    parser.add_argument("--strict", action="store_true",
                        help="doc_drift: exit 1 when any claim is missing, moved, or renamed")
    parser.add_argument("--self-test", action="store_true", help="Run the built-in regression suite and exit")
    args = parser.parse_args()
    if args.self_test:
        return 0 if run_self_test() else 1

    try:
        target = Path(args.root).resolve()
        if not target.exists():
            print(f"error: target path does not exist: {target}", file=sys.stderr)
            return 2
        root = target.parent if target.is_file() else target
        docs = _collect_docs(target, args.docs, include_history=args.include_history)
        if args.mode == "spec_readiness":
            results = [score_spec_readiness(d) for d in docs]
            if args.json:
                print(json.dumps({"mode": "spec_readiness", "version": __version__, "results": results}, indent=2))
            else:
                for r in sorted(results, key=lambda x: x["score"]):
                    undef = r["undefined_acronyms"][:6]
                    print(f"{r['score']:.3f}  {r['doc']}  missing={r['missing']} undefined={undef}")
            return 0

        findings = audit_doc_drift(root, docs)
    except OSError as exc:
        print(f"error: I/O failure during doc_drift: {exc}", file=sys.stderr)
        return 2

    counts = {}
    for f in findings:
        counts[f["status"]] = counts.get(f["status"], 0) + 1
    if args.json:
        print(json.dumps({"mode": "doc_drift", "version": __version__, "docs": len(docs), "counts": counts,
                          "findings": [f for f in findings if f["status"] != "ok"]}, indent=2))
    else:
        for f in findings:
            if f["status"] != "ok":
                hint = f" -> {f['resolved']}" if f.get("resolved") and f["status"] in ("moved", "renamed") else ""
                print(f"{f['status']:10s} {f['kind']:6s} {f['doc']}#L{f['line']}  {f['claim']}{hint}")
        print(f"docs={len(docs)} counts={counts}")
    blocking = sum(counts.get(s, 0) for s in BLOCKING_STATUSES)
    return 1 if args.strict and blocking else 0


if __name__ == "__main__":
    sys.exit(main())
