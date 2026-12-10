"""The play pool cache: a run reads only the play files that are new or
changed, and the pool is the same with or without it."""

from __future__ import annotations

import contextlib
import datetime
import os
import pickle
import shutil
from pathlib import Path

import pytest

from athc.errors import FILE_NOT_FOUND
from athc.fbpro98_play import parse_play, read_play
from athc.playpool import PlayPool, read_play_pool
from athc.playpool.cache import PlayCache, cache_file, decoder_key
from athc.playpool.reader import _ply_entries
from tests.conftest import PNFL_LABELS
from tests.unit.fbpro98_play.conftest import build_ply
from tests.unit.playpool.conftest import PLAYS

# Two built offensive plays of the same size: a run and a pass.
RUN = 0x09
PASS = 0x03


def _write(path: Path, user_category: int) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(build_ply(user_category=user_category))
    return path


def _rewrite_keeping_time(path: Path, data: bytes, *, shift_ns: int = 0) -> None:
    """Replace `path`'s bytes, then set its modified time back (plus `shift_ns`)."""
    before = path.stat()
    path.write_bytes(data)
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns + shift_ns))


def _is_run(pool: PlayPool, name: str = "P") -> bool:
    play = pool.find_by_name(name)
    assert play is not None
    return play.category.is_run


def _cached(cache_dir: Path, root: Path) -> dict:
    with cache_file(cache_dir, root).open("rb") as f:
        return pickle.load(f)


def _summary(pool: PlayPool) -> tuple[list[dict[str, object]], list[str]]:
    plays = [*pool.offensive_plays, *pool.defensive_plays, *pool.special_plays]
    return [p.to_dict() for p in plays], pool.issues


# ── the pool is the same ──────────────────────────────────────────────────────


def test_pool_is_the_same_with_and_without_the_cache(
    tmp_path: Path, cache_dir: Path
) -> None:
    """Invalid, unreadable, misfiled and duplicate plays give the same issues on
    the run that fills the cache and on the run that uses it."""
    root = tmp_path / "plays"
    shutil.copytree(PLAYS, root)
    (root / "locked.ply").mkdir()  # unreadable: a folder by that name
    shutil.copy(root / "Offense" / "PSM" / "AF2AshtZ.ply", root / "Offense" / "PML")
    plain = _summary(read_play_pool(root, labels=PNFL_LABELS))
    filling = _summary(read_play_pool(root, labels=PNFL_LABELS, cache_dir=cache_dir))
    using = _summary(read_play_pool(root, labels=PNFL_LABELS, cache_dir=cache_dir))
    assert plain == filling == using
    assert any(i.endswith(" Skipped.") for i in plain[1])  # invalid and unreadable


def test_a_relative_pool_folder_keeps_relative_paths(
    tmp_path: Path, cache_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Only the cache file's name uses the resolved folder: a play cached from
    the absolute path comes back with the path this run gave."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "plays" / "bad.ply").parent.mkdir()
    (tmp_path / "plays" / "bad.ply").write_bytes(b"\x00")
    _write(tmp_path / "plays" / "sub" / "P.ply", RUN)
    read_play_pool(tmp_path / "plays", cache_dir=cache_dir)
    for _ in range(2):  # the absolute run's cache, then this run's
        pool = read_play_pool("plays", cache_dir=cache_dir)
        play = pool.find_by_name("P")
        assert play is not None and play.file_path == Path("plays/sub/P.ply")
        assert pool.issues == [
            f"{Path('plays/bad.ply')}: The play file is invalid or corrupted. Skipped."
        ]


def test_no_cache_dir_writes_nothing(tmp_path: Path, cache_dir: Path) -> None:
    _write(tmp_path / "P.ply", RUN)
    read_play_pool(tmp_path)
    assert not cache_dir.exists()


# ── what counts as changed ────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("shift_ns", "reread"),
    [(0, False), (100, True), (-100, True)],  # NTFS keeps time in 100 ns steps
)
def test_a_play_is_read_again_only_when_its_time_changed(
    tmp_path: Path, cache_dir: Path, shift_ns: int, reread: bool
) -> None:
    """Same size: the time alone decides, newer or older. Unchanged means the
    file is not read, so the cached (run) play still shows."""
    play = _write(tmp_path / "P.ply", RUN)
    assert _is_run(read_play_pool(tmp_path, cache_dir=cache_dir))
    _rewrite_keeping_time(play, build_ply(user_category=PASS), shift_ns=shift_ns)
    assert _is_run(read_play_pool(tmp_path, cache_dir=cache_dir)) is not reread


