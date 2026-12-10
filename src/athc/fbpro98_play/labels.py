"""A league's labels for the offense and defense play categories.

Leagues abbreviate the game's category names (PNFL: `PSR` for Pass Short Right,
`RunLeft` for defense Run Left). The labels come from the league's settings
file; this module only holds and validates them. Special categories have
no labels and always go by their game name.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from os import PathLike

from athc.errors import ConfigFileError, invalid, unknown_key
from athc.fbpro98_play.model import DefensiveCategory, OffensiveCategory, PlayCategory

StrPath = str | PathLike[str]


@dataclass(frozen=True, slots=True)
class CategoryLabels:
    """League label per offense / defense category. A category absent from its
    mapping has no label and goes by its game name. `CategoryLabels()` is a league
    with no labels."""

    offense: Mapping[OffensiveCategory, str] = field(default_factory=dict)
    defense: Mapping[DefensiveCategory, str] = field(default_factory=dict)

    @classmethod
    def from_tables(
        cls,
        offense: Mapping[str, object],
        defense: Mapping[str, object],
        path: StrPath | None = None,
    ) -> CategoryLabels:
        """Build from two game-name -> label tables (the `[categories.offense]`
        and `[categories.defense]` sections of league.toml). ConfigFileError,
        carrying `path` (the file the tables came from) when given, names every
        bad entry: first each key that is not a category of its side, then each
        label that is not a non-empty string, repeats within its side, or equals
        one of the side's category names."""
        names: list[str] = []
        values: list[str] = []
        offense_labels = _validate(
            "offense", offense, list(OffensiveCategory), names, values
        )
        defense_labels = _validate(
            "defense", defense, list(DefensiveCategory), names, values
        )
        if names or values:
            raise ConfigFileError(names + values, path)
        return cls(offense_labels, defense_labels)

    def label(self, category: PlayCategory) -> str:
        """The league label for `category`, else its game name."""
        if isinstance(category, OffensiveCategory):
            return self.offense.get(category, category.long)
        if isinstance(category, DefensiveCategory):
            return self.defense.get(category, category.long)
        return category.long

    def offense_by_label(self, label: str) -> OffensiveCategory | None:
        """The offense category the league calls `label`; None when none does."""
        return _by_label(self.offense, label)

    def defense_by_label(self, label: str) -> DefensiveCategory | None:
        """The defense category the league calls `label`; None when none does."""
        return _by_label(self.defense, label)


def _validate[C: PlayCategory](
    side: str,
    table: Mapping[str, object],
    members: Iterable[C],
    names: list[str],
    values: list[str],
) -> dict[C, str]:
    """`table`'s labels by category; each unknown key goes to `names`, each bad
    label to `values`."""
    section = f"categories.{side}"
    by_name = {m.long: m for m in members}
    result: dict[C, str] = {}
    used: set[str] = set()
    for name, value in table.items():
        member = by_name.get(name)
        if member is None:
            names.append(unknown_key(name, section))
        elif (
            not isinstance(value, str)
            or not value.strip()
            or value in by_name
            or value in used
        ):
            values.append(invalid(name, value, section))
        else:
            used.add(value)
            result[member] = value
    return result


def _by_label[C: PlayCategory](labels: Mapping[C, str], label: str) -> C | None:
    for member, value in labels.items():
        if value == label:
            return member
    return None
