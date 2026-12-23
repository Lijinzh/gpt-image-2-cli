"""Per-user Windows DPAPI storage. No shell, command-line key or plaintext fallback."""

from __future__ import annotations

import base64
import ctypes
import getpass
import sys
import warnings
from ctypes import wintypes

from .errors import ConfigError


class _Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.c_void_p)]


def _crypt(data: bytes, binding: bytes, *, decrypt: bool) -> bytes:
    if sys.platform != "win32":
        raise ConfigError("Windows DPAPI is unavailable. Use --key-env on this platform.")
    crypt = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    fn = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    ptr = ctypes.POINTER(_Blob)
    fn.argtypes = [ptr, ctypes.c_void_p, ptr, ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ptr]
    fn.restype = wintypes.BOOL
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    kernel.LocalFree.restype = ctypes.c_void_p
    raw = ctypes.create_string_buffer(data)
    extra = ctypes.create_string_buffer(binding)
    source = _Blob(len(data), ctypes.addressof(raw))
    entropy = _Blob(len(binding), ctypes.addressof(extra))
    out = _Blob()
    try:
        # CRYPTPROTECT_UI_FORBIDDEN. Never use the machine-wide protection flag.
        if not fn(source, None, entropy if binding else None, None, None, 1, out):
            raise ConfigError("Cannot access this profile key. Reconfigure it as the same user.")
        return ctypes.string_at(out.data, out.size)
    finally:
        ctypes.memset(raw, 0, len(data))
        if out.data:
            ctypes.memset(out.data, 0, out.size)
            kernel.LocalFree(out.data)


def prompt_key() -> str:
    if sys.platform != "win32":
        raise ConfigError("Use --key-env on this platform. --store-key requires Windows.")
    if not sys.stdin.isatty():
        raise ConfigError("Saving a key requires an interactive terminal.")
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        try:
            return getpass.getpass("API key (hidden): ").strip()
        except (EOFError, KeyboardInterrupt, getpass.GetPassWarning):
            raise ConfigError("Key entry cancelled or secure input unavailable.") from None


def protect(key: str, binding: bytes) -> str:
    if not key or not key.isascii() or not key.isprintable() or " " in key:
        raise ConfigError("Expected a nonempty API key without whitespace.")
    sealed = _crypt(key.encode(), binding, decrypt=False)
    return base64.b64encode(sealed).decode("ascii")


def unprotect(value: str, binding: bytes) -> str:
    try:
        return _crypt(base64.b64decode(value, validate=True), binding, decrypt=True).decode()
    except ValueError:
        raise ConfigError("Invalid protected key.") from None
