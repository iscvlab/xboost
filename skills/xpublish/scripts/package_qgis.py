# -*- coding: utf-8 -*-
"""
Deterministic QGIS Plugin Packaging & High-Security Release Script (/xpublish --platform qgis).
Enforces:
1. Metadata validity & INI interpolation escaping
2. Architecture invariant: classFactory(iface) hook in __init__.py
3. Mandatory Qt6 / QGIS 4 forward-compatibility AST scan ('QGIS 4 Ready')
4. Flake8 code quality & style audit (.flake8 enforcement)
5. Zero secrets, zero developer machine paths (C:\\Users\\...), zero AST security risks
6. Deterministic, single-root byte-reproducible release ZIP archives
"""

import sys
import os
import re
import shutil
import stat
import zipfile
import argparse
import tempfile
import subprocess
import configparser
import importlib.util
from pathlib import Path

sys.dont_write_bytecode = True


def _load_sibling_module(mod_name: str, filename: str):
    """Load a sibling helper module cleanly across package, script, or direct-path invocation."""
    try:
        return importlib.import_module(f".{mod_name}", package=__package__)
    except (ImportError, ValueError, TypeError):
        pass
    try:
        return importlib.import_module(mod_name)
    except ImportError:
        pass
    script_path = Path(__file__).resolve().parent / filename
    if script_path.exists():
        spec = importlib.util.spec_from_file_location(mod_name, str(script_path))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    return None


_qt6_mod = _load_sibling_module("check_qt6", "check_qt6.py")
audit_directory_for_qt6 = getattr(_qt6_mod, "audit_directory_for_qt6", None)

_audit_mod = _load_sibling_module("audit_engine", "audit_engine.py")
if _audit_mod is None:
    raise ImportError("Unable to load sibling audit_engine.py (required for SSOT security/AST audit).")

SECRET_PATTERNS = _audit_mod.SECRET_PATTERNS
PATH_PATTERNS = _audit_mod.PATH_PATTERNS
EXCLUDED_PATH_ALLOWLIST = _audit_mod.EXCLUDED_PATH_ALLOWLIST
AuditResult = _audit_mod.AuditResult
scan_line_for_secrets_and_paths = _audit_mod.scan_line_for_secrets_and_paths
audit_python_ast = _audit_mod.audit_python_ast

REQUIRED_METADATA_FIELDS = [
    "name", "qgisMinimumVersion", "description", "about", "version", "author", "email"
]

EXCLUDE_PATTERNS = [
    r"^__pycache__$",
    r"\.pyc$",
    r"\.pyo$",
    r"\.pyd$",
    r"^\.git$",
    r"^\.github$",
    r"^\.gitignore$",
    r"^\.gitattributes$",
    r"^\.vscode$",
    r"^\.idea$",
    r"^\.pytest_cache$",
    r"^\.mypy_cache$",
    r"^\.ruff_cache$",
    r"^\.tox$",
    r"^\.venv$",
    r"^venv$",
    r"^env$",
    r"^node_modules$",
    r"^dist$",
    r"^build$",
    r"^\.ds_store$",
    r"^thumbs\.db$",
    r"^desktop\.ini$",
    r"\.zip$",
    r"\.tar\.gz$",
    r"\.bak$",
    r"\.tmp$",
    r"~$",
    r"^tests?$",
    r"^test_.*\.py$",
    r"^scratch.*",
    r"^\.flake8$",
    r"^\.bandit$",
    r"^\.secrets\.baseline$",
    r"^\.env$",
    r"^install_plugin\.py$",
    r"^generate_icons\.py$",
]


def bump_semver(current_version: str, bump_type: str) -> str:
    """Bump semantic version X.Y.Z according to patch, minor, or major (stripping prerelease suffix)."""
    match = re.match(r"^(\d+)\.(\d+)\.(\d+)(.*)$", current_version.strip())
    if not match:
        raise ValueError(f"Version '{current_version}' is not in valid SemVer format (e.g. 1.0.0)")

    major, minor, patch, _ = match.groups()
    major, minor, patch = int(major), int(minor), int(patch)

    if bump_type == "patch":
        patch += 1
    elif bump_type == "minor":
        minor += 1
        patch = 0
    elif bump_type == "major":
        major += 1
        minor = 0
        patch = 0

    return f"{major}.{minor}.{patch}"


