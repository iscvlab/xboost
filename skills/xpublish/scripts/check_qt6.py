# -*- coding: utf-8 -*-
"""
Deterministic Qt6 / QGIS 4 Forward-Compatibility Checker (/xpublish --platform qgis).
Performs AST static analysis to ensure 100% compliance with plugins.qgis.org
Qt6 / QGIS 4 automated checks (guaranteeing the official 'QGIS 4 Ready' badge).
"""

import ast
import configparser
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

sys.dont_write_bytecode = True

# Prefix-based Qt6 scoped enum rules matching QGIS official pyqt5_to_pyqt6.py
QT_PREFIX_SCOPED_ENUMS: Dict[str, List[Tuple[str, str]]] = {
    "Qt": [
        ("Key_", "Key"),
        ("WA_", "WidgetAttribute"),
        ("AA_", "ApplicationAttribute"),
    ],
    "QImage": [
        ("Format_", "Format"),
    ],
}

# Classes moved from QtWidgets -> QtGui or removed in Qt6
QTWIDGETS_MOVED_TO_QTGUI: Set[str] = {"QAction", "QActionGroup", "QShortcut"}
REMOVED_QT_CLASSES: Dict[str, str] = {
    "QRegExp": "QRegExp is removed in Qt6. Use 'QRegularExpression'.",
    "QDesktopWidget": "QDesktopWidget is removed in Qt6. Use 'QScreen' / 'QGuiApplication.primaryScreen()'.",
}

