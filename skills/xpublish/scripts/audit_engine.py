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
import html
import json
import math
import time
import argparse
import tempfile
import threading
import subprocess
import unicodedata
import configparser
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
from urllib.parse import unquote

try:
    import tomllib
except ImportError:
    tomllib = None

# Prevent bytecode debris in audited directories
sys.dont_write_bytecode = True

GIT_SUBPROCESS_TIMEOUT = 30
FLAKE8_SUBPROCESS_TIMEOUT = 60
ANCESTRY_POPEN_TIMEOUT = 30.0

_SCRIPTS_DIR = Path(__file__).resolve().parent
_AUDITOR_OWN_FILES: Set[Path] = {
    (_SCRIPTS_DIR / "audit_engine.py").resolve(),
    (_SCRIPTS_DIR / "package_qgis.py").resolve(),
    (_SCRIPTS_DIR / "check_qt6.py").resolve(),
}

# ---------------------------------------------------------------------------
# High-Entropy & API Key Patterns
# ---------------------------------------------------------------------------
SECRET_PATTERNS = [
    ("AWS Access Key ID", re.compile(r"\b((?:AKIA|ASIA)[0-9A-Z]{16})\b")),
    (
        "GitHub Access Token",
        re.compile(r"\b(gh[pousr]_[0-9a-zA-Z]{36}|github_pat_[0-9a-zA-Z_]{82})\b")
    ),
    (
        "OpenAI API Key",
        re.compile(
            r"(?<![/A-Za-z0-9_-])"
            r"(sk-(?!ant-)(?:(?:proj|svcacct)-[A-Za-z0-9_\-]{20,}|[A-Za-z0-9]{20,}))"
            r"(?![A-Za-z0-9_-])"
        ),
    ),
    ("Anthropic API Key", re.compile(r"(?<![/A-Za-z0-9_-])(sk-ant-[a-zA-Z0-9\-_]{20,})(?![A-Za-z0-9_-])")),
    ("Google API Key", re.compile(r"\b(AIza[0-9A-Za-z\-_]{35})\b")),
    ("Slack API Token", re.compile(r"\b(xox[baprs]-[0-9a-zA-Z]{10,48})\b")),
    ("HuggingFace Token", re.compile(r"\b(hf_[0-9a-zA-Z]{34,})\b")),
    ("PyPI API Token", re.compile(r"\b(pypi-AgEIcHlwaS5vcmc[0-9a-zA-Z_\-]{50,})\b")),
    ("GitLab Personal Access Token", re.compile(r"\b(glpat-[0-9a-zA-Z_\-]{20,})\b")),
    ("NPM Access Token", re.compile(r"\b(npm_[0-9a-zA-Z]{36})\b")),
    ("Stripe Live Secret Key", re.compile(r"\b(sk_live_[0-9a-zA-Z]{24,})\b")),
    ("Figma Personal Access Token", re.compile(r"\b(figd_[A-Za-z0-9_-]{30,})\b")),
    ("SendGrid API Key", re.compile(r"\b(SG\.[a-zA-Z0-9_\-]{22}\.[a-zA-Z0-9_\-]{43})\b")),
    ("Telegram Bot Token", re.compile(r"\b(\d{8,10}:AA[A-Za-z0-9_-]{33})\b")),
    (
        "JSON Web Token (JWT)",
        re.compile(r"\b(eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,})\b"),
    ),
    (
        "Discord Webhook URL",
        re.compile(r"https:\/\/(?:ptb\.|canary\.)?discord(?:app)?\.com\/api\/webhooks\/\d+\/[A-Za-z0-9_\-]+")
    ),
    ("Private Key Block", re.compile(r"-----BEGIN (?:(?:RSA|OPENSSH|DSA|EC|PGP|ENCRYPTED) )?PRIVATE KEY-----")),
    (
        "Database Connection String",
        re.compile(
            r"(?i)\b(?:postgres|postgresql|mysql|mongodb(?:\+srv)?|"
            r"redis|rediss|amqp|amqps|mssql):\/\/[^:\s]+:[^@\s]+@[^\s/]+"
        )
    ),
    (
        "Generic Secret Assignment",
        re.compile(
            r"(?i)(?<![a-z0-9_-])([a-z0-9_-]*(?:api[_-]?key|secret[_-]?key|auth[_-]?token|bearer[_-]?token|"
            r"private[_-]?key|db[_-]?password|client[_-]?secret))[\"']?\s*[:=]\s*"
            r"(?:[\"']([a-zA-Z0-9_\-\.+/=]{12,})[\"']|([a-zA-Z0-9_\-\.+/=]{16,})(?=\s*(?:#|$|,|;)))"
        )
    ),
]

