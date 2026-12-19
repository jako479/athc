"""The steps the commands that write a page from the league's season share:
the check of `OUTPUT`, reading the league's `.lge` and `.dat`, the `FAIL`
line for a `.dat` that does not fit, and writing and opening the page."""

from __future__ import annotations

import webbrowser
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import click

from athc.cli._files import is_folder, resolve_output
from athc.config import LEAGUE_FILE, LEAGUE_PATH_KEY, load_league_config, not_set_line
from athc.console import console
from athc.errors import ConfigFileError, FileFormatError
from athc.fbpro98_lge import LgeFile, read_lge
from athc.fbpro98_standings import (
    StandingsError,
    TeamTouchdownRecord,
    touchdown_records,
)
from athc.fbpro98_stats import read_stats

PAGE_EXTENSIONS = (".html", ".htm")


def page_output(
    *, dash: bool
) -> Callable[[click.Context, click.Parameter, str | None], str | None]:
    """The Click callback for an OUTPUT that is a page: a folder, or a name
    with no extension (it gets `.html`), passes as given, and so does `-`
    with `dash`; anything else must be an HTML page."""

    def callback(
        ctx: click.Context, param: click.Parameter, value: str | None
    ) -> str | None:
        if value is None or (dash and value == "-"):
            return value
        if value != "-" and (is_folder(value) or not Path(value).suffix):
            return value
        if Path(value).suffix.lower() not in PAGE_EXTENSIONS:
            # An argument's hint is its bare name, as convert-pdb's give it.
            raise click.BadParameter(
                f"must have a {' or '.join(PAGE_EXTENSIONS)} extension.",
                ctx,
                param,
                param_hint=f"'{param.human_readable_name}'",
            )
        return value

    return callback


@dataclass(frozen=True, slots=True)
class LeagueSeason:
    """A league's season as its files have it."""

    name: str
    """The league's name."""

    dat: Path
    """The `.dat` read, for the `FAIL` line when it does not fit the `.lge`."""

    lge: LgeFile
    touchdowns: list[TeamTouchdownRecord]
    """One record per team, counted from the `.dat`."""


def read_league_season(league: str | None) -> LeagueSeason:
    """The league's `.lge` and the touchdown records of its `.dat`, from the
    folder `path` names in its league.toml.

    Raises:
        ConfigFileError: `path` is not set.
    """
    config = load_league_config(league)
    folder = config.path(LEAGUE_PATH_KEY)
    if folder is None:
        raise ConfigFileError(not_set_line("path"), config.dir / LEAGUE_FILE)
    lge = read_lge(config.name, folder)
    stats = read_stats(config.name, folder)
    return LeagueSeason(
        name=config.name,
        dat=folder / f"{config.name}.dat",
        lge=lge,
        touchdowns=list(touchdown_records(stats)),
    )


@contextmanager
def dat_must_fit(season: LeagueSeason) -> Iterator[None]:
    """Around what ranks the season: the two files not fitting together (a
    record for a team the `.lge` does not have) is a `FAIL` line, never a
    traceback. The `.lge` parsed, so the `.dat` is the one to name."""
    try:
        yield
    except StandingsError as error:
        raise FileFormatError(error.args[0], season.dat) from error


def write_page(html: str, output: str | None, default: Path) -> None:
    """Write the page where `output` says (`default` when none is given),
    replacing one and creating missing folders, open it in the browser and
    print its `OK` line."""
    path = resolve_output(output, default, PAGE_EXTENSIONS[0])
    path.parent.mkdir(parents=True, exist_ok=True)
    # Text mode: the page's lines end as the system's text files do.
    path.write_text(html, encoding="utf-8")
    webbrowser.open(path.resolve().as_uri())
    console.ok(f"{path}: written")