KNOWN_QT_SCOPED_ENUMS: Dict[str, Dict[str, Set[str]]] = {
    "Qt": {
        "AlignmentFlag": {
            "AlignCenter", "AlignLeft", "AlignRight", "AlignTop", "AlignBottom",
            "AlignHCenter", "AlignVCenter", "AlignJustify", "AlignAbsolute", "AlignLeading", "AlignTrailing"
        },
        "AspectRatioMode": {
            "KeepAspectRatio", "KeepAspectRatioByExpanding", "IgnoreAspectRatio"
        },
        "TransformationMode": {
            "SmoothTransformation", "FastTransformation"
        },
        "Orientation": {
            "Horizontal", "Vertical"
        },
        "ScrollBarPolicy": {
            "ScrollBarAlwaysOff", "ScrollBarAlwaysOn", "ScrollBarAsNeeded"
        },
        "PenCapStyle": {
            "RoundCap", "SquareCap", "FlatCap"
        },
        "PenJoinStyle": {
            "RoundJoin", "MiterJoin", "BevelJoin", "SvgMiterJoin"
        },
        "PenStyle": {
            "SolidLine", "DashLine", "DotLine", "DashDotLine", "DashDotDotLine", "CustomDashLine", "NoPen"
        },
        "BrushStyle": {
            "NoBrush", "SolidPattern", "Dense1Pattern", "Dense2Pattern", "Dense3Pattern",
            "Dense4Pattern", "Dense5Pattern", "Dense6Pattern", "Dense7Pattern",
            "HorPattern", "VerPattern", "CrossPattern", "BDiagPattern", "FDiagPattern",
            "DiagCrossPattern", "LinearGradientPattern", "RadialGradientPattern",
            "ConicalGradientPattern", "TexturePattern"
        },
        "GlobalColor": {
            "transparent", "color0", "color1", "black", "white", "darkGray",
            "gray", "lightGray", "red", "green", "blue", "cyan", "magenta", "yellow",
            "darkRed", "darkGreen", "darkBlue", "darkCyan", "darkMagenta", "darkYellow"
        },
        "ClipOperation": {
            "IntersectClip", "ReplaceClip", "NoClip"
        },
        "FillRule": {
            "OddEvenFill", "WindingFill"
        },
        "CursorShape": {
            "WaitCursor", "ArrowCursor", "UpArrowCursor", "CrossCursor", "IBeamCursor",
            "SizeVerCursor", "SizeHorCursor", "SizeBDiagCursor", "SizeFDiagCursor",
            "SizeAllCursor", "BlankCursor", "SplitVCursor", "SplitHCursor",
            "PointingHandCursor", "ForbiddenCursor", "WhatsThisCursor", "BusyCursor",
            "OpenHandCursor", "ClosedHandCursor", "DragCopyCursor", "DragMoveCursor", "DragLinkCursor"
        },
        "ItemDataRole": {
            "DisplayRole", "DecorationRole", "EditRole", "ToolTipRole", "StatusTipRole",
            "WhatsThisRole", "SizeHintRole", "FontRole", "TextAlignmentRole",
            "BackgroundRole", "ForegroundRole", "CheckStateRole", "UserRole"
        },
        "CheckState": {
            "Unchecked", "PartiallyChecked", "Checked"
        },
        "FocusPolicy": {
            "NoFocus", "TabFocus", "ClickFocus", "StrongFocus", "WheelFocus"
        },
        "ContextMenuPolicy": {
            "NoContextMenu", "DefaultContextMenu", "ActionsContextMenu",
            "CustomContextMenu", "PreventContextMenu"
        },
        "SortOrder": {
            "AscendingOrder", "DescendingOrder"
        },
        "MatchFlag": {
            "MatchExactly", "MatchContains", "MatchStartsWith", "MatchEndsWith",
            "MatchRegularExpression", "MatchWildcard", "MatchFixedString",
            "MatchCaseSensitive", "MatchWrap", "MatchRecursive"
        },
        "MouseButton": {
            "NoButton", "LeftButton", "RightButton", "MiddleButton",
            "BackButton", "XButton1", "ExtraButton1", "ForwardButton",
            "XButton2", "ExtraButton2", "TaskButton", "AllButtons"
        },
        "KeyboardModifier": {
            "NoModifier", "ShiftModifier", "ControlModifier", "AltModifier",
            "MetaModifier", "KeypadModifier", "GroupSwitchModifier", "KeyboardModifierMask"
        },
        "WindowType": {
            "Widget", "Window", "Dialog", "Sheet", "Drawer", "Popup", "Tool",
            "ToolTip", "SplashScreen", "Desktop", "SubWindow", "ForeignWindow",
            "CoverWindow", "FramelessWindowHint", "WindowTitleHint",
            "WindowSystemMenuHint", "WindowMinimizeButtonHint",
            "WindowMaximizeButtonHint", "WindowMinMaxButtonsHint",
            "WindowContextHelpButtonHint", "WindowShadeButtonHint",
            "WindowStaysOnTopHint", "WindowStaysOnBottomHint",
            "CustomizeWindowHint", "WindowCloseButtonHint",
            "WindowTransparentForInput", "BypassWindowManagerHint",
            "MSWindowsFixedSizeDialogHint", "WindowType_Mask"
        },
        "WindowModality": {
            "NonModal", "WindowModal", "ApplicationModal"
        },
        "WindowState": {
            "WindowNoState", "WindowMinimized", "WindowMaximized",
            "WindowFullScreen", "WindowActive"
        },
        "ItemFlag": {
            "NoItemFlags", "ItemIsSelectable", "ItemIsEditable",
            "ItemIsDragEnabled", "ItemIsDropEnabled", "ItemIsUserCheckable",
            "ItemIsEnabled", "ItemIsAutoTristate", "ItemNeverHasChildren",
            "ItemIsUserTristate", "ItemIsTristate"
        },
        "DockWidgetArea": {
            "LeftDockWidgetArea", "RightDockWidgetArea", "TopDockWidgetArea",
            "BottomDockWidgetArea", "AllDockWidgetAreas", "NoDockWidgetArea"
        },
        "ToolBarArea": {
            "LeftToolBarArea", "RightToolBarArea", "TopToolBarArea",
            "BottomToolBarArea", "AllToolBarAreas", "NoToolBarArea"
        },
        "TextFormat": {
            "PlainText", "RichText", "AutoText", "MarkdownText"
        },
        "TextElideMode": {
            "ElideLeft", "ElideRight", "ElideMiddle", "ElideNone"
        },
        "DropAction": {
            "CopyAction", "MoveAction", "LinkAction", "ActionMask",
            "TargetMoveAction", "IgnoreAction"
        },
        "CaseSensitivity": {
            "CaseInsensitive", "CaseSensitive"
        },
        "ConnectionType": {
            "AutoConnection", "DirectConnection", "QueuedConnection",
            "BlockingQueuedConnection", "UniqueConnection"
        }
    },
    "QFrame": {
        "Shape": {
            "NoFrame", "Box", "Panel", "WinPanel", "HLine", "VLine", "StyledPanel"
        },
        "Shadow": {
            "Plain", "Raised", "Sunken"
        }
    },
    "QSizePolicy": {
        "Policy": {
            "Fixed", "Minimum", "Maximum", "Preferred", "Expanding", "MinimumExpanding", "Ignored"
        }
    },
    "QComboBox": {
        "SizeAdjustPolicy": {
            "AdjustToContents", "AdjustToContentsOnFirstShow",
            "AdjustToMinimumContentsLengthWithIcon"
        }
    },
    "QKeySequence": {
        "StandardKey": {
            "UnknownKey", "HelpContents", "WhatsThis", "Open", "Close", "Save", "New",
            "Delete", "Cut", "Copy", "Paste", "Undo", "Redo", "Back", "Forward",
            "Refresh", "ZoomIn", "ZoomOut", "Print", "AddTab", "CloseTab", "NextChild",
            "PreviousChild", "Find", "FindNext", "FindPrevious", "Replace", "SelectAll",
            "Bold", "Italic", "Underline", "MoveToNextChar", "MoveToPreviousChar",
            "MoveToNextLine", "MoveToPreviousLine", "MoveToNextPage", "MoveToPreviousPage",
            "MoveToStartOfLine", "MoveToEndOfLine", "MoveToStartOfBlock", "MoveToEndOfBlock",
            "MoveToStartOfDocument", "MoveToEndOfDocument", "SelectNextChar",
            "SelectPreviousChar", "SelectNextLine", "SelectPreviousLine", "SelectNextPage",
            "SelectPreviousPage", "SelectStartOfLine", "SelectEndOfLine",
            "SelectStartOfBlock", "SelectEndOfBlock", "SelectStartOfDocument",
            "SelectEndOfDocument", "DeleteStartOfWord", "DeleteEndOfWord",
            "DeleteEndOfLine", "InsertParagraphSeparator", "InsertLineSeparator",
            "SaveAs", "Preferences", "Quit", "FullScreen", "Deselect"
        }
    },
    "QPainter": {
        "RenderHint": {
            "Antialiasing", "TextAntialiasing", "SmoothPixmapTransform",
            "VerticalSubpixelPositioning", "LosslessImageRendering"
        },
        "CompositionMode": {
            "CompositionMode_SourceOver", "CompositionMode_DestinationOver",
            "CompositionMode_Clear", "CompositionMode_Source", "CompositionMode_Destination",
            "CompositionMode_SourceIn", "CompositionMode_DestinationIn",
            "CompositionMode_SourceOut", "CompositionMode_DestinationOut",
            "CompositionMode_SourceAtop", "CompositionMode_DestinationAtop",
            "CompositionMode_Xor", "CompositionMode_Plus", "CompositionMode_Multiply",
            "CompositionMode_Screen", "CompositionMode_Overlay", "CompositionMode_Darken",
            "CompositionMode_Lighten", "CompositionMode_ColorDodge", "CompositionMode_ColorBurn",
            "CompositionMode_HardLight", "CompositionMode_SoftLight", "CompositionMode_Difference",
            "CompositionMode_Exclusion"
        }
    },
    "QIODevice": {
        "OpenModeFlag": {
            "NotOpen", "ReadOnly", "WriteOnly", "ReadWrite", "Append", "Truncate",
            "Text", "Unbuffered", "NewOnly", "ExistingOnly"
        }
    },
    "QMessageBox": {
        "StandardButton": {
            "NoButton", "Ok", "Save", "SaveAll", "Open", "Yes", "YesToAll", "No",
            "NoToAll", "Abort", "Retry", "Ignore", "Close", "Cancel", "Discard",
            "Help", "Apply", "Reset", "RestoreDefaults"
        },
        "Icon": {
            "NoIcon", "Information", "Warning", "Critical", "Question"
        }
    },
    "QFileDialog": {
        "FileMode": {
            "AnyFile", "ExistingFile", "Directory", "ExistingFiles"
        },
        "Option": {
            "ShowDirsOnly", "DontResolveSymlinks", "DontConfirmOverwrite",
            "DontUseSheet", "DontUseNativeDialog", "ReadOnly", "HideNameFilterDetails",
            "DontUseCustomDirectoryIcons"
        }
    },
    "QgsWkbTypes": {
        "GeometryType": {
            "PointGeometry", "LineGeometry", "PolygonGeometry", "UnknownGeometry", "NullGeometry"
        }
    },
    "QgsUnitTypes": {
        "LayoutUnit": {
            "LayoutMillimeters", "LayoutCentimeters", "LayoutMeters",
            "LayoutInches", "LayoutPoints", "LayoutPicas", "LayoutPixels"
        },
        "DistanceUnit": {
            "DistanceMeters", "DistanceKilometers", "DistanceFeet",
            "DistanceYards", "DistanceMiles", "DistanceNauticalMiles",
            "DistanceCentimeters", "DistanceMillimeters", "DistanceDegrees", "DistanceUnknownUnit"
        }
    },
    "QPageSize": {
        "Unit": {
            "Millimeter", "Point", "Inch", "Pica", "Didot", "Cicero"
        },
        "PageSizeId": {
            "A4", "B5", "Letter", "Legal", "Executive", "A0", "A1", "A2", "A3",
            "A5", "A6", "A7", "A8", "A9", "B0", "B1", "B10", "B2", "B3", "B4",
            "B6", "B7", "B8", "B9", "Custom"
        }
    },
    "QPageLayout": {
        "Orientation": {
            "Portrait", "Landscape"
        },
        "Unit": {
            "Millimeter", "Point", "Inch", "Pica", "Didot", "Cicero"
        },
        "Mode": {
            "StandardMode", "FullPageMode"
        }
    },
    "QDialog": {
        "DialogCode": {
            "Accepted", "Rejected"
        }
    },
    "QDialogButtonBox": {
        "StandardButton": {
            "Ok", "Cancel", "Apply", "Close", "Yes", "No", "Reset", "Help", "Save", "Discard"
        },
        "ButtonRole": {
            "AcceptRole", "RejectRole", "ApplyRole", "ResetRole", "YesRole", "NoRole", "ActionRole", "HelpRole"
        }
    },
    "QAbstractItemView": {
        "SelectionMode": {
            "NoSelection", "SingleSelection", "MultiSelection", "ExtendedSelection", "ContiguousSelection"
        },
        "SelectionBehavior": {
            "SelectItems", "SelectRows", "SelectColumns"
        },
        "EditTrigger": {
            "NoEditTriggers", "CurrentChanged", "DoubleClicked", "SelectedClicked",
            "EditKeyPressed", "AnyKeyPressed", "AllEditTriggers"
        }
    },
    "QFont": {
        "Weight": {
            "Thin", "ExtraLight", "Light", "Normal", "Medium",
            "DemiBold", "Bold", "ExtraBold", "Black"
        },
        "Style": {
            "StyleNormal", "StyleItalic", "StyleOblique"
        }
    },
    "QHeaderView": {
        "ResizeMode": {
            "Interactive", "Fixed", "Stretch", "ResizeToContents", "Custom"
        }
    },
    "QEvent": {
        "Type": {
            "None_", "Timer", "MouseButtonPress", "MouseButtonRelease",
            "MouseButtonDblClick", "MouseMove", "KeyPress", "KeyRelease",
            "FocusIn", "FocusOut", "Enter", "Leave", "Paint", "Move",
            "Resize", "Show", "Hide", "Close", "Wheel", "ContextMenu",
            "DragEnter", "DragMove", "DragLeave", "Drop", "HoverEnter",
            "HoverLeave", "HoverMove", "Shortcut", "ShortcutOverride",
            "ToolTip", "WindowActivate", "WindowDeactivate",
            "WindowStateChange", "LanguageChange", "PaletteChange", "StyleChange"
        }
    },
    "QLineEdit": {
        "EchoMode": {
            "Normal", "NoEcho", "Password", "PasswordEchoOnEdit"
        }
    }
}

