# -*- coding: utf-8 -*-
"""
Zero-Extra-Dependency Model Context Protocol (MCP) JSON-RPC 2.0 `stdio` Server (`xlaya-mcp`).

Exposes warm in-RAM/VRAM Laya (`choice`, `score`, `noul`) and VegaML System 1.5 inference tools
with strict MCP Wire Purity (`sys.stdout` redirected to `sys.stderr`, JSON-RPC frames written
exclusively to `_JSONRPC_OUT`) and thread-safe idle VRAM auto-unload lifecycle management.
"""

import ast
import contextlib
import copy
import ctypes
import importlib
import json
import os
import sys
import threading
from typing import Any, Dict, List, Optional, Tuple

__version__ = "3.0.0"
PROTOCOL_VERSION_LATEST = "2025-03-26"
SUPPORTED_PROTOCOL_VERSIONS: Tuple[str, ...] = ("2025-03-26", "2024-11-05")
_REQUIRED_ANNOTATION_KEYS: Tuple[str, ...] = (
    "readOnlyHint",
    "destructiveHint",
    "idempotentHint",
    "openWorldHint",
)

# Enforce HuggingFace / Transformers Wire Purity before any backend import.
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
if os.name == "nt":
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS", "1")
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    os.environ.setdefault("MIMALLOC_PURGE_DELAY", "0")
    os.environ.setdefault("MIMALLOC_PURGE_DECOMMITS", "1")

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if os.path.isfile(os.path.join(_SCRIPTS_DIR, "laya_triage.py")) and _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

_JSONRPC_OUT = sys.stdout
_IO_LOCK = threading.RLock()
_SERVER_LOCK = threading.RLock()
_IDLE_TIMER: Optional[threading.Timer] = None
_IDLE_GENERATION: int = 0
_WATCHDOG_STOP_EVENT: Optional[threading.Event] = None
_WATCHDOG_THREAD: Optional[threading.Thread] = None
_BACKEND_STAT: Optional[Tuple[int, int]] = None
_DEFAULT_IDLE_TTL_SEC = 1800
_DEFAULT_IDLE_RECYCLE_COMMIT_MB = 2048
_DEFAULT_MAX_COMMIT_MB = 8192
_RECYCLE_EXIT_CODE = 75
_DEFAULT_PATTERN = "*.md,*.html,*.txt,*.json,*.jsonl,*.csv"

if os.name == "nt":
    class _WinPMCEx(ctypes.Structure):
        _fields_ = [
            ("cb", ctypes.c_uint32),
            ("PageFaultCount", ctypes.c_uint32),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
            ("PrivateUsage", ctypes.c_size_t),
        ]

    _WIN_K32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _WIN_GET_CURR_PROC = _WIN_K32.GetCurrentProcess
    _WIN_GET_CURR_PROC.argtypes = []
    _WIN_GET_CURR_PROC.restype = ctypes.c_void_p

    _WIN_OPEN_PROC = _WIN_K32.OpenProcess
    _WIN_OPEN_PROC.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
    _WIN_OPEN_PROC.restype = ctypes.c_void_p

    _WIN_WAIT_OBJ = _WIN_K32.WaitForSingleObject
    _WIN_WAIT_OBJ.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    _WIN_WAIT_OBJ.restype = ctypes.c_uint32

    _WIN_CLOSE_HANDLE = _WIN_K32.CloseHandle
    _WIN_CLOSE_HANDLE.argtypes = [ctypes.c_void_p]
    _WIN_CLOSE_HANDLE.restype = ctypes.c_int

    _WIN_GET_PROC_MEM = getattr(_WIN_K32, "K32GetProcessMemoryInfo", None)
    if _WIN_GET_PROC_MEM is None:
        _WIN_PSAPI = ctypes.WinDLL("psapi", use_last_error=True)
        _WIN_GET_PROC_MEM = _WIN_PSAPI.GetProcessMemoryInfo
    _WIN_GET_PROC_MEM.argtypes = [ctypes.c_void_p, ctypes.POINTER(_WinPMCEx), ctypes.c_uint32]
    _WIN_GET_PROC_MEM.restype = ctypes.c_int


def _stat_backend_file(backend_path: str) -> Optional[Tuple[int, int]]:
    try:
        st = os.stat(backend_path)
        return (int(st.st_mtime_ns), int(st.st_size))
    except OSError:
        return None


def _get_backend() -> Any:
    """Lazily import or safely AST-preflight hot-reload `laya_triage` on `(mtime_ns, size)` change."""
    global _BACKEND_STAT
    with _SERVER_LOCK:
        target_dir = os.path.abspath(_SCRIPTS_DIR)
        backend_path = os.path.join(target_dir, "laya_triage.py")
        cur_stat = _stat_backend_file(backend_path)
        existing = sys.modules.get("laya_triage")

        if existing is not None:
            ex_file = os.path.abspath(getattr(existing, "__file__", "") or "")
            same_dir = bool(ex_file) and (
                os.path.normcase(os.path.dirname(ex_file)) == os.path.normcase(target_dir)
            )
            if same_dir and (_BACKEND_STAT is None or cur_stat is None or cur_stat == _BACKEND_STAT):
                if _BACKEND_STAT is None and cur_stat is not None:
                    _BACKEND_STAT = cur_stat
                return existing
            if cur_stat is None:
                return existing

            try:
                with open(backend_path, "r", encoding="utf-8") as fh:
                    src = fh.read()
                ast.parse(src, filename=backend_path)
            except (OSError, SyntaxError, ValueError) as exc:
                sys.stderr.write(f"[xlaya-mcp] reload skipped (AST/read check failed): {exc}\n")
                sys.stderr.flush()
                return existing

            _cancel_idle_timer()
            unload_fn = getattr(existing, "unload_models", None)
            if callable(unload_fn):
                try:
                    with contextlib.redirect_stdout(sys.stderr):
                        unload_fn()
                except Exception as exc:
                    sys.stderr.write(f"[xlaya-mcp] pre-reload unload warning: {exc}\n")
                    sys.stderr.flush()

            importlib.invalidate_caches()
            if same_dir:
                mod = importlib.reload(existing)
            else:
                if not sys.path or os.path.normcase(os.path.abspath(sys.path[0])) != os.path.normcase(target_dir):
                    sys.path.insert(0, target_dir)
                sys.modules.pop("laya_triage", None)
                import laya_triage as mod  # type: ignore

            _BACKEND_STAT = cur_stat
            return mod

        if os.path.isfile(backend_path) and (
            not sys.path or os.path.normcase(os.path.abspath(sys.path[0])) != os.path.normcase(target_dir)
        ):
            sys.path.insert(0, target_dir)
        import laya_triage  # type: ignore

        _BACKEND_STAT = cur_stat
        return laya_triage


