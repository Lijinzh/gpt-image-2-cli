import json
import sys
from types import SimpleNamespace

import pytest

from gpt_image_cli import pool, profiles, vault
from gpt_image_cli.cli import main
from gpt_image_cli.errors import ConfigError

BASE = "https://images.example/v1"
DRY = ["generate", "demo", "-o", "example.png", "--dry-run", "--json"]


def setup_profile(name="studio"):
    return main(
        [
            "profile",
            "add",
            name,
            "--api-base",
            BASE,
            "--model",
            "gpt-image-2",
            "--key-env",
            "TEST_IMAGE_KEY",
            "--activate",
            "--json",
        ]
    )


def test_cli_switch_without_credential_disclosure(monkeypatch, capsys):
    monkeypatch.setenv("TEST_IMAGE_KEY", "fake-secret-for-testing")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://other.example/v1")
    monkeypatch.setenv("OPENAI_API_KEY", "ambient-test-key")
    monkeypatch.setenv("GPT_IMAGE_MODEL", "ambient-model")
    assert setup_profile() == 0
    assert setup_profile("second") == 0
    assert main(["profile", "use", "studio"]) == 0
    assert main(["profile", "list", "--json"]) == 0
    assert "fake-secret-for-testing" not in profiles.profile_path().read_text()
    output = capsys.readouterr()
    assert "fake-secret-for-testing" not in output.out + output.err
    assert main([*DRY, "--profile", "second", "--model", "custom"]) == 0
    chosen = json.loads(capsys.readouterr().out)
    assert chosen["provider"] == "second" and chosen["model"] == "custom"
    assert main(DRY) == 0
    default = json.loads(capsys.readouterr().out)
    assert default["provider"] == "studio" and default["model"] == "gpt-image-2"
    assert default["endpoint"] == BASE + "/images/generations"
    assert main(["profile", "remove", "studio"]) == 2
    assert main(["profile", "clear"]) == 0
    assert main(["profile", "remove", "studio"]) == 0
    assert main(["profile", "use", "studio"]) == 2


def test_profile_errors_never_use_ambient_provider(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "other")
    monkeypatch.setenv("OPENAI_BASE_URL", BASE)
    monkeypatch.delenv("TEST_IMAGE_KEY", raising=False)
    assert setup_profile() == 0
    assert setup_profile() == 2
    assert main(DRY) == 2
    monkeypatch.setenv("TEST_IMAGE_KEY", "fake-secret")
    for extra in [["--profile", "missing"], ["--api-base", BASE], ["--cc-switch-db", "test.db"]]:
        assert main(DRY + extra) == 2
    profiles.profile_path().write_text("{")
    assert main(DRY) == 2


def test_bad_endpoints_do_not_create_profiles():
    for value in [
        "http://remote.example/v1",
        "https://bad:credentials@example.org/v1",
        "https://relay.example/v1?key=demo",
        "https://[invalid",
    ]:
        assert main(["profile", "add", "bad", "--api-base", value, "--key-env", "TEST_KEY"]) == 2
    assert not profiles.profile_path().exists()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows user DPAPI")
def test_windows_store_bound_to_endpoint(monkeypatch, capsys):
    key = "fake-dpapi-test-key"
    monkeypatch.setattr(vault, "prompt_key", lambda: key)
    assert main(["profile", "add", "test", "--api-base", BASE, "--store-key", "--activate"]) == 0
    config, _, _ = profiles.resolve(None, override=False, proxy=False)
    assert config.api_key == key
    path = profiles.profile_path()
    text = path.read_text()
    assert key not in text + repr(config) + capsys.readouterr().out
    path.write_text(text.replace(BASE, "https://other.example/v1"))
    assert main(DRY) == 2


def test_pool_route_and_hash_pin(monkeypatch, tmp_path, capsys):
    script = tmp_path / "pool.cjs"
    script.write_text("// sample")
    monkeypatch.setattr(pool.shutil, "which", lambda _: sys.executable)
    monkeypatch.setenv("TEST_KEY", "example-key")
    monkeypatch.setenv("HTTP_PROXY", "http://proxy.example:8888")
    assert (
        main(
            [
                "profile",
                "add",
                "test",
                "--api-base",
                BASE,
                "--key-env",
                "TEST_KEY",
                "--pool-script",
                str(script),
                "--activate",
            ]
        )
        == 0
    )
    assert main([*DRY, "--proxy", "http://proxy.example"]) == 2
    monkeypatch.setattr(pool, "_verify", lambda *a: None)

    class Check:
        def __init__(self, **kw):
            assert not kw["trust_env"] and not kw["follow_redirects"]

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def get(self, url):
            assert url == "http://127.0.0.1:13002/_health"
            return SimpleNamespace(raise_for_status=lambda: None, json=lambda: {})

    monkeypatch.setattr(pool.httpx, "Client", Check)
    capsys.readouterr()
    assert main(DRY) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["proxy_mode"] == "disabled"
    assert out["endpoint"] == "http://127.0.0.1:13002/v1/images/generations"
    script.write_text("// changed")
    assert main(DRY) == 2


def test_pool_listener_identity(monkeypatch, tmp_path):
    script = tmp_path / "pool.cjs"
    script.touch()
    spec = {"node": sys.executable, "script": str(script), "port": 13002}
    health = {"host": "images.example", "port": 13002, "pid": 42}
    con = SimpleNamespace(laddr=("127.0.0.1", 13002), status=pool.psutil.CONN_LISTEN)
    process = SimpleNamespace(
        exe=lambda: sys.executable,
        cmdline=lambda: [sys.executable, str(script)],
        net_connections=lambda kind: [con],
    )
    monkeypatch.setattr(pool.psutil, "Process", lambda _: process)
    pool._verify(health, spec, "images.example")
    for bad in [{"pid": 0}, {"host": "elsewhere.example"}, {"port": 8080}]:
        with pytest.raises(ConfigError):
            pool._verify(health | bad, spec, "images.example")
    con.laddr = ("0.0.0.0", 13002)
    with pytest.raises(ConfigError):
        pool._verify(health, spec, "images.example")


def test_pool_launch_does_not_inherit_keys(monkeypatch, tmp_path):
    monkeypatch.setenv("TEST_KEY", "example-secret")
    monkeypatch.setenv("NODE_OPTIONS", "test")
    calls = []
    monkeypatch.setattr(pool.subprocess, "Popen", lambda *a, **kw: calls.append(kw))
    pool._start({"node": "node", "script": str(tmp_path / "pool.cjs")}, "images.example")
    assert not {"TEST_KEY", "NODE_OPTIONS"} & calls[0]["env"].keys()
    assert calls[0]["env"]["BENCH_PUBLIC_HOST"] == "images.example"
