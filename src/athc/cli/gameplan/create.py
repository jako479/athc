"""`athc gameplan create` — a new .pln from a normals list and a specials list."""

from __future__ import annotations

import contextlib
from collections.abc import Sequence
from pathlib import Path

import click

from athc.cli import CONTEXT_SETTINGS, league_option, team_option
from athc.cli._files import is_folder
from athc.cli.gameplan import gameplan
from athc.cli.gameplan._common import (
    TEAM_HELP,
    build_pool,
    epilog,
    is_key,
    locate_key,
    parse_play_list,
    read_play_list,
    require_a_key,
    special_play_reasons,
    validate_special_play_list,
)
from athc.config import resolve_league
from athc.console import console
from athc.errors import ACCESS_DENIED, ALREADY_EXISTS, AthcError, error_line
from athc.fbpro98_gameplan import GamePlan, ProfileType, new_gameplan, write_gameplan
from athc.gameplan.config import load_config
from athc.gameplan.writer import (
    InvalidPlay,
    InvalidPlayListError,
    PlayLine,
    apply_normal_plays,
    apply_special_plays,
)
from athc.playpool import PlayPool
from athc.plural import count_noun

NORMAL_COUNT = GamePlan.NUMBER_NORMAL_PLAYS
SPECIAL_COUNT = len(GamePlan.CUSTOM_SPECIAL_CATEGORIES)
EXTENSION = ".pln"


def _game_plan(ctx: click.Context, param: click.Parameter, value: str) -> str:
    """A keyword, or a file: not `-`, since a .pln never goes to the console,
    and `.pln` (any case) or no extension. A folder passes, for the command to
    refuse in Windows' words."""
    if is_key(value) or is_folder(value):
        return value
    # An argument's hint is its bare name, as convert-pdb's give it.
    hint = f"'{param.human_readable_name}'"
    if value == "-":
        raise click.BadParameter("must be a file, not -.", ctx, param, param_hint=hint)
    suffix = Path(value).suffix
    if suffix and suffix.lower() != EXTENSION:
        raise click.BadParameter(
            f"must have a {EXTENSION} extension.", ctx, param, param_hint=hint
        )
    return value


