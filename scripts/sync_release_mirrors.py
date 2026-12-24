#!/usr/bin/env python3
"""Mirror the latest GitHub wheel and latest.json to GitCode."""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import secrets
import urllib.error
import urllib.request
from pathlib import Path

USER_AGENT = "gpt-image-2-cli-release-sync/1.0"


def request_json(
    method: str,
    url: str,
    *,
    token: str = "",
    fields: dict[str, object] | None = None,
    expected: tuple[int, ...] = (200,),
) -> object:
    safe_url = url.split("?", maxsplit=1)[0]
    data = None if fields is None else json.dumps(fields).encode("utf-8")
    headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
    if fields is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            status = int(response.status)
            body = response.read()
    except urllib.error.HTTPError as exc:
        status = exc.code
        body = exc.read()
    if status not in expected:
        raise RuntimeError(f"HTTP {status} from {safe_url}")
    return json.loads(body.decode("utf-8")) if body.strip() else {}


def multipart_upload(
    url: str,
    path: Path,
    *,
    field: str,
    token: str,
) -> object:
    boundary = f"----gpt-image-release-{secrets.token_hex(16)}"
    content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    body = (
        (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="{field}"; filename="{path.name}"\r\n'
            f"Content-Type: {content_type}\r\n\r\n"
        ).encode()
        + path.read_bytes()
        + f"\r\n--{boundary}--\r\n".encode()
    )
    headers = {
        "Content-Type": f"multipart/form-data; boundary={boundary}",
        "User-Agent": USER_AGENT,
    }
    headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers=headers,
    )
    with urllib.request.urlopen(request, timeout=300) as response:
        payload = response.read()
    return json.loads(payload.decode("utf-8")) if payload.strip() else {}


def github_release(repository: str) -> dict[str, object]:
    payload = request_json(
        "GET",
        f"https://api.github.com/repos/{repository}/releases/latest",
        token=os.getenv("GITHUB_TOKEN", ""),
    )
    if not isinstance(payload, dict):
        raise RuntimeError("GitHub latest release returned an invalid payload")
    return payload


def download_assets(release: dict[str, object]) -> list[Path]:
    wanted = {"latest.json"}
    assets = release.get("assets")
    if not isinstance(assets, list):
        raise RuntimeError("GitHub release has no asset list")
    selected = []
    for item in assets:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "")
        if name.endswith(".whl") or name in wanted:
            selected.append(item)
    if len(selected) != 2:
        raise RuntimeError("GitHub release must contain exactly one wheel and latest.json")
    output = []
    for item in selected:
        name = str(item["name"])
        url = str(item["browser_download_url"])
        destination = Path("dist") / name
        with urllib.request.urlopen(
            urllib.request.Request(url, headers={"User-Agent": USER_AGENT}), timeout=180
        ) as response:
            destination.write_bytes(response.read())
        output.append(destination)
    return output


def sync_gitcode(release: dict[str, object], assets: list[Path]) -> None:
    token = os.environ["GITCODE_TOKEN"]
    owner = os.environ["GITCODE_OWNER"]
    repo = os.environ["GITCODE_REPO"]
    tag = str(release["tag_name"])
    base = f"https://api.gitcode.com/api/v5/repos/{owner}/{repo}/releases"
    try:
        request_json("GET", f"{base}/tags/{tag}", token=token)
    except RuntimeError as exc:
        if "HTTP 404" not in str(exc):
            raise
        request_json(
            "POST",
            base,
            token=token,
            fields={
                "tag_name": tag,
                "name": str(release.get("name") or tag),
                "body": str(release.get("body") or ""),
                "target_commitish": str(release.get("target_commitish") or "main"),
                "release_status": "latest",
            },
        )
    upload = request_json("GET", f"{base}/{tag}/upload_url", token=token)
    if not isinstance(upload, dict):
        raise RuntimeError("GitCode upload URL response was invalid")
    upload_url = str(upload.get("upload_url") or upload.get("url") or "")
    if not upload_url.startswith("https://"):
        raise RuntimeError("GitCode did not return a safe upload URL")
    for path in assets:
        multipart_upload(upload_url, path, field="file", token=token)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("provider", choices=("gitcode",))
    parser.parse_args()
    release = github_release(os.environ["GITHUB_REPOSITORY"])
    assets = download_assets(release)
    sync_gitcode(release, assets)


if __name__ == "__main__":
    main()
