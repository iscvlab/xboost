# -*- coding: utf-8 -*-
"""
Universal Package, Upstream PR & Release Pre-Flight Audit Engine (/xpublish).
Performs secret, privacy, security, Flake8 quality, diff-scoped PR hygiene,
and platform-specific audits prior to releasing to GitHub, QGIS, Food4Rhino, or Upstream PRs.
"""

import sys
import os
import re
import ast
import json
import argparse
import subprocess
import configparser
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Set, Tuple
from urllib.parse import unquote

try:
    import tomllib
except ImportError:
    tomllib = None

# Prevent bytecode debris in audited directories
sys.dont_write_bytecode = True

# ---------------------------------------------------------------------------
# High-Entropy & API Key Patterns
# ---------------------------------------------------------------------------
SECRET_PATTERNS = [
    ("AWS Access Key ID", re.compile(r"(?i)\b(AKIA[0-9A-Z]{16})\b")),
    (
        "GitHub Personal Access Token",
        re.compile(r"\b(ghp_[0-9a-zA-Z]{36}|gho_[0-9a-zA-Z]{36}|github_pat_[0-9a-zA-Z_]{82})\b")
    ),
    ("OpenAI API Key", re.compile(r"\b(sk-[a-zA-Z0-9]{20,}|sk-proj-[a-zA-Z0-9_\-]{20,})\b")),
    ("Anthropic API Key", re.compile(r"\bsk-ant-[a-zA-Z0-9\-_]{20,}\b")),
    ("Google API Key", re.compile(r"\b(AIza[0-9A-Za-z\-_]{35})\b")),
    ("Slack API Token", re.compile(r"\b(xox[baprs]-[0-9a-zA-Z]{10,48})\b")),
    ("HuggingFace Token", re.compile(r"\b(hf_[0-9a-zA-Z]{34,})\b")),
    ("PyPI API Token", re.compile(r"\b(pypi-AgEIcHlwaS5vcmc[0-9a-zA-Z_\-]{50,})\b")),
    ("GitLab Personal Access Token", re.compile(r"\b(glpat-[0-9a-zA-Z_\-]{20,})\b")),
    ("NPM Access Token", re.compile(r"\b(npm_[0-9a-zA-Z]{36})\b")),
    ("Stripe Live Secret Key", re.compile(r"\b(sk_live_[0-9a-zA-Z]{24,})\b")),
    ("SendGrid API Key", re.compile(r"\b(SG\.[a-zA-Z0-9_\-]{22}\.[a-zA-Z0-9_\-]{43})\b")),
    (
        "Discord Webhook URL",
        re.compile(r"https:\/\/(?:ptb\.|canary\.)?discord(?:app)?\.com\/api\/webhooks\/\d+\/[A-Za-z0-9_\-]+")
    ),
    ("RSA/SSH Private Key", re.compile(r"-----BEGIN (?:RSA|OPENSSH|DSA|EC|PGP) PRIVATE KEY-----")),
    (
        "Database Connection String",
        re.compile(r"(?i)\b(?:postgres|postgresql|mysql|mongodb\+srv):\/\/[^:\s]+:[^@\s]+@[^\s/]+")
    ),
    (
        "Generic Secret Assignment",
        re.compile(
            r"(?i)\b(api[_-]?key|secret[_-]?key|auth[_-]?token|bearer[_-]?token|"
            r"private[_-]?key|db[_-]?password|client[_-]?secret)\s*[:=]\s*[\"']([a-zA-Z0-9_\-\.]{12,})[\"']"
        )
    ),
]

# ---------------------------------------------------------------------------
# Machine-Specific Path Patterns (Portability / PII)
# ---------------------------------------------------------------------------
PATH_PATTERNS = [
    ("Windows Absolute User Path", re.compile(r"(?i)\b([a-z]:[/\\]users[/\\](?!<)[a-zA-Z0-9_\-\.]+)")),
    (
        "macOS Absolute User Path",
        re.compile(r"(?:^|[\s\"'`=:(])(?<![a-zA-Z]:)(/Users/(?!<|shared\b|runner\b)[a-zA-Z0-9_\-\.]+/)"),
    ),
    ("Linux Absolute Home Path", re.compile(r"(?:^|[\s\"'`=:(])(/home/(?!<)[a-zA-Z0-9_\-\.]+)")),
]

EXCLUDED_PATH_ALLOWLIST = {
    "<user>", "<username>", "<your_username>", "users/default", "default/python/plugins", "users/...", "users\\..."
}

# ---------------------------------------------------------------------------
# Packaging Debris & Forbidden Extensions
# ---------------------------------------------------------------------------
FORBIDDEN_FILES = {
    ".ds_store", "thumbs.db", "desktop.ini"
}
FORBIDDEN_EXTS = {".pyc", ".pyo", ".pyd", ".swp", ".bak", ".tmp"}
_NATIVE_BINARY_EXTS = {
    ".exe", ".dll", ".so", ".dylib", ".pdb", ".o", ".obj", ".a", ".lib", ".msi", ".dmg", ".appimage",
}
_ARCHIVE_EXTS = {".zip", ".tgz", ".7z", ".whl", ".nupkg"}
_ARCHIVE_WARN_BYTES = 1024 * 1024  # 1 MiB
_CODE_EXTS = {
    ".py", ".rs", ".cs", ".js", ".ts", ".jsx", ".tsx",
    ".c", ".cc", ".cpp", ".h", ".go", ".java", ".kt", ".r", ".jl",
}
_WRAPPER_ALLOW = {"gradle-wrapper.jar", "maven-wrapper.jar"}

PLACEHOLDER_GIT_AUTHORS = {
    "user", "admin", "administrator", "root", "ubuntu", "runner", "default", "owner", "pc", "desktop"
}

ANCESTRY_MAX_COMMITS = 200
ANCESTRY_MAX_PATCH_BYTES = 5 * 1024 * 1024  # 5 MiB

_SENSITIVE_EXACT_FILENAMES = {
    ".env",
    "id_rsa",
    "id_ed25519",
    "id_ecdsa",
    "id_dsa",
    "credentials.json",
    "client_secret.json",
    "service_account.json",
    "service-account.json",
    ".npmrc",
    ".pypirc",
    ".netrc",
    "secrets.json",
    "secrets.yaml",
    "secrets.yml",
    "secrets.toml",
    "secrets.env",
    "token.json",
    "tokens.json",
}
_SENSITIVE_KEY_EXTS = {".pem", ".key", ".p12", ".pfx", ".jks", ".keystore", ".kdbx"}
_SENSITIVE_CONFIG_EXTS = {
    "", ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf", ".env", ".txt", ".xml", ".properties", ".dat",
}
_SENSITIVE_ENV_ALLOW_SUFFIXES = (".example", ".sample", ".template", ".dist", ".defaults", ".schema")
_SENSITIVE_NAME_EXCLUDES = ("example", "sample", "template", "dummy", "mock", "fixture", "tokenizer")
_SENSITIVE_EXCLUDED_DIRS = {
    "test", "tests", "doc", "docs", "example", "examples", "sample", "samples", "fixture", "fixtures",
}
_SENSITIVE_STEM_TOKENS = (
    "secret", "token", "credential", "apikey", "api_key", "private_key", "passwd", "password",
)


class AuditResult:
    def __init__(self):
        self.passed = True
        self.blocking_errors = []
        self.warnings = []
        self.checks_run = 0
        self.files_scanned = 0

    def add_blocking(self, msg: str, file_path: str = "", line_no: int = 0):
        self.passed = False
        prefix = f"[{file_path}:{line_no}] " if file_path and line_no else (f"[{file_path}] " if file_path else "")
        self.blocking_errors.append(f"{prefix}{msg}")

    def add_warning(self, msg: str, file_path: str = "", line_no: int = 0):
        prefix = f"[{file_path}:{line_no}] " if file_path and line_no else (f"[{file_path}] " if file_path else "")
        self.warnings.append(f"{prefix}{msg}")


def scan_line_for_secrets_and_paths(
    line: str,
    file_str: str,
    line_no: int,
    result: AuditResult,
    context_prefix: str = "",
):
    """Inspect a single line of text for secrets, tokens, or hardcoded machine user paths."""
    clean_line = line.strip()
    if clean_line.startswith("#") and "pattern" in clean_line.lower():
        return

    for label, pat in SECRET_PATTERNS:
        for match in pat.finditer(clean_line):
            matched_val = match.group(0)
            low_val = matched_val.lower()
            if label == "Generic Secret Assignment" and any(
                ph in low_val
                for ph in (
                    "your_",
                    "_here",
                    "placeholder",
                    "example",
                    "dummy",
                    "changeme",
                    "replace_",
                    "xxxx",
                    "todo",
                )
            ):
                continue
            masked = matched_val[:4] + "..." + matched_val[-4:] if len(matched_val) > 8 else "***"
            result.add_blocking(f"{context_prefix}Potential {label} detected: `{masked}`", file_str, line_no)

    for label, pat in PATH_PATTERNS:
        for match in pat.finditer(clean_line):
            matched_path = match.group(1).lower()
            if not any(allowed in matched_path for allowed in EXCLUDED_PATH_ALLOWLIST):
                result.add_blocking(
                    f"{context_prefix}Hardcoded absolute machine user path ({label}): `{match.group(1)}`",
                    file_str,
                    line_no,
                )


def audit_file_content(path: Path, result: AuditResult, allowed_lines: Set[int] = None):
    """Scan file lines for secrets, credentials, and hardcoded absolute machine paths."""
    try:
        content = path.read_text(encoding="utf-8", errors="ignore")
    except Exception as e:
        result.add_warning(f"Unable to read file: {e}", str(path))
        return

    for idx, line in enumerate(content.splitlines(), 1):
        if allowed_lines is not None and idx not in allowed_lines:
            continue
        scan_line_for_secrets_and_paths(line, str(path), idx, result)


def audit_python_ast(path: Path, result: AuditResult, allowed_lines: Set[int] = None):
    """Parse Python AST to detect dangerous security calls, shell injection, and broad exception passes."""
    try:
        source = path.read_text(encoding="utf-8", errors="ignore")
        tree = ast.parse(source, filename=str(path))
    except SyntaxError as e:
        result.add_blocking(f"Python SyntaxError: {e.msg}", str(path), e.lineno or 0)
        return

    lines = source.splitlines()

    def in_scope(lineno: int) -> bool:
        return allowed_lines is None or lineno in allowed_lines

    class SecurityVisitor(ast.NodeVisitor):
        def visit_Call(self, node):
            if in_scope(getattr(node, "lineno", 0)):
                # 1. Check eval / exec / compile / __import__
                if isinstance(node.func, ast.Name) and node.func.id in {"eval", "exec", "compile", "__import__"}:
                    result.add_blocking(
                        f"Dangerous dynamic code execution call: `{node.func.id}()`", str(path), node.lineno
                    )

                # 2. Check os.system, os.popen, posix.system
                if isinstance(node.func, ast.Attribute):
                    if node.func.attr in {"system", "popen"}:
                        if isinstance(node.func.value, ast.Name) and node.func.value.id in {"os", "posix"}:
                            result.add_blocking(
                                f"Insecure `{node.func.value.id}.{node.func.attr}()` invocation. "
                                f"Use parameterized `subprocess.run(..., shell=False)`",
                                str(path), node.lineno
                            )

                # 3. Check subprocess shell=True
                if isinstance(node.func, ast.Attribute) and node.func.attr in {
                    "Popen", "run", "call", "check_call", "check_output"
                }:
                    for kw in node.keywords:
                        if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                            result.add_blocking(
                                "Subprocess execution with `shell=True` (Shell Injection risk)", str(path), node.lineno
                            )

                # 4. Check unsafe deserialization (pickle / shelve / marshal)
                if isinstance(node.func, ast.Attribute):
                    if node.func.attr in {"load", "loads"} and isinstance(node.func.value, ast.Name) and (
                        node.func.value.id in {"pickle", "_pickle", "marshal"}
                    ):
                        result.add_blocking(
                            f"Insecure deserialization with `{node.func.value.id}` (Arbitrary Code Execution risk)",
                            str(path), node.lineno
                        )
                    elif (
                        node.func.attr == "mktemp" and isinstance(node.func.value, ast.Name)
                        and node.func.value.id == "tempfile"
                    ):
                        result.add_blocking(
                            "Insecure `tempfile.mktemp()` (Symlink race condition risk). "
                            "Use `NamedTemporaryFile` or `mkstemp`", str(path), node.lineno
                        )
                    elif node.func.attr in {
                        "VirtualAlloc", "VirtualAllocEx", "WriteProcessMemory", "CreateRemoteThread"
                    }:
                        result.add_blocking(
                            f"High-risk memory injection API call detected: `{node.func.attr}`", str(path), node.lineno
                        )

                # 5. Check outbound network sockets / HTTP requests
                if isinstance(node.func, ast.Attribute):
                    if node.func.attr in {"urlopen", "get", "post", "put", "delete", "connect"} and (
                        isinstance(node.func.value, ast.Name)
                    ):
                        if node.func.value.id in {"requests", "urllib", "httpx", "aiohttp", "socket"}:
                            result.add_warning(
                                f"Network outbound call `{node.func.value.id}.{node.func.attr}()` detected. "
                                "Ensure this call is user-authorized, HTTPS-only, and transmits no private telemetry.",
                                str(path), node.lineno
                            )

            self.generic_visit(node)

        def visit_ExceptHandler(self, node):
            if in_scope(getattr(node, "lineno", 0)):
                if node.body and len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
                    end_line = getattr(node.body[0], "lineno", node.lineno)
                    span_lines = lines[max(0, node.lineno - 1): min(len(lines), end_line)]
                    if not any("# nosec" in ln for ln in span_lines):
                        is_broad = False
                        if node.type is None:
                            is_broad = True
                        elif isinstance(node.type, ast.Name) and node.type.id in {"Exception", "BaseException"}:
                            is_broad = True

                        if is_broad:
                            result.add_warning(
                                "Broad `except Exception: pass` without `# nosec B110` or logging",
                                str(path),
                                node.lineno,
                            )

            self.generic_visit(node)

    visitor = SecurityVisitor()
    visitor.visit(tree)


