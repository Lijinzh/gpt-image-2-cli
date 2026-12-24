import hashlib
import json
import urllib.error
from pathlib import Path

import pytest


@pytest.fixture
def mirror(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import mirror_gitee

    return mirror_gitee


@pytest.fixture
def release(mirror, monkeypatch):
    wheel = "gpt_image_2_cli-1.2.3-py3-none-any.whl"
    manifest = {
        "schema_version": 1,
        "package": "gpt-image-2-cli",
        "version": "1.2.3",
        "tag": "v1.2.3",
        "artifact": {
            "name": wheel,
            "size": 3,
            "sha256": hashlib.sha256(b"abc").hexdigest(),
        },
    }
    files = {wheel: b"abc", "latest.json": json.dumps(manifest).encode()}
    monkeypatch.setattr(mirror, "download", lambda url: files[url.split("/")[-1]])
    return {
        "tag_name": "v1.2.3",
        "name": "Release",
        "body": "notes",
        "assets": [
            {"name": n, "browser_download_url": f"{mirror.GITHUB}/v1.2.3/{n}"} for n in files
        ],
    }


def test_create_resume_and_repeat(mirror, monkeypatch, release):
    target = {}
    writes = []

    def api(path, method="GET", fields=None, file=None):
        if method == "GET":
            return target or None
        if file:
            assert path == "/releases/12/attach_files"
            writes.append(file[0])
            target["assets"].append({"name": file[0]})
        else:
            assert path == "/releases"
            target.update(fields, id=12, assets=[])
            writes.append(path)
        return target

    monkeypatch.setattr(mirror, "api", api)
    mirror.reconcile(release)
    assert writes == ["/releases", release["assets"][0]["name"], "latest.json"]
    target["assets"].pop()
    writes.clear()
    mirror.reconcile(release)
    mirror.reconcile(release)
    assert writes == ["latest.json"]


def test_no_overwrite_on_conflict(mirror, monkeypatch, release):
    original = mirror.download
    monkeypatch.setattr(
        mirror,
        "download",
        lambda url: b"different" if url.startswith(mirror.GITEE) else original(url),
    )
    monkeypatch.setattr(mirror, "api", lambda path: dict(release, id=12))
    with pytest.raises(RuntimeError, match="Conflicting"):
        mirror.reconcile(release)


def test_invalid_origin_and_digest(mirror, monkeypatch, release):
    original = mirror.download
    monkeypatch.setattr(
        mirror, "download", lambda url: b"bad" if url.endswith(".whl") else original(url)
    )
    with pytest.raises(RuntimeError, match="manifest"):
        mirror.release_files(release)
    release["assets"][0]["browser_download_url"] = "https://example.invalid/file"
    with pytest.raises(RuntimeError, match="invalid GitHub asset"):
        mirror.release_files(release)


def test_api_credentials_stay_out_of_urls_and_errors(mirror, monkeypatch):
    value = "dummy-test-value"
    monkeypatch.setenv("GITEE_TOKEN", value)

    class Opener:
        def open(self, request, timeout):
            assert value not in request.full_url
            assert request.get_header("Authorization") == f"Bearer {value}"
            raise urllib.error.HTTPError(request.full_url, 403, value, {}, None)

    monkeypatch.setattr(mirror.urllib.request, "build_opener", lambda handler: Opener())
    with pytest.raises(RuntimeError, match="HTTP 403") as error:
        mirror.api("/releases", "POST", {"tag_name": "v1.2.3"})
    assert value not in str(error.value)
    assert mirror.NoRedirect().redirect_request() is None