_PATH_EXT_RE = re.compile(
    r"\.(?:pem|key|crt|cer|der|p12|pfx|pub|json|ya?ml|toml|ini|cfg|conf|txt|env|xml|csv|md|py|sh|ps1)$",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Machine-Specific Path Patterns (Portability / PII)
# ---------------------------------------------------------------------------
PATH_PATTERNS = [
    (
        "Windows/WSL Absolute User Path",
        re.compile(
            r"(?i)((?:\b[a-z](?::|%3a)[/\\]{1,2}|/mnt/[a-z]/)"
            r"users[/\\]{1,2}(?!<)[a-zA-Z0-9_\-\.]+)"
        ),
    ),
    (
        "macOS Absolute User Path",
        re.compile(
            r"(?:^|file://|[\s\"'`=:(,\[{])(?<![a-zA-Z]:)(?<!%3[aA])"
            r"(/Users/(?!<|[Ss]hared\b|runner\b)[a-zA-Z0-9_\-\.]+)"
            r"(?=/|[\"'`\s)\]},]|$)"
        ),
    ),
    (
        "Linux Absolute Home Path",
        re.compile(
            r"(?:^|file://|[\s\"'`=:(,\[{])"
            r"(/home/(?!<)[a-zA-Z0-9_\-\.]+)"
            r"(?=/|[\"'`\s)\]},]|$)"
        ),
    ),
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
        self.skipped_checks = []
        self.checks_run = 0
        self.files_scanned = 0

    def add_blocking(self, msg: str, file_path: str = "", line_no: int = 0):
        self.passed = False
        prefix = f"[{file_path}:{line_no}] " if file_path and line_no else (f"[{file_path}] " if file_path else "")
        self.blocking_errors.append(f"{prefix}{msg}")

    def add_warning(self, msg: str, file_path: str = "", line_no: int = 0):
        prefix = f"[{file_path}:{line_no}] " if file_path and line_no else (f"[{file_path}] " if file_path else "")
        self.warnings.append(f"{prefix}{msg}")

    def add_skipped(self, msg: str, file_path: str = "", line_no: int = 0):
        prefix = f"[{file_path}:{line_no}] " if file_path and line_no else (f"[{file_path}] " if file_path else "")
        self.skipped_checks.append(f"{prefix}{msg}")


_AUDIT_IGNORE_PAT_RE = re.compile(r"#\s*audit:ignore-pattern\s+\S+")


def _is_auditor_file(file_str: str) -> bool:
    """Return True strictly if file_str resolves to one of xpublish's own auditor scripts."""
    if not file_str:
        return False
    try:
        return Path(file_str).resolve() in _AUDITOR_OWN_FILES
    except OSError:
        return False


def _shannon_entropy(text: str) -> float:
    """Compute Shannon entropy (bits/char) for high-entropy base64/token discrimination."""
    if not text:
        return 0.0
    counts: Dict[str, int] = {}
    for ch in text:
        counts[ch] = counts.get(ch, 0) + 1
    total = float(len(text))
    return -sum((cnt / total) * math.log2(cnt / total) for cnt in counts.values())


def _looks_like_path_not_secret(val: str) -> bool:
    """R-04 / E-6 guard: prevent file paths (e.g. certs/server_key.pem) from FPing Generic Secret Assignment."""
    if _PATH_EXT_RE.search(val):
        return True
    if "/" in val:
        has_upper = any("A" <= c <= "Z" for c in val)
        has_lower = any("a" <= c <= "z" for c in val)
        has_digit = any("0" <= c <= "9" for c in val)
        has_b64_sym = ("+" in val) or ("=" in val)
        char_classes = int(has_upper) + int(has_lower) + int(has_digit) + int(has_b64_sym)
        ent = _shannon_entropy(val)
        if char_classes >= 3 and ent >= 3.5:
            return False
        # E-6: Catch 2-class high-entropy base64 secrets containing `/` while keeping lowercase/TitleCase paths clean
        segments = [seg for seg in val.split("/") if seg]
        is_title_or_lower_path = bool(segments) and all(
            re.fullmatch(r"[A-Z]?[a-z_.-]+", seg) for seg in segments
        )
        if (
            char_classes >= 2
            and ent >= 3.8
            and re.fullmatch(r"[A-Za-z0-9+/=]+", val)
            and not is_title_or_lower_path
        ):
            return False
        return True
    return False


def _looks_like_unquoted_code_identifier(val: str) -> bool:
    """AE-SEC guard: keep unquoted `.env` secret detection free of Python/code identifier FPs."""
    if re.fullmatch(r"[a-z][a-z0-9_.]*", val):
        return True
    if re.fullmatch(r"[A-Z][A-Z0-9_]*", val):
        return True
    if re.fullmatch(r"[A-Z][a-z]+(?:[A-Z][a-z]+)+", val):
        return True
    if re.fullmatch(r"[A-Za-z_][A-Za-z_]*(?:\.[A-Za-z_][A-Za-z_]*)+", val):
        return True
    has_upper = any("A" <= c <= "Z" for c in val)
    has_lower = any("a" <= c <= "z" for c in val)
    has_digit = any("0" <= c <= "9" for c in val)
    has_sym = any(c in "+/=-_" for c in val)
    char_classes = int(has_upper) + int(has_lower) + int(has_digit) + int(has_sym)
    return char_classes < 2 or _shannon_entropy(val) < 3.2


def _get_cached_file(
    path: Path,
    file_cache: Optional[Dict[Path, Tuple[bytes, str, Optional[ast.Module]]]] = None,
    parse_ast: bool = False,
) -> Tuple[bytes, str, Optional[ast.Module]]:
    """AE-13 per-run cache for (raw_bytes, utf8_text, optional ast.Module) keyed by resolved Path."""
    resolved = path.resolve()
    if file_cache is not None and resolved in file_cache:
        raw_bytes, text, tree = file_cache[resolved]
        if parse_ast and tree is None:
            tree = ast.parse(text, filename=str(path))
            file_cache[resolved] = (raw_bytes, text, tree)
        return raw_bytes, text, tree

    raw_bytes = path.read_bytes()
    text = raw_bytes.decode("utf-8", errors="ignore")
    tree = ast.parse(text, filename=str(path)) if parse_ast else None
    if file_cache is not None:
        file_cache[resolved] = (raw_bytes, text, tree)
    return raw_bytes, text, tree


def scan_line_for_secrets_and_paths(
    line: str,
    file_str: str,
    line_no: int,
    result: AuditResult,
    context_prefix: str = "",
    resolved_path: str = "",
):
    """Inspect a single line of text for secrets, tokens, or hardcoded machine user paths."""
    clean_line = line.strip()
    if not clean_line:
        return
    # R-03: No blanket `# ... pattern ...` bypass and NO `# nosec` bypass for SECRET/PATH patterns.
    # Explicit opt-out requires `# audit:ignore-pattern <reason>`; `re.compile(` exemption is auditor-only.
    if _AUDIT_IGNORE_PAT_RE.search(clean_line):
        return
    if "re.compile(" in clean_line and _is_auditor_file(resolved_path or file_str):
        return

    for label, pat in SECRET_PATTERNS:
        for match in pat.finditer(clean_line):
            matched_val = match.group(0)
            low_val = matched_val.lower()
            if label == "Generic Secret Assignment":
                quoted_val = match.group(2) if match.lastindex and match.lastindex >= 2 else None
                unquoted_val = match.group(3) if match.lastindex and match.lastindex >= 3 else None
                assigned_val = quoted_val or unquoted_val or matched_val
                if any(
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
                if quoted_val is None and _looks_like_unquoted_code_identifier(assigned_val):
                    continue
                if _looks_like_path_not_secret(assigned_val):
                    continue
            masked = matched_val[:4] + "..." + matched_val[-4:] if len(matched_val) > 8 else "***"
            result.add_blocking(f"{context_prefix}Potential {label} detected: `{masked}`", file_str, line_no)

    for label, pat in PATH_PATTERNS:
        for match in pat.finditer(clean_line):
            matched_path = re.sub(r"[/\\]+", "/", match.group(1).lower()).replace("%3a", ":")
            if not any(allowed in matched_path for allowed in EXCLUDED_PATH_ALLOWLIST):
                result.add_blocking(
                    f"{context_prefix}Hardcoded absolute machine user path ({label}): `{match.group(1)}`",
                    file_str,
                    line_no,
                )


def audit_file_content(
    path: Path,
    result: AuditResult,
    allowed_lines: Set[int] = None,
    file_cache: Optional[Dict[Path, Tuple[bytes, str, Optional[ast.Module]]]] = None,
):
    """Scan file lines for secrets, credentials, and hardcoded absolute machine paths."""
    try:
        _, content, _ = _get_cached_file(path, file_cache=file_cache, parse_ast=False)
    except Exception as e:
        result.add_warning(f"Unable to read file: {e}", str(path))
        return

    for idx, line in enumerate(content.splitlines(), 1):
        if allowed_lines is not None and idx not in allowed_lines:
            continue
        scan_line_for_secrets_and_paths(line, str(path), idx, result)


_SAFE_YAML_LOADERS = {"SafeLoader", "CSafeLoader", "BaseLoader", "CBaseLoader"}
_SUBPROCESS_CALLS = {"Popen", "run", "call", "check_call", "check_output"}
_MEM_INJECT_APIS = {"VirtualAlloc", "VirtualAllocEx", "WriteProcessMemory", "CreateRemoteThread"}
_HTTP_CLIENT_MODS = {"requests", "httpx", "aiohttp"}
_HTTP_CLIENT_METHODS = {"get", "post", "put", "delete", "patch", "request", "head"}


def _expr_tail_name(node: ast.AST) -> str:
    """Extract rightmost identifier name from an ast.Name or ast.Attribute node."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return ""


def audit_python_ast(
    path: Path,
    result: AuditResult,
    allowed_lines: Set[int] = None,
    file_cache: Optional[Dict[Path, Tuple[bytes, str, Optional[ast.Module]]]] = None,
):
    """Parse Python AST to detect dangerous security calls, shell injection, and broad exception passes."""
    try:
        _, source, tree = _get_cached_file(path, file_cache=file_cache, parse_ast=True)
    except SyntaxError as e:
        result.add_blocking(f"Python SyntaxError: {e.msg}", str(path), e.lineno or 0)
        return
    except Exception as e:
        result.add_warning(f"Unable to read Python file: {e}", str(path))
        return

    lines = source.splitlines()

    def in_scope(lineno: int) -> bool:
        return allowed_lines is None or lineno in allowed_lines

    def node_in_scope(node: ast.AST) -> bool:
        """E-3: Check whether any line in a multiline AST node span falls within PR diff scope."""
        if allowed_lines is None:
            return True
        start = getattr(node, "lineno", 0)
        end = getattr(node, "end_lineno", None) or start
        return any(in_scope(ln) for ln in range(start, end + 1))

    def has_nosec(node: ast.AST) -> bool:
        start = max(0, getattr(node, "lineno", 1) - 1)
        end = min(len(lines), getattr(node, "end_lineno", start + 1))
        return any("# nosec" in ln for ln in lines[start:end])

    # Pre-collect module-level import aliases so function-call resolution is order-independent
    base_aliases: Dict[str, str] = {}
    for stmt in tree.body:
        if isinstance(stmt, ast.Import):
            for alias in stmt.names:
                local = alias.asname or alias.name.split(".")[0]
                base_aliases[local] = alias.name if alias.asname else alias.name.split(".")[0]
        elif isinstance(stmt, ast.ImportFrom) and stmt.module:
            for alias in stmt.names:
                if alias.name != "*":
                    local = alias.asname or alias.name
                    base_aliases[local] = f"{stmt.module}.{alias.name}"

    class SecurityVisitor(ast.NodeVisitor):
        def __init__(self):
            self.alias_map: Dict[str, str] = dict(base_aliases)

        def visit_Import(self, node: ast.Import):
            for alias in node.names:
                local = alias.asname or alias.name.split(".")[0]
                self.alias_map[local] = alias.name if alias.asname else alias.name.split(".")[0]
            self.generic_visit(node)

        def visit_ImportFrom(self, node: ast.ImportFrom):
            if node.module:
                for alias in node.names:
                    if alias.name != "*":
                        local = alias.asname or alias.name
                        self.alias_map[local] = f"{node.module}.{alias.name}"
            self.generic_visit(node)

        def _resolve_call_name(self, func_node: ast.AST) -> str:
            parts: List[str] = []
            cur = func_node
            while isinstance(cur, ast.Attribute):
                parts.append(cur.attr)
                cur = cur.value
            if isinstance(cur, ast.Name):
                root = self.alias_map.get(cur.id, cur.id)
                parts.reverse()
                return ".".join([root] + parts) if parts else root
            return ""

        def visit_Call(self, node: ast.Call):
            if node_in_scope(node):
                fqn = self._resolve_call_name(node.func)
                tail = fqn.split(".")[-1] if fqn else _expr_tail_name(node.func)

                # 1. Check eval / exec / compile / __import__ (direct or builtins.*)
                if fqn in {
                    "eval", "exec", "compile", "__import__",
                    "builtins.eval", "builtins.exec", "builtins.compile", "builtins.__import__",
                }:
                    result.add_blocking(
                        f"Dangerous dynamic code execution call: `{fqn}()`", str(path), node.lineno
                    )

                # 2. Check os.system, os.popen, posix.system, posix.popen (incl. from-imports)
                elif fqn in {"os.system", "os.popen", "posix.system", "posix.popen"}:
                    result.add_blocking(
                        f"Insecure `{fqn}()` invocation. "
                        "Use parameterized `subprocess.run(..., shell=False)`",
                        str(path), node.lineno
                    )

                # 3. Check subprocess shell=True (module-qualified or from-imported)
                if (
                    fqn in {f"subprocess.{m}" for m in _SUBPROCESS_CALLS}
                    or (isinstance(node.func, ast.Attribute) and node.func.attr in _SUBPROCESS_CALLS)
                ):
                    for kw in node.keywords:
                        if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                            result.add_blocking(
                                "Subprocess execution with `shell=True` (Shell Injection risk)", str(path), node.lineno
                            )

                # 4. Check unsafe deserialization (pickle / _pickle / marshal / yaml.load) & tempfile.mktemp
                if fqn in {
                    "pickle.load", "pickle.loads", "_pickle.load", "_pickle.loads",
                    "marshal.load", "marshal.loads",
                }:
                    result.add_blocking(
                        f"Insecure deserialization with `{fqn}()` (Arbitrary Code Execution risk)",
                        str(path), node.lineno
                    )
                elif fqn == "yaml.load":
                    safe_loader = False
                    for kw in node.keywords:
                        if kw.arg == "Loader" and _expr_tail_name(kw.value) in _SAFE_YAML_LOADERS:
                            safe_loader = True
                            break
                    if not safe_loader and len(node.args) >= 2:
                        if _expr_tail_name(node.args[1]) in _SAFE_YAML_LOADERS:
                            safe_loader = True
                    if not safe_loader:
                        result.add_blocking(
                            "Insecure `yaml.load()` without `SafeLoader`/`BaseLoader` (Arbitrary Code Execution risk). "
                            "Use `yaml.safe_load()` or pass `Loader=yaml.SafeLoader`.",
                            str(path), node.lineno
                        )
                elif fqn == "torch.load":
                    has_weights_only = any(
                        kw.arg == "weights_only"
                        and isinstance(kw.value, ast.Constant)
                        and kw.value.value is True
                        for kw in node.keywords
                    )
                    if not has_weights_only and not has_nosec(node):
                        result.add_warning(
                            "`torch.load()` without `weights_only=True` uses pickle deserialization. "
                            "Pass `weights_only=True` or annotate `# nosec` for trusted checkpoints.",
                            str(path), node.lineno
                        )
                elif fqn == "tempfile.mktemp":
                    result.add_blocking(
                        "Insecure `tempfile.mktemp()` (Symlink race condition risk). "
                        "Use `NamedTemporaryFile` or `mkstemp`", str(path), node.lineno
                    )
                elif tail in _MEM_INJECT_APIS:
                    result.add_blocking(
                        f"High-risk memory injection API call detected: `{tail}`", str(path), node.lineno
                    )

                # 5. Check outbound network sockets / HTTP requests (CC-3: honors `# nosec` for Advisory)
                is_net_call = (
                    fqn in {"urllib.request.urlopen", "urllib.urlopen", "socket.connect", "socket.create_connection"}
                    or (
                        "." in fqn
                        and fqn.split(".")[0] in _HTTP_CLIENT_MODS
                        and fqn.split(".")[-1] in _HTTP_CLIENT_METHODS
                    )
                    or (
                        isinstance(node.func, ast.Attribute)
                        and node.func.attr == "connect"
                        and isinstance(node.func.value, ast.Name)
                        and node.func.value.id == "socket"
                    )
                )
                if is_net_call and not has_nosec(node):
                    label_call = fqn or tail
                    result.add_warning(
                        f"Network outbound call `{label_call}()` detected. "
                        "Ensure this call is user-authorized, HTTPS-only, and transmits no private telemetry.",
                        str(path), node.lineno
                    )

            self.generic_visit(node)

        def visit_ExceptHandler(self, node):
            if node_in_scope(node):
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
            timeout=FLAKE8_SUBPROCESS_TIMEOUT,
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
    except subprocess.TimeoutExpired:
        result.add_skipped(
            f"Flake8 audit timed out after {FLAKE8_SUBPROCESS_TIMEOUT}s (SKIPPED)",
            str(target_resolved),
        )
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


_MERMAID_HTML_TAG_RE = re.compile(r"</?(?:br|b|i|span|div|strong|em)\b[^>]*>", re.IGNORECASE)


_MD_HEADING_RE = re.compile(r"^ {0,3}(?:>[ \t]?)*#{1,6}[ \t]+(.+?)(?:[ \t]+#+)?[ \t]*$")
_SETEXT_RE = re.compile(r"^ {0,3}((?:>[ \t]?)*)(?:=+|-+)[ \t]*$")
_BQ_PREFIX_RE = re.compile(r"^ {0,3}((?:>[ \t]?)*)(.*)$")
_NON_SETEXT_PREV_RE = re.compile(r"^(?:[-*+][ \t]|\d+[.)][ \t]|\||<!--|<|#{1,6}[ \t])")
_HTML_ANCHOR_RE = re.compile(
    r"<[a-zA-Z][\w:-]*\s[^>]*?\bid\s*=\s*[\"']([^\"']+)[\"']"
    r"|<a\s[^>]*?\bname\s*=\s*[\"']([^\"']+)[\"']",
    re.IGNORECASE,
)
_LINE_ANCHOR_RE = re.compile(r"^L\d+(?:-L?\d+)?$")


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


def _github_heading_slugs(md_text: str) -> Set[str]:
    """AE-16: GitHub-style heading anchors (frontmatter-safe, CommonMark fences, ATX/Setext/BQ, HTML id/name)."""
    slugs: Set[str] = set()
    counts: Dict[str, int] = {}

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
    prev_bq: Optional[int] = None
    prev_text: Optional[str] = None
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
        for id_val, name_val in _HTML_ANCHOR_RE.findall(line):
            anchor = (id_val or name_val).strip().lower()
            if anchor:
                slugs.add(anchor)
                if anchor.startswith("user-content-"):
                    slugs.add(anchor[len("user-content-"):])
        m_head = _MD_HEADING_RE.match(line)
        if m_head:
            _register(_slugify_heading(m_head.group(1)))
            prev_bq = prev_text = None
            continue
        m_setext = _SETEXT_RE.match(line)
        if m_setext and prev_text is not None and m_setext.group(1).count(">") == prev_bq:
            _register(_slugify_heading(prev_text))
            prev_bq = prev_text = None
            continue
        m_bq = _BQ_PREFIX_RE.match(line)
        bq_depth = m_bq.group(1).count(">") if m_bq else 0
        body = m_bq.group(2) if m_bq else line
        if body.strip() and not body.startswith("    ") and not _NON_SETEXT_PREV_RE.match(body.lstrip()):
            prev_bq, prev_text = bq_depth, body.strip()
        else:
            prev_bq = prev_text = None
    return slugs


def _missing_heading_anchor(fragment: str, target_text: str) -> bool:
    """True when a non-line-range `#fragment` matches no GitHub-style heading anchor in `target_text`."""
    frag = unquote(fragment).strip()
    if not frag or _LINE_ANCHOR_RE.match(frag):
        return False
    return frag.lower() not in _github_heading_slugs(target_text)


def _audit_mermaid_html_tags(
    md_file: Path,
    md_text: str,
    result: AuditResult,
    allowed_lines: Optional[Set[int]] = None,
) -> None:
    """R-01 / AE-04: Advisory-only scan for HTML tags inside ```mermaid fences (never bare `<`, `--`, or `&`)."""
    in_fence = False
    in_mermaid = False
    fence_char = ""
    fence_len = 0
    for idx, line in enumerate(md_text.splitlines(), 1):
        m_fence = re.match(r"^\s*(`{3,}|~{3,})(.*)$", line)
        if m_fence:
            tok, info = m_fence.group(1), m_fence.group(2).strip().lower()
            if not in_fence:
                in_fence = True
                fence_char = tok[0]
                fence_len = len(tok)
                in_mermaid = info.startswith("mermaid")
            elif tok[0] == fence_char and len(tok) >= fence_len:
                in_fence = False
                in_mermaid = False
                fence_char = ""
                fence_len = 0
            continue
        if in_mermaid and (allowed_lines is None or idx in allowed_lines):
            for m_html in _MERMAID_HTML_TAG_RE.finditer(line):
                result.add_warning(
                    f"Mermaid block contains HTML tag `{m_html.group(0)}`. "
                    "Avoid HTML tags inside Mermaid labels; use plain text or separate nodes.",
                    str(md_file),
                    idx,
                )


def audit_pr_diff_invariants(
    target: Path,
    result: AuditResult,
    base_ref: str = "",
    skip_flake8: bool = False,
    pr_body_path: str = "",
    full_history: bool = False,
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
    _, st_out = _run_git_text(target, ["status", "--porcelain"], result=result)
    for st_line in st_out.splitlines():
        if st_line.startswith("?? "):
            untracked = st_line[3:].strip()
            result.add_blocking(
                f"Untracked unignored file in worktree: `{untracked}`. "
                "Remove scratch debris or stage intentionally before shipping PR.",
                str(target / untracked),
            )

    # 2. Check Git author identity, timestamp freshness (BG-4), and author.name consistency (BG-5)
    _, author_raw = _run_git_text(target, ["log", "-1", "--format=%an|%ae|%at|%ct"], result=result)
    author_out = author_raw.strip()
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
            _, hist_out = _run_git_text(
                target,
                ["log", "-n", "50", f"--author={author_email}", "--format=%an"],
                result=result,
            )
            prior_names = {
                n.strip()
                for n in hist_out.splitlines()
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
        _, wt_out = _run_git_text(target, ["diff", "--name-only", "HEAD"], result=result)
        if wt_out.strip():
            diff_range_args.append("HEAD")
        else:
            diff_range_args.extend(["HEAD~1", "HEAD"])

    _, diff_text = _run_git_text(target, ["diff", "-U0"] + diff_range_args, result=result)
    added_by_file = parse_unified_diff_added_lines(target, diff_text)
    rc_am, out_am = _run_git_text(target, ["diff", "--name-only", "--diff-filter=AM"] + diff_range_args, result=result)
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

    # AE-13: Cache file bytes/text/AST and batch `git ls-files --eol` in 1 call instead of O(2N)
    pr_file_cache: Dict[Path, Tuple[bytes, str, Optional[ast.Module]]] = {}
    crlf_candidates: Dict[Path, str] = {}
    target_resolved = target.resolve()
    for fpath in added_by_file:
        if not fpath.exists() or not fpath.is_file():
            continue
        if fpath.suffix.lower() in content_suffixes and fpath.suffix.lower() != ".ps1":
            try:
                raw_bytes, _, _ = _get_cached_file(fpath, file_cache=pr_file_cache, parse_ast=False)
                if b"\r\n" in raw_bytes:
                    crlf_candidates[fpath] = fpath.resolve().relative_to(target_resolved).as_posix()
            except (OSError, ValueError) as exc:
                result.add_warning(f"Unable to inspect line endings: {exc}", str(fpath))

    index_lf_map: Dict[str, bool] = {}
    if crlf_candidates:
        rel_list = list(crlf_candidates.values())
        for chunk_i in range(0, len(rel_list), 100):
            rc_eol, out_eol = _run_git_text(
                target,
                ["ls-files", "--eol", "--"] + rel_list[chunk_i: chunk_i + 100],
                result=result,
            )
            if rc_eol == 0:
                for eol_line in out_eol.splitlines():
                    if "\t" in eol_line:
                        attrs, rel_entry = eol_line.split("\t", 1)
                        index_lf_map[rel_entry.strip()] = "i/lf" in attrs

    for fpath, line_set in added_by_file.items():
        if not fpath.exists() or not fpath.is_file():
            continue
        fname = fpath.name.lower()
        if fname in FORBIDDEN_FILES or fpath.suffix.lower() in FORBIDDEN_EXTS or fname.startswith("scratch"):
            result.add_blocking(f"Forbidden build or scratch artifact in PR diff: `{fpath.name}`", str(fpath))

        try:
            rel_posix = fpath.resolve().relative_to(target_resolved).as_posix()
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

        # Check accidental CRLF injection on text files (compare against batched index EOL + base blob)
        if fpath in crlf_candidates:
            rel_git = crlf_candidates[fpath]
            index_is_lf = index_lf_map.get(rel_git, False)
            if not index_is_lf:
                ref_for_blob = base_ref if base_ref else "HEAD"
                rc_blob, blob_bytes = _run_git_bytes(target, ["show", f"{ref_for_blob}:{rel_git}"], result=result)
                base_has_crlf = rc_blob == 0 and (b"\r\n" in blob_bytes)
                if not base_has_crlf:
                    result.add_blocking(
                        "CRLF (`\\r\\n`) line endings injected into LF-based file. "
                        "Normalize to LF (`\\n`) before PR push.",
                        str(fpath),
                    )

        if fpath.suffix.lower() in content_suffixes or fname in {".env", "env"}:
            audit_file_content(fpath, result, allowed_lines=line_set, file_cache=pr_file_cache)

        if fpath.suffix.lower() == ".md":
            try:
                _, md_txt, _ = _get_cached_file(fpath, file_cache=pr_file_cache, parse_ast=False)
                _audit_mermaid_html_tags(fpath, md_txt, result, allowed_lines=line_set if line_set else None)
            except OSError:
                pass

        if fpath.suffix.lower() == ".py" and not fname.startswith("test_"):
            audit_python_ast(fpath, result, allowed_lines=line_set, file_cache=pr_file_cache)
        elif fpath.suffix.lower() == ".py":
            # Still verify valid Python syntax on test files
            try:
                _get_cached_file(fpath, file_cache=pr_file_cache, parse_ast=True)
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
    audit_commit_ancestry(target, result, platform="pr", base_ref=base_ref, full_history=full_history)


def _run_git_text(
    target: Path,
    args: List[str],
    result: Optional[AuditResult] = None,
    timeout: int = GIT_SUBPROCESS_TIMEOUT,
) -> Tuple[int, str]:
    """Run a read-only git command with UTF-8 safe decoding and hard timeout; returns (returncode, stdout)."""
    try:
        proc = subprocess.run(
            ["git", "-c", "core.quotepath=false", "-C", str(target)] + args,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            timeout=timeout,
        )
        return proc.returncode, proc.stdout or ""
    except subprocess.TimeoutExpired:
        if result is not None:
            subcmd = " ".join(args[:3])
            result.add_skipped(f"Git command `git {subcmd}` timed out after {timeout}s (SKIPPED)", str(target))
        return 124, ""
    except OSError:
        return 127, ""


def _run_git_bytes(
    target: Path,
    args: List[str],
    result: Optional[AuditResult] = None,
    timeout: int = GIT_SUBPROCESS_TIMEOUT,
) -> Tuple[int, bytes]:
    """Run a read-only git command returning raw bytes with hard timeout."""
    try:
        proc = subprocess.run(
            ["git", "-c", "core.quotepath=false", "-C", str(target)] + args,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
            timeout=timeout,
        )
        return proc.returncode, proc.stdout or b""
    except subprocess.TimeoutExpired:
        if result is not None:
            subcmd = " ".join(args[:3])
            result.add_skipped(f"Git command `git {subcmd}` timed out after {timeout}s (SKIPPED)", str(target))
        return 124, b""
    except OSError:
        return 127, b""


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
    full_history: bool = False,
) -> None:
    """
    Public-Push Commit Ancestry Gate (`<ancestry_base>..HEAD` or `--full-history`) for `--platform pr` / `github`.
    1. Resolves `<ancestry_base>` via explicit `base_ref` or `git merge-base HEAD <ref>` across
       `@{upstream}`, `origin/main`, `origin/master`, `main`, `master` (or scans root..HEAD under `full_history=True`).
    2. Emits an explicit Advisory when a local-only/remote-less repository has no differing base ref
       unless `--full-history` or `--base-ref` was provided (AE-ANC).
    3. Blocks deleted sensitive/credential files in ancestry (`git log --diff-filter=D`).
    4. Blocks secrets and hardcoded Dual-OS machine user paths on added (`+`) lines across commits
       (bounded at 200 commits / 5 MiB patch).
    5. Emits a concise Advisory notice when `> 1` unpushed commits were audited under `--platform github`
       or `--platform pr` without an explicit `--base-ref` (reminding to branch cleanly off `R_pub/<base>`).
    """
    target = Path(target_dir).resolve()
    plat = (platform or "github").lower()
    explicit_base = (base_ref or "").strip()

    rc_wt, out_wt = _run_git_text(target, ["rev-parse", "--is-inside-work-tree"], result=result)
    if rc_wt != 0 or out_wt.strip().lower() != "true":
        return

    rc_top, out_top = _run_git_text(target, ["rev-parse", "--show-toplevel"], result=result)
    repo_root = Path(out_top.strip()).resolve() if (rc_top == 0 and out_top.strip()) else target

    rc_head, out_head = _run_git_text(target, ["rev-parse", "--verify", "--quiet", "HEAD^{commit}"], result=result)
    if rc_head != 0 or not out_head.strip():
        return
    head_sha = out_head.strip()

    _, branch_out = _run_git_text(target, ["rev-parse", "--abbrev-ref", "HEAD"], result=result)
    current_branch = branch_out.strip()

    ancestry_base = ""
    base_label = ""
    n_commits = 0
    is_full_history = False
    upstream_synced = False

    if full_history:
        rc_cnt, out_cnt = _run_git_text(target, ["rev-list", "--count", "HEAD"], result=result)
        if rc_cnt != 0 or not out_cnt.strip().isdigit() or int(out_cnt.strip()) == 0:
            return
        n_commits = int(out_cnt.strip())
        base_label = "<root>"
        is_full_history = True
    elif explicit_base:
        rc_ref, out_ref = _run_git_text(
            target, ["rev-parse", "--verify", "--quiet", f"{explicit_base}^{{commit}}"], result=result
        )
        if rc_ref != 0 or not out_ref.strip():
            result.add_warning(
                f"Explicit `--base-ref` (`{explicit_base}`) could not be resolved for commit-ancestry audit.",
                str(target),
            )
            return
        ref_sha = out_ref.strip()
        if ref_sha == head_sha:
            return
        rc_mb, out_mb = _run_git_text(target, ["merge-base", "HEAD", ref_sha], result=result)
        cand_base = out_mb.strip() if rc_mb == 0 and out_mb.strip() else ref_sha
        if cand_base == head_sha:
            return
        rc_cnt, out_cnt = _run_git_text(target, ["rev-list", "--count", f"{cand_base}..HEAD"], result=result)
        if rc_cnt != 0 or not out_cnt.strip().isdigit() or int(out_cnt.strip()) == 0:
            return
        ancestry_base = cand_base
        base_label = explicit_base
        n_commits = int(out_cnt.strip())
    else:
        # AE-11 & AE-13: Expand Dual-Credit Fork refs + batch resolution via single `git for-each-ref`
        candidate_refs = (
            "@{upstream}",
            "origin/main",
            "origin/master",
            "upstream/main",
            "upstream/master",
            "origin/develop",
            "main",
            "master",
            "develop",
        )
        refs_map: Dict[str, str] = {}
        rc_refs, out_refs = _run_git_text(
            target,
            ["for-each-ref", "--format=%(refname:short)|%(objectname)", "refs/heads", "refs/remotes"],
            result=result,
        )
        if rc_refs == 0 and out_refs:
            for rline in out_refs.splitlines():
                if "|" in rline:
                    rname, rsha = rline.split("|", 1)
                    refs_map[rname.strip()] = rsha.strip()
        rc_up, out_up = _run_git_text(
            target, ["rev-parse", "--verify", "--quiet", "@{upstream}^{commit}"], result=result
        )
        if rc_up == 0 and out_up.strip():
            refs_map["@{upstream}"] = out_up.strip()
            if refs_map["@{upstream}"] == head_sha:
                upstream_synced = True

        seen_shas: Set[str] = set()
        for cand in candidate_refs:
            ref_sha = refs_map.get(cand, "")
            if not ref_sha:
                continue
            if ref_sha == head_sha:
                if cand == "@{upstream}" and current_branch in {"main", "master", "develop"}:
                    return
                continue
            if ref_sha in seen_shas:
                continue
            seen_shas.add(ref_sha)
            rc_mb, out_mb = _run_git_text(target, ["merge-base", "HEAD", ref_sha], result=result)
            if rc_mb != 0 or not out_mb.strip():
                continue
            mb_sha = out_mb.strip()
            if mb_sha == head_sha:
                continue
            rc_cnt, out_cnt = _run_git_text(target, ["rev-list", "--count", f"{mb_sha}..HEAD"], result=result)
            if rc_cnt == 0 and out_cnt.strip().isdigit() and int(out_cnt.strip()) > 0:
                ancestry_base = mb_sha
                base_label = cand
                n_commits = int(out_cnt.strip())
                break

    if not is_full_history and (not ancestry_base or n_commits <= 0):
        if not explicit_base and not upstream_synced:
            result.add_warning(
                "Commit ancestry audit skipped: no remote or differing base ref found for `HEAD` "
                "(local-only/remote-less repository). Pass `--full-history` or `--base-ref <ref>` "
                "to scan full commit history for historical secret leaks before pushing.",
                str(target),
            )
        return

    rev_range = "HEAD" if is_full_history else f"{ancestry_base}..HEAD"
    range_label = "full history (HEAD)" if is_full_history else f"{base_label}..HEAD"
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
    rc_del, out_del = _run_git_text(target, del_cmd, result=result)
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
                        f"recoverable in Git history (`{range_label}`). Rewrite history or "
                        "re-branch cleanly off `R_pub/<base>` before pushing.",
                        ln,
                    )

    # (b) Leaked secrets & hardcoded machine user paths on added lines across ancestor commits
    if n_commits > ANCESTRY_MAX_COMMITS:
        result.add_warning(
            f"Commit ancestry audit capped at the most recent {ANCESTRY_MAX_COMMITS} of {n_commits} commits "
            f"in `{range_label}`. Pass a narrower `--base-ref` to inspect older commits.",
            str(target),
        )

    patch_cmd = [
        "git",
        "-c",
        "core.quotepath=false",
        "-C",
        str(target),
        "log",
    ]
    if is_full_history:
        patch_cmd.append("--root")
    patch_cmd.extend([
        "-p",
        "--no-color",
        "--no-ext-diff",
        "-U0",
        f"-n{ANCESTRY_MAX_COMMITS}",
        "--format=COMMIT_ANCESTRY_MARKER:%h",
        rev_range,
    ])
    hunk_re = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")
    bytes_read = 0
    patch_truncated = False
    patch_timed_out = False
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
        timed_out_flag = [False]
        deadline = time.monotonic() + ANCESTRY_POPEN_TIMEOUT

        def _on_popen_timeout():
            timed_out_flag[0] = True
            try:
                proc.terminate()
            except OSError:
                pass

        timer = threading.Timer(ANCESTRY_POPEN_TIMEOUT, _on_popen_timeout)
        timer.daemon = True
        timer.start()
        try:
            if proc.stdout is not None:
                for raw_bytes in proc.stdout:
                    if timed_out_flag[0] or time.monotonic() > deadline:
                        timed_out_flag[0] = True
                        break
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
                            cur_resolved = str((repo_root / cur_file).resolve())
                            if len(added_text) <= 65536:
                                scan_line_for_secrets_and_paths(
                                    added_text,
                                    cur_file,
                                    cur_new_line,
                                    result,
                                    context_prefix=f"Commit ancestry ({cur_sha}): ",
                                    resolved_path=cur_resolved,
                                )
                            else:
                                # AE-11: Scan head/tail 32 KiB and warn rather than silently skipping minified lines
                                scan_line_for_secrets_and_paths(
                                    added_text[:32768],
                                    cur_file,
                                    cur_new_line,
                                    result,
                                    context_prefix=f"Commit ancestry ({cur_sha}, head): ",
                                    resolved_path=cur_resolved,
                                )
                                scan_line_for_secrets_and_paths(
                                    added_text[-32768:],
                                    cur_file,
                                    cur_new_line,
                                    result,
                                    context_prefix=f"Commit ancestry ({cur_sha}, tail): ",
                                    resolved_path=cur_resolved,
                                )
                                result.add_warning(
                                    f"Commit ancestry ({cur_sha}): oversized added line "
                                    f"({len(added_text):,} chars > 65,536) scanned at head/tail 32 KiB; "
                                    "inspect manually if minified bundle.",
                                    cur_file,
                                    cur_new_line,
                                )
                            cur_new_line += 1
                        elif line.startswith(" "):
                            cur_new_line += 1
                        elif line.startswith("-") or line.startswith("\\"):
                            pass
                        else:
                            in_hunk = False
        finally:
            timer.cancel()
            patch_timed_out = timed_out_flag[0]
            if patch_truncated or patch_timed_out:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=3)
            if proc.stdout is not None:
                proc.stdout.close()
            if not patch_truncated and not patch_timed_out:
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=3)
                    patch_timed_out = True
    except OSError as exc:
        result.add_warning(f"Commit ancestry patch scan could not execute: {exc}", str(target))

    if patch_timed_out:
        result.add_skipped(
            f"Commit ancestry patch scan timed out after {int(ANCESTRY_POPEN_TIMEOUT)}s (SKIPPED)",
            str(target),
        )

    if patch_truncated:
        max_mb = ANCESTRY_MAX_PATCH_BYTES // (1024 * 1024)
        result.add_warning(
            f"Commit ancestry patch scan capped at {max_mb} MiB in `{range_label}`. "
            "Inspect remaining commits manually or pass a narrower `--base-ref`.",
            str(target),
        )

    # (c) Multi-commit unpushed ancestry advisory notice
    if not is_full_history and n_commits > 1 and (plat == "github" or (plat == "pr" and not explicit_base)):
        result.add_warning(
            f"Multi-commit unpushed ancestry audited: {n_commits} commits in `{range_label}` "
            f"(base `{ancestry_base[:7]}`). If descended from a private or embargoed lineage, "
            "re-branch cleanly off the public remote base (`R_pub/<base>`) before pushing.",
            str(target),
        )

    ancestry_blocking = len(result.blocking_errors) - blocking_before
    if ancestry_blocking == 0:
        print(f"  ✓ Commit Ancestry Gate (`{range_label}`, {n_commits} commit(s)): 100% CLEAN")
    else:
        print(
            f"  ❌ Commit Ancestry Gate (`{range_label}`, {n_commits} commit(s)): "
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

        if cp.has_option("general", "supportsQt6"):
            result.add_warning(
                "Deprecated metadata key `supportsQt6` detected; remove it and declare `qgisMaximumVersion=4.99` "
                "for QGIS 4 / Qt6 compatibility.",
                str(path),
            )

    except Exception as e:
        result.add_blocking(f"Failed to parse `metadata.txt`: {e}", str(path))


def audit_qgis_plugin_invariants(
    target: Path,
    result: AuditResult,
    skip_qt6: bool = False,
    qt6_strict: bool = False,
    file_cache: Optional[Dict[Path, Tuple[bytes, str, Optional[ast.Module]]]] = None,
):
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
                    ast_cache = (
                        {p: (txt, tree) for p, (_, txt, tree) in file_cache.items() if tree is not None}
                        if file_cache
                        else None
                    )
                    qt6_issues = mod.audit_directory_for_qt6(
                        target, qt6_strict=qt6_strict, ast_cache=ast_cache
                    )
                    blocking_qt6 = [issue for issue in qt6_issues if issue[3] == "ERROR"]
                    warning_qt6 = [issue for issue in qt6_issues if issue[3] != "ERROR"]
                    for rel, line, col, sev, msg in blocking_qt6:
                        result.add_blocking(
                            f"Qt6 / QGIS 4 forward-compatibility violation: {msg}", str(target / rel), line
                        )
                    for rel, line, col, sev, msg in warning_qt6:
                        result.add_warning(
                            f"Qt6 / QGIS 4 forward-compatibility advisory: {msg}", str(target / rel), line
                        )
                    if not blocking_qt6:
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
        rc_ls, out_ls = _run_git_text(target, ["ls-files", "-z"], result=result)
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
        rc_log, out_log = _run_git_text(target, ["log", "--format=%at"], result=result)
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
    qt6_strict: bool = False,
    base_ref: str = "",
    pr_body_path: str = "",
    academic: bool = False,
    full_history: bool = False,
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
            full_history=full_history,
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
    file_cache: Dict[Path, Tuple[bytes, str, Optional[ast.Module]]] = {}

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
            audit_file_content(f, result, file_cache=file_cache)
        if suffix == ".md" and name.startswith("readme"):
            try:
                _, text, _ = _get_cached_file(f, file_cache=file_cache, parse_ast=False)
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
        if suffix == ".md" and platform.lower() == "github":
            try:
                _, md_text, _ = _get_cached_file(f, file_cache=file_cache, parse_ast=False)
                _audit_mermaid_html_tags(f, md_text, result)
            except OSError as exc:
                _ = exc

    # 3. Scan Python AST (cached for reuse in skill/qgis invariants)
    py_files = [f for f in all_files if f.suffix.lower() == ".py" and not f.name.startswith("test_")]
    for py in py_files:
        audit_python_ast(py, result, file_cache=file_cache)

    # 4. Flake8 Code Quality Audit
    if not skip_flake8 and platform.lower() != "skill":
        print("🔍 Checking Flake8 code quality & styling...")
        audit_flake8(target, result)

    # 5. Platform-Specific Invariants
    if platform.lower() == "skill":
        audit_skill_invariants(target, result, file_cache=file_cache)

    elif platform.lower() == "qgis":
        meta_file = target / "metadata.txt"
        audit_qgis_metadata(meta_file, result)
        audit_qgis_plugin_invariants(
            target, result, skip_qt6=skip_qt6, qt6_strict=qt6_strict, file_cache=file_cache
        )

        dist_dir = target / "dist"
        if dist_dir.exists():
            zips = list(dist_dir.glob("*.zip"))
            if zips:
                result.add_warning(
                    "dist/*.zip present. For QGIS single-root zip packaging, run `package_qgis.py` in /xpublish."
                )

    elif platform.lower() == "food4rhino":
        # AE-11: Filter already-walked `all_files` (respecting excluded build/git dirs)
        assemblies = [f for f in all_files if f.suffix.lower() in {".gha", ".dll"}]
        sample_gh = [f for f in all_files if f.suffix.lower() == ".gh"]
        if not assemblies:
            result.add_blocking(
                "No compiled `.gha` or `.dll` found. Food4Rhino requires a compiled plugin assembly."
            )
        if not sample_gh:
            result.add_warning("No sample `.gh` canvas found. Recommended for Food4Rhino.")

    elif platform.lower() == "github":
        audit_commit_ancestry(target, result, platform="github", base_ref=base_ref, full_history=full_history)
        _audit_orphan_gitlinks(target, result)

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
    r"read_url_content|task_boundary|notify_user|dispatch_subagent|run_subagent)\b"
)
GIT_ADD_ALL_RE = re.compile(r"\bgit\s+(?:-C\s+(?:\"[^\"]+\"|'[^']+'|\S+)\s+)?add\s+(?:-A|--all)\b")
SKILL_MD_MAX_BYTES = 20480       # 20 KB advisory ceiling
SKILL_MD_HARD_MAX_BYTES = 35840  # 35 KB blocking ceiling
SKILL_MD_HARD_MAX_LINES = 750    # 750-line blocking ceiling
SKILL_MD_MAX_BODY_BYTES = 24000  # host preloaded-body limit (post-frontmatter); excess is silently truncated
REF_MD_MAX_BYTES = 35840         # 35 KB advisory ceiling for references/*.md (CC-4)