def audit_flake8(target: Path, result: AuditResult, scoped_lines_by_file: Dict[Path, Set[int]] = None):
    """Audit project code quality using Flake8 (optionally scoped to PR diff lines)."""
    target_resolved = target.resolve()
    flake8_cfg = target_resolved / ".flake8"
    if not flake8_cfg.exists():
        parent_cfg = target_resolved.parent / ".flake8"
        if parent_cfg.exists():
            flake8_cfg = parent_cfg

    cmd = [sys.executable, "-m", "flake8"]
    if flake8_cfg.exists():
        cmd.append(f"--config={flake8_cfg.resolve()}")

    if scoped_lines_by_file is not None:
        py_targets = []
        for p in scoped_lines_by_file.keys():
            if p.suffix.lower() == ".py" and p.exists():
                try:
                    py_targets.append(p.resolve().relative_to(target_resolved).as_posix())
                except ValueError:
                    py_targets.append(str(p))
        if not py_targets:
            return
        cmd.extend(py_targets)
    else:
        cmd.append(".")

    try:
        proc = subprocess.run(
            cmd,
            cwd=str(target_resolved),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        output = (proc.stdout or "").strip()

        if proc.returncode != 0 and output:
            kept = 0
            for line in output.splitlines():
                clean = line.strip()
                if not clean:
                    continue
                if scoped_lines_by_file is not None:
                    m = re.match(r"^(.*?):(\d+):(\d+):\s*(.*)$", clean)
                    if m:
                        raw_p = Path(m.group(1))
                        fpath = raw_p.resolve() if raw_p.is_absolute() else (target_resolved / raw_p).resolve()
                        lno = int(m.group(2))
                        allowed = scoped_lines_by_file.get(fpath)
                        if allowed is not None and lno not in allowed:
                            continue
                kept += 1
                result.add_blocking(f"Flake8 Style/Lint Violation: {clean}")
            if kept == 0 and scoped_lines_by_file is not None:
                print("  ✓ Diff-Scoped Flake8 Audit: 100% CLEAN on modified lines")
        elif proc.returncode == 0:
            print("  ✓ Flake8 Code Quality Audit: 100% CLEAN (0 violations)")
    except FileNotFoundError:
        result.add_warning(
            "Flake8 module not installed in current Python environment. Run: pip install flake8"
        )
    except Exception as e:
        result.add_warning(f"Flake8 audit failed to run: {e}")


def parse_unified_diff_added_lines(target: Path, diff_text: str) -> Dict[Path, Set[int]]:
    """Parse `git diff -U0` output to map each modified file to its set of added/modified line numbers."""
    added_by_file: Dict[Path, Set[int]] = {}
    current_file: Path = None
    hunk_re = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")

    for raw_line in diff_text.splitlines():
        if raw_line.startswith("+++ b/"):
            rel_path = raw_line[6:].strip()
            current_file = (target / rel_path).resolve()
            added_by_file.setdefault(current_file, set())
        elif raw_line.startswith("+++ /dev/null"):
            current_file = None
        elif raw_line.startswith("Binary files ") and raw_line.endswith(" differ"):
            m_bin = re.match(r"^Binary files .+ and b/(.+) differ$", raw_line)
            if m_bin:
                rel_path = m_bin.group(1).strip()
                bin_file = (target / rel_path).resolve()
                added_by_file.setdefault(bin_file, set())
            current_file = None
        elif current_file is not None and raw_line.startswith("@@ "):
            m = hunk_re.match(raw_line)
            if m:
                start_line = int(m.group(1))
                count = int(m.group(2)) if m.group(2) is not None else 1
                for lno in range(start_line, start_line + count):
                    added_by_file[current_file].add(lno)

    return added_by_file


def _init_pr_body_from_template(target: Path, out_path: Path) -> bool:
    """
    Discover the upstream repository's PR template (`PULL_REQUEST_TEMPLATE.md` > `.github/PULL_REQUEST_TEMPLATE/*.md`)
    and write a clean, comment-stripped starter markdown file to `out_path` (UTF-8, LF) ready to fill in.
    Returns True if an upstream template was found, False if fallback skeleton was generated.
    """
    pr_templates, gov_files = _discover_pr_templates_and_governance(target)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if pr_templates:
        # Prefer default single template or first file if directory has multiple
        chosen = pr_templates[0]
        raw = chosen.read_text(encoding="utf-8", errors="replace")
        # Strip HTML comments while preserving markdown headings and checkboxes cleanly
        cleaned = re.sub(r"<!--.*?-->", "", raw, flags=re.DOTALL)
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip() + "\n"
        out_path.write_bytes(cleaned.replace("\r\n", "\n").encode("utf-8"))
        rel_tmpl = chosen.resolve().relative_to(target.resolve()).as_posix()
        headings, total_cb, _ = _extract_template_structure(cleaned)
        print(
            f"📝 Initialized PR body starter `{out_path}` from upstream template `{rel_tmpl}` "
            f"(Headings: {headings if headings else '(none)'}, Checkboxes: {total_cb})."
        )
        if len(pr_templates) > 1:
            alts = [p.resolve().relative_to(target.resolve()).as_posix() for p in pr_templates]
            print(f"  ℹ️  Multiple templates detected ({alts}); picked `{rel_tmpl}`.")
        return True

    fallback = (
        "## Description\n\n"
        "<!-- No .github/pull_request_template.md found; match recent merged PRs and CONTRIBUTING.md -->\n\n"
        "## Related Issue(s)\n\n"
        "Part of #\n"
    )
    out_path.write_bytes(fallback.encode("utf-8"))
    rel_govs = [g.resolve().relative_to(target.resolve()).as_posix() for g in gov_files]
    print(
        f"📝 No upstream PR template found; wrote fallback starter `{out_path}`. "
        f"Check recent merged PRs (`gh pr list --state merged -L 5`) and governance docs ({rel_govs})."
    )
    return False


def _discover_pr_templates_and_governance(target: Path) -> Tuple[List[Path], List[Path]]:
    """Discover upstream PR templates and governance files (case-insensitive) in a repository."""
    pr_templates: List[Path] = []
    gov_files: List[Path] = []
    seen_tmpl: Set[Path] = set()
    seen_gov: Set[Path] = set()

    candidate_dirs = [target, target / ".github", target / "docs"]
    for cdir in candidate_dirs:
        if not cdir.exists() or not cdir.is_dir():
            continue
        try:
            for item in sorted(cdir.iterdir()):
                low = item.name.lower()
                if item.is_file():
                    if low in {"pull_request_template.md", "pull_request_template.txt"}:
                        resolved = item.resolve()
                        if resolved not in seen_tmpl:
                            seen_tmpl.add(resolved)
                            pr_templates.append(item)
                    elif low in {
                        "contributing.md",
                        "contributing.rst",
                        "ai_policy.md",
                        ".pre-commit-config.yaml",
                    }:
                        resolved = item.resolve()
                        if resolved not in seen_gov:
                            seen_gov.add(resolved)
                            gov_files.append(item)
                elif item.is_dir() and low == "pull_request_template":
                    for sub in sorted(item.glob("*.md")):
                        resolved = sub.resolve()
                        if resolved not in seen_tmpl:
                            seen_tmpl.add(resolved)
                            pr_templates.append(sub)
        except OSError:
            continue
    return pr_templates, gov_files


def _extract_template_structure(md_text: str) -> Tuple[List[str], int, int]:
    """
    Strip HTML comments (`<!-- ... -->`) and fenced code blocks (`BG-1`), then extract:
    - Markdown headings (`^#{1,4}\\s+(.+)$`)
    - Total task-list checkboxes (`- [ ]` or `- [x]`)
    - Checked task-list checkboxes (`- [x]`)
    """
    no_comments = re.sub(r"<!--.*?-->", "", md_text, flags=re.DOTALL)
    clean_text = re.sub(r"```.*?```", "", no_comments, flags=re.DOTALL)
    headings: List[str] = []
    for m in re.finditer(r"(?m)^#{1,4}\s+(.+?)\s*$", clean_text):
        h = m.group(1).strip().rstrip(":").strip()
        if h:
            headings.append(h)
    total_cb = len(re.findall(r"(?m)^\s*[-*+]\s*\[[ xX]\]", clean_text))
    checked_cb = len(re.findall(r"(?m)^\s*[-*+]\s*\[[xX]\]", clean_text))
    return headings, total_cb, checked_cb


def audit_pr_diff_invariants(
    target: Path,
    result: AuditResult,
    base_ref: str = "",
    skip_flake8: bool = False,
    pr_body_path: str = "",
):
    """
    Execute diff-scoped Upstream PR pre-flight audit (`--platform pr`):
    1. Verify git repository & clean untracked worktree (`git status --porcelain`).
    2. Verify Git author identity is not an OS placeholder (`User`, `Admin`, `root`, `ubuntu`, `localhost`),
       check commit timestamp freshness (`AuthorDate` vs `CommitDate` skew `> 24h`, `BG-4`), and check
       `author.name` consistency across the last 50 commits by the same email (`BG-5`).
    3. Resolve diff (`base_ref`, working tree changes, or `HEAD~1..HEAD`) and inspect added lines (`+`) only.
    4. Block accidental CRLF line-ending injection or `100644 -> 100755` executable mode flips.
    5. Run diff-scoped Secret, Machine-Path, Python AST Security, and Flake8 checks on touched lines/files.
    6. Discover upstream PR templates (`.github/pull_request_template.md`, etc.)
       and verify `--pr-body` parity (`BG-1..BG-3`).
    """
    git_dir = target / ".git"
    if not git_dir.exists():
        result.add_blocking(
            "Target directory is not a Git repository (`.git` missing for `--platform pr`)", str(target)
        )
        return

    # 1. Check untracked worktree debris (`git status --porcelain`)
    st_proc = subprocess.run(
        ["git", "-C", str(target), "status", "--porcelain"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    for st_line in (st_proc.stdout or "").splitlines():
        if st_line.startswith("?? "):
            untracked = st_line[3:].strip()
            result.add_blocking(
                f"Untracked unignored file in worktree: `{untracked}`. "
                "Remove scratch debris or stage intentionally before shipping PR.",
                str(target / untracked),
            )

    # 2. Check Git author identity, timestamp freshness (BG-4), and author.name consistency (BG-5)
    author_proc = subprocess.run(
        ["git", "-C", str(target), "log", "-1", "--format=%an|%ae|%at|%ct"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    author_out = (author_proc.stdout or "").strip()
    if "|" in author_out:
        parts = [p.strip() for p in author_out.split("|")]
        author_name = parts[0] if len(parts) > 0 else ""
        author_email = parts[1] if len(parts) > 1 else ""
        at_str = parts[2] if len(parts) > 2 else ""
        ct_str = parts[3] if len(parts) > 3 else ""

        if author_name.lower() in PLACEHOLDER_GIT_AUTHORS:
            result.add_blocking(
                f"Git commit author name `{author_name}` is an unconfigured OS placeholder. "
                "Set `git config user.name` to your real identity before pushing.",
                str(target),
            )
        if not author_email or "@" not in author_email or author_email.lower().endswith(("@localhost", "@example.com")):
            result.add_blocking(
                f"Git commit author email `{author_email}` is invalid or local-only. "
                "Set `git config user.email` to your GitHub-linked email before pushing.",
                str(target),
            )

        # BG-4: Advisory check for stale AuthorDate vs CommitDate (>24h skew after rebasing older local branch)
        if at_str.isdigit() and ct_str.isdigit():
            at_ts, ct_ts = int(at_str), int(ct_str)
            if abs(ct_ts - at_ts) > 86400:
                days_skew = abs(ct_ts - at_ts) / 86400.0
                result.add_warning(
                    f"Commit timestamp skew detected: AuthorDate and CommitDate differ by {days_skew:.1f} days "
                    "(>24h, common after rebasing an older local commit). Unless preserving cherry-pick/co-author "
                    "provenance, run `git commit --amend --reset-author --no-edit` before pushing.",
                    str(target),
                )

        # BG-5: Bounded git log -n 50 check for author.name consistency under the same author.email
        if author_email and "@" in author_email:
            hist_proc = subprocess.run(
                ["git", "-C", str(target), "log", "-n", "50", f"--author={author_email}", "--format=%an"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
            prior_names = {
                n.strip()
                for n in (hist_proc.stdout or "").splitlines()
                if n.strip() and n.strip() != author_name
            }
            if prior_names:
                result.add_warning(
                    f"Git commit author.name `{author_name}` differs from prior commit(s) under `{author_email}` "
                    f"in this repository ({sorted(prior_names)}). Verify `git config user.name` matches your "
                    "established contributor identity.",
                    str(target),
                )

    # 3. Determine diff base and capture unified diff (`-U0`)
    diff_range_args: List[str] = []
    if base_ref:
        diff_range_args.append(base_ref)
    else:
        # Check if there are staged or unstaged changes against HEAD; otherwise compare HEAD~1..HEAD
        wt_proc = subprocess.run(
            ["git", "-C", str(target), "diff", "--name-only", "HEAD"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        if (wt_proc.stdout or "").strip():
            diff_range_args.append("HEAD")
        else:
            diff_range_args.extend(["HEAD~1", "HEAD"])

    diff_cmd = ["git", "-C", str(target), "diff", "-U0"] + diff_range_args

    diff_proc = subprocess.run(
        diff_cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    diff_text = diff_proc.stdout or ""
    added_by_file = parse_unified_diff_added_lines(target, diff_text)
    rc_am, out_am = _run_git_text(target, ["diff", "--name-only", "--diff-filter=AM"] + diff_range_args)
    if rc_am == 0 and out_am:
        for rel_am in out_am.splitlines():
            clean_am = rel_am.strip()
            if clean_am:
                added_by_file.setdefault((target / clean_am).resolve(), set())
    result.files_scanned = len(added_by_file)

    # 4. Check accidental file-mode flips (`100644 -> 100755`) & CRLF injection in touched files
    cur_diff_file = ""
    old_mode = ""
    for raw_line in diff_text.splitlines():
        if raw_line.startswith("diff --git "):
            parts = raw_line.split(" b/")
            cur_diff_file = parts[-1].strip() if len(parts) > 1 else ""
            old_mode = ""
        elif raw_line.startswith("old mode "):
            old_mode = raw_line.split()[-1].strip()
        elif raw_line.startswith("new mode "):
            new_mode = raw_line.split()[-1].strip()
            if old_mode == "100644" and new_mode == "100755" and not cur_diff_file.endswith(".sh"):
                result.add_blocking(
                    f"Accidental executable file-mode flip (`100644 -> 100755`) on `{cur_diff_file}`",
                    str(target / cur_diff_file),
                )

    content_suffixes = {
        ".py", ".txt", ".md", ".json", ".yml", ".yaml", ".ini", ".cs",
        ".xml", ".html", ".env", ".ps1", ".sh", ".toml", ".cfg", ".conf",
    }

    for fpath, line_set in added_by_file.items():
        if not fpath.exists() or not fpath.is_file():
            continue
        fname = fpath.name.lower()
        if fname in FORBIDDEN_FILES or fpath.suffix.lower() in FORBIDDEN_EXTS or fname.startswith("scratch"):
            result.add_blocking(f"Forbidden build or scratch artifact in PR diff: `{fpath.name}`", str(fpath))

        try:
            rel_posix = fpath.resolve().relative_to(target.resolve()).as_posix()
        except ValueError:
            rel_posix = fpath.name
        if (
            fname not in _WRAPPER_ALLOW
            and not _is_test_or_fixture_path(rel_posix)
            and not _is_git_lfs_pointer(fpath)
        ):
            if _is_native_binary_path(fpath):
                result.add_blocking(
                    f"Compiled native binary added or modified in PR diff: `{rel_posix}`. "
                    "Remove compiled binaries from source diffs.",
                    str(fpath),
                )
            elif _is_archive_path(fpath):
                try:
                    arc_size = fpath.stat().st_size
                except OSError:
                    arc_size = 0
                if arc_size > _ARCHIVE_WARN_BYTES:
                    result.add_warning(
                        f"Large archive ({arc_size / (1024 * 1024):.2f} MiB > 1 MiB) added or modified in PR diff: "
                        f"`{rel_posix}`. Distribute large archives via Release assets or Git LFS.",
                        str(fpath),
                    )

        # Check accidental CRLF injection on text files (compare against base blob EOL)
        if fpath.suffix.lower() in content_suffixes and fpath.suffix.lower() != ".ps1":
            try:
                raw_bytes = fpath.read_bytes()
                if b"\r\n" in raw_bytes:
                    rel_git = fpath.resolve().relative_to(target.resolve()).as_posix()
                    ref_for_blob = base_ref if base_ref else "HEAD"
                    blob_proc = subprocess.run(
                        ["git", "-C", str(target), "show", f"{ref_for_blob}:{rel_git}"],
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        check=False,
                    )
                    base_has_crlf = blob_proc.returncode == 0 and (b"\r\n" in (blob_proc.stdout or b""))
                    eol_proc = subprocess.run(
                        ["git", "-C", str(target), "ls-files", "--eol", "--", rel_git],
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        check=False,
                    )
                    eol_out = (eol_proc.stdout or "").strip()
                    index_is_lf = "i/lf" in eol_out
                    if not base_has_crlf and not index_is_lf:
                        result.add_blocking(
                            "CRLF (`\\r\\n`) line endings injected into LF-based file. "
                            "Normalize to LF (`\\n`) before PR push.",
                            str(fpath),
                        )
            except OSError as exc:
                result.add_warning(f"Unable to inspect line endings: {exc}", str(fpath))

        if fpath.suffix.lower() in content_suffixes or fname in {".env", "env"}:
            audit_file_content(fpath, result, allowed_lines=line_set)

        if fpath.suffix.lower() == ".py" and not fname.startswith("test_"):
            audit_python_ast(fpath, result, allowed_lines=line_set)
        elif fpath.suffix.lower() == ".py":
            # Still verify valid Python syntax on test files
            try:
                ast.parse(fpath.read_text(encoding="utf-8", errors="ignore"), filename=str(fpath))
            except SyntaxError as e:
                result.add_blocking(f"Python SyntaxError in test file: {e.msg}", str(fpath), e.lineno or 0)

    if not skip_flake8 and added_by_file:
        print("🔍 Checking Diff-Scoped Flake8 code quality on modified lines...")
        audit_flake8(target, result, scoped_lines_by_file=added_by_file)

    # 6. Discover upstream PR templates & governance docs and verify --pr-body parity (BG-1..BG-3)
    pr_templates, gov_files = _discover_pr_templates_and_governance(target)
    if gov_files:
        rel_govs = [g.resolve().relative_to(target.resolve()).as_posix() for g in gov_files]
        print(f"📜 Upstream Governance Docs detected: {', '.join(rel_govs)}")

    if pr_templates:
        tmpl_meta = []
        for tmpl_path in pr_templates:
            try:
                t_text = tmpl_path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                t_text = ""
            t_headings, t_total_cb, _ = _extract_template_structure(t_text)
            rel_tmpl = tmpl_path.resolve().relative_to(target.resolve()).as_posix()
            tmpl_meta.append((tmpl_path, rel_tmpl, t_headings, t_total_cb))
            print(
                f"📋 Upstream PR Template detected: `{rel_tmpl}` | "
                f"Required Headings: {t_headings if t_headings else '(none)'} | "
                f"Checkboxes: {t_total_cb}"
            )

        if pr_body_path:
            pr_body_file = Path(pr_body_path).resolve()
            if not pr_body_file.exists() or not pr_body_file.is_file():
                result.add_blocking(
                    f"Specified `--pr-body` file does not exist: `{pr_body_file}`", str(pr_body_file)
                )
            else:
                try:
                    body_text = pr_body_file.read_text(encoding="utf-8", errors="replace")
                except OSError as exc:
                    body_text = ""
                    result.add_warning(f"Could not read `--pr-body` file: {exc}", str(pr_body_file))

                body_headings, body_total_cb, body_checked_cb = _extract_template_structure(body_text)
                body_headings_lower = {h.lower() for h in body_headings}

                # BG-2: Match against the single template with highest heading overlap
                best_match = max(
                    tmpl_meta,
                    key=lambda item: (
                        sum(1 for h in item[2] if h.lower() in body_headings_lower) / max(len(item[2]), 1),
                        -len(item[2]),
                    ),
                )
                _, best_rel, best_headings, best_total_cb = best_match
                missing_headings = [h for h in best_headings if h.lower() not in body_headings_lower]

                if missing_headings:
                    result.add_warning(
                        f"PR body (`{pr_body_file.name}`) is missing upstream PR template heading(s) from "
                        f"`{best_rel}`: {missing_headings}. Match owner PR template structure (`PULL_REQUEST_TEMPLATE` "
                        "takes precedence over `CONTRIBUTING.md` prose).",
                        str(pr_body_file),
                    )

                # BG-3: Non-mutually-exclusive checkbox parity
                if best_total_cb > 0:
                    if body_total_cb < best_total_cb:
                        result.add_warning(
                            f"PR body (`{pr_body_file.name}`) has fewer task-list checkboxes ({body_total_cb}) than "
                            f"upstream template `{best_rel}` ({best_total_cb}). Preserve all owner checklist items.",
                            str(pr_body_file),
                        )
                    if body_checked_cb == 0:
                        result.add_warning(
                            f"PR body (`{pr_body_file.name}`) has 0 checked boxes (`- [x]`) out of {best_total_cb} "
                            f"checklist items required by `{best_rel}`.",
                            str(pr_body_file),
                        )

                if not missing_headings and (
                    best_total_cb == 0 or (body_total_cb >= best_total_cb and body_checked_cb > 0)
                ):
                    print(
                        f"  ✓ Upstream PR Template Parity (`{best_rel}`): 100% COMPLIANT "
                        f"({len(best_headings)} headings matched, {body_checked_cb}/{body_total_cb} checkboxes checked)"
                    )
        else:
            print(
                "  ℹ️  Tip: Pass `--pr-body <draft_pr_body.md>` to verify your PR description headings and "
                "checkboxes against the upstream owner's PR template before opening/updating the PR."
            )
    elif pr_body_path:
        pr_body_file = Path(pr_body_path).resolve()
        if not pr_body_file.exists() or not pr_body_file.is_file():
            result.add_blocking(
                f"Specified `--pr-body` file does not exist: `{pr_body_file}`", str(pr_body_file)
            )
        else:
            print(
                "  ℹ️  No `.github/pull_request_template.md` found in repo; inspect recent merged PRs "
                "(`gh pr list --state merged -L 5`) and `CONTRIBUTING.md` for owner format conventions."
            )

    # BG-6: Non-blocking advisory for bare `#1..#99` ordinal/rank tokens in `--pr-body`
    # that GitHub/GitLab auto-link to unrelated upstream issues.
    if pr_body_path:
        pr_body_file = Path(pr_body_path).resolve()
        if pr_body_file.exists() and pr_body_file.is_file():
            _audit_pr_body_bare_autolinks(pr_body_file, result)

    # 7. Public-Push Commit Ancestry Gate (`<ancestry_base>..HEAD`)
    audit_commit_ancestry(target, result, platform="pr", base_ref=base_ref)


def _run_git_text(target: Path, args: List[str]) -> Tuple[int, str]:
    """Run a read-only git command with UTF-8 safe decoding and return (returncode, stdout)."""
    try:
        proc = subprocess.run(
            ["git", "-c", "core.quotepath=false", "-C", str(target)] + args,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        return proc.returncode, proc.stdout or ""
    except OSError:
        return 127, ""


def _is_sensitive_deleted_path(rel_path: str) -> bool:
    """Return True if a deleted git path matches a credential, key, or secret config file."""
    norm = rel_path.replace("\\", "/").strip()
    if not norm:
        return False
    parts = [p.lower() for p in norm.split("/") if p]
    if not parts:
        return False
    basename = parts[-1]
    parent_dirs = set(parts[:-1])
    ext = Path(basename).suffix.lower()

    if basename == ".env":
        return True
    if basename.startswith(".env."):
        return not any(basename.endswith(sfx) for sfx in _SENSITIVE_ENV_ALLOW_SUFFIXES)

    if basename in _SENSITIVE_EXACT_FILENAMES:
        return True

    if ext in _SENSITIVE_KEY_EXTS:
        return not any(m in basename for m in ("example", "sample", "template", "dummy", "mock", "fixture"))

    if ext in _SENSITIVE_CONFIG_EXTS and not (parent_dirs & _SENSITIVE_EXCLUDED_DIRS):
        if any(m in basename for m in _SENSITIVE_NAME_EXCLUDES):
            return False
        if basename.startswith("test_") or "_test." in basename or ".test." in basename:
            return False
        stem = basename[:-len(ext)] if ext else basename
        if any(tok in stem for tok in _SENSITIVE_STEM_TOKENS):
            return True

    return False


def audit_commit_ancestry(
    target_dir: Path,
    result: AuditResult,
    platform: str = "github",
    base_ref: str = "",
) -> None:
    """
    Public-Push Commit Ancestry Gate (`<ancestry_base>..HEAD`) for `--platform pr` and `--platform github`.
    1. Resolves `<ancestry_base>` via explicit `base_ref` or `git merge-base HEAD <ref>` across
       `@{upstream}`, `origin/main`, `origin/master`, `main`, `master`.
    2. Blocks deleted sensitive/credential files in ancestry (`git log --diff-filter=D`).
    3. Blocks secrets and hardcoded Dual-OS machine user paths on added (`+`) lines across all
       unpushed commits in `<ancestry_base>..HEAD` (bounded at 200 commits / 5 MiB patch).
    4. Emits a concise Advisory notice when `> 1` unpushed commits were audited under `--platform github`
       or `--platform pr` without an explicit `--base-ref` (reminding to branch cleanly off `R_pub/<base>`).
    """
    target = Path(target_dir).resolve()
    plat = (platform or "github").lower()
    explicit_base = (base_ref or "").strip()

    rc_wt, out_wt = _run_git_text(target, ["rev-parse", "--is-inside-work-tree"])
    if rc_wt != 0 or out_wt.strip().lower() != "true":
        return

    rc_head, out_head = _run_git_text(target, ["rev-parse", "--verify", "--quiet", "HEAD^{commit}"])
    if rc_head != 0 or not out_head.strip():
        return
    head_sha = out_head.strip()

    _, branch_out = _run_git_text(target, ["rev-parse", "--abbrev-ref", "HEAD"])
    current_branch = branch_out.strip()

    ancestry_base = ""
    base_label = ""
    n_commits = 0

    if explicit_base:
        rc_ref, out_ref = _run_git_text(target, ["rev-parse", "--verify", "--quiet", f"{explicit_base}^{{commit}}"])
        if rc_ref != 0 or not out_ref.strip():
            result.add_warning(
                f"Explicit `--base-ref` (`{explicit_base}`) could not be resolved for commit-ancestry audit.",
                str(target),
            )
            return
        ref_sha = out_ref.strip()
        if ref_sha == head_sha:
            return
        rc_mb, out_mb = _run_git_text(target, ["merge-base", "HEAD", ref_sha])
        cand_base = out_mb.strip() if rc_mb == 0 and out_mb.strip() else ref_sha
        if cand_base == head_sha:
            return
        rc_cnt, out_cnt = _run_git_text(target, ["rev-list", "--count", f"{cand_base}..HEAD"])
        if rc_cnt != 0 or not out_cnt.strip().isdigit() or int(out_cnt.strip()) == 0:
            return
        ancestry_base = cand_base
        base_label = explicit_base
        n_commits = int(out_cnt.strip())
    else:
        candidate_refs = ("@{upstream}", "origin/main", "origin/master", "main", "master")
        for cand in candidate_refs:
            rc_ref, out_ref = _run_git_text(target, ["rev-parse", "--verify", "--quiet", f"{cand}^{{commit}}"])
            if rc_ref != 0 or not out_ref.strip():
                continue
            ref_sha = out_ref.strip()
            if ref_sha == head_sha:
                if cand == "@{upstream}" and current_branch in {"main", "master"}:
                    return
                continue
            rc_mb, out_mb = _run_git_text(target, ["merge-base", "HEAD", ref_sha])
            if rc_mb != 0 or not out_mb.strip():
                continue
            mb_sha = out_mb.strip()
            if mb_sha == head_sha:
                continue
            rc_cnt, out_cnt = _run_git_text(target, ["rev-list", "--count", f"{mb_sha}..HEAD"])
            if rc_cnt == 0 and out_cnt.strip().isdigit() and int(out_cnt.strip()) > 0:
                ancestry_base = mb_sha
                base_label = cand
                n_commits = int(out_cnt.strip())
                break

    if not ancestry_base or n_commits <= 0:
        return

    rev_range = f"{ancestry_base}..HEAD"
    blocking_before = len(result.blocking_errors)

    # (a) Deleted sensitive/credential files in commit ancestry
    del_cmd = [
        "log",
        "--diff-filter=D",
        "--name-only",
        "--format=COMMIT:%h",
        f"-n{ANCESTRY_MAX_COMMITS}",
        rev_range,
    ]
    rc_del, out_del = _run_git_text(target, del_cmd)
    if rc_del == 0 and out_del:
        cur_sha = ""
        seen_del: Set[Tuple[str, str]] = set()
        for raw_line in out_del.splitlines():
            ln = raw_line.strip()
            if not ln:
                continue
            if ln.startswith("COMMIT:"):
                cur_sha = ln.split(":", 1)[1].strip()
                continue
            if cur_sha and _is_sensitive_deleted_path(ln):
                key = (cur_sha, ln)
                if key not in seen_del:
                    seen_del.add(key)
                    result.add_blocking(
                        f"Commit ancestry ({cur_sha}): deleted sensitive/credential file `{ln}` remains "
                        f"recoverable in unpushed Git history (`{base_label}..HEAD`). Rewrite history or "
                        "re-branch cleanly off `R_pub/<base>` before pushing.",
                        ln,
                    )

    # (b) Leaked secrets & hardcoded machine user paths on added lines across ancestor commits
    if n_commits > ANCESTRY_MAX_COMMITS:
        result.add_warning(
            f"Commit ancestry audit capped at the most recent {ANCESTRY_MAX_COMMITS} of {n_commits} commits "
            f"in `{base_label}..HEAD`. Pass a narrower `--base-ref` to inspect older commits.",
            str(target),
        )

    patch_cmd = [
        "git",
        "-c",
        "core.quotepath=false",
        "-C",
        str(target),
        "log",
        "-p",
        "--no-color",
        "--no-ext-diff",
        "-U0",
        f"-n{ANCESTRY_MAX_COMMITS}",
        "--format=COMMIT_ANCESTRY_MARKER:%h",
        rev_range,
    ]
    hunk_re = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")
    bytes_read = 0
    patch_truncated = False
    cur_sha = ""
    cur_file = ""
    in_binary = False
    in_hunk = False
    cur_new_line = 0

    try:
        proc = subprocess.Popen(
            patch_cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        try:
            if proc.stdout is not None:
                for raw_bytes in proc.stdout:
                    bytes_read += len(raw_bytes)
                    if bytes_read > ANCESTRY_MAX_PATCH_BYTES:
                        patch_truncated = True
                        break
                    line = raw_bytes.decode("utf-8", errors="replace").rstrip("\r\n")
                    if line.startswith("COMMIT_ANCESTRY_MARKER:"):
                        cur_sha = line.split(":", 1)[1].strip()
                        cur_file = ""
                        in_binary = False
                        in_hunk = False
                        cur_new_line = 0
                    elif line.startswith("diff --git "):
                        cur_file = ""
                        in_binary = False
                        in_hunk = False
                        cur_new_line = 0
                    elif line == "GIT binary patch" or (
                        line.startswith("Binary files ") and line.endswith(" differ")
                    ):
                        in_binary = True
                        in_hunk = False
                    elif line.startswith("+++ b/"):
                        cur_file = line[6:]
                        in_hunk = False
                    elif line.startswith('+++ "b/') and line.endswith('"'):
                        cur_file = line[7:-1]
                        in_hunk = False
                    elif line.startswith("+++ /dev/null"):
                        cur_file = ""
                        in_hunk = False
                    elif not in_binary and cur_file and line.startswith("@@ "):
                        m = hunk_re.match(line)
                        if m:
                            cur_new_line = int(m.group(1))
                            in_hunk = True
                    elif in_hunk and not in_binary and cur_file:
                        if line.startswith("+") and not line.startswith("+++ "):
                            added_text = line[1:]
                            if len(added_text) <= 65536:
                                scan_line_for_secrets_and_paths(
                                    added_text,
                                    cur_file,
                                    cur_new_line,
                                    result,
                                    context_prefix=f"Commit ancestry ({cur_sha}): ",
                                )
                            cur_new_line += 1
                        elif line.startswith(" "):
                            cur_new_line += 1
                        elif line.startswith("-") or line.startswith("\\"):
                            pass
                        else:
                            in_hunk = False
        finally:
            if patch_truncated:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=3)
            if proc.stdout is not None:
                proc.stdout.close()
            if not patch_truncated:
                proc.wait(timeout=10)
    except OSError as exc:
        result.add_warning(f"Commit ancestry patch scan could not execute: {exc}", str(target))

    if patch_truncated:
        max_mb = ANCESTRY_MAX_PATCH_BYTES // (1024 * 1024)
        result.add_warning(
            f"Commit ancestry patch scan capped at {max_mb} MiB in `{base_label}..HEAD`. "
            "Inspect remaining commits manually or pass a narrower `--base-ref`.",
            str(target),
        )

    # (c) Multi-commit unpushed ancestry advisory notice
    if n_commits > 1 and (plat == "github" or (plat == "pr" and not explicit_base)):
        result.add_warning(
            f"Multi-commit unpushed ancestry audited: {n_commits} commits in `{base_label}..HEAD` "
            f"(base `{ancestry_base[:7]}`). If descended from a private or embargoed lineage, "
            "re-branch cleanly off the public remote base (`R_pub/<base>`) before pushing.",
            str(target),
        )

    ancestry_blocking = len(result.blocking_errors) - blocking_before
    if ancestry_blocking == 0:
        print(f"  ✓ Commit Ancestry Gate (`{base_label}..HEAD`, {n_commits} commit(s)): 100% CLEAN")
    else:
        print(
            f"  ❌ Commit Ancestry Gate (`{base_label}..HEAD`, {n_commits} commit(s)): "
            f"{ancestry_blocking} blocking finding(s)"
        )


_PR_EXPLICIT_REF_RE = re.compile(
    r"(?i)(?:fix(?:es|ed)?|close[sd]?|resolve[sd]?|part\s+of|address(?:es|ed)?|"
    r"see|ref(?:erences?)?|issue|pr|pull|revert(?:s|ed)?|duplicate\s+of|"
    r"depends\s+on|related\s+to|from|in)\s*$"
)
_PR_BARE_AUTOLINK_RE = re.compile(r"(?<![A-Za-z0-9_/&])#([1-9]\d?)(?![0-9A-Fa-f\w])")


def _audit_pr_body_bare_autolinks(pr_body_file: Path, result: AuditResult):
    """BG-6: Warn (Advisory only) on bare `#1..#99` prose tokens in PR bodies."""
    try:
        raw = pr_body_file.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return

    cleaned = re.sub(r"<!--[\s\S]*?-->", "", raw)
    cleaned = re.sub(r"(`{3,}|~{3,})[\s\S]*?\1", "", cleaned)
    cleaned = re.sub(r"`[^`\n]+`", "", cleaned)
    cleaned = re.sub(r"\[[^\]]*\]\([^)]*\)", "", cleaned)
    cleaned = re.sub(r"https?://\S+", "", cleaned)

    flagged_tokens = []
    for match in _PR_BARE_AUTOLINK_RE.finditer(cleaned):
        prefix = cleaned[max(0, match.start() - 32):match.start()]
        if _PR_EXPLICIT_REF_RE.search(prefix):
            continue
        tok = f"#{match.group(1)}"
        if tok not in flagged_tokens:
            flagged_tokens.append(tok)

    if flagged_tokens:
        sample = ", ".join(flagged_tokens[:6])
        result.add_warning(
            f"PR body (`{pr_body_file.name}`) contains bare 1-2 digit `#N` prose token(s) "
            f"({sample}) outside code spans/links that GitHub/GitLab auto-link to unrelated "
            "upstream issues. Write `1st/2nd/3rd` or wrap rank markers in backticks (`` `#1` ``).",
            str(pr_body_file),
        )


def audit_qgis_metadata(path: Path, result: AuditResult):
    """Audit QGIS metadata.txt for interpolation syntax, required fields, and versions."""
    if not path.exists():
        result.add_blocking("Missing mandatory `metadata.txt` for QGIS plugin", str(path))
        return

    content = path.read_text(encoding="utf-8", errors="ignore")

    for line_no, line in enumerate(content.splitlines(), 1):
        if "%" in line:
            unescaped = re.search(r"(?<!%)%(?!%)", line)
            if unescaped and not line.strip().startswith("#"):
                result.add_blocking(
                    "Unescaped `%` character in metadata.txt will cause QGIS server `InterpolationSyntaxError`. "
                    "Use `percent` or `%%`",
                    str(path), line_no
                )

    cp = configparser.ConfigParser(interpolation=None)
    try:
        cp.read(str(path), encoding="utf-8")
        if not cp.has_section("general"):
            result.add_blocking("`metadata.txt` must contain a `[general]` section", str(path))
            return

        required_fields = ["name", "qgisMinimumVersion", "description", "about", "version", "author", "email"]
        for field in required_fields:
            if not cp.has_option("general", field) or not cp.get("general", field).strip():
                result.add_blocking(f"Mandatory metadata field missing or empty: `{field}`", str(path))

        for opt in ["repository", "tracker", "homepage"]:
            if cp.has_option("general", opt):
                val = cp.get("general", opt)
                if not val.startswith(("http://", "https://")):
                    result.add_warning(f"Metadata link `{opt}` does not start with https://: `{val}`", str(path))

    except Exception as e:
        result.add_blocking(f"Failed to parse `metadata.txt`: {e}", str(path))


def audit_qgis_plugin_invariants(target: Path, result: AuditResult, skip_qt6: bool = False):
    """Verify core QGIS plugin requirements: classFactory, icons, and Qt6 forward compatibility."""
    init_path = target / "__init__.py"
    if not init_path.exists():
        result.add_blocking("Missing mandatory `__init__.py` hook for QGIS plugin", str(target))
    else:
        init_content = init_path.read_text(encoding="utf-8", errors="ignore")
        if "def classFactory(" not in init_content:
            result.add_blocking("`__init__.py` must define `def classFactory(iface):`", str(init_path))

    icon_png = target / "icon.png"
    icon_svg = target / "icon.svg"
    if not icon_png.exists() and not icon_svg.exists():
        result.add_warning(
            "Missing `icon.png` or `icon.svg` (required for QGIS toolbar and plugin manager)", str(target)
        )

    # Co-located Qt6 AST check in the same `scripts/` folder
    if not skip_qt6:
        qt6_script = Path(__file__).resolve().parent / "check_qt6.py"
        if qt6_script.exists():
            try:
                import importlib.util
                spec = importlib.util.spec_from_file_location("check_qt6", str(qt6_script))
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                if hasattr(mod, "audit_directory_for_qt6"):
                    qt6_issues = mod.audit_directory_for_qt6(target)
                    blocking_qt6 = [issue for issue in qt6_issues if issue[3] == "ERROR"]
                    if blocking_qt6:
                        for rel, line, col, sev, msg in blocking_qt6:
                            result.add_blocking(
                                f"Qt6 / QGIS 4 forward-compatibility violation: {msg}", str(target / rel), line
                            )
                    else:
                        print("  ✓ Qt6 / QGIS 4 Forward-Compatibility: 100% COMPLIANT (Green badge)")
            except Exception as e:
                result.add_warning(f"Qt6 audit could not execute: {e}")


def _is_test_or_fixture_path(rel_posix: str) -> bool:
    """Return True if any parent directory segment starts with `test` or `fixture`."""
    parts = [p.lower() for p in rel_posix.replace("\\", "/").split("/") if p]
    for parent in parts[:-1]:
        if parent.startswith(("test", "fixture")):
            return True
    return False


def _is_git_lfs_pointer(fpath: Path) -> bool:
    """Return True if `fpath` is a small Git LFS pointer text file."""
    try:
        if not fpath.is_file() or fpath.stat().st_size > 512:
            return False
        head = fpath.read_bytes()[:128]
        return head.startswith(b"version https://git-lfs.github.com/spec/v1")
    except OSError:
        return False


def _is_native_binary_path(fpath: Path) -> bool:
    """Return True if `fpath` has a compiled native executable or object/library suffix."""
    return fpath.suffix.lower() in _NATIVE_BINARY_EXTS


def _is_archive_path(fpath: Path) -> bool:
    """Return True if `fpath` is a compressed package/release archive (including `.tar.gz`)."""
    name = fpath.name.lower()
    return name.endswith(".tar.gz") or fpath.suffix.lower() in _ARCHIVE_EXTS


def audit_tracked_binaries_and_archives(
    target: Path,
    platform: str,
    all_files: List[Path],
    result: AuditResult,
) -> None:
    """
    S-1: Advisory check for tracked native compiled binaries and large (> 1 MiB) archives.
    Uses `git ls-files -z` inside Git worktrees so gitignored build directories (`target/`,
    `bin/`, `obj/`) never false-positive. Explicitly exempts `--platform food4rhino`,
    `--platform skill`, Git LFS pointers, build-tool wrappers, and `test*/fixture*` paths.
    """
    plat = platform.lower()
    if plat not in {"github", "qgis", "generic"}:
        return

    candidates: List[Path] = []
    if (target / ".git").exists():
        rc_ls, out_ls = _run_git_text(target, ["ls-files", "-z"])
        if rc_ls == 0:
            for rel_entry in out_ls.split("\0"):
                if not rel_entry:
                    continue
                cand = (target / rel_entry).resolve()
                if cand.is_file():
                    candidates.append(cand)
        else:
            candidates = [f for f in all_files if f.is_file()]
    else:
        candidates = [f for f in all_files if f.is_file()]

    target_resolved = target.resolve()
    for fpath in candidates:
        fname = fpath.name.lower()
        if fname in _WRAPPER_ALLOW:
            continue
        try:
            rel_posix = fpath.resolve().relative_to(target_resolved).as_posix()
        except ValueError:
            rel_posix = fpath.name
        if _is_test_or_fixture_path(rel_posix) or _is_git_lfs_pointer(fpath):
            continue

        if _is_native_binary_path(fpath):
            result.add_warning(
                f"Tracked native compiled binary in repository: `{rel_posix}`. "
                "Distribute compiled binaries via Release artifacts or Git LFS rather than source history.",
                str(fpath),
            )
        elif _is_archive_path(fpath):
            try:
                size_bytes = fpath.stat().st_size
            except OSError:
                continue
            if size_bytes > _ARCHIVE_WARN_BYTES:
                size_mib = size_bytes / (1024 * 1024)
                result.add_warning(
                    f"Tracked large archive ({size_mib:.2f} MiB > 1 MiB) in repository: `{rel_posix}`. "
                    "Distribute release archives via Release assets or Git LFS.",
                    str(fpath),
                )


def _normalize_semver(raw: str) -> str:
    """Normalize a concrete version string (strip quotes/whitespace/leading `v`); skip placeholders."""
    val = (raw or "").strip().strip('"').strip("'").strip()
    if not val:
        return ""
    if any(ch in val for ch in ("{", "}", "$")):
        return ""
    if re.match(r"^[vV]\d", val):
        val = val[1:]
    if val in {"0.0.0", "0.0.0-dev", "0.0.0.dev0"}:
        return ""
    return val


def _strip_yaml_inline_comment(raw: str) -> str:
    """Strip inline YAML comment (`# ...`) outside matching single/double quotes."""
    s = raw.strip()
    if not s:
        return ""
    if s[0] in {"'", '"'}:
        quote = s[0]
        end = s.find(quote, 1)
        if end != -1:
            return s[1:end].strip()
        return s.strip(quote).strip()
    s = re.split(r"\s+#", s, maxsplit=1)[0]
    return s.strip()


def _load_toml_file(path: Path) -> Dict:
    """Load TOML via stdlib `tomllib` (Python 3.11+) or a minimal section-scoped fallback."""
    try:
        raw_text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}
    if tomllib is not None:
        try:
            parsed = tomllib.loads(raw_text)
            return parsed if isinstance(parsed, dict) else {}
        except Exception:
            return {}

    data: Dict[str, Dict] = {}
    section = ""
    for line in raw_text.splitlines():
        clean = line.strip()
        if not clean or clean.startswith("#"):
            continue
        m_sec = re.match(r"^\[([^\]]+)\]\s*$", clean)
        if m_sec:
            section = m_sec.group(1).strip()
            data.setdefault(section, {})
            continue
        if "=" in clean and section:
            key, val = clean.split("=", 1)
            key = key.strip()
            val = _strip_yaml_inline_comment(val)
            if key == "version.workspace" and val.lower() == "true":
                data[section]["version"] = {"workspace": True}
            elif key == "dynamic" and "version" in val:
                data[section]["dynamic"] = ["version"]
            elif key == "version":
                if val.startswith("{"):
                    data[section]["version"] = {"workspace": "workspace" in val}
                else:
                    data[section]["version"] = val.strip('"').strip("'")
    return data


def _parse_citation_cff_top_level(text: str) -> Dict[str, str]:
    """Parse top-level YAML keys in `CITATION.cff`, recording scalar value or non-empty block marker."""
    top_keys: Dict[str, str] = {}
    lines = text.splitlines()
    for idx, raw_line in enumerate(lines):
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            continue
        if raw_line[0] in {" ", "\t", "-"}:
            continue
        m_key = re.match(r"^([A-Za-z0-9_-]+)\s*:(.*)$", raw_line)
        if not m_key:
            continue
        key = m_key.group(1).strip().lower()
        val = _strip_yaml_inline_comment(m_key.group(2))
        if val:
            top_keys[key] = val
            continue
        # Look ahead for an indented non-comment child line (e.g. `authors:\n  - family-names: ...`)
        has_child = False
        for nxt in lines[idx + 1:]:
            if not nxt.strip() or nxt.lstrip().startswith("#"):
                continue
            if nxt[0] in {" ", "\t"}:
                has_child = True
                break
            break
        top_keys[key] = "<block>" if has_child else ""
    return top_keys


def audit_manifest_version_parity(
    target: Path,
    platform: str,
    all_files: List[Path],
    result: AuditResult,
) -> None:
    """
    S-2: Advisory root-level cross-manifest SemVer drift check across `pyproject.toml`,
    `Cargo.toml`, `package.json`, `CITATION.cff`, and root (or single non-test/non-doc)
    `metadata.txt`. Skips private JS tooling `package.json` when non-JS manifests exist,
    Cargo virtual workspaces, dynamic versions, and `0.0.0` placeholders.
    """
    if platform.lower() not in {"github", "qgis", "generic"}:
        return

    versions: Dict[str, str] = {}
    target_resolved = target.resolve()

    # 1. Root pyproject.toml
    pyproject = target / "pyproject.toml"
    if pyproject.is_file():
        data = _load_toml_file(pyproject)
        proj = data.get("project") if isinstance(data.get("project"), dict) else {}
        dyn = proj.get("dynamic", [])
        if not (isinstance(dyn, list) and "version" in dyn):
            raw_v = proj.get("version")
            if not isinstance(raw_v, str):
                tool_poetry = (
                    data.get("tool", {}).get("poetry", {})
                    if isinstance(data.get("tool"), dict)
                    else data.get("tool.poetry", {})
                )
                if isinstance(tool_poetry, dict):
                    raw_v = tool_poetry.get("version")
            if isinstance(raw_v, str):
                norm_v = _normalize_semver(raw_v)
                if norm_v:
                    versions["pyproject.toml"] = norm_v

    # 2. Root Cargo.toml (skip virtual [workspace] without [package] and version.workspace = true)
    cargo = target / "Cargo.toml"
    if cargo.is_file():
        data = _load_toml_file(cargo)
        pkg = data.get("package")
        if isinstance(pkg, dict):
            raw_v = pkg.get("version")
            if isinstance(raw_v, str):
                norm_v = _normalize_semver(raw_v)
                if norm_v:
                    versions["Cargo.toml"] = norm_v

    # 3. Root CITATION.cff
    citation = target / "CITATION.cff"
    if citation.is_file():
        try:
            cff_keys = _parse_citation_cff_top_level(citation.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            cff_keys = {}
        raw_v = cff_keys.get("version", "")
        if raw_v and raw_v != "<block>":
            norm_v = _normalize_semver(raw_v)
            if norm_v:
                versions["CITATION.cff"] = norm_v

    # 4. Root metadata.txt OR single non-test/non-doc nested metadata.txt
    meta_candidates: List[Path] = []
    root_meta = target / "metadata.txt"
    if root_meta.is_file():
        meta_candidates = [root_meta]
    else:
        for fpath in all_files:
            if fpath.name.lower() != "metadata.txt" or not fpath.is_file():
                continue
            try:
                rel_p = fpath.resolve().relative_to(target_resolved).as_posix()
            except ValueError:
                continue
            parent_parts = [p.lower() for p in rel_p.split("/")[:-1]]
            if any(p.startswith(("test", "fixture", "doc", "example", "sample")) for p in parent_parts):
                continue
            meta_candidates.append(fpath)
    if len(meta_candidates) == 1:
        meta_path = meta_candidates[0]
        cp = configparser.ConfigParser(interpolation=None)
        try:
            cp.read(str(meta_path), encoding="utf-8")
            if cp.has_option("general", "version"):
                norm_v = _normalize_semver(cp.get("general", "version"))
                if norm_v:
                    rel_meta = meta_path.resolve().relative_to(target_resolved).as_posix()
                    versions[rel_meta] = norm_v
        except (OSError, configparser.Error) as exc:
            _ = exc

    # 5. Root package.json (skip `"private": true` JS tooling when non-JS manifests exist)
    pkg_json = target / "package.json"
    if pkg_json.is_file():
        try:
            pj_data = json.loads(pkg_json.read_text(encoding="utf-8", errors="replace"))
        except (OSError, ValueError):
            pj_data = None
        if isinstance(pj_data, dict):
            is_private = pj_data.get("private") is True
            raw_v = pj_data.get("version")
            has_non_js = len(versions) > 0
            if isinstance(raw_v, str) and not (is_private and has_non_js):
                norm_v = _normalize_semver(raw_v)
                if norm_v:
                    versions["package.json"] = norm_v

    if len(versions) >= 2 and len(set(versions.values())) >= 2:
        summary = ", ".join(f"{k}={v}" for k, v in versions.items())
        result.add_warning(
            f"Cross-manifest SemVer version drift detected across root manifests ({summary}). "
            "Synchronize manifest versions before releasing if these packages ship together.",
            str(target),
        )


def audit_citation_and_academic_readiness(
    target: Path,
    platform: str,
    all_files: List[Path],
    academic: bool,
    result: AuditResult,
) -> None:
    """
    S-3: (a) Whenever root `CITATION.cff` exists on `github`/`generic`/`qgis`, validate CFF v1.2.0
    required keys (`cff-version`, `message`, `title`, `authors`) as Advisory;
    (b) ONLY when opt-in `--academic` is passed (strictly Advisory): check `CITATION.cff`,
    `CONTRIBUTING.md`, code-conditioned CI & tests (`has_code_files == True` only),
    and print neutral factual git commit-span telemetry.
    """
    if platform.lower() not in {"github", "generic", "qgis"}:
        return

    cff_path = target / "CITATION.cff"
    if cff_path.is_file():
        try:
            cff_keys = _parse_citation_cff_top_level(cff_path.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            cff_keys = {}
        required_cff = ("cff-version", "message", "title", "authors")
        missing_cff = [k for k in required_cff if not cff_keys.get(k)]
        if missing_cff:
            result.add_warning(
                f"`CITATION.cff` is missing required CFF v1.2.0 key(s): {', '.join(missing_cff)}.",
                str(cff_path),
            )

    if not academic:
        return

    if not cff_path.is_file():
        result.add_warning(
            "Academic/FAIR advisory: missing root `CITATION.cff` (CFF v1.2.0 citation metadata).",
            str(target),
        )

    has_contributing = any(
        (target / rel).is_file()
        for rel in (
            "CONTRIBUTING.md",
            "CONTRIBUTING.rst",
            "contributing.md",
            ".github/CONTRIBUTING.md",
            "docs/CONTRIBUTING.md",
        )
    )
    if not has_contributing:
        result.add_warning(
            "Academic/FAIR advisory: missing `CONTRIBUTING.md` contributor and governance guide.",
            str(target),
        )

    target_resolved = target.resolve()
    has_code_files = any(f.is_file() and f.suffix.lower() in _CODE_EXTS for f in all_files)
    if has_code_files:
        gh_wf_dir = target / ".github" / "workflows"
        has_ci = (
            (gh_wf_dir.is_dir() and any(
                p.is_file() and p.suffix.lower() in {".yml", ".yaml"} for p in gh_wf_dir.iterdir()
            ))
            or (target / ".gitlab-ci.yml").is_file()
            or (target / ".circleci" / "config.yml").is_file()
            or (target / "azure-pipelines.yml").is_file()
        )
        if not has_ci:
            result.add_warning(
                "Academic/FAIR advisory: code repository lacks automated CI workflow "
                "(`.github/workflows/*.yml`, `.github/workflows/*.yaml`, or `.gitlab-ci.yml`).",
                str(target),
            )

        has_tests = False
        for fpath in all_files:
            if not fpath.is_file():
                continue
            try:
                rel_p = fpath.resolve().relative_to(target_resolved).as_posix()
            except ValueError:
                rel_p = fpath.name
            parts_low = [p.lower() for p in rel_p.split("/")]
            fname_low = parts_low[-1]
            if any(p in {"test", "tests"} for p in parts_low[:-1]):
                has_tests = True
                break
            if (
                fname_low.startswith("test_")
                or fname_low.endswith(("_test.py", "_test.go", "_test.rs", ".test.js", ".test.ts",
                                       ".spec.js", ".spec.ts", "tests.cs", "test.cs", "test.java"))
            ):
                has_tests = True
                break
            if fpath.suffix.lower() == ".rs" and "src" in parts_low[:-1]:
                try:
                    rs_txt = fpath.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    rs_txt = ""
                if "#[test]" in rs_txt or "#[cfg(test)]" in rs_txt:
                    has_tests = True
                    break
        if not has_tests:
            result.add_warning(
                "Academic/FAIR advisory: code repository lacks a discoverable automated test suite "
                "(`tests/`, `test/`, `*_test.go`, or `#[test]` in `src/`).",
                str(target),
            )

    # Neutral factual git commit-span telemetry (zero hardcoded thresholds)
    if (target / ".git").exists():
        rc_log, out_log = _run_git_text(target, ["log", "--format=%at"])
        if rc_log == 0 and out_log.strip():
            ts_vals = [int(tok) for tok in out_log.splitlines() if tok.strip().isdigit()]
            if ts_vals:
                min_dt = datetime.fromtimestamp(min(ts_vals), tz=timezone.utc).date()
                max_dt = datetime.fromtimestamp(max(ts_vals), tz=timezone.utc).date()
                span_days = (max_dt - min_dt).days
                print(
                    f"📊 Git history telemetry: {len(ts_vals)} commit(s) across {span_days} day(s) "
                    f"[{min_dt.isoformat()} -> {max_dt.isoformat()}]"
                )


def run_audit(
    target_dir: str,
    platform: str = "generic",
    skip_flake8: bool = False,
    skip_qt6: bool = False,
    base_ref: str = "",
    pr_body_path: str = "",
    academic: bool = False,
) -> AuditResult:
    target = Path(target_dir).resolve()
    result = AuditResult()

    if not target.exists():
        result.add_blocking(f"Target directory does not exist: {target}")
        return result

    print(f"🔍 Starting /xpublish audit on: {target}")
    print(f"📦 Platform Profile: {platform.upper()}\n")

    if platform.lower() == "pr":
        audit_pr_diff_invariants(
            target,
            result,
            base_ref=base_ref,
            skip_flake8=skip_flake8,
            pr_body_path=pr_body_path,
        )
        return result

    all_files = []
    excluded_walk_dirs = {
        ".git",
        "__pycache__",
        "dist",
        "build",
        "target",
        "obj",
        ".idea",
        ".vscode",
        ".venv",
        "venv",
        "env",
        "node_modules",
        ".pytest_cache",
        ".mypy_cache",
        ".tox",
        "site-packages",
    }
    for root, dirs, files in os.walk(target):
        if "__pycache__" in dirs and any((Path(root) / "__pycache__").iterdir()):
            result.add_warning(f"Packaging debris detected: `__pycache__` directory at `{Path(root) / '__pycache__'}`")
        dirs[:] = [d for d in dirs if d not in excluded_walk_dirs]
        for f in files:
            all_files.append(Path(root) / f)

    result.files_scanned = len(all_files)

    # 1. Scan packaging hygiene
    for f in all_files:
        fname = f.name.lower()
        if fname in FORBIDDEN_FILES or f.suffix.lower() in FORBIDDEN_EXTS:
            result.add_warning(f"Forbidden or build artifact file present in package: `{f.name}`", str(f))

    # 2. Scan file content (secrets, machine paths)
    content_suffixes = {
        ".py", ".txt", ".md", ".json", ".yml", ".yaml", ".ini", ".cs",
        ".xml", ".html", ".env", ".ps1", ".sh", ".toml", ".cfg", ".conf",
    }
    overclaim = re.compile(r"(?i)\b(published|1-click install|status:\s*live)\b")
    for f in all_files:
        if not f.is_file():
            continue
        suffix = f.suffix.lower()
        name = f.name.lower()
        if suffix in content_suffixes or name in {".env", "env"}:
            audit_file_content(f, result)
        if suffix == ".md" and name.startswith("readme"):
            try:
                text = f.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                text = ""
            for i, line in enumerate(text.splitlines(), 1):
                if overclaim.search(line) and "pending" not in line.lower() and "registered" not in line.lower():
                    result.add_warning(
                        "README may overclaim public availability (Published / LIVE / 1-click). "
                        "Use REGISTERED / PREPARED / IN PIPELINE unless a receipt exists. "
                        "Vocabulary is owned by /xsync; this is advisory.",
                        str(f),
                        i,
                    )

    # 3. Scan Python AST
    py_files = [f for f in all_files if f.suffix.lower() == ".py" and not f.name.startswith("test_")]
    for py in py_files:
        audit_python_ast(py, result)

    # 4. Flake8 Code Quality Audit
    if not skip_flake8 and platform.lower() != "skill":
        print("🔍 Checking Flake8 code quality & styling...")
        audit_flake8(target, result)

    # 5. Platform-Specific Invariants
    if platform.lower() == "skill":
        audit_skill_invariants(target, result)

    elif platform.lower() == "qgis":
        meta_file = target / "metadata.txt"
        audit_qgis_metadata(meta_file, result)
        audit_qgis_plugin_invariants(target, result, skip_qt6=skip_qt6)

        dist_dir = target / "dist"
        if dist_dir.exists():
            zips = list(dist_dir.glob("*.zip"))
            if zips:
                result.add_warning(
                    "dist/*.zip present. For QGIS single-root zip packaging, run `package_qgis.py` in /xpublish."
                )

    elif platform.lower() == "food4rhino":
        assemblies = list(target.glob("**/*.gha")) + list(target.glob("**/*.dll"))
        sample_gh = list(target.glob("**/*.gh"))
        if not assemblies:
            result.add_blocking(
                "No compiled `.gha` or `.dll` found. Food4Rhino requires a compiled plugin assembly."
            )
        if not sample_gh:
            result.add_warning("No sample `.gh` canvas found. Recommended for Food4Rhino.")

    elif platform.lower() == "github":
        audit_commit_ancestry(target, result, platform="github", base_ref=base_ref)

    # 6. License & README (skipped for skill profile)
    if platform.lower() != "skill":
        has_readme = any(f.name.lower().startswith("readme") for f in all_files)
        has_license = any(f.name.lower().startswith("license") for f in all_files)
        plat = platform.lower()
        if not has_readme:
            result.add_warning("Missing README.md.")
        if not has_license:
            if plat == "github":
                result.add_blocking("Missing LICENSE. GitHub platform profile requires an OSI-style LICENSE file.")
            else:
                result.add_warning("Missing LICENSE file.")

    # 7. Tracked binaries/archives (S-1), root manifest SemVer parity (S-2), and CITATION/academic FAIR (S-3)
    if platform.lower() in {"github", "qgis", "generic"}:
        audit_tracked_binaries_and_archives(target, platform, all_files, result)
        audit_manifest_version_parity(target, platform, all_files, result)
        audit_citation_and_academic_readiness(target, platform, all_files, academic, result)

    return result


LEGACY_REMOVED_TOOLS_RE = re.compile(
    r"\b(view_file|write_to_file|replace_file_content|multi_replace_file_content|"
    r"read_url_content|task_boundary|notify_user)\b"
)
SKILL_MD_MAX_BYTES = 20480  # 20 KB advisory ceiling to catch dense line-compression walls


def _is_dont_write_bytecode_assign(stmt: ast.AST) -> bool:
    """Return True if top-level AST statement assigns `sys.dont_write_bytecode = True`."""
    if not isinstance(stmt, ast.Assign):
        return False
    if not (isinstance(stmt.value, ast.Constant) and stmt.value.value is True):
        return False
    for tgt in stmt.targets:
        if (
            isinstance(tgt, ast.Attribute)
            and isinstance(tgt.value, ast.Name)
            and tgt.value.id == "sys"
            and tgt.attr == "dont_write_bytecode"
        ):
            return True
    return False


def _is_main_guard(stmt: ast.AST) -> bool:
    """Return True if AST statement is `if __name__ == '__main__':`."""
    if not isinstance(stmt, ast.If) or not isinstance(stmt.test, ast.Compare):
        return False
    cmp = stmt.test
    if len(cmp.ops) != 1 or not isinstance(cmp.ops[0], ast.Eq) or len(cmp.comparators) != 1:
        return False
    left, right = cmp.left, cmp.comparators[0]
    return (
        isinstance(left, ast.Name)
        and left.id == "__name__"
        and isinstance(right, ast.Constant)
        and right.value == "__main__"
    ) or (
        isinstance(right, ast.Name)
        and right.id == "__name__"
        and isinstance(left, ast.Constant)
        and left.value == "__main__"
    )


def _find_top_level_reconfigure_lines(tree: ast.Module) -> List[int]:
    """Return line numbers of module top-level `sys.stdout.reconfigure` / `sys.stderr.reconfigure` calls."""
    hits: List[int] = []

    class _TopLevelVisitor(ast.NodeVisitor):
        def visit_FunctionDef(self, node):
            return

        def visit_AsyncFunctionDef(self, node):
            return

        def visit_ClassDef(self, node):
            return

        def visit_Lambda(self, node):
            return

        def visit_If(self, node):
            if _is_main_guard(node):
                return
            self.generic_visit(node)

        def visit_Call(self, node):
            if (
                isinstance(node.func, ast.Attribute)
                and node.func.attr == "reconfigure"
                and isinstance(node.func.value, ast.Attribute)
                and isinstance(node.func.value.value, ast.Name)
                and node.func.value.value.id == "sys"
                and node.func.value.attr in {"stdout", "stderr"}
            ):
                hits.append(getattr(node, "lineno", 0))
            self.generic_visit(node)

    visitor = _TopLevelVisitor()
    for stmt in tree.body:
        visitor.visit(stmt)
    return hits


def _load_optional_excluded_skills(target: Path) -> Set[str]:
    """Load sibling `skills.json` `exclude` list only when present locally (100% portable when absent)."""
    skills_json = target.parent.parent / "skills.json"
    if not skills_json.is_file():
        return set()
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


def audit_skill_invariants(target: Path, result: AuditResult):
    """Audit agent skill directory against /xcreate-skill and /xlearn standards (frontmatter, links, invariants)."""
    skill_md = target / "SKILL.md"
    if not skill_md.is_file() and (target / "skills").is_dir():
        child_skills = sorted((target / "skills").glob("*/SKILL.md"))
        if child_skills:
            for child_md in child_skills:
                audit_skill_invariants(child_md.parent, result)
            return
    if not skill_md.exists():
        result.add_blocking("Missing mandatory `SKILL.md` in skill directory", str(target))
        return

    if (target / target.name).exists() and (target / target.name).is_dir():
        result.add_blocking(f"Recursive self-nesting detected: `{target.name}/{target.name}`", str(target))

    target_abs = str(target.resolve()).replace("\\", "/")
    home_agents_abs = str((Path.home() / ".agents").resolve()).replace("\\", "/")
    is_workspace_agents_silo = (
        ("/.agents/skills/" in target_abs or target_abs.endswith("/.agents/skills") or "/.agents/" in target_abs)
        and not target_abs.startswith(home_agents_abs)
    )
    if is_workspace_agents_silo:
        result.add_warning(
            f"Skill is isolated in workspace `.agents/skills/` ({target.name}). "
            "Universal Globalization standard recommends storing shared agent skills in your Global Agent "
            "Skills Root (`~/.agents/skills/<name>/` or `~/.<agent>/skills/<name>/`) so they appear "
            "in every workspace and synchronize automatically across all devices.",
            str(skill_md),
        )

    try:
        raw_skill_bytes = skill_md.read_bytes()
    except Exception as e:
        result.add_blocking(f"Failed to read `SKILL.md`: {e}", str(skill_md))
        return

    if b"\r\n" in raw_skill_bytes:
        result.add_warning(
            "`SKILL.md` contains Windows CRLF (`\\r\\n`) line endings. Normalize to UTF-8 LF (`\\n`).",
            str(skill_md),
        )

    content = raw_skill_bytes.decode("utf-8", errors="replace")

    lines = content.splitlines()
    if not lines or lines[0].strip() != "---":
        result.add_blocking("Frontmatter must start with `---` on line 1", str(skill_md), 1)
        return

    fm_lines = []
    end_idx = -1
    for i, line in enumerate(lines[1:], 2):
        if line.strip() == "---":
            end_idx = i
            break
        fm_lines.append(line)

    if end_idx == -1:
        result.add_blocking("Frontmatter missing closing `---` delimiter", str(skill_md))
        return

    fm_data = {}
    try:
        import yaml
        fm_data = yaml.safe_load("\n".join(fm_lines)) or {}
    except Exception:
        cur_key = None
        cur_parts = []
        for fm_line in fm_lines:
            if re.match(r"^[a-zA-Z0-9_-]+\s*:", fm_line):
                if cur_key is not None:
                    fm_data[cur_key] = " ".join(p for p in cur_parts if p).strip()
                k, v = fm_line.split(":", 1)
                cur_key = k.strip()
                v_clean = re.sub(r"^[>|]\s*", "", v.strip()).strip("\"'")
                if v_clean.lower() in ("true", "false"):
                    fm_data[cur_key] = v_clean.lower() == "true"
                    cur_key = None
                    cur_parts = []
                else:
                    cur_parts = [v_clean] if v_clean else []
            elif cur_key is not None:
                cur_parts.append(fm_line.strip())
        if cur_key is not None:
            fm_data[cur_key] = " ".join(p for p in cur_parts if p).strip()

    if not isinstance(fm_data, dict):
        result.add_blocking("YAML frontmatter must be a valid key-value mapping", str(skill_md))
        return

    # 1. Check Name
    name = fm_data.get("name")
    name_str = ""
    name_regex = re.compile(r"^[a-z0-9-]+$")
    if not name:
        result.add_blocking("Frontmatter missing mandatory field: `name`", str(skill_md))
    else:
        name_str = str(name).strip()
        if not name_regex.match(name_str):
            result.add_blocking(
                f"Invalid skill name format `{name_str}`. Must be lowercase alphanumeric and hyphens (`^[a-z0-9-]+$`)",
                str(skill_md),
            )
        if len(name_str) > 64:
            result.add_blocking(f"Skill name exceeds 64 characters ({len(name_str)} chars)", str(skill_md))
        if name_str != target.name and not target.name.startswith("_") and "/plugins/" not in target_abs:
            result.add_warning(
                f"Skill folder name `{target.name}` does not match frontmatter name `{name_str}`", str(skill_md)
            )

    # 2. Check Description
    desc = fm_data.get("description")
    if not desc:
        result.add_blocking("Frontmatter missing mandatory field: `description`", str(skill_md))
    else:
        desc_str = str(desc).strip()
        if len(desc_str) > 1024:
            result.add_blocking(f"Skill description exceeds 1024 characters ({len(desc_str)} chars)", str(skill_md))
        elif len(desc_str) > 500:
            result.add_warning(
                f"Skill description is {len(desc_str)} characters long (>500 chars). "
                "Aim for a compact description (≤ 250-400 chars) to prevent triggering the host AI agent's "
                "system prompt context budget limit, which silently drops skills from the active list.",
                str(skill_md),
            )

        is_disabled = fm_data.get("disable-model-invocation", False) is True
        if not is_disabled:
            has_pos = any(k in desc_str.lower() for k in ["use when", "use this skill", "trigger", "when the user"])
            if not has_pos:
                result.add_warning(
                    "Description lacks clear positive triggers (e.g. `Use when...`, `Use this skill when...`)",
                    str(skill_md),
                )
            has_neg = any(k in desc_str.lower() for k in ["do not use", "not for", "don't use", "exclude"])
            if not has_neg:
                result.add_warning(
                    "Description lacks explicit negative exclusion clause (e.g. `Do NOT use for...`)",
                    str(skill_md),
                )

    # 3. Check Frontmatter Compatibility Flags
    if fm_data.get("disable-model-invocation", False) is True:
        result.add_warning(
            "`disable-model-invocation: true` detected. This skill is user-invoked only and will be "
            "completely stripped from the LLM prompt context (<skills>) in host agent runtimes. "
            "Avoid if you expect pair-programming agents to discover and invoke it autonomously.",
            str(skill_md),
        )
    if "argument-hint" in fm_data:
        result.add_warning(
            "Non-standard frontmatter key `argument-hint` detected. "
            "Universal agent skill schemas standardize on `name` and `description`.",
            str(skill_md),
        )

    # 4. Anti-Hardcoded Bucket 3 Quotas, Byte Budget, Excluded-Skill Refs, Legacy Tools & Persona Scanner
    if len(lines) > 500:
        result.add_warning(
            f"`SKILL.md` is {len(lines)} lines long (>500-line budget). "
            "Disclose deep reference matrices or taxonomies into `references/*.md` behind context pointers "
            "to prevent skill Sprawl.",
            str(skill_md),
        )
    if len(raw_skill_bytes) > SKILL_MD_MAX_BYTES:
        result.add_warning(
            f"`SKILL.md` is {len(raw_skill_bytes):,} bytes ({len(raw_skill_bytes) / 1024:.1f} KB > 20 KB budget). "
            "Disclose deep reference tables into `references/*.md` instead of compressing dense walls of text.",
            str(skill_md),
        )

    excluded_skills = _load_optional_excluded_skills(target) - {target.name, name_str}
    excluded_skill_pat = (
        re.compile(
            r"(?<![A-Za-z0-9_./:-])/("
            + "|".join(re.escape(sk) for sk in sorted(excluded_skills, key=len, reverse=True))
            + r")(?![A-Za-z0-9_-])"
        )
        if excluded_skills
        else None
    )

    persona_pat = re.compile(
        r"(?i)\b(my\s+(?:laptop|home\s+pc|desktop\s+pc|workstation|personal\s+pc|"
        r"thesis|dissertation|vault)|home\s+pc|windows\s+desktop\s+pc|personal\s+desktop\s+pc)\b"
    )
    bucket3_pat = re.compile(
        r"(?i)(≤\s*150[- ]words?|150[- ]word\s+caveman|≤\s*12\s+lines|"
        r"\b4[-–]12`?\s+agents\b|\b4[-–]5`?\s+agents\b|\bup\s+to\s+`?6`?\s+concurrent\s+scouts\b|"
        r"<\s*30-line\s+reproduction)"
    )
    overfit_law_pat = re.compile(
        r"(\bx\s*=\s*0\s*(?:->|→|=>|⇒)\s*y\s*=\s*0(?:\.0)?\b|"
        r"d\s*log\s*\\?\|?Y\\?\|?\s*/\s*d\s*log\s*(?:alpha|α)\s*==\s*p|"
        r"\bf\(x\)\[k:\]\s*==\s*f\(x\[k:\]\)|"
        r"__module__\s*==\s*(?:prod_module|target_module)\b)"
    )
    negation_tags = (
        "Bucket 3",
        "Anti-Pattern",
        "Strictly Forbidden",
        "Forbidden",
        "Never",
        "NEVER",
        "Flaw",
        "Instead of",
        "fails on",
        "fails when",
        "breaks on",
        "zero unqualified",
        "over-specific",
        "❌",
    )
    legacy_skip_tags = (
        "deprecated",
        "removed",
        "legacy",
        "instead of",
        "never",
        "do not",
        "don't",
        "forbidden",
        "anti-pattern",
        "migrated",
        "renamed",
        "replaced by",
        "changelog",
        "❌",
    )
    in_fence = False
    fence_char = ""
    fence_len = 0
    for i, line in enumerate(lines, 1):
        m_fence = re.match(r"^\s*(`{3,}|~{3,})", line)
        if m_fence:
            tok = m_fence.group(1)
            if not in_fence:
                in_fence = True
                fence_char = tok[0]
                fence_len = len(tok)
            elif tok[0] == fence_char and len(tok) >= fence_len:
                in_fence = False
                fence_char = ""
                fence_len = 0
            continue

        m_pers = persona_pat.search(line)
        if m_pers:
            result.add_warning(
                f"Potential hardcoded personal hardware/project/thesis string detected: `{m_pers.group(0)}`. "
                "Use universal, project-agnostic terminology.",
                str(skill_md),
                i,
            )
        if not any(tag in line for tag in negation_tags):
            m_b3 = bucket3_pat.search(line)
            if m_b3:
                result.add_warning(
                    f"Potential hardcoded Bucket 3 task/swarm quota detected: `{m_b3.group(0)}`. "
                    "Use the 4-Law Elastic Cognitive Swarm (`N x K x T`) and Pointer-Not-Payload contract instead.",
                    str(skill_md),
                    i,
                )
            m_ovf = overfit_law_pat.search(line)
            if m_ovf:
                result.add_warning(
                    f"Potential over-specific session equation/probe detected: `{m_ovf.group(0)}`. "
                    "Apply the 5-Gate Universal Law Falsification Protocol in /xcreate-skill and /xlearn "
                    "(use Zero-Forcing Equilibrium `Δx = 0 => Δy = 0`, baseline-subtracted `ΔY(α) = Y(α) - Y(0)`, "
                    "Prefix Causality / finite lookback `W`, and wrapper-safe live entrypoint calls).",
                    str(skill_md),
                    i,
                )

        if not in_fence:
            low_line = line.lower()
            is_neg_or_changelog = any(tag in line for tag in negation_tags) or any(
                tag in low_line for tag in legacy_skip_tags
            )
            if not is_neg_or_changelog:
                if excluded_skill_pat is not None:
                    for m_ex in excluded_skill_pat.finditer(line):
                        result.add_warning(
                            f"Reference to locally excluded skill `/{m_ex.group(1)}` "
                            "(listed in sibling `skills.json` `exclude`). Remove or replace with an active skill.",
                            str(skill_md),
                            i,
                        )
                for m_leg in LEGACY_REMOVED_TOOLS_RE.finditer(line):
                    result.add_warning(
                        f"Legacy removed tool name `{m_leg.group(1)}` referenced. "
                        "Use current native tools (`read_file`, `write_file`, `edit_file`, `search_web`).",
                        str(skill_md),
                        i,
                    )

    # 5. Markdown Links, Forward-Slash & Zero-LaTeX Typography Audit
    latex_macro_pat = re.compile(r"\\(?:rightarrow|leftarrow|leftrightarrow|times|approx|pm|leq|geq)\b")
    for md_file in target.rglob("*.md"):
        try:
            md_text = md_file.read_text(encoding="utf-8", errors="replace")
        except Exception as exc:
            _ = exc
            continue

        clean_md = re.sub(r"(`{3,}|~{3,})[\s\S]*?\1", "", md_text)
        clean_md = re.sub(r"``[^\n]+?``", "", clean_md)
        clean_md = re.sub(r"\[`([^`\n]+)`\]\(", r"[\1](", clean_md)
        clean_md = re.sub(r"`[^`\n]+`", "", clean_md)

        for m_lat in latex_macro_pat.finditer(clean_md):
            result.add_warning(
                f"Raw LaTeX macro `{m_lat.group(0)}` outside code span. Use native UTF-8 Unicode symbols.",
                str(md_file),
            )

        for m in re.finditer(r"\[([^\]]+)\]\(([^)]+)\)", clean_md):
            link_text, raw_url = m.group(1), m.group(2).strip()
            raw_token = raw_url.split()[0] if raw_url else ""
            link_url = raw_token.strip("<>")
            if "\\" in link_url:
                result.add_blocking(
                    f"Markdown link contains backslash: `[{link_text}]({link_url})`. "
                    "Always use POSIX forward slashes (`/`).",
                    str(md_file),
                )
            if link_url and not link_url.startswith(
                (
                    "http://",
                    "https://",
                    "#",
                    "mailto:",
                    "file://",
                    "conversation://",
                    "data:",
                    "javascript:",
                    "vscode:",
                    "obsidian://",
                    "/",
                )
            ):
                rel_clean = unquote(link_url.split("#")[0].split("?")[0].strip())
                is_placeholder_link = bool(re.search(r"<[^>\s/\\]+>", raw_token))
                if rel_clean and not is_placeholder_link:
                    target_file = (md_file.parent / rel_clean).resolve()
                    if not target_file.exists():
                        result.add_blocking(
                            f"Broken relative markdown link: `[{link_text}]({link_url})` (file not found)",
                            str(md_file),
                        )

    # 6. Helper Scripts Audit (AST placement guards)
    scripts_dir = target / "scripts"
    if scripts_dir.exists() and scripts_dir.is_dir():
        for py_file in scripts_dir.rglob("*.py"):
            try:
                py_src = py_file.read_text(encoding="utf-8", errors="replace")
                tree = ast.parse(py_src, filename=str(py_file))
            except SyntaxError as se:
                result.add_blocking(f"Python SyntaxError in helper script: {se}", str(py_file), se.lineno or 0)
                continue
            except Exception as e:
                result.add_warning(f"Could not parse script: {e}", str(py_file))
                continue

            if not any(_is_dont_write_bytecode_assign(stmt) for stmt in tree.body):
                result.add_warning(
                    "Helper script lacks module top-level `sys.dont_write_bytecode = True` guard "
                    "(must sit at module top-level, not inside `main()`, to prevent `__pycache__` debris)",
                    str(py_file),
                )

            top_rec_lines = _find_top_level_reconfigure_lines(tree)
            for rec_line in top_rec_lines:
                result.add_warning(
                    "Module top-level `sys.stdout.reconfigure` / `sys.stderr.reconfigure` detected. "
                    "Move stream reconfiguration strictly inside `main()` or `if __name__ == '__main__':` "
                    "to avoid mutating streams on import.",
                    str(py_file),
                    rec_line,
                )

            if "sys.stdout" not in py_src or "reconfigure" not in py_src:
                result.add_warning(
                    "Helper script lacks UTF-8 `sys.stdout.reconfigure(encoding='utf-8')` guard", str(py_file)
                )


def main():
    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(
        description="Universal Package, Upstream PR & Release Pre-Flight Audit Engine (/xpublish)"
    )
    parser.add_argument("target", help="Path to project directory or git repository to audit")
    parser.add_argument(
        "--platform",
        choices=["generic", "pr", "qgis", "food4rhino", "github", "skill"],
        default="generic",
        help="Platform profile to evaluate against",
    )
    parser.add_argument(
        "--base-ref",
        default="",
        help=(
            "Explicit git base ref for --platform pr diff comparison (default: working tree or HEAD~1) "
            "and --platform pr/github commit-ancestry audit (<base>..HEAD)"
        ),
    )
    parser.add_argument(
        "--pr-body",
        default="",
        help="Optional path to draft PR body markdown file to verify against upstream PR template (--platform pr)",
    )
    parser.add_argument(
        "--init-pr-body",
        "--extract-pr-template",
        dest="init_pr_body",
        default="",
        help="Generate a clean starter PR body markdown file from upstream PR template (strips HTML comments) and exit",
    )
    parser.add_argument("--skip-flake8", action="store_true", help="Skip Flake8 code quality audit")
    parser.add_argument("--skip-qt6", action="store_true", help="Skip Qt6 / QGIS 4 forward-compatibility AST scan")
    parser.add_argument(
        "--academic",
        action="store_true",
        help=(
            "Emit opt-in FAIR / research-release advisories "
            "(CITATION.cff, CONTRIBUTING, code-conditioned CI/tests, neutral git-span telemetry)"
        ),
    )
    args = parser.parse_args()

    if args.init_pr_body:
        target_path = Path(args.target).resolve()
        if not target_path.exists():
            print(f"❌ Target directory does not exist: {target_path}")
            sys.exit(1)
        _init_pr_body_from_template(target_path, Path(args.init_pr_body).resolve())
        sys.exit(0)

    res = run_audit(
        args.target,
        platform=args.platform,
        skip_flake8=args.skip_flake8,
        skip_qt6=args.skip_qt6,
        base_ref=args.base_ref,
        pr_body_path=args.pr_body,
        academic=args.academic,
    )

    print("\n" + "=" * 70)
    print("PRE-FLIGHT AUDIT SCORECARD")
    print("=" * 70)
    print(f"Target:    {args.target}")
    print(f"Platform:  {args.platform}")
    print(f"Files:     {res.files_scanned}")
    print(f"Blocking:  {len(res.blocking_errors)}")
    print(f"Advisory:  {len(res.warnings)}")
    print("-" * 70)

    if res.blocking_errors:
        print("\n❌ BLOCKING ISSUES (must resolve before publishing):")
        for err in res.blocking_errors:
            print(f"  • {err}")

    if res.warnings:
        print("\n⚠️  ADVISORY NOTICES:")
        for warn in res.warnings:
            print(f"  - {warn}")

    if res.passed and not res.blocking_errors:
        print("\n✅ VERDICT: PASS (100% Risk-Proof & Safe to Publish)")
        sys.exit(0)
    else:
        print("\n❌ VERDICT: FAIL (Resolve blocking errors before publishing)")
        sys.exit(1)


if __name__ == "__main__":
    main()
