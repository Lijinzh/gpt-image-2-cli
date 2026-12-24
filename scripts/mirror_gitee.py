"""Reconcile stable CLI releases from GitHub with the public Gitee mirror."""

import hashlib
import json
import os
import re
import secrets
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

GITHUB = "https://github.com/Lijinzh/gpt-image-2-cli/releases/download"
REPO = "shan-yujun/gpt-image-2-cli"
GITEE = f"https://gitee.com/{REPO}/releases/download"
API = f"https://gitee.com/api/v5/repos/{REPO}"
HEADERS = {"User-Agent": "gpt-image-2-cli-mirror/1.0"}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def api(path, method="GET", fields=None, file=None):
    """Never put credentials in URLs or forward them across redirects."""
    token = os.environ["GITEE_TOKEN"]
    headers = {**HEADERS, "Authorization": f"Bearer {token}"}
    data = None
    if file:
        name, content = file
        boundary = secrets.token_hex(24)
        headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
        data = (
            (
                f'--{boundary}\r\nContent-Disposition: form-data; name="access_token"\r\n\r\n'
                f"{token}\r\n--{boundary}\r\n"
                f'Content-Disposition: form-data; name="file"; filename="{name}"\r\n'
                "Content-Type: application/octet-stream\r\n\r\n"
            ).encode()
            + content
            + f"\r\n--{boundary}--\r\n".encode()
        )
    elif fields:
        data = urllib.parse.urlencode({**fields, "access_token": token}).encode()
    request = urllib.request.Request(API + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.build_opener(NoRedirect).open(request, timeout=90) as response:
            return json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as exc:
        if exc.code == 404 and method == "GET" and path.startswith("/releases/tags/"):
            return None
        raise RuntimeError(f"Gitee API {method} {path} returned HTTP {exc.code}") from None


def download(url):
    # Public files may redirect to object storage. No authorization on these requests.
    for attempt in range(4):
        try:
            with urllib.request.urlopen(
                urllib.request.Request(url, headers=HEADERS), timeout=60
            ) as response:
                return response.read()
        except OSError:
            if attempt == 3:
                raise RuntimeError(f"Public download failed: {url}") from None
            time.sleep(2**attempt)


def release_files(release):
    tag = release["tag_name"]
    if not re.fullmatch(r"v\d+\.\d+\.\d+", tag):
        raise RuntimeError("Expected a stable version tag")
    name = f"gpt_image_2_cli-{tag[1:]}-py3-none-any.whl"
    urls = {a["name"]: a["browser_download_url"] for a in release["assets"]}
    files = {}
    for filename in (name, "latest.json"):
        url = f"{GITHUB}/{tag}/{filename}"
        if urls.get(filename) != url:
            raise RuntimeError(f"Missing or invalid GitHub asset: {tag}/{filename}")
        files[filename] = download(url)
    manifest = json.loads(files["latest.json"])
    expected = {
        "schema_version": 1,
        "package": "gpt-image-2-cli",
        "version": tag[1:],
        "tag": tag,
        "artifact": {
            "name": name,
            "size": len(files[name]),
            "sha256": hashlib.sha256(files[name]).hexdigest(),
        },
    }
    if manifest != expected:
        raise RuntimeError(f"Invalid GitHub manifest: {tag}")
    return files


def reconcile(release):
    files = release_files(release)
    tag = release["tag_name"]
    path = f"/releases/tags/{tag}"
    target = api(path)
    details = {"name": release["name"] or tag, "body": release["body"] or ""}
    if target is None:
        target = api("/releases", "POST", {**details, "tag_name": tag, "target_commitish": "main"})
    if target["tag_name"] != tag:
        raise RuntimeError(f"Wrong Gitee release: {tag}")
    base = f"/releases/{int(target['id'])}"
    existing = {a["name"] for a in target.get("assets", [])}
    for name, content in files.items():
        if name in existing and download(f"{GITEE}/{tag}/{name}") != content:
            raise RuntimeError(f"Conflicting Gitee asset: {tag}/{name}")
    if any(
        (target.get(k) or "").replace("\r", "").strip() != v.replace("\r", "").strip()
        for k, v in details.items()
    ):
        api(base, "PATCH", details)
    for name, content in files.items():
        if name not in existing:
            api(base + "/attach_files", "POST", file=(name, content))
            if download(f"{GITEE}/{tag}/{name}") != content:
                raise RuntimeError(f"Gitee verification failed: {tag}/{name}")
    print(f"{tag}: wheel and latest.json verified")


def main():
    if api("")["full_name"] != REPO:
        raise RuntimeError("Unexpected Gitee repository")
    pages = json.loads(Path(sys.argv[1]).read_bytes())
    stable = [r for page in pages for r in page if not r["draft"] and not r["prerelease"]]
    for release in sorted(stable, key=lambda r: r["published_at"]):
        reconcile(release)


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as error:
        sys.exit(str(error))
    except Exception as error:
        sys.exit(f"Mirror failed: {type(error).__name__}")
