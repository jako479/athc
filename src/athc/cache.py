"""Where athc keeps its caches: `cache_dir()`.

A cache only saves time; deleting the folder loses nothing.
"""

from __future__ import annotations

import os
from pathlib import Path

from platformdirs import user_cache_path


def cache_dir() -> Path:
    """`%LOCALAPPDATA%\\athc\\Cache`, or `ATHC_CACHE_DIR` when set (tests, dev)."""
    if override := os.environ.get("ATHC_CACHE_DIR"):
        return Path(override)
    return user_cache_path("athc", appauthor=False)
