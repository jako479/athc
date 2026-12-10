"""The play pool cache: each play file decoded, with the size and modified time
it had, so a run reads from disk only the plays that are new or changed.

A play counts as changed when its size or modified time differs from the
cache's, the check Python's own `.pyc` files use; no file is hashed, since
hashing would read every file, the very cost the cache saves. Decoded plays go
stale when athc's play decoder changes, so the cache is tied to the decoder
(`decoder_key`), as a `.pyc` is tied to its Python version.

One file per pool folder, `<cache_dir>/playpool/<key>.pickle`. A cache that
cannot be read or written is ignored: it only saves time.
"""

from __future__ import annotations

import contextlib
import dataclasses
import hashlib
import importlib.metadata
import os
import pickle
import tempfile
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from athc.fbpro98_play import PlayFile, read_play
from athc.fbpro98_play import model as play_model
from athc.fbpro98_play import reader as play_reader
from athc.fbpro98_play import schema as play_schema
from athc.fbpro98_play.model import Command, LogicBox, PlayerHeader, PlayerLogic
from athc.playpool.model import StrPath

# Bump when the cache file's layout changes.
FORMAT = 1
FOLDER = "playpool"

# The modules that turn a play file into a PlayFile.
_DECODER = (play_model, play_reader, play_schema)

# Every class a cached play is built from, by the name pickle gives it; the
# loader refuses any other.
_ALLOWED: dict[tuple[str, str], type] = {
    (cls.__module__, cls.__qualname__): cls
    for cls in (PlayFile, PlayerHeader, PlayerLogic, LogicBox, Command, type(Path()))
}

# (modified time in ns, size, the decoded play)
Entry = tuple[int, int, PlayFile]


def _version() -> str:
    try:
        return importlib.metadata.version("athc")
    except importlib.metadata.PackageNotFoundError:
        return ""


def decoder_key(sources: Iterable[StrPath] | None = None) -> str:
    """The cache format, athc's version and a hash of the play decoder's
    source (`sources`, the decoder's modules by default). athc's version stays
    put while the decoder changes in development, so the version alone would
    not do; a source file that can't be read counts as empty."""
    if sources is None:
        sources = [module.__file__ for module in _DECODER if module.__file__]
    digest = hashlib.sha256(f"{FORMAT}:{_version()}".encode())
    for source in sources:
        with contextlib.suppress(OSError):
            digest.update(Path(source).read_bytes())
    return digest.hexdigest()


def _root_key(root: Path) -> str:
    """The pool folder as the cache knows it: resolved, case-normalized."""
    return os.path.normcase(root.resolve())


def cache_file(cache_dir: StrPath, root: StrPath) -> Path:
    """The cache file for the pool folder `root`."""
    digest = hashlib.sha256(_root_key(Path(root)).encode()).hexdigest()
    return Path(cache_dir) / FOLDER / f"{digest[:16]}.pickle"


class _PlayUnpickler(pickle.Unpickler):
    """Loads plain values and the play classes only: any other class or
    function named in the file is refused, so a tampered cache cannot run code
    (Python docs, "Restricting Globals")."""

    def find_class(self, module: str, name: str) -> Any:
        try:
            return _ALLOWED[(module, name)]
        except KeyError:
            raise pickle.UnpicklingError(f"{module}.{name} is not allowed") from None


def _is_entry(key: object, value: object) -> bool:
    return (
        isinstance(key, str)
        and isinstance(value, tuple)
        and len(value) == 3
        and type(value[0]) is int
        and type(value[1]) is int
        and isinstance(value[2], PlayFile)
    )


class PlayCache:
    """The cache of one pool folder for one run: `read` each play through it,
    then `save`."""

    def __init__(self, cache_dir: StrPath, root: StrPath) -> None:
        self._root = _root_key(Path(root))
        self._decoder = decoder_key()
        self._path = cache_file(cache_dir, root)
        self._old = self._load()
        self._new: dict[str, Entry] = {}
        self._changed = False

    def _load(self) -> dict[str, Entry]:
        """The cached plays, or none when the file is missing, unreadable, or
        made by another decoder or for another pool folder."""
        try:
            with self._path.open("rb") as f:
                data = _PlayUnpickler(f).load()
        # A damaged pickle can fail in many ways; any of them means no cache.
        except Exception:
            return {}
        if not (
            isinstance(data, dict)
            and data.get("decoder") == self._decoder
            and data.get("root") == self._root
            and isinstance(plays := data.get("plays"), dict)
            and all(_is_entry(k, v) for k, v in plays.items())
        ):
            return {}
        return plays

    def read(self, rel: str, path: Path, stat: os.stat_result | None) -> PlayFile:
        """The play at `path` (`rel` from the pool folder), decoded: the cached
        one when `stat`'s size and modified time match the cache's, else read
        from the file. With no `stat` the file is read and not cached. Reading
        raises as `read_play` does, and a play that fails is never cached."""
        if stat is None:
            return read_play(path)
        cached = self._old.get(rel)
        if (
            cached is not None
            and cached[0] == stat.st_mtime_ns
            and cached[1] == stat.st_size
        ):
            play = cached[2]
            if str(play.file_path) != str(path):
                # The same folder reached another way (relative, another case).
                play = dataclasses.replace(play, file_path=path)
        else:
            # The size and time come from before the read, so a change made
            # while reading shows as a new time on the next run.
            play = read_play(path)
            self._changed = True
        self._new[rel] = (stat.st_mtime_ns, stat.st_size, play)
        return play

    def save(self) -> None:
        """Write the plays read this run, dropping the ones no longer there;
        nothing is written when nothing changed."""
        if not self._changed and self._new.keys() == self._old.keys():
            return
        payload = {"decoder": self._decoder, "root": self._root, "plays": self._new}
        tmp: Path | None = None
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            # A temp file, then a rename: a reader never sees half a cache.
            with tempfile.NamedTemporaryFile(
                dir=self._path.parent, suffix=".tmp", delete=False
            ) as f:
                tmp = Path(f.name)
                # Pinned, so a newer Python's default never changes the file.
                pickle.dump(payload, f, protocol=5)
            tmp.replace(self._path)
            tmp = None
        except OSError:
            pass  # the next run reads the files again
        finally:
            if tmp is not None:
                with contextlib.suppress(OSError):
                    tmp.unlink()


__all__ = ["FORMAT", "PlayCache", "cache_file", "decoder_key"]