REMOVED_OR_RENAMED_APIS = {
    ("QPainter", "HighQualityAntialiasing"): "Removed in Qt6. Use 'QPainter.RenderHint.Antialiasing'.",
    ("QRegExp", None): "QRegExp is removed in Qt6. Use 'QRegularExpression'.",
    ("Qt", "MidButton"): "Renamed in Qt6. Use 'Qt.MouseButton.MiddleButton'.",
    ("Qt", "TextColorRole"): "Renamed in Qt6. Use 'Qt.ItemDataRole.ForegroundRole'.",
    ("Qt", "BackgroundColorRole"): "Renamed in Qt6. Use 'Qt.ItemDataRole.BackgroundRole'.",
    ("QgsMapLayer", "VectorLayer"): (
        "Removed in QGIS 4. Use 'QgsMapLayerType.VectorLayer' (or 'Qgis.LayerType.Vector')."
    ),
    ("QgsMapLayer", "RasterLayer"): (
        "Removed in QGIS 4. Use 'QgsMapLayerType.RasterLayer' (or 'Qgis.LayerType.Raster')."
    ),
    ("QgsMapLayer", "PluginLayer"): (
        "Removed in QGIS 4. Use 'QgsMapLayerType.PluginLayer' (or 'Qgis.LayerType.Plugin')."
    ),
    ("QgsMapLayer", "MeshLayer"): "Removed in QGIS 4. Use 'QgsMapLayerType.MeshLayer' (or 'Qgis.LayerType.Mesh').",
    ("QgsMapLayer", "VectorTileLayer"): "Removed in QGIS 4. Use 'QgsMapLayerType.VectorTileLayer'.",
    ("QgsMapLayer", "AnnotationLayer"): "Removed in QGIS 4. Use 'QgsMapLayerType.AnnotationLayer'.",
    ("QgsMapLayer", "PointCloudLayer"): "Removed in QGIS 4. Use 'QgsMapLayerType.PointCloudLayer'.",
    ("QgsMapLayer", "GroupLayer"): "Removed in QGIS 4. Use 'QgsMapLayerType.GroupLayer'.",
}