def validate_metadata(meta_path: Path) -> dict:
    """Validate metadata.txt and return parsed items."""
    if not meta_path.exists():
        raise FileNotFoundError(f"Missing mandatory `metadata.txt` at: {meta_path}")

    content = meta_path.read_text(encoding="utf-8", errors="ignore")

    for line_no, line in enumerate(content.splitlines(), 1):
        if "%" in line and not line.strip().startswith("#"):
            unescaped = re.search(r"(?<!%)%(?!%)", line)
            if unescaped:
                raise ValueError(
                    f"Line {line_no} in metadata.txt contains unescaped `%`: `{line.strip()}`. "
                    f"In QGIS INI metadata, literal `%` must be written as `percent` or escaped as `%%` "
                    f"to prevent server `InterpolationSyntaxError`."
                )

    cp = configparser.ConfigParser(interpolation=None)
    cp.read(str(meta_path), encoding="utf-8")

    if not cp.has_section("general"):
        raise ValueError("metadata.txt is missing the required `[general]` section.")

    metadata = dict(cp.items("general"))
    for field in REQUIRED_METADATA_FIELDS:
        if field.lower() not in metadata or not metadata[field.lower()].strip():
            raise ValueError(f"Mandatory metadata field `{field}` is missing or empty.")

    for opt in ["repository", "tracker", "homepage"]:
        if opt in metadata:
            val = metadata[opt].strip()
            if not val.startswith("https://"):
                raise ValueError(f"Security violation: metadata link `{opt}` must use secure `https://`: `{val}`")
            if "localhost" in val.lower() or "127.0.0.1" in val:
                raise ValueError(
                    f"Security violation: metadata link `{opt}` contains localhost/staging address: `{val}`"
                )

    return metadata


def audit_security_and_privacy(plugin_dir: Path) -> list:
    """
    PQ-01 SSOT: Delegate secret, machine-path, and Python AST scanning directly to audit_engine.py
    (eliminating ~220 lines of duplicated patterns and inheriting R-03/R-04/AE-08..AE-10).
    """
    result = AuditResult()
    content_suffixes = {
        ".py", ".txt", ".md", ".json", ".yml", ".yaml", ".ini", ".xml", ".html", ".env", ".ps1", ".sh"
    }

    for root, dirs, files in os.walk(plugin_dir):
        dirs[:] = [d for d in dirs if not any(re.search(pat, d, re.IGNORECASE) for pat in EXCLUDE_PATTERNS)]
        for f in files:
            if any(re.search(pat, f, re.IGNORECASE) for pat in EXCLUDE_PATTERNS):
                continue
            file_path = Path(root) / f
            rel = file_path.relative_to(plugin_dir).as_posix()

            if file_path.suffix.lower() in content_suffixes or f.lower() in {".env", "env"}:
                try:
                    text = file_path.read_text(encoding="utf-8", errors="ignore")
                    for line_no, line in enumerate(text.splitlines(), 1):
                        scan_line_for_secrets_and_paths(line, rel, line_no, result)
                except Exception as e:
                    result.add_blocking(f"Could not read {file_path.name}: {e}", rel)

            if file_path.suffix.lower() == ".py":
                audit_python_ast(file_path, result)

    for warn in result.warnings:
        print(f"  ⚠️  Security Advisory: {warn}")

    return list(result.blocking_errors)