def _get_idle_ttl_sec() -> int:
    """Return idle VRAM auto-unload TTL in seconds (`0` disables auto-unload)."""
    raw = os.environ.get("LAYA_IDLE_TTL_SEC", str(_DEFAULT_IDLE_TTL_SEC)).strip()
    try:
        parsed = int(float(raw))
    except ValueError:
        return _DEFAULT_IDLE_TTL_SEC
    return max(0, parsed)


def _get_env_int_mb(env_name: str, default_mb: int) -> int:
    raw = os.environ.get(env_name, str(default_mb)).strip()
    try:
        parsed = int(float(raw))
    except ValueError:
        return default_mb
    return max(0, parsed)


def _get_idle_recycle_commit_mb() -> int:
    """Return post-unload private commit threshold in MiB that triggers a clean worker recycle (`0` disables)."""
    return _get_env_int_mb("LAYA_IDLE_RECYCLE_COMMIT_MB", _DEFAULT_IDLE_RECYCLE_COMMIT_MB)


def _get_max_commit_mb() -> int:
    """Return hard active private commit ceiling in MiB checked between requests (`0` disables)."""
    return _get_env_int_mb("LAYA_MAX_COMMIT_MB", _DEFAULT_MAX_COMMIT_MB)


def _is_supervised() -> bool:
    """Return True when launched under the auto-recycling `mcp_config.json` supervisor."""
    return (
        os.environ.get("XSIEVE_SUPERVISED", "").strip() == "1"
        or os.environ.get("XLAYA_SUPERVISED", "").strip() == "1"
    )