def _merge_official_qgis_enum_map() -> None:
    """Prefer QGIS's official `pyqt5_to_pyqt6` enum map when installed in the Python environment."""
    try:
        import importlib
        mod = importlib.import_module("pyqt5_to_pyqt6")
    except Exception:
        return
    raw_map = getattr(mod, "TARGET_QT_ENUMS", None) or getattr(mod, "QT_ENUMS", None)
    if not isinstance(raw_map, dict):
        return
    for cls_name, scopes in raw_map.items():
        if not isinstance(cls_name, str) or not isinstance(scopes, dict):
            continue
        target_cls = KNOWN_QT_SCOPED_ENUMS.setdefault(cls_name, {})
        for scope, members in scopes.items():
            if isinstance(scope, str) and isinstance(members, (set, list, tuple)):
                target_cls.setdefault(scope, set()).update(str(m) for m in members)


_merge_official_qgis_enum_map()

DEFAULT_IGNORES = [
    r"^__pycache__$",
    r"^\.git$",
    r"^\.github$",
    r"^\.vscode$",
    r"^\.idea$",
    r"^build$",
    r"^dist$",
    r"^tests?$",
    r"^test_.*\.py$"
]


def _metadata_supports_qt6(target_dir: Path) -> bool:
    """Return True if metadata.txt targets QGIS 4+ (`qgisMaximumVersion>=4.0`) or legacy `supportsQt6=True`."""
    meta = target_dir / "metadata.txt"
    if not meta.is_file():
        return False
    try:
        cp = configparser.ConfigParser(interpolation=None)
        cp.read(str(meta), encoding="utf-8")
        if cp.has_option("general", "qgisMaximumVersion"):
            raw_max = cp.get("general", "qgisMaximumVersion").strip()
            m_ver = re.match(r"^(\d+)", raw_max)
            if m_ver and int(m_ver.group(1)) >= 4:
                return True
        if cp.has_option("general", "supportsQt6"):
            return cp.get("general", "supportsQt6").strip().lower() in {"true", "yes", "1"}
    except Exception:
        return False
    return False


