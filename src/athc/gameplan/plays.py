"""A game plan's custom plays, each looked up where the game plan says it is.

A game plan names a custom play by a path: the play folder's own name, then
the play's path inside it (`PNFL\\Offense\\RL\\OR45RL01.ply`). A play folder can
have any name, so only the path inside it is looked up in the pool; a play
that is not at that path is not looked for anywhere else.

`find_plays` gives each custom play with the play file at its path;
`loaded_gameplan` is the game plan those play files make: every play's
category from its file, and the plays that cannot be used left out.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path, PureWindowsPath

from athc.fbpro98_gameplan import CustomPlayRef, GamePlan, PlayRef, SpecialSlot
from athc.fbpro98_play import PlayCategory, resolve_category
from athc.playpool import Play, PlayPool


class PlayProblem(Enum):
    """What is wrong with one custom play of a game plan."""

    MISSING = "missing"
    """No file at the saved path."""

    UNREADABLE = "unreadable"
    """The file at the saved path is not a play the pool could read."""

    WRONG_KIND = "wrong_kind"
    """A special play in a normal slot, or a normal play in a special slot."""

    WRONG_SIDE = "wrong_side"
    """A defensive play in an offensive game plan, or the reverse."""

    CATEGORY_CHANGED = "category_changed"
    """The play file's category is not the one the game plan saved."""


@dataclass(frozen=True, slots=True)
class PlanPlay:
    """One custom play of a game plan and the play file at its saved path."""

    ref: CustomPlayRef
    is_offense: bool
    """The game plan's side."""

    normal_slot: int | None
    """Its 0-based normal slot; None for a special play."""

    special_category: int | None
    """Its custom special slot's category (1-10); None for a normal play."""

    record: Play | None
    """The pool's play at the saved path; None when no play is there."""

    unreadable: bool = False
    """A file is at the saved path, but the pool could not read it."""

    @property
    def problem(self) -> PlayProblem | None:
        """The first thing wrong with the play, or None."""
        if self.record is None:
            return PlayProblem.UNREADABLE if self.unreadable else PlayProblem.MISSING
        play_file = self.record.play_file
        if play_file.is_special != (self.special_category is not None):
            return PlayProblem.WRONG_KIND
        if play_file.is_offensive != self.is_offense:
            return PlayProblem.WRONG_SIDE
        if self.file_category != self.saved_category:
            return PlayProblem.CATEGORY_CHANGED
        return None

    @property
    def usable(self) -> bool:
        """Whether the play file fits the slot: it is there, it is for the
        game plan's side, and it is a normal play in a normal slot or a
        special play of the slot's own category in a special one
        (docs/formats/pln.md section 3). A normal play whose category changed
        still fits: it counts as what its file says."""
        problem = self.problem
        if problem is PlayProblem.CATEGORY_CHANGED:
            return self.special_category is None
        return problem is None

    @property
    def saved_category(self) -> PlayCategory:
        """The category the game plan holds for the play: a normal play's
        saved category bytes, a special play's slot."""
        if self.special_category is not None:
            return resolve_category(int(self.is_offense), self.special_category, 0)
        ref = self.ref
        return resolve_category(
            ref.play_category, ref.special_category, ref.user_category
        )

    @property
    def file_category(self) -> PlayCategory | None:
        """The play file's own category; None when no play is at the path."""
        return None if self.record is None else self.record.category


def pool_path(filename: str, root_dir: Path) -> str | None:
    """The path inside the play folder `root_dir` that a game plan's saved
    `filename` names; None when it names a file outside it.

    A path with no drive is the play folder's own name, then the path inside
    it: the name is dropped, whatever it is, and a path with no folder is kept
    as it is. A path with a drive is the file's whole path (docs/formats/pln.md
    section 2.3), so it is inside only when it is under `root_dir`.
    """
    saved = PureWindowsPath(filename)
    if saved.drive:
        try:
            inside = saved.relative_to(PureWindowsPath(root_dir.resolve()))
        except ValueError:
            return None
        return str(inside)
    parts = saved.relative_to(saved.anchor).parts
    return "\\".join(parts[1:] if len(parts) > 1 else parts)


def find_play(
    ref: CustomPlayRef,
    pool: PlayPool,
    *,
    is_offense: bool,
    normal_slot: int | None = None,
    special_category: int | None = None,
) -> PlanPlay:
    """`ref` with the pool's play at its saved path."""
    path = pool_path(ref.filename, pool.root_dir)
    return PlanPlay(
        ref=ref,
        is_offense=is_offense,
        normal_slot=normal_slot,
        special_category=special_category,
        record=None if path is None else pool.find_by_path(path),
        unreadable=path is not None and pool.is_unreadable(path),
    )


def find_plays(gameplan: GamePlan, pool: PlayPool) -> list[PlanPlay]:
    """Every custom play of `gameplan` with the play file at its saved path:
    the normal slots in order, then the custom special slots by category. A
    stock play has no file, so it is not listed."""
    is_offense = gameplan.is_offense
    plays = [
        find_play(play, pool, is_offense=is_offense, normal_slot=slot)
        for slot, play in enumerate(gameplan.normal_plays)
        if isinstance(play, CustomPlayRef)
    ]
    plays.extend(
        find_play(play, pool, is_offense=is_offense, special_category=category)
        for category, play in zip(
            GamePlan.CUSTOM_SPECIAL_CATEGORIES,
            gameplan.custom_special_plays,
            strict=True,
        )
        if play is not None
    )
    return plays


def loaded_gameplan(gameplan: GamePlan, pool: PlayPool) -> GamePlan:
    """`gameplan` as its play files make it, in a copy: each normal custom
    play holds its play file's category, and a custom play that does not fit
    its slot (`PlanPlay.usable`) is left out. Stock plays are kept as they
    are."""
    normal_plays: list[PlayRef | None] = list(gameplan.normal_plays)
    special_plays = [
        SpecialSlot(custom=slot.custom, stock=slot.stock)
        for slot in gameplan.special_plays
    ]
    for play in find_plays(gameplan, pool):
        if play.normal_slot is not None:
            entry = _from_file(play) if play.usable else None
            normal_plays[play.normal_slot] = entry
        elif play.special_category is not None and not play.usable:
            special_plays[play.special_category - 1].custom = None
    return GamePlan(
        profile_type=gameplan.profile_type,
        normal_plays=normal_plays,
        special_plays=special_plays,
        audible=gameplan.audible,
        map_filename=gameplan.map_filename,
    )


def _from_file(play: PlanPlay) -> CustomPlayRef:
    """The play's entry with the category bytes of its play file."""
    assert play.record is not None  # a usable play has its file
    play_file = play.record.play_file
    return CustomPlayRef(
        filename=play.ref.filename,
        play_category=play_file.play_category,
        special_category=play_file.special_category,
        user_category=play_file.user_category,
    )


__all__ = [
    "PlanPlay",
    "PlayProblem",
    "find_play",
    "find_plays",
    "loaded_gameplan",
    "pool_path",
]