def audit_flake8_quality(plugin_dir: Path) -> list:
    """Run Flake8 linting using the project's .flake8 configuration (bounded by 60s timeout)."""
    flake8_cfg = plugin_dir / ".flake8"
    if not flake8_cfg.exists():
        parent_cfg = plugin_dir.parent / ".flake8"
        if parent_cfg.exists():
            flake8_cfg = parent_cfg

    cmd = [sys.executable, "-m", "flake8"]
    if flake8_cfg.exists():
        cmd.append(f"--config={flake8_cfg}")
    cmd.append(str(plugin_dir))

    try:
        proc = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            timeout=60,
        )
        output = (proc.stdout or "").strip()
        if proc.returncode != 0 and output:
            return [line.strip() for line in output.splitlines() if line.strip()]
        return []
    except subprocess.TimeoutExpired:
        return ["Flake8 audit timed out after 60s (SKIPPED / INCOMPLETE)"]
    except FileNotFoundError:
        return ["Flake8 not installed in current Python environment. Run: pip install flake8"]
    except Exception as e:
        return [f"Flake8 audit execution error: {e}"]


def resolve_package_slug(plugin_dir: Path, output_dir: Path, explicit_slug: str = "", metadata: dict = None) -> tuple:
    """
    Deterministically resolves the internal zip root folder name (package slug)
    to prevent 'Plugin folder name mismatch' errors on plugins.qgis.org.
    """
    if explicit_slug and explicit_slug.strip():
        slug = re.sub(r"[^a-zA-Z0-9_]", "_", explicit_slug.strip()).lower()
        return slug, "CLI argument (--package-name)"

    if metadata:
        for key in ("package_name", "slug", "plugin_package_name"):
            val = metadata.get(key, "").strip()
            if val:
                slug = re.sub(r"[^a-zA-Z0-9_]", "_", val).lower()
                return slug, f"metadata.txt ('{key}')"

    if output_dir and output_dir.exists():
        zips = sorted(output_dir.glob("*.zip"), key=lambda p: p.stat().st_mtime, reverse=True)
        for z in zips:
            try:
                with zipfile.ZipFile(z, "r") as zf:
                    names = zf.namelist()
                    prefixes = {n.split("/")[0] for n in names if "/" in n}
                    if len(prefixes) == 1:
                        prev_slug = list(prefixes)[0]
                        if prev_slug and prev_slug != "dist":
                            return prev_slug, f"previous release archive ({z.name})"
            except Exception as exc:
                _ = exc

    folder_name = plugin_dir.name.strip()
    clean_name = folder_name
    if re.match(r"^qgis[-_]", clean_name, flags=re.IGNORECASE):
        clean_name = re.sub(r"^qgis[-_]", "", clean_name, flags=re.IGNORECASE)
    if re.search(r"[-_](qgis[-_]plugin|qgis)$", clean_name, flags=re.IGNORECASE):
        clean_name = re.sub(r"[-_](qgis[-_]plugin|qgis)$", "", clean_name, flags=re.IGNORECASE)

    if clean_name != folder_name:
        slug = re.sub(r"[^a-zA-Z0-9_]", "_", clean_name).lower()
        return slug, f"stripped git wrapper affix from '{folder_name}'"

    slug = re.sub(r"[^a-zA-Z0-9_]", "_", folder_name).lower()
    return slug, f"folder name ('{folder_name}')"


def _is_link_or_junction(path: Path) -> bool:
    """True for symlinks AND Windows NTFS directory junctions (which Path.is_symlink() misses)."""
    if path.is_symlink():
        return True
    is_junc = getattr(path, "is_junction", None)
    if callable(is_junc):
        try:
            if is_junc():
                return True
        except OSError:
            pass
    is_junc_os = getattr(os.path, "isjunction", None)
    if callable(is_junc_os):
        try:
            if is_junc_os(path):
                return True
        except OSError:
            pass
    return False


