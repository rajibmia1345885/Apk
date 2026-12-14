"""Safe import guard for Android shared libraries (.so) and optional native modules."""

import builtins
import importlib
import sys

_REAL_IMPORT = builtins.__import__
_INSTALLED = False


def _is_broken_so_error(exc: BaseException) -> bool:
    msg = str(exc).lower()
    return (
        "dlopen failed" in msg
        or "elf program header" in msg
        or "cannot locate symbol" in msg
        or "relocation" in msg
        or ("__" in msg and ".so" in msg)
    )


def _safe_import(name, globals=None, locals=None, fromlist=(), level=0):
    top = (name or "").split(".")[0]
    if top == "pydantic" and "pydantic" in sys.modules:
        mod = sys.modules["pydantic"]
        if getattr(mod, "_is_fallback", False):
            if hasattr(mod, "_ensure_submodules"):
                mod._ensure_submodules()
            if fromlist:
                for item in fromlist:
                    if not hasattr(mod, item):
                        setattr(mod, item, getattr(mod, "BaseModel"))
            return mod
    try:
        return _REAL_IMPORT(name, globals, locals, fromlist, level)
    except Exception as exc:
        if top == "pydantic" and _is_broken_so_error(exc):
            fb = importlib.import_module("_pydantic_fallback")
            fb._is_fallback = True
            sys.modules["pydantic"] = fb
            if hasattr(fb, "_ensure_submodules"):
                fb._ensure_submodules()
            if fromlist:
                for item in fromlist:
                    if not hasattr(fb, item):
                        setattr(fb, item, getattr(fb, "BaseModel"))
            return fb
        raise


def install_import_guard():
    global _INSTALLED
    if not _INSTALLED:
        builtins.__import__ = _safe_import
        _INSTALLED = True