@gameplan.command(
    name="create",
    context_settings=CONTEXT_SETTINGS,
    epilog=epilog(
        "athc gameplan create off1 normals.txt specials.txt",
        r"athc gameplan create plans\NEW-O1 normals.txt specials.txt",
    ),
)
@click.argument(
    "game_plan",
    callback=_game_plan,
    help="The new .pln file or a game plan keyword.",
)
@click.argument(
    "normals_file",
    type=click.Path(path_type=Path),
    help="Normal plays, one name per line.",
)
@click.argument(
    "specials_file",
    type=click.Path(path_type=Path),
    help="Special plays, one name per line.",
)
@click.option("-f", "--force", is_flag=True, help="Replace an existing game plan.")
@team_option(TEAM_HELP)
@league_option
@click.pass_context
def create(
    ctx: click.Context,
    game_plan: str,
    normals_file: Path,
    specials_file: Path,
    force: bool,
    team: str | None,
    league: str | None,
) -> None:
    """Create a game plan from two play lists.

    Any bad play stops it, and nothing is written.
    """
    require_a_key(team, [game_plan])
    if league is not None:
        resolve_league(league)  # a league that does not exist fails first
    key_side: ProfileType | None = None
    if is_key(game_plan):
        target = locate_key(game_plan, team, league).path
        key_side = (
            ProfileType.OFFENSE
            if game_plan.casefold().startswith("off")
            else ProfileType.DEFENSE
        )
    elif is_folder(game_plan):
        # There is no default name, so a folder is a folder given for a file.
        raise AthcError(ACCESS_DENIED, Path(game_plan))
    else:
        path = Path(game_plan)
        target = path if path.suffix else path.with_suffix(EXTENSION)
    # Before the lists, so a mistyped name fails first.
    if target.is_file() and not force:
        raise AthcError(f"{ALREADY_EXISTS} Use --force to replace it.", target)

    normals = parse_play_list(read_play_list(normals_file))
    if len(normals) > NORMAL_COUNT:
        raise AthcError(
            f"Too many plays ({len(normals)}). The most is {NORMAL_COUNT}.",
            normals_file,
        )
    # Each special play goes to its own category's slot, so a blank line means
    # nothing here.
    specials = [
        play for play in parse_play_list(read_play_list(specials_file)) if play.name
    ]
    if len(specials) > SPECIAL_COUNT:
        raise AthcError(
            f"Too many plays ({len(specials)}). The most is {SPECIAL_COUNT}.",
            specials_file,
        )
    if not specials and not any(play.name for play in normals):
        # No play decides the side.
        raise AthcError("No plays in either list.")

    config = load_config(league, rule_files=())  # no gameplan rules needed
    pool = build_pool(
        config.play_path, config.categories, rollout_margin=config.rollout_margin
    )
    side = _side(pool, [*normals, *specials]) if key_side is None else key_side
    gp = new_gameplan(side)
    normal_errors = _fill_normals(gp, normals, pool)
    special_errors = _fill_specials(gp, specials, pool)
    if normal_errors or special_errors:
        for invalid in normal_errors:
            console.fail(f"{normals_file}: line {invalid.line}: {invalid.reason}")
        for invalid in special_errors:
            console.fail(f"{specials_file}: line {invalid.line}: {invalid.reason}")
        ctx.exit(2)

    # Folders are made only now, and taken away again if the write fails, so a
    # run that fails leaves no folder behind.
    made = _missing_folders(target.parent)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        write_gameplan(gp, target)
    except (AthcError, OSError) as error:
        for folder in made:
            # One that was never made, or is not empty, stays as it is.
            with contextlib.suppress(OSError):
                folder.rmdir()
        console.fail(error_line(error))
        ctx.exit(2)
    normal_count = sum(1 for play in gp.normal_plays if play is not None)
    special_count = sum(1 for play in gp.custom_special_plays if play is not None)
    console.ok(
        f"{target}: created ({count_noun(normal_count, 'normal play')}, "
        f"{count_noun(special_count, 'special play')})"
    )


def _missing_folders(folder: Path) -> list[Path]:
    """The folders `mkdir(parents=True)` makes for `folder`, deepest first."""
    missing: list[Path] = []
    while not folder.exists() and folder.parent != folder:
        missing.append(folder)
        folder = folder.parent
    return missing


def _side(pool: PlayPool, plays: Sequence[PlayLine]) -> ProfileType:
    """The side of the first play found in the pool. When none is, every line
    fails as not in the pool, so either side will do."""
    for play in plays:
        if play.name and (record := pool.find_by_name(play.name)) is not None:
            if record.play_file.is_offensive:
                return ProfileType.OFFENSE
            return ProfileType.DEFENSE
    return ProfileType.OFFENSE


def _fill_normals(
    gp: GamePlan, plays: Sequence[PlayLine], pool: PlayPool
) -> list[InvalidPlay]:
    """Fill the normal slots; every bad line, a special play's saying it goes
    in the specials list in place of the writer's reason."""
    specials = special_play_reasons(plays, pool, hint="Put it in the specials list.")
    try:
        apply_normal_plays(gp, plays, pool)
    except InvalidPlayListError as error:
        return [
            InvalidPlay(invalid.line, specials.get(invalid.line, invalid.reason))
            for invalid in error.invalid_plays
        ]
    return []


def _fill_specials(
    gp: GamePlan, plays: Sequence[PlayLine], pool: PlayPool
) -> list[InvalidPlay]:
    """Fill the custom special slots; every bad line in line order: the list's
    own checks as set-specials makes them, then the writer's on the rest."""
    errors = validate_special_play_list(
        plays, pool, not_special_hint="Put it in the normals list."
    )
    flagged = {invalid.line for invalid in errors}
    try:
        apply_special_plays(
            gp, [play for play in plays if play.line not in flagged], pool
        )
    except InvalidPlayListError as error:
        errors.extend(error.invalid_plays)
    return sorted(errors, key=lambda invalid: invalid.line)