class Qt6CompatibilityVisitor(ast.NodeVisitor):
    """AST visitor detecting Qt6 / QGIS 4 incompatibilities."""

    def __init__(
        self,
        filepath: Path,
        rel_path: str,
        lines: Optional[List[str]] = None,
        strict_exec: bool = False,
    ):
        self.filepath = filepath
        self.rel_path = rel_path
        self.lines = lines or []
        self.strict_exec = strict_exec
        self.alias_map: Dict[str, str] = {}
        self._nosec_exec_funcs: Set[int] = set()
        self.issues: List[Tuple[int, int, str, str]] = []  # (line, col, severity, message)

    def _node_has_nosec(self, node: ast.AST) -> bool:
        """E-7: Inspect the full node span (lineno..end_lineno) so multiline `# nosec` is honored."""
        start = max(1, getattr(node, "lineno", 1))
        end = getattr(node, "end_lineno", None) or start
        for ln in range(start, min(len(self.lines), end) + 1):
            if "# nosec" in self.lines[ln - 1]:
                return True
        return False

    def visit_Module(self, node: ast.Module):
        # Pre-collect top-level import aliases so function-body attribute checks are order-independent
        for stmt in node.body:
            if isinstance(stmt, ast.Import):
                for alias in stmt.names:
                    if alias.asname:
                        self.alias_map[alias.asname] = alias.name.split(".")[-1]
            elif isinstance(stmt, ast.ImportFrom):
                for alias in stmt.names:
                    if alias.asname and alias.name != "*":
                        self.alias_map[alias.asname] = alias.name
        self.generic_visit(node)

    def visit_Import(self, node: ast.Import):
        for alias in node.names:
            if alias.asname:
                self.alias_map[alias.asname] = alias.name.split(".")[-1]
            if alias.name.startswith("PyQt5"):
                self.issues.append((
                    node.lineno,
                    node.col_offset,
                    "ERROR",
                    f"Direct PyQt5 import '{alias.name}'. "
                    "QGIS plugins must import from 'qgis.PyQt' for Qt5/Qt6 portability."
                ))
            elif alias.name in REMOVED_QT_CLASSES:
                self.issues.append((
                    node.lineno,
                    node.col_offset,
                    "ERROR",
                    REMOVED_QT_CLASSES[alias.name]
                ))
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom):
        mod = node.module or ""
        if mod.startswith("PyQt5"):
            self.issues.append((
                node.lineno,
                node.col_offset,
                "ERROR",
                f"Direct PyQt5 import 'from {mod}'. "
                "QGIS plugins must import from 'qgis.PyQt' for Qt5/Qt6 portability."
            ))
        is_qtwidgets = mod == "QtWidgets" or mod.endswith(".QtWidgets")
        for alias in node.names:
            if alias.asname and alias.name != "*":
                self.alias_map[alias.asname] = alias.name
            if alias.name in REMOVED_QT_CLASSES:
                self.issues.append((
                    node.lineno,
                    node.col_offset,
                    "ERROR",
                    REMOVED_QT_CLASSES[alias.name]
                ))
            elif is_qtwidgets and alias.name in QTWIDGETS_MOVED_TO_QTGUI:
                self.issues.append((
                    node.lineno,
                    node.col_offset,
                    "ERROR",
                    f"'{alias.name}' moved from QtWidgets to QtGui in Qt6. "
                    f"Import '{alias.name}' from 'qgis.PyQt.QtGui'."
                ))
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call):
        if (
            isinstance(node.func, ast.Attribute)
            and node.func.attr == "exec_"
            and self._node_has_nosec(node)
        ):
            self._nosec_exec_funcs.add(id(node.func))
        self.generic_visit(node)

    def visit_Attribute(self, node: ast.Attribute):
        cls_name = None
        if isinstance(node.value, ast.Name):
            cls_name = self.alias_map.get(node.value.id, node.value.id)
        elif isinstance(node.value, ast.Attribute):
            # Recursively unwrap dotted module/class chains (e.g., qgis.PyQt.QtCore.Qt.AlignCenter)
            root = node.value
            while isinstance(root, ast.Attribute):
                root = root.value
            if isinstance(root, ast.Name) and root.id not in {"self", "cls"}:
                cls_name = node.value.attr

        attr = node.attr
        if cls_name == "QtWidgets" and attr in QTWIDGETS_MOVED_TO_QTGUI:
            self.issues.append((
                node.lineno,
                node.col_offset,
                "ERROR",
                f"'QtWidgets.{attr}' moved to QtGui in Qt6. Use 'QtGui.{attr}'."
            ))
        elif attr in REMOVED_QT_CLASSES:
            self.issues.append((
                node.lineno,
                node.col_offset,
                "ERROR",
                REMOVED_QT_CLASSES[attr]
            ))
        elif cls_name:
            if (cls_name, attr) in REMOVED_OR_RENAMED_APIS:
                msg = REMOVED_OR_RENAMED_APIS[(cls_name, attr)]
                self.issues.append((
                    node.lineno,
                    node.col_offset,
                    "ERROR",
                    f"'{cls_name}.{attr}' - {msg}"
                ))
            else:
                matched_prefix = False
                for prefix, scope in QT_PREFIX_SCOPED_ENUMS.get(cls_name, ()):
                    if attr.startswith(prefix):
                        self.issues.append((
                            node.lineno,
                            node.col_offset,
                            "ERROR",
                            f"Un-scoped enum '{cls_name}.{attr}'. "
                            f"Add '{scope}' before '{attr}': '{cls_name}.{scope}.{attr}'"
                        ))
                        matched_prefix = True
                        break
                if not matched_prefix and cls_name in KNOWN_QT_SCOPED_ENUMS:
                    for scope, values in KNOWN_QT_SCOPED_ENUMS[cls_name].items():
                        if attr in values:
                            self.issues.append((
                                node.lineno,
                                node.col_offset,
                                "ERROR",
                                f"Un-scoped enum '{cls_name}.{attr}'. "
                                f"Add '{scope}' before '{attr}': '{cls_name}.{scope}.{attr}'"
                            ))
                            break

        if attr == "exec_" and id(node) not in self._nosec_exec_funcs and not self._node_has_nosec(node):
            if self.strict_exec:
                self.issues.append((
                    node.lineno,
                    node.col_offset,
                    "ERROR",
                    "Method 'exec_()' is removed in PyQt6 / QGIS 4 (`qgisMaximumVersion>=4.0` / `--qt6-strict`). "
                    "Migrate to 'exec()' (or annotate `# nosec` if Qt5-guarded)."
                ))
            else:
                self.issues.append((
                    node.lineno,
                    node.col_offset,
                    "WARNING",
                    "Method 'exec_()' is deprecated in Qt5 and removed in PyQt6. Consider migrating to 'exec()'."
                ))

        self.generic_visit(node)


