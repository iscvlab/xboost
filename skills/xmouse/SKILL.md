---
name: xmouse
description: >
  CAD/GIS opaque-canvas Set-of-Mark (SoM) grids, Human Reflex Yield drags (< 10 ms), and classic Win32/MFC dialog automation (/xmouse).
  Use when targeting opaque 3D viewport SoM grids or reflex-monitored CAD drags.
  Do NOT use for general UIA/Electron/WPF/WinUI3 apps, hotkeys, or macOS/Linux (/cua-driver), browser webviews (/browser), or PDF OCR (/xocr).
---

# XMouse CAD Canvas & Reflex Companion (`/xmouse` v1.0.0)

Lightweight, zero-binary Windows companion engine (`/xmouse`, package `@iscvlab/xmouse`, pure Python `ctypes` + `Pillow`, zero telemetry, zero AGPL) paired with `/cua-driver`.

### Hybrid Role Split (`/cua-driver` Primary + `/xmouse` Companion)
- **Use `/xmouse` for**:
  1. **Zero-AGPL `Set-of-Mark` (`SoM`) Coordinate Grids (`xmouse_som_capture`)**: Exact area-conserving numbered grids (`1..K`, `∑ cell_area == W × H`) over opaque 3D CAD/GIS/OpenGL viewports (Rhino, QGIS, Blender) where OS accessibility trees are empty.
  2. **Human Reflex Yield Physical Move & Drag (`xmouse_reflex_move`, `xmouse_reflex_drag`)**: Cubic Hermite trajectories (`left`, `right`, or `middle` CAD orbit/pan) boosted with `winmm.timeBeginPeriod(1)` that immediately abort and release mouse buttons in `< 10 ms` if the user moves the physical mouse (`tolerance_px`) or hits `failsafe_xy` (`(0, 0)`).
  3. **Classic Win32/MFC Zero-Cursor-Delta Dialog Fallback**: Background clicks/text/scroll (`BM_CLICK`, `WM_*BUTTON*`, `WM_MOUSEWHEEL`, guarded `WM_SETTEXT` on edit controls only) with `0.0 px` physical cursor delta and honest UIPI failure reporting (`DISPATCH_FAILED_OR_UIPI_BLOCKED`).
- **Route to `/cua-driver` instead for**:
  - Real `IUIAutomation` / `AXUIElement` / `AT-SPI` accessibility tree walking on modern apps (Chromium, Electron, VS Code, Figma, WPF, WinUI 3, UWP, Qt).
  - Keyboard shortcuts, hotkeys, modifiers (`Ctrl+C/V/S`), clipboard, batched `run_steps` / `run_script`, window-bound CDP `browser_*`, `WGC` GPU window capture, or macOS/Linux automation.

---

## 1. Companion Architecture & Routing Flow

`CAD / Canvas Task (/xmouse)` → (`Opaque 3D Viewport`: `PrintWindow` + Exact-Partition Set-of-Mark Grid `1..K` → [`3D Orbit/Pan Drag`: Physical Takeover `timeBeginPeriod(1)` + `< 10 ms` Human Reflex Yield, L/R/Middle | `Classic Win32/MFC HWND`: Ghost Click / Type / Scroll `0.0 px` Hijack, UIPI-Honest]) • `Modern UIA / Hotkey / Electron / macOS` → delegate to `/cua-driver`.

### Core Guarantees & Known Boundaries
1. **Exact-Partition `Set-of-Mark` (`SoM`)**: `compute_som_grid` partitions any live non-minimized window client area into `grid_cols × grid_rows` cells (`∑ cell_area == width × height`) and emits `<stem>_som_manifest.json` without ML downloads or AGPL models.
2. **Real `< 10 ms` Human Reflex Yield**: `physical_move_with_reflex` and `physical_drag_with_reflex` (`left|right|middle`) activate Windows `1 ms` timer resolution (`timeBeginPeriod(1)` in `try/finally`), measure true wall-clock reaction latency from the previous step write, support negative-coordinate secondary monitors (`x < 0` or `y < 0`), and guarantee button release in `finally:`.
3. **Honest Win32 Dispatch & Title Protection**: `_send_msg` failures (UIPI `ERROR_ACCESS_DENIED` or `500 ms` hang timeout) return `ok: false, status: "DISPATCH_FAILED_OR_UIPI_BLOCKED"`. `WM_SETTEXT` is restricted strictly to edit-like child controls (`edit`/`richedit`/`scintilla`/`combobox`) so top-level window titles are never overwritten.
4. **Windows-Focused Scope**: Production Win32 `ctypes` behavior applies on Windows; use `/cua-driver` on macOS and Linux.