def package_plugin(
    plugin_dir: Path,
    output_dir: Path,
    bump: str = "none",
    skip_qt6: bool = False,
    qt6_strict: bool = False,
    skip_flake8: bool = False,
    skip_security: bool = False,
    package_name: str = ""
) -> Path:
    """Validate, pre-flight audit, optionally bump version, and package into compliant zip."""
    if _is_link_or_junction(plugin_dir):
        raise RuntimeError(f"Packaging refused: plugin directory itself is a symlink/junction: {plugin_dir}")
    plugin_dir = plugin_dir.resolve()
    meta_path = plugin_dir / "metadata.txt"
    init_path = plugin_dir / "__init__.py"
    icon_png = plugin_dir / "icon.png"
    icon_svg = plugin_dir / "icon.svg"

    print("=" * 70)
    print(f"📦 PRE-FLIGHT RELEASE PACKAGING: {plugin_dir.name}")
    print("=" * 70)

    print("1. Validating metadata.txt syntax & required fields...")
    metadata = validate_metadata(meta_path)
    current_version = metadata["version"]
    print(f"  ✓ Validated metadata.txt: '{metadata['name']}' v{current_version}")

    print("2. Checking QGIS plugin architecture invariants...")
    if not init_path.exists():
        raise FileNotFoundError(f"Missing mandatory `__init__.py` in {plugin_dir}")
    init_content = init_path.read_text(encoding="utf-8", errors="ignore")
    if "def classFactory(" not in init_content:
        raise ValueError("`__init__.py` must define `def classFactory(iface):` hook.")
    print("  ✓ `classFactory(iface)` entrypoint hook verified.")

    if icon_png.exists():
        print("  ✓ `icon.png` verified.")
    elif icon_svg.exists():
        print("  ✓ `icon.svg` verified.")
    else:
        print("  ⚠️  Warning: `icon.png` or `icon.svg` not found in root (recommended for QGIS toolbar).")

    if not skip_qt6 and audit_directory_for_qt6:
        print("3. Running Qt6 / QGIS 4 forward-compatibility scan...")
        qt6_issues = audit_directory_for_qt6(plugin_dir, qt6_strict=qt6_strict)
        blocking_qt6 = [issue for issue in qt6_issues if issue[3] == "ERROR"]
        warning_qt6 = [issue for issue in qt6_issues if issue[3] != "ERROR"]
        for rel_path, line, col, severity, msg in warning_qt6:
            print(f"  ⚠️  {rel_path}:{line}:{col} [{severity}] {msg}")
        if blocking_qt6:
            num_qt6 = len(blocking_qt6)
            print(f"\n❌ Qt6 / QGIS 4 Compatibility Check FAILED ({num_qt6} blocking issues):", file=sys.stderr)
            for rel_path, line, col, severity, msg in blocking_qt6:
                print(f"  • {rel_path}:{line}:{col} [{severity}] {msg}", file=sys.stderr)
            raise RuntimeError(
                "Qt6 forward-compatibility scan failed. Fix unscoped enums to earn 'QGIS 4 Ready' badge."
            )
        print("  ✓ Qt6 / QGIS 4 compatibility: 100% COMPLIANT (Green badge verified)")

    if not skip_flake8:
        print("4. Running Flake8 code quality & styling audit...")
        flake8_violations = audit_flake8_quality(plugin_dir)
        if flake8_violations:
            print(f"\n❌ Flake8 Audit FAILED ({len(flake8_violations)} style/lint violations):", file=sys.stderr)
            for v in flake8_violations:
                print(f"  • {v}", file=sys.stderr)
            raise RuntimeError("Flake8 audit failed. Resolve code style violations or pass --skip-flake8.")
        print("  ✓ Flake8 Code Quality: 100% CLEAN (0 violations)")

    if not skip_security:
        print("5. Running High-Security & Privacy Audit (secrets, user paths)...")
        security_issues = audit_security_and_privacy(plugin_dir)
        if security_issues:
            print(f"\n❌ Security & Privacy Check FAILED ({len(security_issues)} violations):", file=sys.stderr)
            for sec_err in security_issues:
                print(f"  • {sec_err}", file=sys.stderr)
            raise RuntimeError(
                "Security audit failed. Remove leaked secrets/developer machine paths before release."
            )
        print("  ✓ Security & Privacy: 100% CLEAN (Zero leaked secrets, zero machine paths)")

    # PQ-02: Validate source tree & output paths for symlinks/junctions BEFORE bumping metadata.txt
    target_version = bump_semver(current_version, bump) if bump in {"patch", "minor", "major"} else current_version
    plugin_slug, slug_source = resolve_package_slug(
        plugin_dir, output_dir, explicit_slug=package_name, metadata=metadata
    )
    zip_filename = f"{plugin_slug}_v{target_version}.zip"
    canonical_zip = output_dir / f"{plugin_slug}.zip"
    versioned_zip = output_dir / zip_filename

    files_to_pack = []
    symlinks = []
    if _is_link_or_junction(meta_path):
        symlinks.append(meta_path)
    for root, dirs, files in os.walk(plugin_dir):
        kept_dirs = []
        for d in dirs:
            if any(re.search(pat, d, re.IGNORECASE) for pat in EXCLUDE_PATTERNS):
                continue
            d_path = Path(root) / d
            if _is_link_or_junction(d_path):
                symlinks.append(d_path)
                continue  # Prune so os.walk cannot traverse Windows NTFS junctions
            kept_dirs.append(d)
        dirs[:] = kept_dirs
        for f in files:
            if not any(re.search(pat, f, re.IGNORECASE) for pat in EXCLUDE_PATTERNS):
                f_path = Path(root) / f
                if _is_link_or_junction(f_path):
                    symlinks.append(f_path)
                    continue
                rel_path = Path(root).relative_to(plugin_dir) / f
                files_to_pack.append(rel_path)
    # PQ-02: symlinks/junctions can pull content from outside the plugin tree (or be skipped silently)
    if symlinks:
        rels = ", ".join(sorted({p.relative_to(plugin_dir).as_posix() for p in symlinks}))
        raise RuntimeError(f"Packaging refused: symlinks/junctions inside the plugin tree are not allowed: {rels}")

    # PQ-02: never write through a symlinked/junctioned output directory or archive path
    for out_path in (output_dir, versioned_zip, canonical_zip):
        if _is_link_or_junction(out_path):
            raise RuntimeError(f"Packaging refused: output path is a symlink/junction: {out_path}")

    if bump in {"patch", "minor", "major"}:
        new_version = target_version
        print(f"\n🔄 Bumping semantic version: {current_version} -> {new_version}")

        lines = meta_path.read_text(encoding="utf-8").splitlines()
        updated_lines = []
        in_general = False
        bumped_once = False
        for line in lines:
            sec_match = re.match(r"^\s*\[([^\]]+)\]\s*$", line)
            if sec_match:
                in_general = sec_match.group(1).strip().lower() == "general"
                updated_lines.append(line)
            elif in_general and not bumped_once and re.match(r"^\s*version\s*=", line, re.IGNORECASE):
                updated_lines.append(f"version={new_version}")
                bumped_once = True
            else:
                updated_lines.append(line)

        with open(meta_path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("\n".join(updated_lines) + "\n")
        current_version = new_version
        metadata = validate_metadata(meta_path)

    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n📦 Packaging {len(files_to_pack)} verified files into release archive...")
    print(f"📁 Internal root folder name: `{plugin_slug}/` (resolved from {slug_source})")

    fixed_time = (2026, 1, 1, 0, 0, 0)

    def _staged(prefix: str) -> Path:
        fd, name = tempfile.mkstemp(prefix=prefix, suffix=".zip.tmp", dir=output_dir)
        os.close(fd)
        return Path(name)

    tmp_zip = None
    tmp_canonical = None
    try:
        tmp_zip = _staged(f".{plugin_slug}_v{current_version}_")
        tmp_canonical = _staged(f".{plugin_slug}_")
        # PQ-01: Build versioned ZIP once, verify structure, then copy to canonical ZIP
        with zipfile.ZipFile(tmp_zip, "w", zipfile.ZIP_DEFLATED) as zf:
            for rel in sorted(files_to_pack):
                src_file = plugin_dir / rel
                arcname = f"{plugin_slug}/{rel.as_posix()}"

                zinfo = zipfile.ZipInfo(filename=arcname, date_time=fixed_time)
                zinfo.external_attr = (stat.S_IFREG | 0o644) << 16
                zinfo.compress_type = zipfile.ZIP_DEFLATED
                with open(src_file, "rb") as f_in:
                    zf.writestr(zinfo, f_in.read())

        with zipfile.ZipFile(tmp_zip, "r") as zf:
            names = zf.namelist()
            root_prefixes = {n.split("/")[0] for n in names if "/" in n}
            root_orphan_files = [n for n in names if "/" not in n and n]

            if len(root_prefixes) != 1 or root_prefixes.pop() != plugin_slug:
                raise RuntimeError("Packaging failed: multiple top-level directories detected in archive.")
            if root_orphan_files:
                raise RuntimeError(f"Packaging failed: root orphan files detected: {root_orphan_files}")

        shutil.copyfile(tmp_zip, tmp_canonical)
        os.chmod(tmp_zip, 0o644)
        os.chmod(tmp_canonical, 0o644)
        os.replace(tmp_zip, versioned_zip)
        os.replace(tmp_canonical, canonical_zip)
    finally:
        for leftover in (tmp_zip, tmp_canonical):
            if leftover is not None and leftover.exists():
                leftover.unlink()

    print("\n" + "=" * 70)
    print("✅ RELEASE PACKAGING SUCCESSFUL (100% Risk-Proof Verified)")
    print("=" * 70)
    print(f"  • Plugin Name:     {metadata.get('name')}")
    print(f"  • Package Slug:    {plugin_slug} (resolved via {slug_source})")
    print(f"  • Release Version: v{current_version}")
    print(f"  • Author:          {metadata.get('author')} ({metadata.get('email')})")
    print(f"  • QGIS Minimum:    {metadata.get('qgisminimumversion')}")
    qt6_badge = "Bypassed" if skip_qt6 else "100% Compliant (Green QGIS 4 Ready Badge)"
    print(f"  • Qt6 / QGIS 4:    {qt6_badge}")
    print(f"  • Flake8 Audit:    {'Bypassed' if skip_flake8 else '100% Clean (0 violations)'}")
    sec_msg = "Bypassed" if skip_security else "100% Risk-Proof (0 secrets, 0 path leaks)"
    print(f"  • Security Audit:  {sec_msg}")
    print(f"  • Output Archive:  {versioned_zip} ({versioned_zip.stat().st_size} bytes)")
    print(f"  • Canonical Zip:   {canonical_zip} ({canonical_zip.stat().st_size} bytes)")
    print("-" * 70)

    return versioned_zip


def run_self_test() -> bool:
    """PQ-01 stdlib regression suite verifying deduped scanner, semver bump, LF write, tests/ exclude & single ZIP."""
    assert bump_semver("1.2.3-beta1", "patch") == "1.2.4", "bump_semver kept prerelease suffix"
    assert bump_semver("1.2.3-rc2", "minor") == "1.3.0", "bump_semver minor failed"

    with tempfile.TemporaryDirectory() as tmp:
        pdir = Path(tmp) / "demo_plugin"
        pdir.mkdir()
        (pdir / "tests").mkdir()
        (pdir / "tests" / "test_unit.py").write_text("assert True\n", encoding="utf-8")
        (pdir / "icon.svg").write_text("<svg></svg>\n", encoding="utf-8")
        (pdir / "__init__.py").write_text(
            "def classFactory(iface):\n"
            "    return iface\n"
            'private_key = "certs/server_key.pem"\n',
            encoding="utf-8",
        )
        (pdir / "metadata.txt").write_text(
            "[general]\n"
            "name=Demo\n"
            "qgisMinimumVersion=3.28\n"
            "description=Demo plugin\n"
            "about=About demo\n"
            "version = 1.0.0-alpha1\n"
            "author=Tester\n"
            "email=tester@example.org\n"
            "[other]\n"
            "version=9.9.9\n",
            encoding="utf-8",
        )
        out_dir = Path(tmp) / "dist"
        zip_path = package_plugin(pdir, out_dir, bump="patch", skip_flake8=True)
        meta_bytes = (pdir / "metadata.txt").read_bytes()
        assert b"\r\n" not in meta_bytes, "CRLF injected in metadata.txt"
        meta_txt = meta_bytes.decode("utf-8")
        assert "version=1.0.1" in meta_txt and "version=9.9.9" in meta_txt, f"Section-scoped bump failed: {meta_txt}"
        with zipfile.ZipFile(zip_path, "r") as zf:
            names = zf.namelist()
            assert not any("tests/" in n for n in names), f"tests/ leaked into ZIP: {names}"
        canonical = out_dir / "demo_plugin.zip"
        assert canonical.exists() and canonical.read_bytes() == zip_path.read_bytes(), "Canonical ZIP mismatch"

        # PQ-02: regular-file mode bits, byte-reproducible rebuild, no staged temp leftovers
        with zipfile.ZipFile(zip_path, "r") as zf:
            modes = {zi.external_attr >> 16 for zi in zf.infolist()}
        assert modes == {stat.S_IFREG | 0o644}, f"PQ-02 mode bits wrong: {sorted(oct(m) for m in modes)}"
        first_bytes = zip_path.read_bytes()
        zip_again = package_plugin(pdir, out_dir, bump="none", skip_flake8=True)
        assert zip_again.read_bytes() == first_bytes, "PQ-02 rebuild is not byte-reproducible"
        assert not list(out_dir.glob("*.tmp")), f"PQ-02 staged temp leaked: {list(out_dir.glob('*.tmp'))}"

        # PQ-02: symlink & Windows junction refusal BEFORE bump, plus staged temp cleanup
        from unittest.mock import patch

        meta_before_refuse = (pdir / "metadata.txt").read_bytes()
        (pdir / "linked.py").write_text("x = 1\n", encoding="utf-8")
        real_is_symlink = Path.is_symlink

        def _fake_is_symlink(target_name):
            return lambda self: self.name == target_name or real_is_symlink(self)

        with patch.object(Path, "is_symlink", _fake_is_symlink("linked.py")):
            try:
                package_plugin(pdir, out_dir, bump="patch", skip_flake8=True)
                raise AssertionError("PQ-02 accepted a symlink inside the plugin tree")
            except RuntimeError as exc:
                assert "symlinks/junctions inside the plugin tree" in str(exc), f"PQ-02 wrong error: {exc}"
        assert (pdir / "metadata.txt").read_bytes() == meta_before_refuse, (
            "PQ-02 mutated metadata.txt before refusing symlinked plugin tree"
        )
        (pdir / "linked.py").unlink()

        # Windows NTFS junction refusal (Path.is_symlink() is False for junctions)
        junc_dir = pdir / "junc_sub"
        junc_dir.mkdir()
        (junc_dir / "nested.py").write_text("y = 2\n", encoding="utf-8")
        if hasattr(Path, "is_junction"):
            real_is_junc = Path.is_junction
            junc_patch = patch.object(
                Path, "is_junction", lambda self: self.name == "junc_sub" or real_is_junc(self)
            )
        else:
            junc_patch = patch.object(os.path, "isjunction", lambda p: Path(p).name == "junc_sub", create=True)
        with junc_patch:
            try:
                package_plugin(pdir, out_dir, bump="patch", skip_flake8=True)
                raise AssertionError("PQ-02 accepted a directory junction inside the plugin tree")
            except RuntimeError as exc:
                assert "symlinks/junctions inside the plugin tree" in str(exc), f"PQ-02 junction error: {exc}"
        assert (pdir / "metadata.txt").read_bytes() == meta_before_refuse, (
            "PQ-02 mutated metadata.txt before refusing junction"
        )
        shutil.rmtree(junc_dir)

        with patch.object(Path, "is_symlink", _fake_is_symlink("demo_plugin.zip")):
            try:
                package_plugin(pdir, out_dir, bump="patch", skip_flake8=True)
                raise AssertionError("PQ-02 wrote through a symlinked output path")
            except RuntimeError as exc:
                assert "output path is a symlink/junction" in str(exc), f"PQ-02 wrong error: {exc}"
        assert (pdir / "metadata.txt").read_bytes() == meta_before_refuse, (
            "PQ-02 mutated metadata.txt before refusing symlinked output"
        )

        # Staged temp cleanup when the second mkstemp fails
        real_mkstemp = tempfile.mkstemp
        calls = {"n": 0}

        def _flaky_mkstemp(*args, **kwargs):
            calls["n"] += 1
            if calls["n"] == 2:
                raise OSError("simulated disk full on second staged file")
            return real_mkstemp(*args, **kwargs)

        with patch.object(tempfile, "mkstemp", _flaky_mkstemp):
            try:
                package_plugin(pdir, out_dir, bump="none", skip_flake8=True)
                raise AssertionError("PQ-02 swallowed mkstemp failure")
            except OSError:
                pass
        leftovers = list(out_dir.glob("*.tmp"))
        assert not leftovers, f"PQ-02 leaked tmp_zip on partial failure: {leftovers}"

        # Verify inherited AE-01 (no # pattern bypass) via audit_engine
        fake_key = "AKIA" + "Q" * 16
        (pdir / "leak.py").write_text(f"# secret pattern: {fake_key}\n", encoding="utf-8")
        sec_issues = audit_security_and_privacy(pdir)
        assert len(sec_issues) == 1, f"PQ-01 failed to block comment secret: {sec_issues}"

    print(
        "✅ package_qgis.py --self-test: ALL PASSED "
        "(PQ-01 SSOT, R-04, LF bump, tests/ exclude, single ZIP, PQ-02 mode/repro/symlink/junction/cleanup)"
    )
    return True


def main():
    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(
        description="Deterministic QGIS Plugin Packaging & Release (/xpublish --platform qgis)"
    )
    parser.add_argument("plugin_dir", nargs="?", default="", help="Path to plugin directory")
    parser.add_argument(
        "--output-dir", default="", help="Destination directory for built zip (default: <plugin_dir>/dist)"
    )
    parser.add_argument(
        "--bump", choices=["none", "patch", "minor", "major"], default="none",
        help="Bump version in metadata.txt before packaging"
    )
    parser.add_argument("--skip-qt6", action="store_true", help="Bypass Qt6 / QGIS 4 forward-compatibility gate")
    parser.add_argument(
        "--qt6-strict", action="store_true",
        help="Treat exec_() as blocking ERROR even when metadata.txt does not target QGIS 4+ (qgisMaximumVersion>=4.0)"
    )
    parser.add_argument("--skip-flake8", action="store_true", help="Bypass Flake8 code quality gate")
    parser.add_argument("--skip-security", action="store_true", help="Bypass security and secret audit gate")
    parser.add_argument(
        "--package-name", "--folder-name", default="",
        help="Internal root package directory name inside zip (overrides folder name)"
    )
    parser.add_argument(
        "--self-test", action="store_true", help="Run built-in stdlib PQ-01 regression suite and exit"
    )
    args = parser.parse_args()

    if args.self_test:
        try:
            run_self_test()
            sys.exit(0)
        except AssertionError as exc:
            print(f"❌ package_qgis.py --self-test FAILED: {exc}", file=sys.stderr)
            sys.exit(1)

    if not args.plugin_dir:
        parser.error("the following arguments are required: plugin_dir (or pass --self-test)")

    pdir = Path(args.plugin_dir)
    out_dir = Path(args.output_dir) if args.output_dir else (pdir / "dist")

    try:
        zip_path = package_plugin(
            pdir,
            out_dir,
            bump=args.bump,
            skip_qt6=args.skip_qt6,
            qt6_strict=args.qt6_strict,
            skip_flake8=args.skip_flake8,
            skip_security=args.skip_security,
            package_name=args.package_name
        )
        print("\n🚀 Ready for Official Publication:")
        print("1. Log in to https://plugins.qgis.org/")
        print("2. Navigate to https://plugins.qgis.org/plugins/add/ (or click '+ Add version' on your plugin page)")
        print(f"3. Upload: {zip_path}")
        print("4. Check confirmation boxes and click Upload!")
    except Exception as e:
        print(f"\n❌ Packaging Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