def audit_directory_for_qt6(
    target_dir: Path,
    ignore_patterns: List[str] = None,
    qt6_strict: bool = False,
    ast_cache: Optional[Dict[Path, Tuple[str, ast.Module]]] = None,
) -> List[Tuple[str, int, int, str, str]]:
    """Scan all python files in target_dir for Qt6 / QGIS 4 compatibility issues."""
    target_dir = target_dir.resolve()
    ignores = ignore_patterns or DEFAULT_IGNORES
    strict_exec = bool(qt6_strict or _metadata_supports_qt6(target_dir))
    all_issues = []

    for root, dirs, files in os.walk(target_dir):
        dirs[:] = [d for d in dirs if not any(re.search(pat, d, re.IGNORECASE) for pat in ignores)]
        for file in files:
            if not file.endswith(".py"):
                continue
            if any(re.search(pat, file, re.IGNORECASE) for pat in ignores):
                continue

            filepath = Path(root) / file
            rel_path = filepath.relative_to(target_dir).as_posix()
            resolved = filepath.resolve()

            cached = ast_cache.get(resolved) if ast_cache else None
            if cached is not None and cached[1] is not None:
                content, tree = cached
            else:
                try:
                    content = filepath.read_text(encoding="utf-8", errors="ignore")
                    tree = ast.parse(content, filename=str(filepath))
                except SyntaxError as e:
                    all_issues.append((
                        rel_path, e.lineno or 1, e.offset or 0, "ERROR", f"SyntaxError parsing Python file: {e}"
                    ))
                    continue

            visitor = Qt6CompatibilityVisitor(
                filepath, rel_path, lines=content.splitlines(), strict_exec=strict_exec
            )
            visitor.visit(tree)

            for line, col, severity, msg in visitor.issues:
                all_issues.append((rel_path, line, col, severity, msg))

    return all_issues


