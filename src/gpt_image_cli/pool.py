"""Opt-in loopback image pool. Validate the listener before releasing a key."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import time
from pathlib import Path
from urllib.parse import urlsplit

import httpx
import psutil

from .errors import ConfigError


def pool_origin(base: str, port: int) -> tuple[str, str]:
    url = urlsplit(base)
    if (
        url.scheme != "https"
        or not url.hostname
        or url.netloc.lower() != url.hostname
        or url.path != "/v1"
        or not 1 <= port <= 65535
    ):
        raise ConfigError("Pools require https://HOST/v1 and a valid loopback port.")
    return url.hostname, f"http://127.0.0.1:{port}"


def describe(script: Path, port: int, base: str) -> dict:
    pool_origin(base, port)
    node = shutil.which("node")
    if not node or not script.is_file() or script.suffix not in (".cjs", ".js", ".mjs"):
        raise ConfigError("Pool setup requires Node.js and a trusted JavaScript pool file.")
    return {
        "script": str(script.resolve()),
        "node": str(Path(node).resolve()),
        "port": port,
        "sha256": hashlib.sha256(script.read_bytes()).hexdigest(),
    }


def _verify(health: dict, pool: dict, host: str) -> None:
    port = pool["port"]
    pid = health.get("pid")
    if (
        not isinstance(pid, int)
        or pid <= 0
        or health.get("host") != host
        or health.get("port") != port
    ):
        raise ConfigError("Unexpected pool identity or upstream.")
    process = psutil.Process(pid)
    args = process.cmdline()
    if (
        len(args) != 2
        or not os.path.samefile(process.exe(), pool["node"])
        or not os.path.samefile(args[1], pool["script"])
    ):
        raise ConfigError("Unexpected pool executable or script.")
    if not any(
        conn.status == psutil.CONN_LISTEN and conn.laddr == ("127.0.0.1", port)
        for conn in process.net_connections(kind="tcp4")
    ):
        raise ConfigError("Could not verify loopback listener ownership.")


def _start(pool: dict, host: str) -> None:
    # Do not pass CLI keys, NODE_OPTIONS or ambient provider configuration to Node.
    keep = {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "TMPDIR", "PATH", "LANG"}
    env = {name: value for name, value in os.environ.items() if name.upper() in keep}
    env["BENCH_PUBLIC_HOST"] = host
    subprocess.Popen(
        [pool["node"], pool["script"]],
        env=env,
        cwd=Path(pool["script"]).parent,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        start_new_session=os.name != "nt",
    )


def ensure_pool(pool: dict, base: str) -> str:
    host, origin = pool_origin(base, pool["port"])
    try:
        if hashlib.sha256(Path(pool["script"]).read_bytes()).hexdigest() != pool["sha256"]:
            raise ConfigError("Pool script changed. Review it before replacing this profile.")
        with httpx.Client(trust_env=False, timeout=2.0, follow_redirects=False) as client:
            for attempt in range(31):
                try:
                    response = client.get(origin + "/_health")
                except httpx.ConnectError:
                    if not attempt:
                        _start(pool, host)
                    time.sleep(0.1)
                    continue
                response.raise_for_status()
                health = response.json()
                if not isinstance(health, dict):
                    raise ConfigError("Invalid pool health response.")
                _verify(health, pool, host)
                return origin + "/v1"
    except (OSError, httpx.HTTPError, psutil.Error, ValueError, OverflowError):
        raise ConfigError("Local pool check failed. No fallback was attempted.") from None
    raise ConfigError("Local pool did not start. Check the listener and Node installation.")