---

## 2. Deterministic CLI & MCP Execution

Run [`scripts/xmouse_cli.py`](scripts/xmouse_cli.py) relative to this skill's directory (`<SKILL_DIR>`), or invoke the `xmouse` MCP server (`11` tools):

**Windows (PowerShell)**:
```powershell
# 1. Enumerate displays, virtual screen bounds (negative coords), and DPI v2
python "<SKILL_DIR>/scripts/xmouse_cli.py" monitors

# 2. List visible Windows HWNDs
python "<SKILL_DIR>/scripts/xmouse_cli.py" windows --filter "Title"

# 3. Capture zero-AGPL Set-of-Mark (SoM) coordinate grid for an opaque CAD/GIS viewport
python "<SKILL_DIR>/scripts/xmouse_cli.py" som --hwnd <HWND> --output "./som_grid.png" --cols 12 --rows 8

# 4. Resolve a 1-based SoM cell ID into exact client & screen XY
python "<SKILL_DIR>/scripts/xmouse_cli.py" resolve-cell --manifest "./som_grid_som_manifest.json" --cell 42

# 5. Move physical cursor with < 10 ms Human Reflex Yield
python "<SKILL_DIR>/scripts/xmouse_cli.py" reflex-move --x 800 --y 500 --duration-ms 60 --tolerance-px 4

# 6. Run deterministic bidirectional counter-anchor self-test (A_pos & A_neg)
python "<SKILL_DIR>/scripts/xmouse_cli.py" self-test
```

### MCP Tools (`xmouse-mcp`, 11 Tools)
- **CAD Canvas & Reflex Primary**: `xmouse_som_capture`, `xmouse_reflex_move`, `xmouse_reflex_drag` (`left|right|middle`), `xmouse_list_monitors`, `xmouse_list_windows`, `xmouse_hud_update`.
- **Classic Win32/MFC Dialog Fallback**: `xmouse_inspect_uia` (Win32 `EnumChildWindows` only), `xmouse_ghost_click`, `xmouse_ghost_type`, `xmouse_ghost_scroll`, `xmouse_window_cmd`.

---

## 3. Composable XBoost Ecosystem Integration (`/xmouse` × `/x*`)

| Chained Command | Execution Protocol |
| :--- | :--- |
| **`/xmouse` + `/cua-driver`** | **Hybrid Primary/Companion Split**: Run `/cua-driver` for native UIA/AX/AT-SPI control trees, hotkeys, Electron/WinUI3/WPF apps, and CDP `browser_*`; invoke `/xmouse` for zero-AGPL opaque-canvas SoM grids and `< 10 ms` Human Reflex Yield drags. |
| **`/xmouse` + `/rhino` / `/qgis` / `/cad` / `/blender`** | **API First, Reflex Viewport Fallback**: Use dedicated CAD/GIS/3D MCP tools for geometry/layer mutations; use `/xmouse` (`xmouse_som_capture` + `xmouse_reflex_drag` with `button="middle"`/`"right"`) when visual viewport orbit/pan with instant human yield is needed. |
| **`/xmouse` + `/xultra` / `/swarm` / `run_workflow`** | **Single-Writer Hardware Cursor & HWND Lock**: Parallel workers may run read-only `xmouse_list_monitors`, `xmouse_list_windows`, or off-screen `xmouse_som_capture`; strictly **1 designated single-writer worker** in `/swarm` (never Coordinator inline; serialized Wave 2 applier in `run_workflow`) must execute all `xmouse_reflex_*`, `xmouse_ghost_*`, and `xmouse_window_cmd` calls sequentially so concurrent cursor moves never trigger `< 10 ms` Human Reflex Yield self-aborts or HWND races. |
| **`/xmouse` + `/xboost`** | **Live Runtime & Counter-Anchor Verification (`UL-01..UL-08`)**: Verify `∑ cell_area == W × H`, `reaction_latency_ms < 10.0` with `timeBeginPeriod(1)`, `DISPATCH_FAILED_OR_UIPI_BLOCKED` on failed dispatch, and `0` top-level title overwrites. |
| **`/xmouse` + `/xsync`** | **Cross-Repo Mirror Parity**: Keep `skills/xmouse/SKILL.md` SHA-256 byte-identical between the global skills root and the standalone `@iscvlab/xmouse` package tree (using inline code for sibling skills so standalone clones have `0` broken relative links). |
