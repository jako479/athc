"""In-memory data model for a play pool.

Typed play records that wrap a parsed .ply file, and the `PlayPool` that holds
them. A record's `category` comes from the play file (`play_file.category`, an
`fbpro98_play` enum member). The reader sets the attributes: offense `screen`
from the folder; `rollout`, `qb_run`, `pass_logic` and defense
`defensive_front` from the play file.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from os import PathLike
from pathlib import Path, PureWindowsPath

from athc.fbpro98_play import DefensiveFront, PlayCategory, PlayFile

StrPath = str | PathLike[str]


class PassLogic(Enum):
    """How an offensive pass play reads the field."""

    TIMED = "Timed"
    CHECK_RECEIVERS = "Check Receivers"


@dataclass(frozen=True, slots=True)
class Play:
    """A play: its name plus the parsed .ply file behind it."""

    name: str
    play_file: PlayFile

    @property
    def file_path(self) -> Path:
        return self.play_file.file_path

    @property
    def category(self) -> PlayCategory:
        """The play's category; `UNKNOWN_CATEGORY` if its special code is
        unrecognized."""
        return self.play_file.category

    @property
    def play_category(self) -> int:
        return self.play_file.play_category

    @property
    def special_category(self) -> int:
        return self.play_file.special_category

    @property
    def user_category(self) -> int:
        return self.play_file.user_category

    def _base_dict(self, *, relative_to: Path | None = None) -> dict[str, object]:
        file_path = self.file_path
        if relative_to is not None:
            file_path = file_path.relative_to(relative_to)
        return {
            "name": self.name,
            "file_path": file_path.as_posix(),
            "category": self.category.long,
            "play_category": self.play_category,
            "special_category": self.special_category,
            "user_category": self.user_category,
        }

    def to_dict(self, *, relative_to: Path | None = None) -> dict[str, object]:
        return self._base_dict(relative_to=relative_to)


@dataclass(frozen=True, slots=True)
class OffensivePlay(Play):
    """An offensive play: `screen` from the folder, the rest from the play file."""

    screen: bool = False
    rollout: bool = False
    qb_run: bool = False
    pass_logic: PassLogic | None = None

    def to_dict(self, *, relative_to: Path | None = None) -> dict[str, object]:
        result = self._base_dict(relative_to=relative_to)
        result["screen"] = self.screen
        result["rollout"] = self.rollout
        result["qb_run"] = self.qb_run
        result["pass_logic"] = self.pass_logic.value if self.pass_logic else None
        return result


@dataclass(frozen=True, slots=True)
class DefensivePlay(Play):
    """A defensive play: `defensive_front` from the play file, when it has one."""

    defensive_front: DefensiveFront | None = None

    def to_dict(self, *, relative_to: Path | None = None) -> dict[str, object]:
        result = self._base_dict(relative_to=relative_to)
        result["defensive_front"] = (
            self.defensive_front.value if self.defensive_front else None
        )
        return result


@dataclass(frozen=True, slots=True)
class SpecialPlay(Play):
    """A special play; adds no fields beyond the base."""


class PlayPool:
    """All plays under a root directory, indexed by name and by their path
    inside it, and split by side."""

    def __init__(self, root_dir: StrPath) -> None:
        self.root_dir = Path(root_dir)
        self.offensive_plays: list[OffensivePlay] = []
        self.defensive_plays: list[DefensivePlay] = []
        self.special_plays: list[SpecialPlay] = []
        # The reader's warnings, kept word for word so a caller like playpool
        # check can print and count them as findings.
        self.issues: list[str] = []
        self._plays_by_name: dict[str, Play] = {}
        self._plays_by_path: dict[str, Play] = {}
        self._unreadable: set[str] = set()

    def find_by_name(self, name: str) -> Play | None:
        """The play named `name` (any case); of several, the last one added."""
        return self._plays_by_name.get(name.upper())

    def find_by_path(self, path: StrPath) -> Play | None:
        """The play at `path` inside the pool, counted from its root (any case,
        either separator)."""
        return self._plays_by_path.get(_path_key(path))

    def is_unreadable(self, path: StrPath) -> bool:
        """Whether the file at `path` inside the pool is one the reader could
        not read as a play."""
        return _path_key(path) in self._unreadable

    def add(self, play: OffensivePlay | DefensivePlay | SpecialPlay) -> None:
        """File `play` under its side and index it by name (case-insensitive; a
        repeated name replaces the earlier entry in that index) and by its
        path inside the pool. ValueError when its file is not under the root."""
        if not isinstance(play, OffensivePlay | DefensivePlay | SpecialPlay):
            raise TypeError(f"not an offensive, defensive or special play: {play!r}")
        key = _path_key(self._inside(play.file_path))
        if isinstance(play, OffensivePlay):
            self.offensive_plays.append(play)
        elif isinstance(play, DefensivePlay):
            self.defensive_plays.append(play)
        else:
            self.special_plays.append(play)
        self._plays_by_name[play.name.upper()] = play
        self._plays_by_path[key] = play

    def add_unreadable(self, file_path: StrPath) -> None:
        """Note a file under the root that could not be read as a play."""
        self._unreadable.add(_path_key(self._inside(Path(file_path))))

    def _inside(self, file_path: Path) -> Path:
        try:
            return file_path.relative_to(self.root_dir)
        except ValueError:
            raise ValueError(f"{file_path} is not in {self.root_dir}") from None


def _path_key(path: StrPath) -> str:
    """`path` as the pool's path index spells it: either separator, any case."""
    return "/".join(PureWindowsPath(path).parts).casefold()


__all__ = [
    "DefensivePlay",
    "OffensivePlay",
    "PassLogic",
    "Play",
    "PlayPool",
    "SpecialPlay",
]
