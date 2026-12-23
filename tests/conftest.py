"""Tests never consult a developer's provider profiles."""

import pytest

from gpt_image_cli import profiles


@pytest.fixture(autouse=True)
def isolate_profiles(monkeypatch, tmp_path):
    monkeypatch.setattr(profiles, "profile_path", lambda: tmp_path / "profiles.json")
