"""Where athc keeps its caches."""

from __future__ import annotations

from pathlib import Path

import pytest

from athc import cache


def test_cache_dir_defaults_to_the_user_cache_folder(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("ATHC_CACHE_DIR", raising=False)
    path = cache.cache_dir()
    assert path.name == "Cache" and path.parent.name == "athc"


def test_athc_cache_dir_overrides(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ATHC_CACHE_DIR", str(tmp_path / "cache"))
    assert cache.cache_dir() == tmp_path / "cache"
