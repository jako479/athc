"""`athc config` command group, and what its verbs share: the KEY and KEYWORD
matching and the file `path`, `edit` and `reveal` act on."""

from __future__ import annotations

from pathlib import Path

import click

from athc.cli import CONTEXT_SETTINGS, CommandGroup
from athc.config import LEAGUE_FILE, config_file, league_dir, resolve_league
from athc.gameplan.config import GAMEPLAN_RULES_FILE
from athc.profile.config import PROFILE_RULES_FILE
from athc.scheduler.config import SCHEDULER_RULES_FILE

# The settings `get` prints and `set` writes, in their canonical spelling.
KEYS = ("league", "path", "play_path", "team", "ppp_path")
# The league keywords `path`, `edit` and `reveal` take, and the file each names
# in the league's folder.
LEAGUE_FILES = {
    "league": LEAGUE_FILE,
    "gameplan": GAMEPLAN_RULES_FILE,
    "profile": PROFILE_RULES_FILE,
    "scheduler": SCHEDULER_RULES_FILE,
}
FILE_KEYWORDS = ("athc", *LEAGUE_FILES)
KEYWORD_HELP = (
    "Settings file: athc, league, gameplan, profile or scheduler (default: athc)."
)

# The \b line keeps Click from joining the examples into one line.
EXAMPLES = """Examples:

\b
  athc config set league PCFL
  athc config edit league
"""


@click.group(cls=CommandGroup, context_settings=CONTEXT_SETTINGS, epilog=EXAMPLES)
def config() -> None:
    """Show or change athc and league settings or rules.

    All live in your settings folder, %LOCALAPPDATA%\\athc.
    """


def _match(word: str, names: tuple[str, ...]) -> str | None:
    """The name `word` spells, without case, or None."""
    return next((name for name in names if name.casefold() == word.casefold()), None)


def _not_one_of(word: str, names: tuple[str, ...]) -> str:
    """Click's own `Choice` wording for a word that is none of `names`."""
    return click.Choice(names).get_invalid_choice_message(word, None)


def key_callback(ctx: click.Context, param: click.Parameter, value: str) -> str:
    """KEY matched without case; the canonical spelling is what `set` writes.

    A plain argument rather than a `Choice`, whose placeholder would list the
    keys in the usage line. Click adds the argument's own hint, `'KEY'`.
    """
    key = _match(value, KEYS)
    if key is None:
        raise click.BadParameter(_not_one_of(value, KEYS))
    return key


def keyword_callback(
    ctx: click.Context, param: click.Parameter, value: str | None
) -> str | None:
    """KEYWORD matched without case; None when it was left out."""
    if value is None:
        return None
    keyword = _match(value, FILE_KEYWORDS)
    if keyword is None:
        # Click's own hint for an optional argument would read '[KEYWORD]'.
        raise click.BadParameter(
            _not_one_of(value, FILE_KEYWORDS), param_hint="'KEYWORD'"
        )
    return keyword


def settings_file(keyword: str | None, league: str | None) -> Path:
    """The file `path`, `edit` and `reveal` act on: `athc.toml` for `athc` or
    no keyword, else the keyword's file in the league's folder. A named league
    must exist even with `athc`; a blank `--league` counts as not given, as in
    `resolve_league`. `athc.toml`'s names are not checked, so these still work
    for fixing it."""
    if keyword is None or keyword == "athc":
        if (league or "").strip():
            # Checked only: athc.toml has nothing per league.
            resolve_league(league, check=False)
        return config_file()
    return league_dir(resolve_league(league, check=False)) / LEAGUE_FILES[keyword]


from athc.cli.config import edit as edit  # noqa: E402  (registers the leaf command)
from athc.cli.config import get as get  # noqa: E402
from athc.cli.config import path as path  # noqa: E402
from athc.cli.config import reveal as reveal  # noqa: E402
from athc.cli.config import set as set  # noqa: E402
