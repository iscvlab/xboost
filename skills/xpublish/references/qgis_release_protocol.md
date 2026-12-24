# QGIS Plugin Release & Publishing Protocol (`/xpublish --platform qgis`)

> **Scope**: Canonical specification for deterministic ZIP archive packaging, `qgis.PyQt` AST forward-compatibility enforcement (`QGIS 3.16+` ↔ `QGIS 4.x / Qt6`), and portal publication on the Official QGIS Python Plugins Repository ([plugins.qgis.org](https://plugins.qgis.org/plugins/)) via [`../SKILL.md`](../SKILL.md) (`/xpublish`, aliases `/xpublish-qgis`, `/publish-qgis`).  
> **Governing Invariants**: Single-root `<package_slug>/` archive topology (`0` root-level loose files), `0` unescaped `%` characters in `metadata.txt` (`configparser` interpolation guard), `100%` scoped `Qt6` enums via `qgis.PyQt` (`"QGIS 4 Ready"` badge), fixed ZIP epoch `(2026, 1, 1, 0, 0, 0)` with `0o644` permissions, and `0` bundled linter/scanner config files (`Validated` vs. `Validated (configured)`).  
> **Active Enforcement Engines**: [`../scripts/audit_engine.py`](../scripts/audit_engine.py) • [`../scripts/check_qt6.py`](../scripts/check_qt6.py) • [`../scripts/package_qgis.py`](../scripts/package_qgis.py)

---

## 1. Non-Negotiable QGIS Packaging Invariants (`FALS-QGIS-*`)

| Invariant ID & Name | Defect Signature | Portal / Runtime Failure Mode | Mandatory Guardrail & Fix |
| :--- | :--- | :--- | :--- |
| **`FALS-QGIS-01` — Root Slug Mismatch or Loose Root Files** | Zipping loose `.py` files at archive root, or changing top-level directory from `Y` to `X-main` across releases | Portal rejects upload with `Plugin folder name mismatch` or `Zip file must contain a single top-level directory` | Resolve canonical `<package_slug>` via the 5-rung ladder (`§3 Step 3`) and prefix every ZIP entry with `<package_slug>/`. |
| **`FALS-QGIS-02` — Unescaped `%` in `metadata.txt`** | Writing raw `50% faster` in `description=` or `about=` INI fields | Python `configparser` raises `InterpolationSyntaxError: '%' must be followed by '%' or '('` on portal ingestion and plugin load | Write `percent` or escaped `%%` in `metadata.txt`; verified pre-build by `audit_engine.py --platform qgis`. |
| **`FALS-QGIS-03` — Missing `classFactory(iface)` Entrypoint** | Missing `__init__.py` or omitting `def classFactory(iface):` | QGIS plugin loader fails at startup with `AttributeError: module has no attribute 'classFactory'` | Define `def classFactory(iface): return MyPlugin(iface)` in `<package_slug>/__init__.py`. |
| **`FALS-QGIS-04` — Unscoped PyQt5 Enums & Direct `PyQt5` Imports** | `from PyQt5.QtCore import Qt` or unscoped `Qt.AlignCenter`, `QDialog.Accepted` | Fails `plugins.qgis.org` `pyqt5_to_pyqt6.py` AST check, triggers red `Qt6 Check` warning banner, and crashes under QGIS 4 (`Qt6`) | Import strictly from `qgis.PyQt.*` and scope all enums (`Qt.AlignmentFlag.AlignCenter`); verify via `check_qt6.py`. |
| **`FALS-QGIS-05` — Bundled Linter Configs Triggering `Validated (configured)`** | Including `.flake8`, `.bandit`, or `.secrets.baseline` inside the release `.zip` | Portal security scanner flags the archive as developer-overridden **`Validated (configured)`** instead of clean **`Validated`** | Strip all dot-config and test files automatically via `package_qgis.py` runtime whitelist. |

---

## 2. Qt6 / QGIS 4 Forward-Compatibility Protocol ("QGIS 4 Ready")

When plugins are uploaded to `plugins.qgis.org`, the portal executes an automated AST migration check (`pyqt5_to_pyqt6.py`). Any unscoped enum or direct `PyQt5` import triggers red warning banners and blocks the **"QGIS 4 Ready"** badge.

### Scoped Enum & Qt6 Migration Patterns *(Canonical Map: [`../scripts/check_qt6.py`](../scripts/check_qt6.py))*

The exhaustive scoped-enum and API-removal mapping lives in [`../scripts/check_qt6.py`](../scripts/check_qt6.py) (preferring QGIS's official `pyqt5_to_pyqt6` map). Representative patterns:

| Pattern Category | Legacy / Unscoped PyQt5 | Scoped Qt6 / QGIS 4 (Portable via `qgis.PyQt`) |
| :--- | :--- | :--- |
| **Core `Qt` Flags** | `Qt.AlignCenter`, `Qt.KeepAspectRatio`, `Qt.Horizontal`, `Qt.WaitCursor` | `Qt.AlignmentFlag.AlignCenter`, `Qt.AspectRatioMode.KeepAspectRatio`, `Qt.Orientation.Horizontal`, `Qt.CursorShape.WaitCursor` |
| **Widgets & Painting** | `QFrame.NoFrame`, `QSizePolicy.Expanding`, `QPainter.Antialiasing` | `QFrame.Shape.NoFrame`, `QSizePolicy.Policy.Expanding`, `QPainter.RenderHint.Antialiasing` *(removed `HighQualityAntialiasing` → `Antialiasing`)* |
| **IO, Key & Page Enums** | `QIODevice.ReadOnly`, `QKeySequence.Copy`, `QPageLayout.Portrait` | `QIODevice.OpenModeFlag.ReadOnly`, `QKeySequence.StandardKey.Copy`, `QPageLayout.Orientation.Portrait` |
| **QGIS Geometry / Units** | `QgsWkbTypes.PolygonGeometry`, `QgsUnitTypes.LayoutMillimeters` | `QgsWkbTypes.GeometryType.PolygonGeometry`, `QgsUnitTypes.LayoutUnit.LayoutMillimeters` |
| **Moved / Removed APIs** | `QtWidgets.QAction`, `QDesktopWidget`, `dialog.exec_()` *(under `qgisMaximumVersion>=4.0` / `--qt6-strict`)* | `qgis.PyQt.QtGui.QAction`, `QApplication.primaryScreen()`, `dialog.exec()` *(`check_qt6.py` escalates `exec_()` to `ERROR` when `qgisMaximumVersion>=4.0`, legacy `supportsQt6=True`, or `--qt6-strict`)* |

> [!IMPORTANT]
> **Zero Direct `from PyQt5` Imports:** Never import directly from `PyQt5.QtCore` or `PyQt5.QtGui`, even in fallback `except ImportError` blocks. Always import from `qgis.PyQt.*`.

---

## 3. Release Lifecycle: 4 Progressive Steps

```mermaid
flowchart LR
    S1["Step 1: Pre-Flight Security & Qt6 Audit"] --> S2["Step 2: Version Bump & Metadata Lock"]
    S2 --> S3["Step 3: Deterministic ZIP Packaging"]
    S3 --> S4["Step 4: Portal Upload & Git Release Tag"]
```

### Step 1: Execute Pre-Flight Audits
Before packaging, run the universal security, Flake8, and Qt6 forward-compatibility scan ([`../scripts/audit_engine.py`](../scripts/audit_engine.py) and [`../scripts/check_qt6.py`](../scripts/check_qt6.py), where `<SKILL_DIR>` is the `xpublish` skill directory):

```bash
python -B "<SKILL_DIR>/scripts/audit_engine.py" "<plugin_dir>" --platform qgis
python -B "<SKILL_DIR>/scripts/check_qt6.py" "<plugin_dir>"          # add --qt6-strict for strict Qt6 exec_() checks
```

### Step 2: Semantic Version Management & Metadata Verification
QGIS enforces strict unique version numbers per plugin name in its database. You **cannot overwrite** an existing version number via the upload form.

**Uploaded occupies the number even if not approved.** Always `--bump patch` from the **highest uploaded** version, not from the last public one:
- **Patch release** (`1.1.0` → `1.1.1`): Bug fixes, metadata updates, packaging hotfixes, Qt6 forward scoping.
- **Minor release** (`1.1.0` → `1.2.0`): New features, additional framing modes, new projection sliders.
- **Major release** (`1.0.0` → `2.0.0`): Breaking architecture changes or native QGIS 4 architecture.

#### Required & Recommended Fields in `metadata.txt`:
```ini
[general]
name=My Plugin Name
package_name=my_plugin_slug
qgisMinimumVersion=3.16
qgisMaximumVersion=4.99
description=Short one-sentence summary in English.
about=Detailed description. If using percentages, write '50 percent' or '50%%' - NEVER raw '%'.
category=Cartography
version=1.0.0
author=Your Name
email=your.personal@email.com
homepage=https://github.com/username/plugin-repo
tracker=https://github.com/username/plugin-repo/issues
repository=https://github.com/username/plugin-repo
experimental=False
deprecated=False
icon=icon.png        # or icon.svg
tags=axonometric,isometric,cartography,diagram
```
*(Note: `supportsQt6=True` is deprecated in QGIS 4 metadata; declare `qgisMaximumVersion=4.99` instead — `plugins.qgis.org` automatically runs Qt6 Check and grants the Qt6-compatible status without `supportsQt6`.)*

### Step 3: Package Release ZIP Archive (5 Integrated Quality Gates)
Run the deterministic packaging engine ([`../scripts/package_qgis.py`](../scripts/package_qgis.py)):

```bash
# Package current version (automatically enforces all 5 gates):
python -B "<SKILL_DIR>/scripts/package_qgis.py" "<plugin_dir>"

# Automatically bump patch version and package:
python -B "<SKILL_DIR>/scripts/package_qgis.py" "<plugin_dir>" --bump patch

# Explicitly override internal package folder name:
python -B "<SKILL_DIR>/scripts/package_qgis.py" "<plugin_dir>" --package-name "<slug>"
```

#### Deterministic Package Name Resolution Ladder (5 Rungs):
1. **CLI Flag (`--package-name <slug>`)**: Highest priority manual override.
2. **Metadata Key (`package_name=<slug>` in `metadata.txt`)**: Recommended best practice locking the canonical slug in git.
3. **Previous Release Archive Inspection (`dist/*.zip`)**: Adopts the prior root prefix for 100% version-to-version continuity.
4. **Git Wrapper Affix Stripping**: Strips common git wrapper prefixes (`qgis-*`, `qgis_*`) or suffixes (`*-qgis`, `*-plugin`).
5. **Folder Name**: Sanitized lowercase directory name fallback.

#### What `package_qgis.py` Guarantees:
1. **Root Slug Continuity** & **Post-Build Unzip Verification** (`0` orphan files at zip root).
2. **Mandatory Qt6, Flake8 & Security Gates** before archive creation (importing canonical scanners directly from `audit_engine.py`).
3. **Deterministic ZIP Timestamps (`2026-01-01`) & Permissions (`0o644`)** for byte-reproducible builds.
4. **Build Debris & Scanner-Config Elimination**: Strips `__pycache__`, `.git`, `.DS_Store`, `tests/`, `test_*.py`, `scratch*`, and `.flake8` / `.bandit` / `.secrets.baseline` so the portal marks the upload as clean **Validated** rather than **Validated (configured)**.

### Step 4: Upload to QGIS Official Portal & Human-Consent Git Release
1. Navigate to [plugins.qgis.org/plugins/add/](https://plugins.qgis.org/plugins/add/) (first release) or `https://plugins.qgis.org/plugins/<id>/` → **`+ Add version`**.
2. Upload `<plugin_dir>/dist/<plugin_slug>_v<version>.zip` and confirm the checklist boxes.
3. Verify the Security Scan tab reports `0` critical issues and plain **Validated** status.
4. Commit and tag locally (`git add metadata.txt && git commit -m "chore(release): bump version to v<version>" && git tag -a v<version> -m "Release v<version>"`). **Human-Consent Gate**: Obtain explicit user approval before running `git push origin main --tags` or submitting uploads on external portals.

---

## 4. Troubleshooting & Recovery Matrix

| Error Message on Portal | Root Cause | Instant Fix |
| :--- | :--- | :--- |
| `Plugin folder name mismatch: ... (X) is different from the original (Y)` | Original version was registered with root folder `Y`, but current package uses `X`. | Add `package_name=Y` to `metadata.txt` (or run `package_qgis.py <dir> --package-name Y`). |
| `Qt6 Check [N issues]` (Red Tab) | Unscoped Qt enums (`Qt.AlignCenter`) or direct `PyQt5` import. | Run `check_qt6.py <plugin_dir>` to list exact lines and scoped replacements. |
| `Errors parsing metadata.txt. '%' must be followed by '%' or '('` | Raw unescaped `%` in `description` or `about`. | Replace `%` with `percent` or `%%` in `metadata.txt`. |
| `Zip file must contain a single top-level directory` | Zipped loose files without parent folder. | Use `package_qgis.py` which automatically prefixes archive paths with `<plugin_slug>/`. |
| `A plugin with this name and version number already exists` | Version string already exists in the portal DB (including unapproved uploads). | Run `package_qgis.py <plugin_dir> --bump patch` from the highest uploaded version. |
| `Validated (configured)` / Developer-Supplied Config Files | ZIP contains `.flake8`, `.bandit`, or `.secrets.baseline`. | Re-package with `package_qgis.py --bump patch` (which strips scanner configs automatically). |