def test_a_play_is_read_again_when_its_size_changed(
    tmp_path: Path, cache_dir: Path
) -> None:
    play = _write(tmp_path / "P.ply", RUN)
    read_play_pool(tmp_path, cache_dir=cache_dir)
    pass_play = (PLAYS / "Offense" / "PSM" / "AF2AshtZ.ply").read_bytes()
    assert len(pass_play) != play.stat().st_size
    _rewrite_keeping_time(play, pass_play)
    assert not _is_run(read_play_pool(tmp_path, cache_dir=cache_dir))


def test_a_new_play_is_read(tmp_path: Path, cache_dir: Path) -> None:
    _write(tmp_path / "P.ply", RUN)
    read_play_pool(tmp_path, cache_dir=cache_dir)
    _write(tmp_path / "sub" / "Q.ply", PASS)
    pool = read_play_pool(tmp_path, cache_dir=cache_dir)
    assert not _is_run(pool, "Q")
    assert set(_cached(cache_dir, tmp_path)["plays"]) == {"P.ply", "sub/Q.ply"}


def test_a_deleted_play_leaves_the_pool_and_the_cache(
    tmp_path: Path, cache_dir: Path
) -> None:
    _write(tmp_path / "P.ply", RUN)
    _write(tmp_path / "Q.ply", PASS)
    read_play_pool(tmp_path, cache_dir=cache_dir)
    (tmp_path / "Q.ply").unlink()
    pool = read_play_pool(tmp_path, cache_dir=cache_dir)
    assert pool.find_by_name("Q") is None
    assert set(_cached(cache_dir, tmp_path)["plays"]) == {"P.ply"}


def test_an_unchanged_pool_does_not_rewrite_the_cache(
    tmp_path: Path, cache_dir: Path
) -> None:
    _write(tmp_path / "P.ply", RUN)
    read_play_pool(tmp_path, cache_dir=cache_dir)
    path = cache_file(cache_dir, tmp_path)
    os.utime(path, ns=(10**18, 10**18))
    read_play_pool(tmp_path, cache_dir=cache_dir)
    assert path.stat().st_mtime_ns == 10**18


# ── a cache that cannot be used is rebuilt ────────────────────────────────────


def _stale_cache(root: Path, play: Path, /, **changes: object) -> bytes:
    """A cache that claims `play` holds a pass play, its size and time
    matching, with `changes` applied; used as is, the pool would show a pass."""
    stat = play.stat()
    pass_play = parse_play(build_ply(user_category=PASS), play)
    payload: dict[str, object] = {
        "decoder": decoder_key(),
        "root": os.path.normcase(root.resolve()),
        "plays": {"P.ply": (stat.st_mtime_ns, stat.st_size, pass_play)},
    }
    payload.update(changes)
    return pickle.dumps(payload)


@pytest.mark.parametrize(
    "bad",
    [
        pytest.param(lambda root, play: b"not a pickle", id="corrupt"),
        pytest.param(lambda root, play: b"", id="empty"),
        pytest.param(
            lambda root, play: _stale_cache(root, play, decoder="another"),
            id="other-decoder",
        ),
        pytest.param(
            lambda root, play: _stale_cache(root, play, root=str(root / "other")),
            id="other-root",
        ),
        pytest.param(
            lambda root, play: _stale_cache(
                root, play, extra=datetime.date(2026, 10, 15)
            ),
            id="holds-another-class",
        ),
        pytest.param(
            lambda root, play: _stale_cache(root, play, plays={"P.ply": (1, 2)}),
            id="bad-entry",
        ),
        pytest.param(
            lambda root, play: _stale_cache(root, play, plays=[]),
            id="plays-not-a-dict",
        ),
        pytest.param(lambda root, play: pickle.dumps([1, 2]), id="not-a-dict"),
    ],
)
def test_an_unusable_cache_is_ignored_and_rebuilt(
    tmp_path: Path, cache_dir: Path, bad
) -> None:
    root = tmp_path / "plays"
    play = _write(root / "P.ply", RUN)
    path = cache_file(cache_dir, root)
    path.parent.mkdir(parents=True)
    path.write_bytes(bad(root, play))
    assert _is_run(read_play_pool(root, cache_dir=cache_dir))
    rebuilt = _cached(cache_dir, root)
    assert rebuilt["decoder"] == decoder_key()
    assert rebuilt["plays"]["P.ply"][2] == read_play(play)


def test_the_stale_cache_is_used_when_nothing_is_wrong(
    tmp_path: Path, cache_dir: Path
) -> None:
    """The other side of the test above: the same cache, unchanged, is used."""
    root = tmp_path / "plays"
    play = _write(root / "P.ply", RUN)
    path = cache_file(cache_dir, root)
    path.parent.mkdir(parents=True)
    path.write_bytes(_stale_cache(root, play))
    assert not _is_run(read_play_pool(root, cache_dir=cache_dir))