_MD_TABLE_SEP_RE = re.compile(r"^\s*\|?(?:\s*:?-{3,}:?\s*\|)+\s*:?-{3,}:?\s*\|?\s*$")
_FORBIDDEN_COL_MARKERS = ("❌", "forbidden", "anti-pattern", "bucket 3", "wrong", "bad", "avoid", "do not")
_STRUCTURAL_NEG_TAGS = (
    "Bucket 3",
    "Anti-Pattern",
    "Strictly Forbidden",
    "Forbidden",
    "fails on",
    "fails when",
    "breaks on",
    "zero unqualified",
    "over-specific",
    "❌",
)
_PRE_NEG_RE = re.compile(
    r"(?i)\b(?:never|do\s+not|don't|avoid|forbidden|instead\s+of|rather\s+than|not)\b"
)
_POST_NEG_RE = re.compile(
    r"(?i)(?:\(\s*(?:never|avoid|forbidden|deprecated|removed|anti-pattern)\b|"
    r"\b(?:fails\s+(?:on|when)|breaks\s+on)\b)"
)
_LEGACY_SKIP_TAGS = (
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


def _mask_inline_code(line: str) -> str:
    """E-5: Replace inline backtick spans with equal-length spaces so `|` inside code never splits table cells."""
    out = list(line)
    i = 0
    n = len(line)
    while i < n:
        if line[i] == "`":
            j = i
            while j < n and line[j] == "`":
                j += 1
            ticks = line[i:j]
            end = line.find(ticks, j)
            if end != -1:
                for k in range(i, end + len(ticks)):
                    out[k] = " "
                i = end + len(ticks)
                continue
            i = j
        else:
            i += 1
    return "".join(out)


def _split_md_table_cells(line: str) -> List[Tuple[int, int, int, str]]:
    """E-5: Split a Markdown table row on unescaped `|` outside backticks, with optional leading/trailing `|`."""
    masked = _mask_inline_code(line)
    pipes = [m.start() for m in re.finditer(r"(?<!\\)\|", masked)]
    if not pipes:
        return []
    stripped_l = line.lstrip()
    stripped_r = line.rstrip()
    has_lead = stripped_l.startswith("|") and pipes[0] == len(line) - len(stripped_l)
    has_trail = stripped_r.endswith("|") and pipes[-1] == len(stripped_r) - 1
    bounds: List[Tuple[int, int]] = []
    if not has_lead:
        bounds.append((0, pipes[0]))
    for k in range(len(pipes) - 1):
        bounds.append((pipes[k] + 1, pipes[k + 1]))
    if not has_trail:
        bounds.append((pipes[-1] + 1, len(line)))
    return [(col_idx, s, e, line[s:e]) for col_idx, (s, e) in enumerate(bounds)]


def _is_match_negated(
    line: str,
    match: re.Match,
    cells: List[Tuple[int, int, int, str]],
    forbidden_cols: Set[int],
    allow_legacy_tags: bool = False,
) -> bool:
    """
    R-02 / CC-2 / E-5 negation check:
    1. Table-column-aware: any cell under a `❌`/`Forbidden` column header counts as negated.
    2. Explicit structural prohibition markers (`Bucket 3`, `Forbidden`, `Anti-Pattern`, `❌`,
       `fails on`, `breaks on`, etc.) negate within the cell (for tables) or non-table line.
    3. Directional clause-bounded `±40`-char proximity windows (stopping at `;`, `. `, or `,`):
       preceding negation (`never`, `do not`, `instead of`, `not`, etc.) applies strictly before
       the match, and trailing parenthetical/critique negation applies strictly after the match.
    """
    scope_text = line
    rel_s = match.start()
    rel_e = match.end()

    if cells:
        for col_idx, c_start, c_end, c_text in cells:
            if c_start <= match.start() <= c_end:
                if col_idx in forbidden_cols:
                    return True
                scope_text = c_text
                rel_s = match.start() - c_start
                rel_e = match.end() - c_start
                break

    if any(tag in scope_text for tag in _STRUCTURAL_NEG_TAGS):
        return True

    # E-5: Clause-bounded ±40-char directional proximity windows (stop at `;`, `. `, or `,`)
    win_left_raw = scope_text[max(0, rel_s - 40): rel_s]
    win_right_raw = scope_text[rel_e: min(len(scope_text), rel_e + 40)]
    for sep in (";", ". ", ","):
        if sep in win_left_raw:
            win_left_raw = win_left_raw.rsplit(sep, 1)[-1]
        if sep in win_right_raw:
            win_right_raw = win_right_raw.split(sep, 1)[0]

    if _PRE_NEG_RE.search(win_left_raw) or _POST_NEG_RE.search(win_right_raw):
        return True

    if allow_legacy_tags:
        low_scope = scope_text.lower()
        if any(tag in low_scope for tag in _LEGACY_SKIP_TAGS):
            return True

    return False


def _find_first_non_stdlib_import_line(tree: ast.Module) -> Optional[int]:
    """AE-07: Return earliest line number of any non-stdlib or relative top-level import."""
    stdlib_names: Set[str] = set(getattr(sys, "stdlib_module_names", ()))
    stdlib_names.add("__future__")
    earliest: Optional[int] = None

    def _record(lineno: int) -> None:
        nonlocal earliest
        if earliest is None or lineno < earliest:
            earliest = lineno

    def _inspect_stmts(stmts: List[ast.stmt]) -> None:
        for stmt in stmts:
            if isinstance(stmt, ast.Import):
                for alias in stmt.names:
                    top = alias.name.split(".")[0]
                    if stdlib_names and top not in stdlib_names:
                        _record(stmt.lineno)
            elif isinstance(stmt, ast.ImportFrom):
                if stmt.level and stmt.level > 0:
                    _record(stmt.lineno)
                elif stmt.module:
                    top = stmt.module.split(".")[0]
                    if stdlib_names and top not in stdlib_names:
                        _record(stmt.lineno)
            elif isinstance(stmt, ast.Try):
                _inspect_stmts(stmt.body)
                for handler in stmt.handlers:
                    _inspect_stmts(handler.body)
                _inspect_stmts(stmt.orelse)
                _inspect_stmts(stmt.finalbody)
            elif isinstance(stmt, ast.If) and not _is_main_guard(stmt):
                _inspect_stmts(stmt.body)
                _inspect_stmts(stmt.orelse)

    _inspect_stmts(tree.body)
    return earliest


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


def _has_cli_entrypoint(tree: ast.Module) -> bool:
    """Return True if module defines top-level `def main(...)` or `if __name__ == '__main__':`."""
    for stmt in tree.body:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)) and stmt.name == "main":
            return True
        if _is_main_guard(stmt):
            return True
    return False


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


