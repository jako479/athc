"""`athc gameplan` command group."""

from __future__ import annotations

import click

from athc.cli import CONTEXT_SETTINGS, CommandGroup


@click.group(cls=CommandGroup, context_settings=CONTEXT_SETTINGS)
def gameplan() -> None:
    """Check and edit game plans (.pln)."""


from athc.cli.gameplan import check as check  # noqa: E402  (registers the leaf command)
from athc.cli.gameplan import create as create  # noqa: E402
from athc.cli.gameplan import find_play as find_play  # noqa: E402
from athc.cli.gameplan import list_normals as list_normals  # noqa: E402
from athc.cli.gameplan import list_specials as list_specials  # noqa: E402
from athc.cli.gameplan import replace_play as replace_play  # noqa: E402
from athc.cli.gameplan import set_normals as set_normals  # noqa: E402
from athc.cli.gameplan import set_specials as set_specials  # noqa: E402