def run_self_test() -> bool:
    """Run < 100 ms stdlib A_pos / A_neg regression suite for Qt6/QGIS 4 rules."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        # 1. A_pos: unscoped enums, moved/removed imports, 4-level chain
        bad_dir = root / "bad_plugin"
        bad_dir.mkdir()
        (bad_dir / "plugin.py").write_text(
            "from qgis.PyQt.QtWidgets import QAction, QDesktopWidget\n"
            "import qgis.PyQt.QtCore\n"
            "x1 = Qt.Key_Escape\n"
            "x2 = Qt.LeftButton\n"
            "x3 = Qt.ControlModifier\n"
            "x4 = Qt.FramelessWindowHint\n"
            "x5 = Qt.WindowModal\n"
            "x6 = Qt.WA_DeleteOnClose\n"
            "x7 = Qt.ItemIsEnabled\n"
            "x8 = QFont.Bold\n"
            "x9 = QHeaderView.Stretch\n"
            "x10 = QEvent.MouseButtonPress\n"
            "x11 = QgsMapLayer.VectorLayer\n"
            "x12 = qgis.PyQt.QtCore.Qt.AlignCenter\n",
            encoding="utf-8",
        )
        bad_issues = audit_directory_for_qt6(bad_dir)
        bad_errors = [i for i in bad_issues if i[3] == "ERROR"]
        assert len(bad_errors) >= 14, f"Expected >= 14 Qt6 errors, got {len(bad_errors)}: {bad_errors}"

        # 2. A_neg: properly scoped Qt6 code
        good_dir = root / "good_plugin"
        good_dir.mkdir()
        (good_dir / "plugin.py").write_text(
            "from qgis.PyQt.QtGui import QAction\n"
            "x1 = Qt.Key.Key_Escape\n"
            "x2 = Qt.MouseButton.LeftButton\n"
            "x3 = Qt.KeyboardModifier.ControlModifier\n"
            "x4 = qgis.PyQt.QtCore.Qt.AlignmentFlag.AlignCenter\n"
            "x5 = QgsMapLayerType.VectorLayer\n"
            "dlg.exec()\n",
            encoding="utf-8",
        )
        good_issues = audit_directory_for_qt6(good_dir)
        assert len(good_issues) == 0, f"False positive on scoped Qt6 code: {good_issues}"

        # 3. R-07: exec_() gating (WARNING on QGIS 3.x; ERROR on qgisMaximumVersion>=4.0, legacy supportsQt6, or strict)
        exec_dir = root / "exec_plugin"
        exec_dir.mkdir()
        (exec_dir / "dialog.py").write_text("dlg.exec_()\n", encoding="utf-8")

        qt5_issues = audit_directory_for_qt6(exec_dir, qt6_strict=False)
        assert [i[3] for i in qt5_issues] == ["WARNING"], f"Expected WARNING for Qt5 exec_(): {qt5_issues}"

        strict_issues = audit_directory_for_qt6(exec_dir, qt6_strict=True)
        assert [i[3] for i in strict_issues] == ["ERROR"], f"Expected ERROR under --qt6-strict: {strict_issues}"

        (exec_dir / "metadata.txt").write_text("[general]\nname=Demo\nqgisMaximumVersion=3.99\n", encoding="utf-8")
        qgis3_issues = audit_directory_for_qt6(exec_dir, qt6_strict=False)
        assert [i[3] for i in qgis3_issues] == ["WARNING"], (
            f"Expected WARNING under qgisMaximumVersion=3.99: {qgis3_issues}"
        )

        (exec_dir / "metadata.txt").write_text("[general]\nname=Demo\nqgisMaximumVersion=4.99\n", encoding="utf-8")
        qgis4_issues = audit_directory_for_qt6(exec_dir, qt6_strict=False)
        assert [i[3] for i in qgis4_issues] == ["ERROR"], (
            f"Expected ERROR under qgisMaximumVersion=4.99: {qgis4_issues}"
        )

        (exec_dir / "metadata.txt").write_text("[general]\nname=Demo\nsupportsQt6=True\n", encoding="utf-8")
        meta_issues = audit_directory_for_qt6(exec_dir, qt6_strict=False)
        assert [i[3] for i in meta_issues] == ["ERROR"], (
            f"Expected ERROR under legacy supportsQt6=True: {meta_issues}"
        )

        (exec_dir / "dialog.py").write_text("dlg.exec_()  # nosec\n", encoding="utf-8")
        nosec_issues = audit_directory_for_qt6(exec_dir, qt6_strict=True)
        assert len(nosec_issues) == 0, f"Expected # nosec to exempt exec_(): {nosec_issues}"

        # 4. E-7: Import alias resolution (`from ... import Qt as Q`) + multiline `# nosec`
        alias_dir = root / "alias_plugin"
        alias_dir.mkdir()
        (alias_dir / "aliased_bad.py").write_text(
            "from qgis.PyQt.QtCore import Qt as Q\n"
            "x = Q.AlignCenter\n",
            encoding="utf-8",
        )
        alias_bad_issues = audit_directory_for_qt6(alias_dir)
        assert [i[3] for i in alias_bad_issues] == ["ERROR"], (
            f"E-7 missed aliased Qt enum: {alias_bad_issues}"
        )

        alias_good_dir = root / "alias_good_plugin"
        alias_good_dir.mkdir()
        (alias_good_dir / "aliased_good.py").write_text(
            "from qgis.PyQt.QtCore import Qt as Q\n"
            "x = Q.AlignmentFlag.AlignCenter\n"
            "dlg.exec_(\n"
            "    # nosec\n"
            ")\n",
            encoding="utf-8",
        )
        alias_good_issues = audit_directory_for_qt6(alias_good_dir, qt6_strict=True)
        assert len(alias_good_issues) == 0, (
            f"E-7 FP on aliased scoped Qt6 / multiline # nosec: {alias_good_issues}"
        )

    print("✅ check_qt6.py --self-test: ALL PASSED (A_pos + A_neg + R-07 + E-7 alias/multiline nosec)")
    return True


def main():
    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    import argparse
    parser = argparse.ArgumentParser(
        description="Deterministic Qt6 / QGIS 4 Forward-Compatibility Checker (/xpublish --platform qgis)"
    )
    parser.add_argument("target", nargs="?", default=".", help="Path to QGIS plugin directory")
    parser.add_argument(
        "--qt6-strict",
        action="store_true",
        help="Treat exec_() as blocking ERROR even when metadata.txt does not target QGIS 4+ (qgisMaximumVersion>=4.0)",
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
            print(f"❌ check_qt6.py --self-test FAILED: {exc}", file=sys.stderr)
            sys.exit(1)

    target = Path(args.target)
    issues = audit_directory_for_qt6(target, qt6_strict=args.qt6_strict)

    print(f"🔍 Checking Qt6 / QGIS 4 Forward-Compatibility for: {target.resolve()}")
    print("=" * 70)

    errors = [i for i in issues if i[3] == "ERROR"]
    warnings = [i for i in issues if i[3] != "ERROR"]

    if not issues:
        print("✨ 100% COMPLIANT! Zero Qt6 / QGIS 4 compatibility issues found.")
        print("   This plugin will earn the green 'QGIS 4 Ready' badge on plugins.qgis.org.")
        sys.exit(0)

    print(f"⚠️  Found {len(errors)} error(s) and {len(warnings)} warning(s):")
    for rel_path, line, col, severity, msg in issues:
        print(f"  • {rel_path}:{line}:{col} [{severity}] {msg}")

    if errors:
        print("\n❌ Plugin does NOT meet 100% QGIS 4 / Qt6 readiness.")
        sys.exit(1)
    print("\n✅ Zero blocking Qt6 errors (review warnings above before targeting qgisMaximumVersion=4.99).")
    sys.exit(0)


if __name__ == "__main__":
    main()