_PERSONA_PAT = re.compile(
    r"(?i)\b(my\s+(?:laptop|home\s+pc|desktop\s+pc|workstation|personal\s+pc|"
    r"thesis|dissertation|vault)|home\s+pc|windows\s+desktop\s+pc|personal\s+desktop\s+pc)\b"
)
_PLAN_VENDOR_PAT = re.compile(
    r"(?i)\b(?:Ultra\s*20x|Max\s*20x|Pro\s*5x|"
    r"ChatGPT\s+(?:Plus|Pro|Team|Enterprise|Free)|"
    r"Claude\s+(?:Pro|Max|Team|Enterprise)|"
    r"Gemini\s+(?:Advanced|Ultra)|"
    r"Gemini\s+\d+(?:\.\d+)?|Claude\s+(?:Opus|Sonnet|Haiku)\s+\d+(?:\.\d+)?|"
    r"GPT-[4-9](?:\.\d+)*(?:-[a-z0-9-]+)?)\b"
)
_BUCKET3_PAT = re.compile(
    r"(?i)(≤\s*150[- ]words?|150[- ]word\s+caveman|≤\s*12\s+lines|"
    r"\b4[-–]12`?\s+agents\b|\b4[-–]5`?\s+agents\b|\bup\s+to\s+`?6`?\s+concurrent\s+scouts\b|"
    r"<\s*30-line\s+reproduction|\b1:2[-–]4\b|~8\s+workers\b)"
)
_OVERFIT_LAW_PAT = re.compile(
    r"(\bx\s*=\s*0\s*(?:->|→|=>|⇒)\s*y\s*=\s*0(?:\.0)?\b|"
    r"d\s*log\s*\\?\|?Y\\?\|?\s*/\s*d\s*log\s*(?:alpha|α)\s*==\s*p|"
    r"\bf\(x\)\[k:\]\s*==\s*f\(x\[k:\]\)|"
    r"__module__\s*==\s*(?:prod_module|target_module)\b)"
)


