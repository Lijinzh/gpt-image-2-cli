"""Named, endpoint-bound provider profiles stored outside the installation."""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from . import pool, vault
from .config import ApiConfig, normalize_api_base
from .errors import ConfigError


def profile_path() -> Path:
    if sys.platform == "win32":
        root = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    elif sys.platform == "darwin":
        root = Path.home() / "Library" / "Application Support"
    else:
        root = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    if not root.is_absolute():
        raise ConfigError("The profile directory must be absolute.")
    return root / "gpt-image-2-cli" / "profiles.json"


def _validate(name: str, item: dict) -> None:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", name):
        raise ConfigError("Use a short alphanumeric profile name.")
    if not isinstance(item, dict) or not isinstance(item.get("base"), str):
        raise ConfigError("Invalid profile.")
    base = item["base"]
    if (
        normalize_api_base(base) != base
        or not urlsplit(base).hostname
        or any(c.isspace() or c == "\\" for c in base)
    ):
        raise ConfigError("Invalid profile endpoint.")
    if not re.fullmatch(r"[\w.-]{1,128}", item["model"]):
        raise ConfigError("Invalid profile model.")
    if "pool" in item:
        spec = item["pool"]
        if (
            not isinstance(spec, dict)
            or not isinstance(spec["port"], int)
            or not Path(spec["node"]).is_absolute()
            or not Path(spec["script"]).is_absolute()
            or not re.fullmatch("[0-9a-f]{64}", spec["sha256"])
        ):
            raise ConfigError("Invalid pool settings.")
        pool.pool_origin(base, spec["port"])
    if "key_env" in item and not re.fullmatch("[A-Za-z_][A-Za-z0-9_]{0,127}", item["key_env"]):
        raise ConfigError("Invalid key environment variable name.")


def _read() -> dict:
    path = profile_path()
    try:
        if path.is_symlink():
            raise ConfigError("Refusing a symbolic link at the profile path.")
        doc = json.loads(path.read_text(encoding="utf-8"))
        if (
            not isinstance(doc, dict)
            or doc["version"] != 1
            or not isinstance(doc["profiles"], dict)
            or doc["active"] is not None
            and doc["active"] not in doc["profiles"]
        ):
            raise ValueError
        for name, item in doc["profiles"].items():
            _validate(name, item)
            if ("key_env" in item) == ("sealed" in item) or not isinstance(
                item.get("sealed", ""), str
            ):
                raise ValueError
        return doc
    except FileNotFoundError:
        return {"version": 1, "active": None, "profiles": {}}
    except (TypeError, ValueError, OSError, KeyError):
        raise ConfigError("Cannot read profiles. Check the local configuration.") from None


def _write(doc: dict) -> None:
    path = profile_path()
    tmp = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with tempfile.NamedTemporaryFile(
            mode="w", dir=path.parent, encoding="utf-8", delete=False
        ) as f:
            tmp = Path(f.name)
            json.dump(doc, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(path)
    except OSError:
        raise ConfigError("Could not save the profile file.") from None
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def _binding(name: str, item: dict) -> bytes:
    return json.dumps([name, item["base"], item.get("pool")], sort_keys=True).encode()


def manage(
    action: str,
    name: str | None = None,
    *,
    base: str | None = None,
    model: str | None = None,
    key_env: str | None = None,
    script: Path | None = None,
    port: int = 13002,
    activate: bool = False,
    replace: bool = False,
) -> dict:
    doc = _read()
    entries = doc["profiles"]
    if action == "add":
        if name in entries and not replace:
            raise ConfigError("Profile exists. Use --replace to reconfigure it.")
        try:
            item = {"base": normalize_api_base(base), "model": model}
            if script:
                item["pool"] = pool.describe(script, port, item["base"])
            elif port != 13002:
                raise ConfigError("--pool-port requires --pool-script.")
            if key_env is not None:
                item["key_env"] = key_env
            _validate(name, item)
        except (ValueError, OSError):
            raise ConfigError("Invalid endpoint or pool script.") from None
        if key_env is None:
            item["sealed"] = vault.protect(vault.prompt_key(), _binding(name, item))
        entries[name] = item
        if activate:
            doc["active"] = name
    elif action == "clear":
        doc["active"] = None
    elif action in ("use", "remove"):
        if name not in entries:
            raise ConfigError("Unknown profile.")
        if action == "use":
            doc["active"] = name
        else:
            if doc["active"] == name:
                raise ConfigError("Switch profiles or run profile clear before removing it.")
            del entries[name]
    elif action != "list":
        raise ConfigError("Unknown profile action.")
    if action != "list":
        _write(doc)
    return {
        "active": doc["active"],
        "profiles": [
            {
                "name": n,
                "model": p["model"],
                "pool": "pool" in p,
                "storage": "environment" if "key_env" in p else "dpapi",
            }
            for n, p in sorted(entries.items())
        ],
    }


def resolve(name: str | None, *, override: bool, proxy: bool) -> tuple[ApiConfig, str, bool] | None:
    doc = _read()
    if name is None:
        name = doc["active"]
    if name is None:
        return None
    if name not in doc["profiles"]:
        raise ConfigError("Unknown profile. No fallback was attempted.")
    if override:
        raise ConfigError("Cannot override an active profile with --api-base or --cc-switch-db.")
    item = doc["profiles"][name]
    base = item["base"]
    direct = "pool" in item or urlsplit(base).hostname in ("localhost", "127.0.0.1", "::1")
    if direct and proxy:
        raise ConfigError("Local profiles cannot be routed through a proxy.")
    if "pool" in item:
        base = pool.ensure_pool(item["pool"], base)
    if "sealed" in item:
        key = vault.unprotect(item["sealed"], _binding(name, item))
    else:
        key = os.getenv(item["key_env"], "").strip()
    if not key or not key.isascii() or not key.isprintable() or " " in key:
        raise ConfigError("Missing or invalid profile credential. No fallback was attempted.")
    return ApiConfig(name, base, key, "profile"), item["model"], direct