def test_the_decoder_key_follows_the_decoders_source(tmp_path: Path) -> None:
    """A change to the decoder's source gives a new key, so the old cache is
    ignored; a source that can't be read counts as empty."""
    source = tmp_path / "reader.py"
    source.write_text("one", encoding="utf-8")
    before = decoder_key([source])
    assert decoder_key([source]) == before
    assert decoder_key([source, tmp_path / "missing.py"]) == before
    source.write_text("two", encoding="utf-8")
    assert decoder_key([source]) != before
    assert decoder_key() == decoder_key()  # the real decoder: stable per run


def test_a_cache_folder_that_cannot_be_written_still_gives_the_pool(
    tmp_path: Path,
) -> None:
    blocker = tmp_path / "blocker"
    blocker.write_text("a file where the cache folder would go", encoding="utf-8")
    _write(tmp_path / "plays" / "P.ply", RUN)
    assert _is_run(read_play_pool(tmp_path / "plays", cache_dir=blocker))


def test_a_failed_write_leaves_no_temp_file(
    tmp_path: Path, cache_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Another run holding the cache open makes the rename fail."""

    def refuse(self: Path, target: Path) -> Path:
        raise PermissionError("in use")

    _write(tmp_path / "plays" / "P.ply", RUN)
    monkeypatch.setattr(Path, "replace", refuse)
    assert _is_run(read_play_pool(tmp_path / "plays", cache_dir=cache_dir))
    assert list((cache_dir / "playpool").iterdir()) == []


def test_each_pool_folder_has_its_own_cache_file(
    tmp_path: Path, cache_dir: Path
) -> None:
    _write(tmp_path / "a" / "P.ply", RUN)
    _write(tmp_path / "b" / "P.ply", PASS)
    assert _is_run(read_play_pool(tmp_path / "a", cache_dir=cache_dir))
    assert not _is_run(read_play_pool(tmp_path / "b", cache_dir=cache_dir))
    assert cache_file(cache_dir, tmp_path / "a") != cache_file(
        cache_dir, tmp_path / "b"
    )
    assert _is_run(read_play_pool(tmp_path / "a", cache_dir=cache_dir))


# ── the listing matches what glob("**/*.ply") matched ─────────────────────────


@pytest.mark.parametrize("relative", [False, True])
def test_listing_matches_glob(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, relative: bool
) -> None:
    """The listing finds exactly what `glob("**/*.ply")` found, a symlinked
    folder (when one can be made) included."""
    root = tmp_path / "plays"
    for name in ("a.ply", "x.PLY", ".ply", "b/c.ply", "b/d/e.ply", "odd.ply/in.ply"):
        _write(root / name, RUN)
    (root / "notes.txt").write_text("not a play", encoding="utf-8")
    (root / "b" / "f.ply.bak").write_bytes(b"")
    with contextlib.suppress(OSError):  # needs Developer Mode on Windows
        (root / "link").symlink_to(root / "b", target_is_directory=True)
    if relative:
        monkeypatch.chdir(root)
        root = Path()
    listed = sorted(Path(entry.path) for entry in _ply_entries(str(root)))
    assert listed == sorted(root.glob("**/*.ply"))


def test_listing_matches_any_case_and_recurses_into_ply_named_folders(
    tmp_path: Path, cache_dir: Path
) -> None:
    _write(tmp_path / "UPPER.PLY", RUN)
    _write(tmp_path / "odd.ply" / "inner.ply", RUN)
    pool = read_play_pool(tmp_path, cache_dir=cache_dir)
    assert pool.find_by_name("UPPER") is not None
    assert pool.find_by_name("inner") is not None
    assert pool.issues == [f"{tmp_path / 'odd.ply'}: Access is denied. Skipped."]


def test_a_broken_symlink_is_an_issue_as_before(
    tmp_path: Path, cache_dir: Path
) -> None:
    """Its size and time can't be had, so it is read without the cache and
    fails as it always did."""
    try:
        (tmp_path / "gone.ply").symlink_to(tmp_path / "missing.ply")
    except OSError:
        pytest.skip("creating a symlink needs Developer Mode on Windows")
    pool = read_play_pool(tmp_path, cache_dir=cache_dir)
    assert pool.issues == [f"{tmp_path / 'gone.ply'}: {FILE_NOT_FOUND} Skipped."]


def test_a_play_without_size_and_time_is_read_and_not_cached(
    tmp_path: Path, cache_dir: Path
) -> None:
    play = _write(tmp_path / "P.ply", RUN)
    cache = PlayCache(cache_dir, tmp_path)
    assert cache.read("P.ply", play, None) == read_play(play)
    cache.save()
    assert not cache_dir.exists()


def test_a_missing_pool_folder_is_an_empty_pool(
    tmp_path: Path, cache_dir: Path
) -> None:
    pool = read_play_pool(tmp_path / "missing", cache_dir=cache_dir)
    assert (pool.offensive_plays, pool.issues) == ([], [])
    assert not cache_dir.exists()