def _scan_skill_markdown_check4(
    md_path: Path,
    lines: List[str],
    result: AuditResult,
    excluded_skill_pat: Optional[re.Pattern] = None,
) -> None:
    """
    Check 4 scanner applied to both `SKILL.md` and `references/*.md` (AE-02, AE-03, AE-05, R-02).
    Honors fenced code blocks, Markdown table `❌`/`Forbidden` columns, and clause-bounded `±40`-char negation.
    """
    in_fence = False
    fence_char = ""
    fence_len = 0
    in_table = False
    table_forbidden_cols: Set[int] = set()
    total_lines = len(lines)

    for idx, line in enumerate(lines):
        lineno = idx + 1
        m_fence = re.match(r"^\s*(`{3,}|~{3,})", line)
        if m_fence:
            tok = m_fence.group(1)
            if not in_fence:
                in_fence = True
                fence_char = tok[0]
                fence_len = len(tok)
                in_table = False
                table_forbidden_cols = set()
            elif tok[0] == fence_char and len(tok) >= fence_len:
                in_fence = False
                fence_char = ""
                fence_len = 0
            continue

        cells: List[Tuple[int, int, int, str]] = []
        if not in_fence:
            next_line = lines[idx + 1] if (idx + 1) < total_lines else ""
            if _MD_TABLE_SEP_RE.match(next_line):
                header_cells = _split_md_table_cells(line)
                if header_cells:
                    in_table = True
                    table_forbidden_cols = {
                        c_idx
                        for c_idx, _, _, c_txt in header_cells
                        if any(mk in c_txt.lower() for mk in _FORBIDDEN_COL_MARKERS)
                    }
                    continue
            if in_table:
                if _MD_TABLE_SEP_RE.match(line):
                    continue
                cells = _split_md_table_cells(line)
                if not cells:
                    in_table = False
                    table_forbidden_cols = set()

        # Universal `git add -A` check (AE-05): inspects both prose and code fences (e.g. bash snippets)
        for m_ga in GIT_ADD_ALL_RE.finditer(line):
            if not _is_match_negated(line, m_ga, cells, table_forbidden_cols, allow_legacy_tags=True):
                result.add_warning(
                    f"Broad `{m_ga.group(0)}` detected in skill instructions. "
                    "Use path-scoped `git add -- <path>` after `git status --short` to avoid staging unrelated files.",
                    str(md_path),
                    lineno,
                )

        if in_fence:
            continue

        for m_pers in _PERSONA_PAT.finditer(line):
            if not _is_match_negated(line, m_pers, cells, table_forbidden_cols):
                result.add_warning(
                    f"Potential hardcoded personal hardware/project/thesis string detected: `{m_pers.group(0)}`. "
                    "Use universal, project-agnostic terminology.",
                    str(md_path),
                    lineno,
                )

        for m_pv in _PLAN_VENDOR_PAT.finditer(line):
            if not _is_match_negated(line, m_pv, cells, table_forbidden_cols):
                result.add_warning(
                    f"Potential billing plan or volatile model-generation snapshot detected: `{m_pv.group(0)}`. "
                    "Keep global skills portable and vendor-neutral (Bucket 3).",
                    str(md_path),
                    lineno,
                )

        for m_b3 in _BUCKET3_PAT.finditer(line):
            if not _is_match_negated(line, m_b3, cells, table_forbidden_cols):
                result.add_warning(
                    f"Potential hardcoded Bucket 3 task/swarm quota detected: `{m_b3.group(0)}`. "
                    "Use `/xultra` Cognitive Strategy (`N × K × C × T`) and Pointer-Not-Payload contract instead.",
                    str(md_path),
                    lineno,
                )

        for m_ovf in _OVERFIT_LAW_PAT.finditer(line):
            if not _is_match_negated(line, m_ovf, cells, table_forbidden_cols):
                result.add_warning(
                    f"Potential over-specific session equation/probe detected: `{m_ovf.group(0)}`. "
                    "Apply the 5-Gate Universal Law Falsification Protocol in /xcreate-skill and /xlearn "
                    "(use Zero-Forcing Equilibrium `Δx = 0 => Δy = 0`, baseline-subtracted `ΔY(α) = Y(α) - Y(0)`, "
                    "Prefix Causality / finite lookback `W`, and wrapper-safe live entrypoint calls).",
                    str(md_path),
                    lineno,
                )

        if excluded_skill_pat is not None:
            for m_ex in excluded_skill_pat.finditer(line):
                if not _is_match_negated(line, m_ex, cells, table_forbidden_cols, allow_legacy_tags=True):
                    result.add_warning(
                        f"Reference to locally excluded skill `/{m_ex.group(1)}` "
                        "(listed in sibling `skills.json` `exclude`). Remove or replace with an active skill.",
                        str(md_path),
                        lineno,
                    )

        for m_leg in LEGACY_REMOVED_TOOLS_RE.finditer(line):
            if not _is_match_negated(line, m_leg, cells, table_forbidden_cols, allow_legacy_tags=True):
                result.add_warning(
                    f"Legacy removed tool name `{m_leg.group(1)}` referenced. "
                    "Use current native tools (`read_file`, `write_file`, `edit_file`, `search_web`).",
                    str(md_path),
                    lineno,
                )


def _parse_gitmodules_paths(repo_root: Path) -> Set[str]:
    """Extract normalized POSIX relative submodule paths registered in `<repo_root>/.gitmodules`."""
    gm = repo_root / ".gitmodules"
    paths: Set[str] = set()
    if not gm.is_file():
        return paths
    try:
        text = gm.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return paths
    for line in text.splitlines():
        m = re.match(r"^\s*path\s*=\s*(.+?)\s*$", line)
        if m:
            norm = m.group(1).strip().strip("\"'").replace("\\", "/").strip("/")
            if norm:
                paths.add(norm)
    return paths


def _get_git_repo_tracking_info(
    target: Path,
    result: AuditResult,
) -> Optional[Tuple[Path, Set[str], Set[str], List[Tuple[str, str]], Set[str]]]:
    """
    Collect repo-wide Git index tracking state in one batched `git ls-files -z -s` call.
    Returns `(repo_root, tracked_norm_files, tracked_norm_dirs, gitlinks, gitmodules_paths)` or `None`.
    """
    target_resolved = target.resolve()
    rc_wt, out_wt = _run_git_text(target_resolved, ["rev-parse", "--is-inside-work-tree"], result=result)
    if rc_wt != 0 or out_wt.strip().lower() != "true":
        return None
    rc_top, out_top = _run_git_text(target_resolved, ["rev-parse", "--show-toplevel"], result=result)
    if rc_top != 0 or not out_top.strip():
        return None
    repo_root = Path(out_top.strip()).resolve()
    rc_ls, out_ls = _run_git_text(repo_root, ["ls-files", "-z", "-s"], result=result)
    if rc_ls != 0:
        return None

    tracked_files: Set[str] = set()
    tracked_dirs: Set[str] = set()
    gitlinks: List[Tuple[str, str]] = []
    repo_root_norm = os.path.normcase(str(repo_root))

    for rec in out_ls.split("\0"):
        if not rec or "\t" not in rec:
            continue
        meta, rel = rec.split("\t", 1)
        meta_parts = meta.split()
        if len(meta_parts) < 2:
            continue
        mode, sha = meta_parts[0], meta_parts[1]
        norm_rel = rel.replace("\\", "/").strip("/")
        if mode == "160000":
            gitlinks.append((norm_rel, sha))
            continue
        abs_p = (repo_root / norm_rel).resolve()
        tracked_files.add(os.path.normcase(str(abs_p)))
        cur_parent = abs_p.parent
        while True:
            cur_norm = os.path.normcase(str(cur_parent))
            if cur_norm in tracked_dirs:
                break
            tracked_dirs.add(cur_norm)
            if cur_norm == repo_root_norm or cur_parent == cur_parent.parent:
                break
            cur_parent = cur_parent.parent

    gitmodules_paths = _parse_gitmodules_paths(repo_root)
    return repo_root, tracked_files, tracked_dirs, gitlinks, gitmodules_paths


