"""convert-pdb config: `[convert-pdb]` in `athc.toml`, laid over key by key by
the same table in the league's `league.toml` (`layered_settings`), and, from
the league folder, the play pool settings (`[playpool]`) and the category
labels.

`play_path` locates the play pool used to classify and tag plays, read with
the league's `rollout_margin`. The settings
are the three workbook options; `[convert-pdb.category_order]`, which lists per
side the categories the workbook shows and the order they sort in (the row
order within each team and the Options sheet lists the sort macros use), named
by the league's labels from `league.toml` (the game name where the league has
none); and `deleted_plays`, plays removed from the pool whose stat lines are
skipped quietly instead of warning "Play file not found". Every key is
optional: a missing list is empty (nothing of that type exported).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import TypeIs

from athc.config import (
    CONFIG_FILE,
    LEAGUE_FILE,
    ConfigFileError,
    Layered,
    config_file,
    layered_settings,
    load_league_config,
    not_set_line,
    resolve_league,
)
from athc.fbpro98_play import (
    CategoryLabels,
    DefensiveCategory,
    OffensiveCategory,
    PlayCategory,
)
from athc.pdbtoexcel.pdb import PLAY_DATA
from athc.playpool.reader import ROLLOUT_MARGIN

PACKAGE_DIR = Path(__file__).resolve().parent
SECTION = "convert-pdb"

ORDER_TABLE = "category_order"
DELETED_KEY = "deleted_plays"
# The workbook options and what a missing one is.
_OPTIONS: Mapping[str, bool] = {
    "calculate_percentages": True,
    "include_category_worksheets": False,
    "exclude_sacks_from_pass_attempts": True,
}
# [convert-pdb.category_order] key -> the PDB play type its list orders.
_ORDER_KEYS: Mapping[str, PLAY_DATA.PLAY_TYPE] = {
    "run": PLAY_DATA.PLAY_TYPE.RUN,
    "pass": PLAY_DATA.PLAY_TYPE.PASS,
    "defense": PLAY_DATA.PLAY_TYPE.DEFENSE,
}

type CategoryOrder = Mapping[PLAY_DATA.PLAY_TYPE, tuple[PlayCategory, ...]]


def empty_category_order() -> CategoryOrder:
    """No categories listed for any play type (nothing exported)."""
    return dict.fromkeys(_ORDER_KEYS.values(), ())


@dataclass(frozen=True, slots=True)
class Config:
    play_path: str = ""
    # The file deleted_plays came from, for the stale-entry warning.
    deleted_plays_file: Path = Path(CONFIG_FILE)
    calculate_percentages: bool = True
    include_category_worksheets: bool = False
    exclude_sacks_from_pass_attempts: bool = True
    category_order: CategoryOrder = field(default_factory=empty_category_order)
    categories: CategoryLabels = field(default_factory=CategoryLabels)
    deleted_plays: frozenset[str] = (
        frozenset()
    )  # as written; matched case-insensitively
    rollout_margin: int = ROLLOUT_MARGIN


def get_runtime_path(filename: str) -> Path:
    return PACKAGE_DIR / "resources" / filename


def load_config(league: str | None = None) -> Config:
    """Locate the play pool and read the settings.

    `play_path`, `rollout_margin` and the category labels come from the league
    folder (LeagueError when no league can be resolved); a league without
    `play_path` is a ConfigFileError. The settings are `[convert-pdb]` of
    `athc.toml` with the league's `[convert-pdb]` laid over it; a missing key
    keeps its default. The problems met reading them, then every bad value in
    file order, are one ConfigFileError, a line each naming the file it came
    from."""
    # athc.toml's unknown names are left to the settings' problems, so they
    # come out with its bad values, whether or not --league named the league.
    cfg = load_league_config(resolve_league(league, check=False))
    play_path = cfg.path("play_path")
    if play_path is None:
        raise ConfigFileError(not_set_line("play_path"), cfg.dir / LEAGUE_FILE)
    settings = layered_settings(SECTION, cfg)
    bad: list[str] = []
    options = dict(_OPTIONS)
    order = empty_category_order()
    deleted: frozenset[str] = frozenset()
    # Unknown keys are skipped: the readers already put them in a problem line.
    for key, value in settings.values.items():  # file order
        if key in options:
            if isinstance(value, bool):
                options[key] = value
            else:
                bad.append(settings.invalid(key))
        elif key == ORDER_TABLE:
            order = _category_order(settings, cfg.categories, bad)
        elif key == DELETED_KEY:
            if _strings(value):
                deleted = frozenset(value)
            else:
                bad.append(settings.invalid(key))
    if settings.problems or bad:
        raise ConfigFileError([*settings.problems, *bad])
    return Config(
        play_path=str(play_path),
        deleted_plays_file=settings.sources.get((DELETED_KEY,), config_file()),
        calculate_percentages=options["calculate_percentages"],
        include_category_worksheets=options["include_category_worksheets"],
        exclude_sacks_from_pass_attempts=options["exclude_sacks_from_pass_attempts"],
        category_order=order,
        categories=cfg.categories,
        deleted_plays=deleted,
        rollout_margin=cfg.rollout_margin,
    )


def _strings(value: object) -> TypeIs[list[str]]:
    return isinstance(value, list) and all(isinstance(v, str) for v in value)


def _category_order(
    settings: Layered, labels: CategoryLabels, problems: list[str]
) -> CategoryOrder:
    """`[convert-pdb.category_order]`: each of `run`, `pass` and `defense` a
    list of that side's category names under `labels` (a labeled category by
    its label, an unlabeled one by its game name), none repeated; a missing
    list is empty. Each bad value goes to `problems`, in file order."""
    order = dict(empty_category_order())
    table = settings.values[ORDER_TABLE]
    if not isinstance(table, Mapping):
        problems.append(settings.invalid(ORDER_TABLE))
        return order
    offense = {labels.label(c): c for c in OffensiveCategory}
    # Per key: the names that belong in its list.
    valid: dict[str, Mapping[str, PlayCategory]] = {
        "run": {n: c for n, c in offense.items() if c.is_run},
        "pass": {n: c for n, c in offense.items() if c.is_pass},
        "defense": {labels.label(c): c for c in DefensiveCategory},
    }
    for key, value in table.items():  # file order
        play_type = _ORDER_KEYS.get(key)
        if play_type is None:
            continue
        members = _resolve(value, valid[key])
        if members is None:
            problems.append(settings.invalid(ORDER_TABLE, key))
        else:
            order[play_type] = members
    return order


def _resolve(
    names: object, valid: Mapping[str, PlayCategory]
) -> tuple[PlayCategory, ...] | None:
    """`names` as their categories; None when it is not a list of names
    `valid` holds, each once."""
    if not _strings(names):
        return None
    members: list[PlayCategory] = []
    for name in names:
        member = valid.get(name)
        if member is None or member in members:
            return None
        members.append(member)
    return tuple(members)