def _get_process_commit_mb() -> Optional[float]:
    """Return current process private commit (Windows) or RSS (POSIX) in MiB without importing torch."""
    mod = sys.modules.get("laya_triage")
    if mod is not None and callable(getattr(mod, "get_process_commit_mb", None)):
        try:
            return mod.get_process_commit_mb()
        except Exception:  # nosec B110
            pass

    if os.name == "nt":
        try:
            pmc = _WinPMCEx()
            pmc.cb = ctypes.sizeof(_WinPMCEx)
            if _WIN_GET_PROC_MEM(_WIN_GET_CURR_PROC(), ctypes.byref(pmc), pmc.cb):
                return round(float(pmc.PrivateUsage) / (1024.0 * 1024.0), 1)
        except Exception:  # nosec B110
            return None
        return None

    try:
        with open("/proc/self/status", "r", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if line.startswith("VmRSS:"):
                    return round(int(line.split()[1]) / 1024.0, 1)
    except OSError:
        pass
    try:
        import resource  # type: ignore

        rss = float(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        return round(rss / (1024.0 * 1024.0), 1) if sys.platform == "darwin" else round(rss / 1024.0, 1)
    except Exception:  # nosec B110
        return None


def _maybe_recycle_process(reason: str, threshold_mb: int) -> bool:
    """Exit with `_RECYCLE_EXIT_CODE` (75) when supervised and private commit exceeds `threshold_mb`."""
    if threshold_mb <= 0:
        return False
    commit_mb = _get_process_commit_mb()
    if commit_mb is None or commit_mb < float(threshold_mb):
        return False
    if _is_supervised():
        sys.stderr.write(
            f"[xlaya-mcp] commit guard ({reason}): {commit_mb:.1f} MiB >= {threshold_mb} MiB; "
            f"recycling worker (exit {_RECYCLE_EXIT_CODE})\n"
        )
        sys.stderr.flush()
        os._exit(_RECYCLE_EXIT_CODE)
    sys.stderr.write(
        f"[xlaya-mcp] commit guard ({reason}): {commit_mb:.1f} MiB >= {threshold_mb} MiB "
        "(unsupervised; skipping self-recycle)\n"
    )
    sys.stderr.flush()
    return True


def _stop_parent_watchdog(timeout: float = 1.5) -> None:
    """Signal and join any active parent-PID watchdog thread so handles and threads never leak."""
    global _WATCHDOG_STOP_EVENT, _WATCHDOG_THREAD
    with _SERVER_LOCK:
        stop_ev = _WATCHDOG_STOP_EVENT
        thread = _WATCHDOG_THREAD
        _WATCHDOG_STOP_EVENT = None
        _WATCHDOG_THREAD = None
    if stop_ev is not None:
        stop_ev.set()
    if thread is not None and thread.is_alive() and thread is not threading.current_thread():
        thread.join(timeout=timeout)


def _start_parent_watchdog(
    ppid: Optional[int] = None,
    *,
    poll_interval_sec: float = 2.0,
) -> Optional[threading.Thread]:
    """Monitor parent PID in a stoppable daemon thread and terminate immediately if orphaned."""
    global _WATCHDOG_STOP_EVENT, _WATCHDOG_THREAD
    if (
        os.environ.get("XSIEVE_DISABLE_PARENT_WATCHDOG", "").strip() == "1"
        or os.environ.get("XLAYA_DISABLE_PARENT_WATCHDOG", "").strip() == "1"
    ):
        return None
    target_ppid = os.getppid() if ppid is None else int(ppid)
    if target_ppid <= 1:
        return None
    _stop_parent_watchdog()
    stop_event = threading.Event()

    def _watch() -> None:
        if os.name == "nt":
            try:
                synchronize = 0x00100000
                wait_timeout_ms = max(50, min(500, int(poll_interval_sec * 1000)))
                ctypes.set_last_error(0)
                handle = _WIN_OPEN_PROC(synchronize, 0, target_ppid)
                if not handle:
                    err = int(ctypes.get_last_error())
                    if err == 87 and not stop_event.is_set():  # ERROR_INVALID_PARAMETER -> parent already gone
                        sys.stderr.write(
                            f"[xlaya-mcp] parent PID {target_ppid} already exited; terminating orphan\n"
                        )
                        sys.stderr.flush()
                        os._exit(0)
                    return
                try:
                    while not stop_event.is_set():
                        wait_res = int(_WIN_WAIT_OBJ(handle, wait_timeout_ms))
                        if wait_res == 0:  # WAIT_OBJECT_0
                            if not stop_event.is_set():
                                sys.stderr.write(
                                    f"[xlaya-mcp] parent PID {target_ppid} exited; terminating to prevent orphan\n"
                                )
                                sys.stderr.flush()
                                os._exit(0)
                            return
                        if wait_res != 258:  # WAIT_TIMEOUT
                            return
                finally:
                    _WIN_CLOSE_HANDLE(handle)
            except Exception:  # nosec B110
                return
        else:
            interval = max(0.05, float(poll_interval_sec))
            while not stop_event.wait(interval):
                if os.getppid() != target_ppid:
                    sys.stderr.write(
                        f"[xlaya-mcp] parent PID {target_ppid} exited; terminating to prevent orphan\n"
                    )
                    sys.stderr.flush()
                    os._exit(0)

    thread = threading.Thread(target=_watch, name="xlaya-parent-watchdog", daemon=True)
    with _SERVER_LOCK:
        _WATCHDOG_STOP_EVENT = stop_event
        _WATCHDOG_THREAD = thread
    thread.start()
    return thread


def _cancel_idle_timer() -> None:
    """Cancel any pending idle VRAM auto-unload timer under `_SERVER_LOCK`."""
    global _IDLE_TIMER, _IDLE_GENERATION
    with _SERVER_LOCK:
        _IDLE_GENERATION += 1
        if _IDLE_TIMER is not None:
            _IDLE_TIMER.cancel()
            _IDLE_TIMER = None


def _backend_has_loaded_models(backend: Any = None) -> bool:
    """R-09: Return True only when the backend holds warm models in `_MODEL_CACHE`."""
    mod = backend if backend is not None else sys.modules.get("laya_triage")
    if mod is None:
        return False
    cache = getattr(mod, "_MODEL_CACHE", None)
    return bool(cache)


def _on_idle_timeout(expected_gen: Optional[int] = None) -> None:
    """Daemon timer callback: unload warm Laya/VegaML models after idle TTL expires
    (lock order: _IO_LOCK -> _SERVER_LOCK)."""
    global _IDLE_TIMER
    with _IO_LOCK, _SERVER_LOCK:
        if expected_gen is not None and expected_gen != _IDLE_GENERATION:
            return
        _IDLE_TIMER = None
        backend = sys.modules.get("laya_triage")
        if backend is None or not hasattr(backend, "unload_models"):
            return
        if not _backend_has_loaded_models(backend):
            return
        try:
            with contextlib.redirect_stdout(sys.stderr):
                backend.unload_models()
        except Exception as exc:
            sys.stderr.write(f"[xlaya-mcp] idle auto-unload warning: {exc}\n")
            sys.stderr.flush()
        _maybe_recycle_process("idle-post-unload", _get_idle_recycle_commit_mb())


def _reset_idle_timer() -> None:
    """R-09: Arm or replace the idle VRAM auto-unload timer ONLY when `_MODEL_CACHE` is non-empty."""
    global _IDLE_TIMER, _IDLE_GENERATION
    with _SERVER_LOCK:
        _IDLE_GENERATION += 1
        if _IDLE_TIMER is not None:
            _IDLE_TIMER.cancel()
            _IDLE_TIMER = None
        if not _backend_has_loaded_models():
            return
        ttl_sec = _get_idle_ttl_sec()
        if ttl_sec > 0:
            gen_token = _IDLE_GENERATION
            timer = threading.Timer(float(ttl_sec), _on_idle_timeout, args=(gen_token,))
            timer.daemon = True
            timer.name = "xlaya-idle-unload-watchdog"
            _IDLE_TIMER = timer
            timer.start()


def _arg_str(args: Dict[str, Any], key: str, default: str = "") -> str:
    val = args.get(key)
    return default if val is None else str(val)


def _arg_int(args: Dict[str, Any], key: str, default: int = 0) -> int:
    val = args.get(key)
    return default if val is None else int(val)


def _arg_float(args: Dict[str, Any], key: str, default: float = 0.0) -> float:
    val = args.get(key)
    return default if val is None else float(val)


def _arg_bool(args: Dict[str, Any], key: str, default: bool = False) -> bool:
    val = args.get(key)
    if val is None:
        return default
    if isinstance(val, str):
        return val.strip().lower() in ("1", "true", "yes", "on")
    return bool(val)


def _normalize_dict_payload(res: Any) -> Dict[str, Any]:
    if isinstance(res, dict):
        return dict(res)
    return {"ok": True, "result": res}


MCP_TOOLS: List[Dict[str, Any]] = [
    {
        "name": "xlaya_status",
        "description": (
            "Inspect XLaya System 1 runtime health, adaptive hardware profile (`auto`, `nano`, `edge`, "
            "`workstation`, `max`), warm-loaded models (`en`, `multi`, `typed`, `ensemble`, `vegaml`), "
            "CUDA/VRAM availability, MCP server version, and idle auto-unload TTL."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "profile": {
                    "type": "string",
                    "enum": ["auto", "nano", "edge", "workstation", "max"],
                    "default": "auto",
                    "description": (
                        "Optional adaptive hardware profile check "
                        "(`auto`, `nano`, `edge`, `workstation`, `max`)."
                    ),
                },
                "agent_tier": {
                    "type": "string",
                    "enum": ["auto", "e4b-sniper", "31b-deep"],
                    "default": "auto",
                    "description": "Optional target agent tier (`auto`, `e4b-sniper`, `31b-deep`).",
                },
                "probe_hardware": {
                    "type": "boolean",
                    "default": False,
                    "description": (
                        "Optional live CUDA/VRAM hardware probe (`False` by default so status avoids "
                        "eagerly importing `torch` when no models are loaded)."
                    ),
                },
            },
        },
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
    {
        "name": "xlaya_triage",
        "description": (
            "Run high-throughput System 1 document/code-graph triage (`shortlist`, `contradiction`, "
            "`rubric`, `classify`) across files or directories with adaptive `--profile` (`nano`..`max`), "
            "`--agent-tier` (`e4b-sniper`/`31b-deep`), `--sieve-weights`, `--thorough` 4-facet scan, "
            "multi-view debiasing (`views=1..3`), trained `policy_path`, and VegaML escalation."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "paths": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "File or directory paths to scan and triage.",
                },
                "mode": {
                    "type": "string",
                    "enum": ["shortlist", "contradiction", "rubric", "classify"],
                    "default": "rubric",
                    "description": "Triage mode (`shortlist`, `contradiction`, `rubric`, `classify`).",
                },
                "query": {
                    "type": "string",
                    "default": "",
                    "description": "Target query or rubric prompt (`shortlist` / `rubric` modes).",
                },
                "ssot": {
                    "type": "string",
                    "default": "",
                    "description": "Canonical Single Source of Truth claim (`contradiction` mode).",
                },
                "true_desc": {
                    "type": "string",
                    "default": "",
                    "description": "Positive criterion description (`rubric` `noul` evaluation).",
                },
                "false_desc": {
                    "type": "string",
                    "default": "",
                    "description": "Negative criterion description (`rubric` `noul` evaluation).",
                },
                "labels_spec": {
                    "type": "string",
                    "default": "",
                    "description": "Label specification (`label:desc|label2:desc2`) for `classify` mode.",
                },
                "noul_labels": {
                    "type": "string",
                    "default": "",
                    "description": "Optional custom `noul` label pair (`false_label,true_label`).",
                },
                "lang": {
                    "type": "string",
                    "enum": ["auto", "en", "multi", "typed", "ensemble"],
                    "default": "auto",
                    "description": "Laya model/ensemble selector (`auto`, `en`, `multi`, `typed`, `ensemble`).",
                },
                "device": {
                    "type": "string",
                    "enum": ["auto", "cuda", "mps", "cpu"],
                    "default": "auto",
                    "description": "Compute device (`auto`, `cuda`, `mps`, `cpu`).",
                },
                "profile": {
                    "type": "string",
                    "enum": ["auto", "nano", "edge", "workstation", "max"],
                    "default": "auto",
                    "description": "Adaptive hardware envelope (`auto`, `nano`, `edge`, `workstation`, `max`).",
                },
                "agent_tier": {
                    "type": "string",
                    "enum": ["auto", "e4b-sniper", "31b-deep"],
                    "default": "auto",
                    "description": "Target SWE agent context budget tier (`auto`, `e4b-sniper`, `31b-deep`).",
                },
                "sieve_weights": {
                    "type": "string",
                    "default": "",
                    "description": (
                        "Optional JSON file path to evolved code-graph sieve genomes (`sieve_genomes.json`)."
                    ),
                },
                "sieve_mode": {
                    "type": "string",
                    "enum": ["legacy", "a1_mc", "cascade"],
                    "default": "legacy",
                    "description": "Code-graph sieve scoring mode (`legacy`, `a1_mc`, `cascade`).",
                },
                "mc_beta": {
                    "type": "number",
                    "default": 0.25,
                    "description": "Multi-chunk file aggregation weight beta (`0.25` default).",
                },
                "file_cap": {
                    "type": "integer",
                    "default": 1,
                    "description": "Max chunks per file in `a1_mc`/`cascade` mode (`1` default).",
                },
                "cascade_threshold": {
                    "type": "number",
                    "description": "Optional entropy escalation threshold in `cascade` mode.",
                },
                "max_chars": {
                    "type": "integer",
                    "default": 1600,
                    "description": "Maximum characters per split section chunk.",
                },
                "whole_file": {
                    "type": "boolean",
                    "default": False,
                    "description": "Evaluate each file as a single unit instead of splitting headings.",
                },
                "max_chunks": {
                    "type": "integer",
                    "default": 2048,
                    "description": "Upper cap on total candidate chunks evaluated.",
                },
                "top_k": {
                    "type": "integer",
                    "description": (
                        "Maximum top-ranked results to return (defaults to 10, 20 when thorough=True "
                        "on non-classify modes, or 0/all in classify; pass 0 explicitly for all chunks)."
                    ),
                },
                "threshold": {
                    "type": "number",
                    "default": 0.55,
                    "description": "Minimum confidence/score threshold in `[0.0, 1.0]`.",
                },
                "batch_size": {
                    "type": "integer",
                    "default": 32,
                    "description": "Inference batch size.",
                },
                "pattern": {
                    "type": "string",
                    "default": _DEFAULT_PATTERN,
                    "description": (
                        "Comma-separated glob patterns or preset alias (`web`, `code`, `default`) "
                        "when scanning directories."
                    ),
                },
                "lexical_prefilter": {
                    "type": "integer",
                    "default": 0,
                    "description": "Optional lexical prefilter cap before neural scoring (`0` disables).",
                },
                "vega": {
                    "type": "boolean",
                    "default": False,
                    "description": "Enable System 1.5 VegaML escalation on top candidates.",
                },
                "vega_model": {
                    "type": "string",
                    "enum": ["auto", "0.8b", "4b", "gemma-1b", "27b", "none"],
                    "default": "auto",
                    "description": "VegaML model tier (`auto`, `0.8b`, `4b`, `gemma-1b`, `27b`, `none`).",
                },
                "vega_top_k": {
                    "type": "integer",
                    "default": 10,
                    "description": "Number of top Laya candidates to re-score with VegaML.",
                },
                "views": {
                    "type": "integer",
                    "enum": [1, 2, 3],
                    "default": 1,
                    "description": (
                        "Multi-view debiasing passes (`1` = standard, `2` = option-order reversal, "
                        "`3` = reversal + prose template paraphrase; returns `view_agreement`)."
                    ),
                },
                "thorough": {
                    "type": "boolean",
                    "default": False,
                    "description": (
                        "Enable thorough scan: raises `max_chunks` to 4096, disables `lexical_prefilter`, "
                        "runs 4-facet decomposed rubric scoring (`mode='rubric'`) + `file_summaries`, and "
                        "caps default `top_k=20` on non-`classify` modes (pass `top_k=0` for all chunks; "
                        "pass `lang='ensemble'` / `vega=True` / `views=3` explicitly when escalation is desired)."
                    ),
                },
                "rubric_preset": {
                    "type": "string",
                    "enum": ["default", "architecture", "code_audit", "doc_sync", "research"],
                    "default": "default",
                    "description": (
                        "Domain-calibrated 4-facet rubric preset (`default`, `architecture`, "
                        "`code_audit`, `doc_sync`, `research`)."
                    ),
                },
                "policy_path": {
                    "type": "string",
                    "default": "",
                    "description": (
                        "Optional directory path to a trained `VegaAgent` TTT/conformal policy "
                        "(`heads.npz`, `calibration.json`, `manifest.json`, `questions.json`)."
                    ),
                },
                "graph_path": {
                    "type": "string",
                    "default": "",
                    "description": "Optional NetworkX `node_link_data` call-graph JSON path for `shortlist`.",
                },
                "embeddings_path": {
                    "type": "string",
                    "default": "",
                    "description": "Optional symbol-keyed `.npz` embeddings sidecar path for `shortlist`.",
                },
            },
            "required": ["paths"],
        },
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": True,
        },
    },
    {
        "name": "xlaya_predict",
        "description": (
            "Execute raw typed System 1 decisions (`choice`, `score`, `noul`) over a single `state`, "
            "batch `states`, local multimodal input (`image`, `audio`, `video`), OR zero-torch conformal "
            "tool-call routing (`tools` + `query` -> `triage_tool_call`) using warm Laya/VegaML."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "questions": {
                    "type": "object",
                    "description": (
                        "Mapping of `question_id -> {type: 'choice'|'score'|'noul', "
                        "instructions: str, criteria: dict|list}`."
                    ),
                },
                "state": {
                    "description": "Single state payload (string, object, or array) to evaluate.",
                },
                "states": {
                    "type": "array",
                    "items": {},
                    "description": "Batch list of state payloads to evaluate.",
                },
                "model": {
                    "type": "string",
                    "enum": ["auto", "en", "multi", "typed", "ensemble"],
                    "default": "auto",
                    "description": "Laya model/ensemble selector (`auto`, `en`, `multi`, `typed`, `ensemble`).",
                },
                "device": {
                    "type": "string",
                    "enum": ["auto", "cuda", "mps", "cpu"],
                    "default": "auto",
                    "description": "Compute device (`auto`, `cuda`, `mps`, `cpu`).",
                },
                "batch_size": {
                    "type": "integer",
                    "default": 32,
                    "description": "Inference batch size.",
                },
                "group_size": {
                    "type": "integer",
                    "default": 16,
                    "description": "Question group size per forward pass.",
                },
                "vega": {
                    "type": "boolean",
                    "default": False,
                    "description": "Route or escalate evaluation through VegaML.",
                },
                "vega_model": {
                    "type": "string",
                    "enum": ["auto", "0.8b", "4b", "gemma-1b", "27b", "none"],
                    "default": "auto",
                    "description": "VegaML model tier (`auto`, `0.8b`, `4b`, `gemma-1b`, `27b`, `none`).",
                },
                "views": {
                    "type": "integer",
                    "enum": [1, 2, 3],
                    "default": 1,
                    "description": "Multi-view debiasing passes (`1`, `2`, or `3`; returns `view_agreement`).",
                },
                "profile": {
                    "type": "string",
                    "enum": ["auto", "nano", "edge", "workstation", "max"],
                    "default": "auto",
                    "description": (
                        "Hardware execution profile (`auto`, `nano` zero-torch pure-Python sieve, "
                        "`edge` single CPU encoder, `workstation` 16 GB GPU, `max` 40 GB+ / L4x4)."
                    ),
                },
                "agent_tier": {
                    "type": "string",
                    "enum": ["auto", "e4b-sniper", "31b-deep"],
                    "default": "auto",
                    "description": "Target agent tier (`auto`, `e4b-sniper`, `31b-deep`).",
                },
                "tools": {
                    "type": "array",
                    "items": {},
                    "description": (
                        "Optional tool schema objects (`{name, description, parameters}`) for zero-torch "
                        "conformal tool routing (`triage_tool_call`); mutually exclusive with `questions`."
                    ),
                },
                "query": {
                    "type": "string",
                    "default": "",
                    "description": "User prompt for conformal tool-call routing when `tools` is supplied.",
                },
                "sieve_weights": {
                    "type": "string",
                    "default": "",
                    "description": "Optional path to evolved `sieve_genomes.json` policy bundle.",
                },
                "policy_path": {
                    "type": "string",
                    "default": "",
                    "description": "Optional directory path to a trained `VegaAgent` TTT/conformal policy.",
                },
                "image": {
                    "type": "string",
                    "description": "Optional local image file path for multimodal `VegaVision` decision evaluation.",
                },
                "audio": {
                    "type": "string",
                    "description": "Optional local audio file path for local ASR + decision evaluation.",
                },
                "video": {
                    "type": "string",
                    "description": "Optional local video file path for local speech/contact-sheet decision evaluation.",
                },
            },
            "required": [],
        },
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": True,
        },
    },
    {
        "name": "xlaya_fit",
        "description": (
            "Fit and persist a calibrated `VegaAgent` TTTHead + split-conformal policy "
            "(`heads.npz`, `calibration.json`, `manifest.json`, `questions.json`) with OOD `outbound` centroid guard."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "rows": {
                    "description": (
                        "Labeled training rows (`[{'state': ..., 'gold': {...}}]` array or string path "
                        "to a `.csv` / `.jsonl` file)."
                    ),
                },
                "questions": {
                    "type": "object",
                    "description": (
                        "Mapping of `question_id -> {type: 'choice'|'score'|'noul', "
                        "instructions: str, criteria: dict|list}`."
                    ),
                },
                "policy_path": {
                    "type": "string",
                    "description": (
                        "Directory path where `heads.npz`, `calibration.json`, `manifest.json`, "
                        "and `questions.json` will be saved."
                    ),
                },
                "vega_model": {
                    "type": "string",
                    "enum": ["auto", "0.8b", "4b", "gemma-1b", "27b"],
                    "default": "0.8b",
                    "description": "VegaML model tier (`auto`, `0.8b`, `4b`, `gemma-1b`, `27b`).",
                },
                "device": {
                    "type": "string",
                    "enum": ["auto", "cuda", "mps", "cpu"],
                    "default": "auto",
                    "description": "Compute device (`auto`, `cuda`, `mps`, `cpu`).",
                },
                "folds": {
                    "type": "integer",
                    "default": 5,
                    "description": "Number of out-of-fold splits for split-conformal calibration.",
                },
                "calibrate": {
                    "type": "boolean",
                    "default": True,
                    "description": "Run split-conformal threshold and temperature calibration.",
                },
                "target_precision": {
                    "type": "number",
                    "default": 0.95,
                    "description": "Target precision in `(0.0, 1.0)` for conformal auto-routing calibration.",
                },
            },
            "required": ["rows", "questions", "policy_path"],
        },
        "annotations": {
            "readOnlyHint": False,
            "destructiveHint": True,
            "idempotentHint": True,
            "openWorldHint": True,
        },
    },
    {
        "name": "xlaya_preload",
        "description": (
            "Pre-warm Laya (`en`, `multi`, `typed`, `ensemble`) and/or VegaML models in RAM/VRAM "
            "so subsequent MCP calls skip cold-start checkpoint loading."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "models": {
                    "type": "array",
                    "items": {"type": "string", "enum": ["en", "multi", "typed", "ensemble"]},
                    "default": ["en"],
                    "description": (
                        "Laya models to preload (`['en']`, `['multi']`, `['typed']`, `['ensemble']`, "
                        "or any combination)."
                    ),
                },
                "vega": {
                    "type": "boolean",
                    "default": False,
                    "description": "Also preload the VegaML escalation model.",
                },
                "vega_model": {
                    "type": "string",
                    "enum": ["auto", "0.8b", "4b", "gemma-1b", "27b"],
                    "default": "auto",
                    "description": "VegaML model tier (`auto`, `0.8b`, `4b`, `gemma-1b`, `27b`).",
                },
                "device": {
                    "type": "string",
                    "enum": ["auto", "cuda", "mps", "cpu"],
                    "default": "auto",
                    "description": "Compute device (`auto`, `cuda`, `mps`, `cpu`).",
                },
            },
        },
        "annotations": {
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": True,
        },
    },
    {
        "name": "xlaya_unload",
        "description": (
            "Cancel any pending idle watchdog timer and unload warm Laya/VegaML models from "
            "CPU RAM and CUDA VRAM."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
        "annotations": {
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
]


_XSIEVE_TO_XLAYA_TOOL_ALIASES: Dict[str, str] = {
    "xsieve_status": "xlaya_status",
    "xsieve_triage": "xlaya_triage",
    "xsieve_predict": "xlaya_predict",
    "xsieve_fit": "xlaya_fit",
    "xsieve_preload": "xlaya_preload",
    "xsieve_unload": "xlaya_unload",
}


def build_xsieve_tools() -> List[Dict[str, Any]]:
    """Return a deep copy of `MCP_TOOLS` with canonical `xsieve_*` tool names."""
    out: List[Dict[str, Any]] = []
    for tool in MCP_TOOLS:
        cloned = copy.deepcopy(tool)
        tname = str(cloned.get("name", ""))
        if tname.startswith("xlaya_"):
            cloned["name"] = "xsieve_" + tname[len("xlaya_"):]
        out.append(cloned)
    return out


def _resolve_canonical_identity(canonical: str) -> Tuple[str, List[Dict[str, Any]], str]:
    """Return `(server_name, tools_list, tool_prefix)` for `'xlaya'` or `'xsieve'`."""
    if canonical == "xsieve":
        return ("xsieve-mcp", build_xsieve_tools(), "xsieve")
    return ("xlaya-mcp", MCP_TOOLS, "xlaya")


def dispatch_mcp_tool(name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
    """
    Dispatch an MCP tool call by name under `_SERVER_LOCK` and `redirect_stdout(sys.stderr)`
    so backend model logs/bars never leak onto the JSON-RPC `stdio` pipe.
    Accepts both canonical `xlaya_*` and `xsieve_*` v3.0 tool names transparently.
    """
    name = _XSIEVE_TO_XLAYA_TOOL_ALIASES.get(name, name)
    args = arguments or {}
    with _SERVER_LOCK, contextlib.redirect_stdout(sys.stderr):
        backend = _get_backend()

        if name == "xlaya_status":
            payload = _normalize_dict_payload(
                backend.get_status(
                    profile=_arg_str(args, "profile", "auto"),
                    agent_tier=_arg_str(args, "agent_tier", "auto"),
                    probe_hardware=_arg_bool(args, "probe_hardware", False),
                )
            )
            payload["mcp_version"] = __version__
            payload["idle_ttl_sec"] = _get_idle_ttl_sec()
            payload["process_commit_mb"] = _get_process_commit_mb()
            payload["idle_recycle_commit_mb"] = _get_idle_recycle_commit_mb()
            payload["max_commit_mb"] = _get_max_commit_mb()
            payload["supervised"] = _is_supervised()
            return payload

        if name == "xlaya_triage":
            raw_paths = args.get("paths")
            if isinstance(raw_paths, str):
                paths_list = [raw_paths] if raw_paths.strip() else []
            elif isinstance(raw_paths, (list, tuple)):
                paths_list = [str(p) for p in raw_paths if str(p).strip()]
            else:
                paths_list = []
            if not paths_list:
                raise ValueError("Parameter 'paths' requires at least one file or directory path.")

            default_pattern = getattr(backend, "DEFAULT_PATTERN", _DEFAULT_PATTERN)
            _cancel_idle_timer()
            try:
                res = backend.run_triage(
                    paths=paths_list,
                    mode=_arg_str(args, "mode", "rubric"),
                    query=_arg_str(args, "query", ""),
                    ssot=_arg_str(args, "ssot", ""),
                    true_desc=_arg_str(args, "true_desc", ""),
                    false_desc=_arg_str(args, "false_desc", ""),
                    labels_spec=_arg_str(args, "labels_spec", ""),
                    noul_labels=_arg_str(args, "noul_labels", ""),
                    lang=_arg_str(args, "lang", "auto"),
                    device=_arg_str(args, "device", "auto"),
                    max_chars=_arg_int(args, "max_chars", 1600),
                    whole_file=_arg_bool(args, "whole_file", False),
                    max_chunks=_arg_int(args, "max_chunks", 2048),
                    top_k=None if args.get("top_k") is None else _arg_int(args, "top_k", 10),
                    threshold=_arg_float(args, "threshold", 0.55),
                    batch_size=_arg_int(args, "batch_size", 32),
                    pattern=_arg_str(args, "pattern", default_pattern),
                    lexical_prefilter=_arg_int(args, "lexical_prefilter", 0),
                    vega=_arg_bool(args, "vega", False),
                    vega_model=_arg_str(args, "vega_model", "auto"),
                    vega_top_k=_arg_int(args, "vega_top_k", 10),
                    views=_arg_int(args, "views", 1),
                    thorough=_arg_bool(args, "thorough", False),
                    rubric_preset=_arg_str(args, "rubric_preset", "default"),
                    policy_path=_arg_str(args, "policy_path", ""),
                    graph_path=_arg_str(args, "graph_path", "") or None,
                    embeddings_path=_arg_str(args, "embeddings_path", "") or None,
                    profile=_arg_str(args, "profile", "auto"),
                    agent_tier=_arg_str(args, "agent_tier", "auto"),
                    sieve_weights=_arg_str(args, "sieve_weights", ""),
                    sieve_mode=_arg_str(args, "sieve_mode", "legacy"),
                    mc_beta=_arg_float(args, "mc_beta", 0.25),
                    file_cap=_arg_int(args, "file_cap", 1),
                    cascade_threshold=(
                        None if args.get("cascade_threshold") is None else _arg_float(args, "cascade_threshold", 0.964)
                    ),
                )
                return _normalize_dict_payload(res)
            finally:
                _reset_idle_timer()

        if name == "xlaya_predict":
            raw_tools = args.get("tools")
            if raw_tools is not None:
                if args.get("questions") is not None:
                    raise ValueError("Parameters 'tools' and 'questions' are mutually exclusive; supply only one.")
                if not isinstance(raw_tools, list) or not raw_tools:
                    raise ValueError("Parameter 'tools' must be a non-empty array when provided.")
                q_text = _arg_str(args, "query", "")
                if not q_text.strip() and isinstance(args.get("state"), str):
                    q_text = str(args.get("state"))
                if not q_text.strip():
                    raise ValueError("Tool-gate routing requires non-empty 'query' (or string 'state') with 'tools'.")
                _cancel_idle_timer()
                try:
                    res = backend.triage_tool_call(
                        query=q_text,
                        tools=raw_tools,
                        sieve_weights=_arg_str(args, "sieve_weights", "") or None,
                    )
                    return _normalize_dict_payload(res)
                finally:
                    _reset_idle_timer()

            raw_questions = args.get("questions")
            if not isinstance(raw_questions, dict) or not raw_questions:
                raise ValueError("Parameter 'questions' must be a non-empty object (or provide 'tools' + 'query').")
            raw_states = args.get("states")
            if raw_states is not None and not isinstance(raw_states, list):
                raise ValueError("Parameter 'states' must be an array when provided.")
            image_arg = _arg_str(args, "image", "").strip() or None
            audio_arg = _arg_str(args, "audio", "").strip() or None
            video_arg = _arg_str(args, "video", "").strip() or None

            _cancel_idle_timer()
            try:
                res = backend.predict_direct(
                    questions=raw_questions,
                    state=args.get("state"),
                    states=raw_states,
                    model=_arg_str(args, "model", "auto"),
                    device=_arg_str(args, "device", "auto"),
                    batch_size=_arg_int(args, "batch_size", 32),
                    group_size=_arg_int(args, "group_size", 16),
                    vega=_arg_bool(args, "vega", False),
                    vega_model=_arg_str(args, "vega_model", "auto"),
                    views=_arg_int(args, "views", 1),
                    policy_path=_arg_str(args, "policy_path", ""),
                    image=image_arg,
                    audio=audio_arg,
                    video=video_arg,
                    profile=_arg_str(args, "profile", "auto"),
                    agent_tier=_arg_str(args, "agent_tier", "auto"),
                )
                return _normalize_dict_payload(res)
            finally:
                _reset_idle_timer()

        if name == "xlaya_fit":
            raw_rows = args.get("rows")
            if raw_rows is None or (isinstance(raw_rows, (str, list)) and len(raw_rows) == 0):
                raise ValueError("Parameter 'rows' must be a non-empty array of row objects or a file path.")
            raw_questions = args.get("questions")
            if not isinstance(raw_questions, dict) or not raw_questions:
                raise ValueError("Parameter 'questions' must be a non-empty object.")
            policy_path = _arg_str(args, "policy_path", "").strip()
            if not policy_path:
                raise ValueError("Parameter 'policy_path' must be a non-empty directory path.")

            _cancel_idle_timer()
            try:
                res = backend.fit_policy(
                    rows=raw_rows,
                    questions=raw_questions,
                    policy_path=policy_path,
                    vega_model=_arg_str(args, "vega_model", "0.8b"),
                    device=_arg_str(args, "device", "auto"),
                    folds=_arg_int(args, "folds", 5),
                    calibrate=_arg_bool(args, "calibrate", True),
                    target_precision=_arg_float(args, "target_precision", 0.95),
                )
                return _normalize_dict_payload(res)
            finally:
                _reset_idle_timer()

        if name == "xlaya_preload":
            raw_models = args.get("models")
            if raw_models is None:
                models_list: List[str] = ["en"]
            elif isinstance(raw_models, str):
                cleaned = raw_models.strip()
                if cleaned.lower() == "all":
                    models_list = ["en", "multi", "typed"]
                else:
                    models_list = [m.strip() for m in cleaned.split(",") if m.strip()]
            elif isinstance(raw_models, (list, tuple)):
                models_list = [str(m).strip() for m in raw_models if str(m).strip()]
            else:
                raise ValueError("Parameter 'models' must be an array of strings or a string.")

            _cancel_idle_timer()
            try:
                res = backend.preload_models(
                    models=models_list,
                    vega=_arg_bool(args, "vega", False),
                    vega_model=_arg_str(args, "vega_model", "auto"),
                    device=_arg_str(args, "device", "auto"),
                )
                return _normalize_dict_payload(res)
            finally:
                _reset_idle_timer()

        if name == "xlaya_unload":
            _cancel_idle_timer()
            res = backend.unload_models()
            return _normalize_dict_payload(res)

    raise ValueError(f"Unknown MCP tool: {name}")


def _negotiate_protocol_version(requested: Any) -> str:
    """Negotiate MCP protocol version (`2025-03-26` default; explicit `2024-11-05` fallback)."""
    if isinstance(requested, str):
        cleaned = requested.strip()
        if cleaned in SUPPORTED_PROTOCOL_VERSIONS:
            return cleaned
    return PROTOCOL_VERSION_LATEST


def handle_jsonrpc_request(
    req: Dict[str, Any],
    *,
    server_name: str = "xlaya-mcp",
    tools: Optional[List[Dict[str, Any]]] = None,
) -> Optional[Dict[str, Any]]:
    """Process a single JSON-RPC 2.0 request and return the response dictionary (or `None`)."""
    method = str(req.get("method", ""))
    req_id = req.get("id")
    raw_params = req.get("params")
    params = raw_params if isinstance(raw_params, dict) else {}
    active_tools = MCP_TOOLS if tools is None else tools

    if method == "notifications/initialized" or (method.startswith("notifications/") and req_id is None):
        return None

    if method == "initialize":
        negotiated_version = _negotiate_protocol_version(params.get("protocolVersion"))
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": negotiated_version,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": server_name, "version": __version__},
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {"tools": active_tools},
        }

    if method == "tools/call":
        tool_name = str(params.get("name", ""))
        tool_args = params.get("arguments") or {}
        if not isinstance(tool_args, dict):
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps({"ok": False, "error": "Tool arguments must be a JSON object."}),
                        }
                    ],
                    "isError": True,
                },
            }
        try:
            payload = dispatch_mcp_tool(tool_name, tool_args)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}],
                    "isError": not bool(payload.get("ok", True)),
                },
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False),
                        }
                    ],
                    "isError": True,
                },
            }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def run_self_check(
    *,
    server_name: str = "xlaya-mcp",
    tools: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Validate JSON-RPC `initialize` negotiation + `tools/list` schema & `annotations` without stdin."""
    active_tools = MCP_TOOLS if tools is None else tools
    prefix = "xsieve" if server_name == "xsieve-mcp" else "xlaya"
    init_cases = (
        ({}, PROTOCOL_VERSION_LATEST),
        ({"protocolVersion": "2025-03-26"}, "2025-03-26"),
        ({"protocolVersion": "2099-01-01"}, PROTOCOL_VERSION_LATEST),
        ({"protocolVersion": "2024-11-05"}, "2024-11-05"),
    )
    for idx, (init_params, expected_proto) in enumerate(init_cases, start=1):
        init_resp = handle_jsonrpc_request(
            {"jsonrpc": "2.0", "id": idx, "method": "initialize", "params": init_params},
            server_name=server_name,
            tools=active_tools,
        )
        got_proto = (init_resp or {}).get("result", {}).get("protocolVersion")
        if got_proto != expected_proto:
            raise RuntimeError(
                f"initialize protocolVersion check failed for {init_params!r}: "
                f"expected {expected_proto!r}, got {got_proto!r}"
            )
        server_info = (init_resp or {})["result"].get("serverInfo", {})
        if server_info.get("name") != server_name or server_info.get("version") != __version__:
            raise RuntimeError("initialize serverInfo check failed")

    notif_resp = handle_jsonrpc_request(
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        server_name=server_name,
        tools=active_tools,
    )
    if notif_resp is not None:
        raise RuntimeError("notifications/initialized must return None")

    ping_resp = handle_jsonrpc_request(
        {"jsonrpc": "2.0", "id": 10, "method": "ping"},
        server_name=server_name,
        tools=active_tools,
    )
    if not ping_resp or ping_resp.get("result") != {}:
        raise RuntimeError("ping check failed")

    list_resp = handle_jsonrpc_request(
        {"jsonrpc": "2.0", "id": 11, "method": "tools/list"},
        server_name=server_name,
        tools=active_tools,
    )
    listed_tools = (list_resp or {}).get("result", {}).get("tools", [])
    expected_names = [
        f"{prefix}_status",
        f"{prefix}_triage",
        f"{prefix}_predict",
        f"{prefix}_fit",
        f"{prefix}_preload",
        f"{prefix}_unload",
    ]
    actual_names = [t.get("name") for t in listed_tools]
    if actual_names != expected_names:
        raise RuntimeError(f"tools/list mismatch: expected {expected_names}, got {actual_names}")
    for tool in listed_tools:
        schema = tool.get("inputSchema", {})
        if schema.get("type") != "object" or not isinstance(schema.get("properties"), dict):
            raise RuntimeError(f"Invalid inputSchema for tool {tool.get('name')}")
        annotations = tool.get("annotations")
        if not isinstance(annotations, dict):
            raise RuntimeError(f"Missing annotations dict for tool {tool.get('name')}")
        for hint_key in _REQUIRED_ANNOTATION_KEYS:
            if hint_key not in annotations or type(annotations[hint_key]) is not bool:
                raise RuntimeError(
                    f"Invalid annotation '{hint_key}' for tool {tool.get('name')}: "
                    f"{annotations.get(hint_key)!r}"
                )

    unknown_resp = handle_jsonrpc_request({"jsonrpc": "2.0", "id": 12, "method": "unknown/method"})
    if not unknown_resp or unknown_resp.get("error", {}).get("code") != -32601:
        raise RuntimeError("unknown method -32601 check failed")

    st_res = dispatch_mcp_tool(f"{prefix}_status", {"profile": "nano", "agent_tier": "31b-deep"})
    if st_res.get("agent_tier") != "31b-deep":
        raise RuntimeError(f"{prefix}_status agent_tier dispatch parity failed")
    tg_res = dispatch_mcp_tool(
        f"{prefix}_predict",
        {
            "query": "What is the current weather forecast in Seattle in celsius?",
            "tools": [
                {
                    "name": "get_current_weather",
                    "description": "Get the current temperature and weather forecast for a given city.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "city": {"type": "string", "description": "City name, e.g. Seattle"},
                            "unit": {"type": "string", "enum": ["celsius", "fahrenheit"]},
                        },
                        "required": ["city"],
                    },
                }
            ],
        },
    )
    if tg_res.get("decision") != "tool_call":
        raise RuntimeError(f"{prefix}_predict tool_gate self-check failed: {tg_res}")
    _cancel_idle_timer()

    return {
        "ok": True,
        "server": server_name,
        "version": __version__,
        "protocolVersion": PROTOCOL_VERSION_LATEST,
        "supportedProtocolVersions": list(SUPPORTED_PROTOCOL_VERSIONS),
        "tools": actual_names,
        "annotations_verified": True,
        "idle_ttl_sec": _get_idle_ttl_sec(),
        "process_commit_mb": _get_process_commit_mb(),
        "idle_recycle_commit_mb": _get_idle_recycle_commit_mb(),
        "max_commit_mb": _get_max_commit_mb(),
        "supervised": _is_supervised(),
    }


def _post_response_commit_guard(req: Dict[str, Any]) -> None:
    """Check private commit strictly AFTER a JSON-RPC response has been flushed to stdout."""
    if str(req.get("method", "")) != "tools/call":
        return
    params = req.get("params")
    tool_name = str(params.get("name", "")) if isinstance(params, dict) else ""
    tool_name = _XSIEVE_TO_XLAYA_TOOL_ALIASES.get(tool_name, tool_name)
    if tool_name == "xlaya_unload":
        _maybe_recycle_process("post-unload", _get_idle_recycle_commit_mb())
        return
    hard_mb = _get_max_commit_mb()
    if hard_mb <= 0:
        return
    commit_mb = _get_process_commit_mb()
    if commit_mb is None or commit_mb < float(hard_mb):
        return
    with _IO_LOCK, _SERVER_LOCK:
        _cancel_idle_timer()
        backend = sys.modules.get("laya_triage")
        if backend is not None and callable(getattr(backend, "unload_models", None)):
            try:
                with contextlib.redirect_stdout(sys.stderr):
                    backend.unload_models()
            except Exception as exc:
                sys.stderr.write(f"[xlaya-mcp] hard-ceiling unload warning: {exc}\n")
                sys.stderr.flush()
        post_thresh = _get_idle_recycle_commit_mb() or hard_mb
        _maybe_recycle_process("hard-commit-ceiling", min(hard_mb, post_thresh))


def _reconfigure_utf8(stream: Any) -> None:
    if stream is not None and hasattr(stream, "reconfigure"):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception as exc:
            sys.stderr.write(f"[xlaya-mcp] stream reconfigure note: {exc}\n")


def main(argv: Optional[List[str]] = None) -> int:
    """Run the JSON-RPC 2.0 MCP server loop over `stdin`/`_JSONRPC_OUT` with Wire Purity."""
    global _JSONRPC_OUT
    sys.dont_write_bytecode = True
    args = list(sys.argv[1:] if argv is None else argv)

    canonical = "xlaya"
    for idx, tok in enumerate(args):
        if tok == "--canonical" and idx + 1 < len(args):
            canonical = args[idx + 1].strip().lower()
        elif tok.startswith("--canonical="):
            canonical = tok.split("=", 1)[1].strip().lower()
    if canonical not in ("xlaya", "xsieve"):
        raise ValueError(f"Unsupported --canonical value: {canonical!r} (expected 'xlaya' or 'xsieve')")
    server_name, active_tools, _ = _resolve_canonical_identity(canonical)

    prev_stdout = sys.stdout
    prev_jsonrpc_out = _JSONRPC_OUT
    _JSONRPC_OUT = prev_stdout
    _reconfigure_utf8(sys.stdin)
    _reconfigure_utf8(_JSONRPC_OUT)
    _reconfigure_utf8(sys.stderr)
    sys.stdout = sys.stderr

    try:
        if "--self-check" in args:
            summary = run_self_check(server_name=server_name, tools=active_tools)
            _JSONRPC_OUT.write(json.dumps(summary, ensure_ascii=False) + "\n")
            _JSONRPC_OUT.flush()
            return 0

        _start_parent_watchdog()
        raw_stdin = getattr(sys.stdin, "buffer", None)
        while True:
            if raw_stdin is not None:
                raw_bytes = raw_stdin.readline()
                if not raw_bytes:
                    break
                line = raw_bytes.decode("utf-8", errors="replace").strip()
            else:
                raw_line = sys.stdin.readline()
                if not raw_line:
                    break
                line = raw_line.strip()
            if not line:
                continue
            try:
                req = json.loads(line)
            except json.JSONDecodeError as exc:
                sys.stderr.write(f"[{server_name}] ignoring malformed JSON frame: {exc}\n")
                sys.stderr.flush()
                continue
            if not isinstance(req, dict):
                continue
            with _IO_LOCK:
                resp = handle_jsonrpc_request(req, server_name=server_name, tools=active_tools)
                if resp is not None:
                    _JSONRPC_OUT.write(json.dumps(resp, ensure_ascii=False) + "\n")
                    _JSONRPC_OUT.flush()
                _post_response_commit_guard(req)
    finally:
        _stop_parent_watchdog()
        _cancel_idle_timer()
        sys.stdout = prev_stdout
        _JSONRPC_OUT = prev_jsonrpc_out
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