def _audit_orphan_gitlinks(
    target: Path,
    result: AuditResult,
    git_info: Optional[Tuple[Path, Set[str], Set[str], List[Tuple[str, str]], Set[str]]] = None,
) -> None:
    """Flag any `160000` gitlink at or inside `target` that lacks a `.gitmodules` entry as Blocking."""
    target_resolved = target.resolve()
    target_norm = os.path.normcase(str(target_resolved))
    target_prefix = target_norm.rstrip("\\/") + os.sep
    infos_to_check = []
    if git_info is not None:
        infos_to_check.append(git_info)
    else:
        info = _get_git_repo_tracking_info(target_resolved, result)
        if info is not None:
            infos_to_check.append(info)
    if (target_resolved / ".git").exists() and target_resolved.parent != target_resolved:
        parent_info = _get_git_repo_tracking_info(target_resolved.parent, result)
        if parent_info is not None and (not infos_to_check or parent_info[0] != infos_to_check[0][0]):
            infos_to_check.append(parent_info)

    seen_orphans: Set[Tuple[str, str]] = set()
    for repo_root, _, _, gitlinks, gitmodules_paths in infos_to_check:
        for gl_rel, gl_sha in gitlinks:
            if gl_rel in gitmodules_paths:
                continue
            gl_abs = (repo_root / gl_rel).resolve()
            gl_norm = os.path.normcase(str(gl_abs))
            if gl_norm == target_norm or gl_norm.startswith(target_prefix):
                key = (gl_norm, gl_sha)
                if key not in seen_orphans:
                    seen_orphans.add(key)
                    result.add_blocking(
                        f"Orphaned gitlink (`160000` commit `{gl_sha[:7]}`) at `{gl_rel}` has no matching "
                        f"`.gitmodules` entry. Register as a submodule or run `git rm --cached {gl_rel}`.",
                        str(gl_abs),
                    )


def audit_skill_invariants(
    target: Path,
    result: AuditResult,
    file_cache: Optional[Dict[Path, Tuple[bytes, str, Optional[ast.Module]]]] = None,
    git_info: Optional[Tuple[Path, Set[str], Set[str], List[Tuple[str, str]], Set[str]]] = None,
):
    """Audit agent skill directory against /xcreate-skill and /xlearn standards (frontmatter, links, invariants)."""
    if git_info is None:
        git_info = _get_git_repo_tracking_info(target, result)

    skill_md = target / "SKILL.md"
    if not skill_md.is_file() and (target / "skills").is_dir():
        child_skills = sorted((target / "skills").glob("*/SKILL.md"))
        if child_skills:
            for child_md in child_skills:
                audit_skill_invariants(child_md.parent, result, file_cache=file_cache, git_info=git_info)
            return
    if not skill_md.exists():
        result.add_blocking("Missing mandatory `SKILL.md` in skill directory", str(target))
        return

    _audit_orphan_gitlinks(target, result, git_info=git_info)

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
        raw_skill_bytes, content, _ = _get_cached_file(skill_md, file_cache=file_cache, parse_ast=False)
    except Exception as e:
        result.add_blocking(f"Failed to read `SKILL.md`: {e}", str(skill_md))
        return

    if b"\r\n" in raw_skill_bytes:
        result.add_warning(
            "`SKILL.md` contains Windows CRLF (`\\r\\n`) line endings. Normalize to UTF-8 LF (`\\n`).",
            str(skill_md),
        )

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

    # 4. Size Ceilings, Bucket 3 Quotas, Vendor/Plan Leaks, Excluded-Skill Refs, Legacy Tools & Persona Scanner
    if len(lines) > SKILL_MD_HARD_MAX_LINES:
        result.add_blocking(
            f"`SKILL.md` is {len(lines)} lines long (> {SKILL_MD_HARD_MAX_LINES}-line hard cap). "
            "Split reference matrices into `references/*.md` behind relative context pointers.",
            str(skill_md),
        )
    elif len(lines) > 500:
        result.add_warning(
            f"`SKILL.md` is {len(lines)} lines long (>500-line budget). "
            "Disclose deep reference matrices or taxonomies into `references/*.md` behind context pointers "
            "to prevent skill Sprawl.",
            str(skill_md),
        )
    if len(raw_skill_bytes) > SKILL_MD_HARD_MAX_BYTES:
        result.add_blocking(
            f"`SKILL.md` is {len(raw_skill_bytes):,} bytes ({len(raw_skill_bytes) / 1024:.1f} KB > 35 KB hard cap). "
            "Move heavy reference tables into `references/*.md` behind context pointers.",
            str(skill_md),
        )
    elif len(raw_skill_bytes) > SKILL_MD_MAX_BYTES:
        result.add_warning(
            f"`SKILL.md` is {len(raw_skill_bytes):,} bytes ({len(raw_skill_bytes) / 1024:.1f} KB > 20 KB budget). "
            "Disclose deep reference tables into `references/*.md` instead of compressing dense walls of text.",
            str(skill_md),
        )
    body_bytes = len("".join(content.splitlines(keepends=True)[end_idx:]).encode("utf-8"))
    if body_bytes > SKILL_MD_MAX_BODY_BYTES:
        result.add_blocking(
            f"`SKILL.md` body after frontmatter is {body_bytes:,} bytes (> {SKILL_MD_MAX_BODY_BYTES:,} B host "
            "preloaded-body limit; the host silently truncates the excess). Move content into `references/*.md`.",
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

    _scan_skill_markdown_check4(skill_md, lines, result, excluded_skill_pat=excluded_skill_pat)

    # AE-03 & CC-4: Extend Check 4 + >35 KB single-read ceiling to `references/*.md`
    refs_dir = target / "references"
    if refs_dir.is_dir():
        for ref_md in sorted(refs_dir.rglob("*.md")):
            try:
                ref_bytes, ref_text, _ = _get_cached_file(ref_md, file_cache=file_cache, parse_ast=False)
            except Exception as exc:
                result.add_warning(f"Unable to read reference markdown: {exc}", str(ref_md))
                continue
            if len(ref_bytes) > REF_MD_MAX_BYTES:
                result.add_warning(
                    f"Reference doc `{ref_md.name}` is {len(ref_bytes):,} bytes "
                    f"({len(ref_bytes) / 1024:.1f} KB > 35 KB single-read ceiling). "
                    "Trim or add a top TOC with section line ranges for targeted reads.",
                    str(ref_md),
                )
            _scan_skill_markdown_check4(ref_md, ref_text.splitlines(), result, excluded_skill_pat=excluded_skill_pat)

    # 5. Markdown Links, CRLF, Mermaid HTML-Tag Advisory (R-01), & Zero-LaTeX Typography Audit (AE-06)
    latex_macro_pat = re.compile(
        r"\\(?:rightarrow|leftarrow|leftrightarrow|Rightarrow|Leftarrow|times|div|approx|pm|leq|geq|neq)\b"
    )
    skill_md_resolved = skill_md.resolve()
    for md_file in target.rglob("*.md"):
        try:
            md_bytes, md_text, _ = _get_cached_file(md_file, file_cache=file_cache, parse_ast=False)
        except Exception as exc:
            _ = exc
            continue

        if md_file.resolve() != skill_md_resolved and b"\r\n" in md_bytes:
            result.add_warning(
                f"`{md_file.name}` contains Windows CRLF (`\\r\\n`) line endings. Normalize to UTF-8 LF (`\\n`).",
                str(md_file),
            )

        # AE-04 (R-01): HTML-tag Mermaid Advisory ONLY
        _audit_mermaid_html_tags(md_file, md_text, result)

        clean_md = re.sub(r"(`{3,}|~{3,})[\s\S]*?\1", "", md_text)
        clean_md = re.sub(r"``[^\n]+?``", "", clean_md)
        clean_md = re.sub(r"\[`([^`\n]+)`\]\(", r"[\1](", clean_md)
        clean_md = re.sub(r"`[^`\n]+`", "", clean_md)

        # AE-06 (PRUNE-3): Strip $$...$$ display math blocks before checking standalone inline LaTeX macros
        latex_scan_md = re.sub(r"\$\$[\s\S]*?\$\$", "", clean_md)
        for m_lat in latex_macro_pat.finditer(latex_scan_md):
            result.add_warning(
                f"Raw LaTeX macro `{m_lat.group(0)}` outside code span. Use native UTF-8 Unicode symbols.",
                str(md_file),
            )

        seen_untracked_links: Set[str] = set()
        for m in re.finditer(r"\[([^\]]+)\]\(([^)]+)\)", clean_md):
            link_text, raw_url = m.group(1), m.group(2).strip()
            raw_token = raw_url.split()[0] if raw_url else ""
            link_url = raw_token.strip("<>")
            # AE-16: advisory GitHub-style heading-anchor check (intra-file `#x` and relative `file.md#x`)
            if "#" in link_url and not link_url.startswith(("http://", "https://", "file://", "mailto:")):
                path_part, _, frag_part = link_url.partition("#")
                path_part = unquote(path_part.split("?")[0].strip())
                anchor_file = md_file if not path_part else (md_file.parent / path_part)
                if anchor_file.suffix.lower() == ".md" and anchor_file.is_file():
                    try:
                        _, anchor_text, _ = _get_cached_file(anchor_file, file_cache=file_cache, parse_ast=False)
                    except Exception:
                        anchor_text = None
                    if anchor_text is not None and _missing_heading_anchor(frag_part, anchor_text):
                        result.add_warning(
                            f"Heading anchor not found (advisory, GitHub-style slug): `[{link_text}]({link_url})`",
                            str(md_file),
                        )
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
                    elif git_info is not None:
                        g_root, g_files, g_dirs, _, _ = git_info
                        g_root_prefix = os.path.normcase(str(g_root)).rstrip("\\/") + os.sep
                        md_norm = os.path.normcase(str(md_file.resolve()))
                        tgt_norm = os.path.normcase(str(target_file))
                        if (
                            md_norm in g_files
                            and tgt_norm.startswith(g_root_prefix)
                            and tgt_norm not in seen_untracked_links
                        ):
                            if target_file.is_file() and tgt_norm not in g_files:
                                seen_untracked_links.add(tgt_norm)
                                result.add_blocking(
                                    f"Tracked file links to untracked relative target: `[{link_text}]({link_url})` "
                                    "(target exists locally but is not tracked in Git; stage/commit or remove link)",
                                    str(md_file),
                                )
                            elif target_file.is_dir() and tgt_norm not in g_dirs:
                                seen_untracked_links.add(tgt_norm)
                                result.add_blocking(
                                    f"Tracked file links to untracked relative directory: "
                                    f"`[{link_text}]({link_url})` (directory contains no Git-tracked files)",
                                    str(md_file),
                                )

    # 6. Helper Scripts Audit (CRLF + AST placement guards, AE-03, AE-07, AE-13)
    scripts_dir = target / "scripts"
    if scripts_dir.exists() and scripts_dir.is_dir():
        for py_file in scripts_dir.rglob("*.py"):
            try:
                py_bytes, py_src, tree = _get_cached_file(py_file, file_cache=file_cache, parse_ast=True)
            except SyntaxError as se:
                result.add_blocking(f"Python SyntaxError in helper script: {se}", str(py_file), se.lineno or 0)
                continue
            except Exception as e:
                result.add_warning(f"Could not parse script: {e}", str(py_file))
                continue

            if b"\r\n" in py_bytes:
                result.add_warning(
                    f"Helper script `{py_file.name}` contains Windows CRLF (`\\r\\n`) line endings. "
                    "Normalize to UTF-8 LF (`\\n`).",
                    str(py_file),
                )

            dwb_lines = [stmt.lineno for stmt in tree.body if _is_dont_write_bytecode_assign(stmt)]
            if not dwb_lines:
                result.add_warning(
                    "Helper script lacks module top-level `sys.dont_write_bytecode = True` guard "
                    "(must sit at module top-level, not inside `main()`, to prevent `__pycache__` debris)",
                    str(py_file),
                )
            else:
                first_3p = _find_first_non_stdlib_import_line(tree)
                if first_3p is not None and min(dwb_lines) > first_3p:
                    result.add_warning(
                        f"Module top-level `sys.dont_write_bytecode = True` (line {min(dwb_lines)}) appears "
                        f"after non-stdlib/local import (line {first_3p}); move it above non-stdlib imports.",
                        str(py_file),
                        min(dwb_lines),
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

            if _has_cli_entrypoint(tree) and ("sys.stdout" not in py_src or "reconfigure" not in py_src):
                result.add_warning(
                    "Helper script lacks UTF-8 `sys.stdout.reconfigure(encoding='utf-8')` guard", str(py_file)
                )


def _resolve_verdict(res: AuditResult) -> Tuple[str, int]:
    """R-05: Classify AuditResult into ('PASS', 0), ('INCOMPLETE', 2), or ('FAIL', 1)."""
    if res.blocking_errors or not res.passed:
        return "FAIL", 1
    if res.skipped_checks:
        return "INCOMPLETE", 2
    return "PASS", 0


def run_self_test() -> bool:
    """
    AE-14 / CC-1 / R-06: < 200 ms stdlib A_pos / A_neg regression suite.
    All secret and path fixtures are assembled at runtime so run_audit never self-flags audit_engine.py.
    """
    from unittest.mock import patch

    # 1. AE-01 (R-03): Comment bypass removed; # nosec never suppresses SECRET_PATTERNS; audit:ignore-pattern works
    r1 = AuditResult()
    fake_aws = "AKIA" + "Q" * 16
    fake_win = "C:\\" + "Users\\Alice\\secret"
    scan_line_for_secrets_and_paths(f"# secret pattern: {fake_aws}", "demo.py", 1, r1)
    scan_line_for_secrets_and_paths(f"# path pattern: {fake_win}", "demo.py", 2, r1)
    scan_line_for_secrets_and_paths(f"k = '{fake_aws}'  # nosec", "demo.py", 3, r1)
    assert len(r1.blocking_errors) == 3, f"R-03 bypass regression: {r1.blocking_errors}"

    r1_ign = AuditResult()
    scan_line_for_secrets_and_paths(f"k = '{fake_aws}'  # audit:ignore-pattern synthetic-fixture", "demo.py", 4, r1_ign)
    assert len(r1_ign.blocking_errors) == 0, f"audit:ignore-pattern failed: {r1_ign.blocking_errors}"

    # 2. AE-08 (R-04) + AE-SEC + E-6: Modern secrets, Figma PAT, JSON/.env kv, 2-class base64 A_pos & A_neg
    r2_pos = AuditResult()
    fake_figma = "figd_" + "aB3_" * 9 + "xY"
    modern_secrets = [
        "ASIA" + "Z" * 16,
        "ghu_" + "a" * 36,
        "ghs_" + "b" * 36,
        "ghr_" + "c" * 36,
        "sk-svcacct-" + "d" * 24,
        "-----BEGIN " + "PRIVATE KEY-----",
        "-----BEGIN " + "ENCRYPTED PRIVATE KEY-----",
        "123456789" + ":AA" + "e" * 33,
        "eyJhbGciOi" + "JIUzI1NiJ9." + "eyJzdWIiOiIxMjM0NTYifQ." + "SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c",
        "redis://" + "user:pass" + "@localhost:6379/0",
        "amqp://" + "user:pass" + "@broker:5672/",
        "mssql://" + "sa:pass" + "@db:1433",
        "secret_" + 'key = "Ab3+Xy9/Zq2=Km7+Np4/Rs8="',
        fake_figma,
        '"API_' + 'KEY": "' + "xK9mP2qR7vW4zB8nL5cT" + '"',
        '"FIGMA_API_' + 'KEY": "' + "xK9mP2qR7vW4zB8nL5cT" + '"',
        "API_" + "KEY=" + "xK9mP2qR7vW4zB8nL5cT",
        "secret_" + 'key = "' + "AbCdEfGhIjKl/MnOpQrStUvWxYz" + '"',
    ]
    for idx, tok in enumerate(modern_secrets, 1):
        scan_line_for_secrets_and_paths(tok, "secrets.py", idx, r2_pos)
    assert len(r2_pos.blocking_errors) == len(modern_secrets), (
        f"AE-08/AE-SEC/E-6 missed secret(s): got {len(r2_pos.blocking_errors)}/{len(modern_secrets)}"
    )

    r2_neg = AuditResult()
    safe_lines = [
        "url = 'https://example.com/" + "sk-" + "a" * 30 + "'",
        "private_" + 'key = "certs/server_key.pem"',
        "client_" + 'secret = "config/client_secret.json"',
        "api_" + 'key = "secrets/prod/my_key_file"',
        "secret_" + 'key = "Config/Secrets/Key"',
        '"FIGMA_API_' + 'KEY": "${FIGMA_API_KEY}"',
        "api_" + "key = default_api_key_value",
        "api_" + "key = DEFAULT_API_KEY_VALUE",
        "api_" + "key = DefaultConfig.API_KEY",
    ]
    for idx, sl in enumerate(safe_lines, 1):
        scan_line_for_secrets_and_paths(sl, "safe.py", idx, r2_neg)
    assert len(r2_neg.blocking_errors) == 0, f"R-04 / AE-SEC / E-6 false positive: {r2_neg.blocking_errors}"

    # 3. AE-09 + E-1 + E-2: Escaped backslashes, file:///, %3A, brackets/braces, commas, Default allowlist
    r3_neg = AuditResult()
    scan_line_for_secrets_and_paths('p = "' + "/Users/" + 'Shared/data"', "paths.py", 1, r3_neg)
    scan_line_for_secrets_and_paths("https://example.com" + "/Users/" + "Alice/profile", "paths.py", 2, r3_neg)
    scan_line_for_secrets_and_paths("C:\\" + "Users\\Default\\AppData", "paths.py", 3, r3_neg)
    scan_line_for_secrets_and_paths("C:\\\\" + "Users\\\\Default\\\\AppData", "paths.py", 4, r3_neg)
    assert len(r3_neg.blocking_errors) == 0, f"AE-09 / E-1 / E-2 A_neg FP: {r3_neg.blocking_errors}"

    r3_pos = AuditResult()
    e1_lines = [
        'p = "' + "/Users/" + 'Alice"',
        'w = "' + "/mnt/c/" + 'Users/Alice/docs"',
        '"' + "C:\\\\" + 'Users\\\\Alice\\\\file"',
        "file:///" + "Users/" + "Alice/doc.md",
        "file:///" + "c%3A/" + "Users/Alice/doc.md",
        "[" + "/Users/" + "Alice]",
        "{" + "/home/" + "alice}",
    ]
    for idx, pl in enumerate(e1_lines, 1):
        scan_line_for_secrets_and_paths(pl, "paths.py", idx, r3_pos)
    assert len(r3_pos.blocking_errors) == len(e1_lines), (
        f"E-1 single-path mismatch ({len(r3_pos.blocking_errors)}/{len(e1_lines)}): {r3_pos.blocking_errors}"
    )

    r3_multi = AuditResult()
    scan_line_for_secrets_and_paths("/Users/" + "Alice, " + "/Users/" + "Bob", "paths.py", 10, r3_multi)
    scan_line_for_secrets_and_paths("/home/" + "alice," + "/home/" + "bob", "paths.py", 11, r3_multi)
    assert len(r3_multi.blocking_errors) == 4, f"E-1 comma-separated path miss: {r3_multi.blocking_errors}"

    with tempfile.TemporaryDirectory() as tmp:
        troot = Path(tmp)

        # 4. AE-10 (CC-3) + E-3: from-imports, dotted calls, yaml.load, torch.load, multiline diff-scoped AST
        bad_py = troot / "bad_ast.py"
        bad_py.write_text(
            "from os import system\n"
            "from subprocess import run\n"
            "from pickle import loads\n"
            "import builtins\n"
            "import urllib.request\n"
            "import yaml\n"
            "import torch\n"
            "system('id')\n"
            "run('id', shell=True)\n"
            "loads(b'x')\n"
            "builtins.eval('1')\n"
            "yaml.load('a: 1')\n"
            "urllib.request.urlopen('https://example.com')\n"
            "torch.load('ckpt.pt')\n",
            encoding="utf-8",
        )
        r4 = AuditResult()
        audit_python_ast(bad_py, r4)
        assert len(r4.blocking_errors) == 5, f"AE-10 blocking mismatch: {r4.blocking_errors}"
        assert len(r4.warnings) == 2, f"AE-10 warning mismatch: {r4.warnings}"

        ml_py = troot / "multiline_ast.py"
        ml_py.write_text(
            "import subprocess\n"
            "subprocess.run(\n"
            "    'id',\n"
            "    shell=True,\n"
            ")\n",
            encoding="utf-8",
        )
        r4_ml_pos = AuditResult()
        audit_python_ast(ml_py, r4_ml_pos, allowed_lines={4})
        assert len(r4_ml_pos.blocking_errors) == 1, f"E-3 multiline diff-scoped AST miss: {r4_ml_pos.blocking_errors}"
        r4_ml_neg = AuditResult()
        audit_python_ast(ml_py, r4_ml_neg, allowed_lines={1})
        assert len(r4_ml_neg.blocking_errors) == 0, f"E-3 out-of-scope AST FP: {r4_ml_neg.blocking_errors}"

        safe_py = troot / "safe_ast.py"
        safe_py.write_text(
            "import urllib.request\n"
            "import yaml\n"
            "import torch\n"
            "yaml.load('a: 1', Loader=yaml.SafeLoader)\n"
            "urllib.request.urlopen('https://example.com')  # nosec B310\n"
            "torch.load('ckpt.pt', weights_only=True)\n",
            encoding="utf-8",
        )
        r4_safe = AuditResult()
        audit_python_ast(safe_py, r4_safe)
        assert len(r4_safe.blocking_errors) == 0 and len(r4_safe.warnings) == 0, (
            f"CC-3 / AE-10 safe FP: blk={r4_safe.blocking_errors}, warn={r4_safe.warnings}"
        )

        # 5. AE-02 / R-02 (CC-2) + E-5: Directional negation, comma boundary, optional pipes, backtick pipes
        r5_pos = AuditResult()
        _scan_skill_markdown_check4(
            troot / "SKILL.md",
            [
                "* **" + "Ultra " + "20x Model Policy**: Always inherit for primary harvesting and auditing. "
                + "**NEVER use flash**.",
                "Spawn " + "4-12 agents; never skip tests.",
                "Spawn " + "4-12 agents, never skip checks.",
                "Use " + "GPT-5" + " instead of " + "GPT-4" + ".",
                "Ultra " + "20x is great; fix Flaw later.",
                "Good | ❌ Forbidden",
                "--- | ---",
                "GPT-5" + " | " + "GPT-4",
                "| Rule | ❌ Forbidden |",
                "| :--- | :--- |",
                "| `a | b` " + "Ultra " + "20x | safe |",
                "```bash",
                "git -C repo add -A",
                "```",
                "Use dispatch_subagent for parallel scouts.",
                "Default to " + "gpt-6" + ".3-astra for audits.",
                "Keep quota lean on " + "ChatGPT " + "Plus plans.",
            ],
            r5_pos,
        )
        assert len(r5_pos.warnings) == 11, f"AE-02/05/E-5 mismatch ({len(r5_pos.warnings)}/11): {r5_pos.warnings}"

        r5_neg = AuditResult()
        _scan_skill_markdown_check4(
            troot / "universal_law_gates.md",
            [
                "Never cite " + "Ultra " + "20x in global skills.",
                "Sign in with ChatGPT OAuth or OpenAI Codex CLI.",
                "Never hardcode " + "gpt-6" + ".3-astra or " + "ChatGPT " + "Plus in global skills.",
                "Avoid `a | b` in tables:",
                "| Rule | ❌ Forbidden |",
                "| :--- | :--- |",
                "| `a | b` | " + "Ultra " + "20x |",
                "| # | Boundary Axis | ❌ Forbidden Over-Specific Form | ✅ Mandatory Form |",
                "| :---: | :--- | :--- | :--- |",
                "| **3.1** | **Eq** | `x = 0 → y = 0` *(fails on affine offsets)* | `Δx = 0 ⇒ Δy = 0.0` |",
                "| **3.2** | **Scale** | `d log\\|Y\\|/d log α == p` *(fails when `Y(0) ≠ 0`)* | `ΔY(α)` |",
                "| **3.5** | **Causal** | `f(x)[k:] == f(x[k:])` *(fails on stateful filters)* | `W` lookback |",
                "| **3.7** | **Prov** | `callable.__module__ == prod_module` *(breaks on `@wraps`)* | Live import |",
            ],
            r5_neg,
        )
        assert len(r5_neg.warnings) == 0, f"R-02 / E-5 A_neg FP on table/proximity: {r5_neg.warnings}"

        # Also validate live co-located universal_law_gates.md if present (R-02)
        live_ulg = _SCRIPTS_DIR.parent.parent / "xcreate-skill" / "references" / "universal_law_gates.md"
        if live_ulg.is_file():
            r5_live = AuditResult()
            _scan_skill_markdown_check4(live_ulg, live_ulg.read_text(encoding="utf-8").splitlines(), r5_live)
            assert len(r5_live.warnings) == 0, f"R-02 FP on live universal_law_gates.md: {r5_live.warnings}"

        # 6. AE-04 (R-01): HTML-tag Mermaid Advisory ONLY (no --, no &, no bare <)
        r6 = AuditResult()
        mermaid_sample = (
            '```mermaid\nflowchart LR\n'
            '  A["Line 1<br>Line 2"] --> B["--flag (< 10 ms)"]\n'
            '  B & C --> D["<= 20 KB"]\n```\n'
        )
        _audit_mermaid_html_tags(troot / "mermaid.md", mermaid_sample, r6)
        assert len(r6.warnings) == 1 and "<br>" in r6.warnings[0], f"R-01 Mermaid mismatch: {r6.warnings}"

        # 7. AE-06 (PRUNE-3) & AE-07: Display math $$...$$ preserved, inline \rightarrow caught, late dwb caught
        sk_dir = troot / "demo-skill"
        (sk_dir / "scripts").mkdir(parents=True)
        (sk_dir / "SKILL.md").write_text(
            "---\nname: demo-skill\n"
            "description: Demo skill. Use when testing. Do NOT use for prod.\n---\n\n"
            "$$\\sum_{i=1}^n x_i \\rightarrow y$$\n"
            "Inline bad macro: \\rightarrow here.\n",
            encoding="utf-8",
        )
        (sk_dir / "scripts" / "late_dwb.py").write_text(
            "import third_party_demo_pkg\n"
            "import sys\n"
            "sys.dont_write_bytecode = True\n",
            encoding="utf-8",
        )
        r7 = AuditResult()
        audit_skill_invariants(sk_dir, r7)
        assert any("Raw LaTeX macro `\\rightarrow`" in w for w in r7.warnings), f"AE-06 inline miss: {r7.warnings}"
        assert sum("Raw LaTeX macro" in w for w in r7.warnings) == 1, f"AE-06 display math FP: {r7.warnings}"
        assert any("after non-stdlib/local import" in w for w in r7.warnings), f"AE-07 late dwb miss: {r7.warnings}"

        # 7b. AE-15: 24,000 B post-frontmatter body cap
        # (A_pos at the boundary, A_neg one byte over, CRLF body, indented closing delimiter)
        cases = (
            ("body-pos", 24000, False, "\n", "---"),
            ("body-neg", 24001, True, "\n", "---"),
            ("body-crlf", 24001, True, "\r\n", "---"),
            ("body-indent", 24001, True, "\n", "  ---"),
        )
        for label, body_len, expect_block, nl, close in cases:
            b_dir = troot / label
            b_dir.mkdir()
            head = (
                f"---{nl}name: {label}{nl}"
                f"description: Demo skill. Use when testing. Do NOT use for prod.{nl}{close}{nl}"
            )
            (b_dir / "SKILL.md").write_bytes(
                (head + "a" * (body_len - len(nl)) + nl).encode("utf-8")
            )
            r7b = AuditResult()
            audit_skill_invariants(b_dir, r7b)
            hit = any("host preloaded-body limit" in e for e in r7b.blocking_errors)
            assert hit == expect_block, f"AE-15 body cap {label} mismatch: {r7b.blocking_errors}"

        # 7c. AE-16: advisory heading anchors (frontmatter, CommonMark fences, Setext, BQ, entities, dup collisions)
        anchor_md = (
            "---\n# YAML Comment Not Heading\nname: demo\n---\n"
            "# Setup Guide\n## Setup Guide-1\n## Setup Guide\n"
            "## การติดตั้ง\n## Consultant special (2×2 matrix)\n"
            "## A &amp; B with _italic_ and snake_case\n"
            "## See [Ref Guide][r1]\n"
            "> ## Quoted Heading\n"
            "Setext Title\n============\n\n"
            "---\n"
            '<span id="custom-span">anchor</span>\n'
            "    # Indented Code Not Heading\n"
            "```\n```python\n# Still Inside Fence\n```\n"
        )
        slugs = _github_heading_slugs(anchor_md)
        expected_slugs = {
            "setup-guide", "setup-guide-1", "setup-guide-2",
            "การติดตั้ง", "consultant-special-22-matrix",
            "a--b-with-italic-and-snake_case", "see-ref-guide",
            "quoted-heading", "setext-title", "custom-span",
        }
        assert expected_slugs <= slugs, f"AE-16 missing expected slugs: {expected_slugs - slugs} in {slugs}"
        for forbidden in ("yaml-comment-not-heading", "indented-code-not-heading", "still-inside-fence"):
            assert forbidden not in slugs, f"AE-16 false heading leaked ({forbidden}): {slugs}"
        assert not _missing_heading_anchor("setup-guide-2", anchor_md)
        assert not _missing_heading_anchor("L10-L20", anchor_md)
        assert _missing_heading_anchor("consultant-special-2×2-matrix", anchor_md)

        # 8. AE-12 (R-05): TimeoutExpired -> SKIPPED + VERDICT: INCOMPLETE + non-zero exit
        r8 = AuditResult()
        with patch("subprocess.run", side_effect=subprocess.TimeoutExpired(cmd=["flake8"], timeout=1)):
            audit_flake8(troot, r8)
        verdict, exit_code = _resolve_verdict(r8)
        assert len(r8.skipped_checks) == 1 and verdict == "INCOMPLETE" and exit_code != 0, (
            f"R-05 timeout verdict mismatch: skipped={r8.skipped_checks}, verdict={verdict}, rc={exit_code}"
        )

        # 9. E-4: Auditor `re.compile(` exemption resolves via `resolved_path` regardless of CWD
        r9_aud = AuditResult()
        scan_line_for_secrets_and_paths(
            "PAT = re.compile(r'" + fake_win + "')",
            "skills/xpublish/scripts/audit_engine.py",
            1,
            r9_aud,
            resolved_path=str(Path(__file__).resolve()),
        )
        assert len(r9_aud.blocking_errors) == 0, f"E-4 auditor resolved_path FP: {r9_aud.blocking_errors}"
        r9_other = AuditResult()
        scan_line_for_secrets_and_paths(
            "PAT = re.compile(r'" + fake_win + "')",
            "other.py",
            1,
            r9_other,
            resolved_path=str(troot / "other.py"),
        )
        assert len(r9_other.blocking_errors) == 1, f"E-4 non-auditor bypass: {r9_other.blocking_errors}"

        # 10. AE-ANC (remote-less Advisory + --full-history root scan) + Tracked-Link + Orphan 160000 Gitlink
        grepo = troot / "git_coherence_repo"
        (grepo / "skills" / "demo" / "references").mkdir(parents=True)
        (grepo / "leaked.json").write_text(
            '{"FIGMA_API_' + 'KEY": "' + fake_figma + '"}\n',
            encoding="utf-8",
        )
        (grepo / "skills" / "demo" / "SKILL.md").write_text(
            "---\nname: demo\n"
            "description: Demo skill. Use when testing. Do NOT use for prod.\n---\n\n"
            "See [committed](references/committed_ref.md) and [pending](references/pending_ref.md).\n",
            encoding="utf-8",
        )
        (grepo / "skills" / "demo" / "references" / "committed_ref.md").write_text("# Tracked\n", encoding="utf-8")
        rc_init, _ = _run_git_text(grepo, ["init"])
        if rc_init == 0:
            _run_git_text(
                grepo,
                ["add", "leaked.json", "skills/demo/SKILL.md", "skills/demo/references/committed_ref.md"],
            )
            _run_git_text(
                grepo,
                ["-c", "user.name=Test Author", "-c", "user.email=test@example.org", "commit", "-m", "init"],
            )
            _, head_sha = _run_git_text(grepo, ["rev-parse", "HEAD"])
            head_sha = head_sha.strip()
            (grepo / "skills" / "demo" / "references" / "pending_ref.md").write_text(
                "# Untracked\n", encoding="utf-8"
            )
            _run_git_text(
                grepo, ["update-index", "--add", "--cacheinfo", f"160000,{head_sha},skills/orphan-sub"]
            )

            # 10a. Remote-less Advisory without --full-history
            r10_warn = AuditResult()
            audit_commit_ancestry(grepo, r10_warn, platform="github", full_history=False)
            assert any("--full-history" in w for w in r10_warn.warnings), (
                f"AE-ANC remote-less advisory missing: {r10_warn.warnings}"
            )
            assert len(r10_warn.blocking_errors) == 0, f"AE-ANC unexpected block: {r10_warn.blocking_errors}"

            # 10b. --full-history catches root-commit Figma PAT
            r10_full = AuditResult()
            audit_commit_ancestry(grepo, r10_full, platform="github", full_history=True)
            assert any("Figma Personal Access Token" in e for e in r10_full.blocking_errors), (
                f"AE-ANC --full-history missed root secret: {r10_full.blocking_errors}"
            )

            # 10c. Tracked SKILL.md -> untracked relative target blocked; tracked target clean
            r10_lnk = AuditResult()
            audit_skill_invariants(grepo / "skills" / "demo", r10_lnk)
            assert any("untracked relative target" in e and "pending_ref.md" in e for e in r10_lnk.blocking_errors), (
                f"Tracked-link coherence miss: {r10_lnk.blocking_errors}"
            )
            assert not any("committed_ref.md" in e for e in r10_lnk.blocking_errors), (
                f"Tracked-link FP on tracked target: {r10_lnk.blocking_errors}"
            )

            # 10d. Orphan 160000 gitlink blocked; registered .gitmodules entry allowed
            r10_gl = AuditResult()
            _audit_orphan_gitlinks(grepo, r10_gl)
            assert any("Orphaned gitlink" in e and "skills/orphan-sub" in e for e in r10_gl.blocking_errors), (
                f"Orphan 160000 gitlink miss: {r10_gl.blocking_errors}"
            )
            (grepo / ".gitmodules").write_text(
                '[submodule "skills/orphan-sub"]\n\tpath = skills/orphan-sub\n\turl = https://example.com/s.git\n',
                encoding="utf-8",
            )
            r10_gl_ok = AuditResult()
            _audit_orphan_gitlinks(grepo, r10_gl_ok)
            assert len(r10_gl_ok.blocking_errors) == 0, (
                f"Registered submodule FP: {r10_gl_ok.blocking_errors}"
            )

    print(
        "✅ audit_engine.py --self-test: ALL 10 SUITES PASSED "
        "(R-01..R-06, AE-01..AE-16, E-1..E-6, AE-SEC/ANC, Gitlink)"
    )
    return True


def main():
    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(
        description="Universal Package, Upstream PR & Release Pre-Flight Audit Engine (/xpublish)"
    )
    parser.add_argument("target", nargs="?", default="", help="Path to project directory or git repository to audit")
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
        "--qt6-strict",
        action="store_true",
        help=(
            "Treat Qt6 exec_() as blocking ERROR even when metadata.txt does not target QGIS 4+ "
            "(qgisMaximumVersion>=4.0)"
        ),
    )
    parser.add_argument(
        "--academic",
        action="store_true",
        help=(
            "Emit opt-in FAIR / research-release advisories "
            "(CITATION.cff, CONTRIBUTING, code-conditioned CI/tests, neutral git-span telemetry)"
        ),
    )
    parser.add_argument(
        "--full-history",
        action="store_true",
        help=(
            "Audit full commit history from root commit (`git log --root`) in commit-ancestry checks "
            "even when no remote or differing base ref exists (bounded by commit/byte caps)"
        ),
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Run built-in stdlib A_pos/A_neg regression suite and exit",
    )
    args = parser.parse_args()

    if args.self_test:
        try:
            run_self_test()
            sys.exit(0)
        except AssertionError as exc:
            print(f"❌ audit_engine.py --self-test FAILED: {exc}", file=sys.stderr)
            sys.exit(1)

    if not args.target:
        parser.error("the following arguments are required: target (or pass --self-test)")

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
        qt6_strict=args.qt6_strict,
        base_ref=args.base_ref,
        pr_body_path=args.pr_body,
        academic=args.academic,
        full_history=args.full_history,
    )

    print("\n" + "=" * 70)
    print("PRE-FLIGHT AUDIT SCORECARD")
    print("=" * 70)
    print(f"Target:    {args.target}")
    print(f"Platform:  {args.platform}")
    print(f"Files:     {res.files_scanned}")
    print(f"Blocking:  {len(res.blocking_errors)}")
    print(f"Advisory:  {len(res.warnings)}")
    if res.skipped_checks:
        print(f"Skipped:   {len(res.skipped_checks)}")
    print("-" * 70)

    if res.blocking_errors:
        print("\n❌ BLOCKING ISSUES (must resolve before publishing):")
        for err in res.blocking_errors:
            print(f"  • {err}")

    if res.warnings:
        print("\n⚠️  ADVISORY NOTICES:")
        for warn in res.warnings:
            print(f"  - {warn}")

    if res.skipped_checks:
        print("\n⏭️  SKIPPED CHECKS (audit incomplete):")
        for skp in res.skipped_checks:
            print(f"  • {skp}")

    verdict, exit_code = _resolve_verdict(res)
    if verdict == "PASS":
        print("\n✅ VERDICT: PASS (100% Risk-Proof & Safe to Publish)")
    elif verdict == "INCOMPLETE":
        print("\n⚠️  VERDICT: INCOMPLETE (One or more checks timed out or were skipped)")
    else:
        print("\n❌ VERDICT: FAIL (Resolve blocking errors before publishing)")
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
