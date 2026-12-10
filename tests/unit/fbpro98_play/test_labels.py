"""Unit tests for CategoryLabels: a league's offense/defense category labels."""

from __future__ import annotations

from pathlib import Path

import pytest

from athc.errors import ConfigFileError
from athc.fbpro98_play import (
    CategoryLabels,
    DefensiveCategory,
    OffensiveCategory,
    SpecialOffensiveCategory,
)

OFFENSE = {"Run Right": "RR", "Pass Short Right": "PSR"}
DEFENSE = {"Run Right": "RunRight", "Pass Short": "PassShort"}


def test_from_tables_maps_game_names_to_members() -> None:
    labels = CategoryLabels.from_tables(OFFENSE, DEFENSE)
    assert labels.offense == {
        OffensiveCategory.RUN_RIGHT: "RR",
        OffensiveCategory.PASS_SHORT_RIGHT: "PSR",
    }
    assert labels.defense == {
        DefensiveCategory.RUN_RIGHT: "RunRight",
        DefensiveCategory.PASS_SHORT: "PassShort",
    }


def test_label_is_league_label_else_game_name() -> None:
    labels = CategoryLabels.from_tables(OFFENSE, DEFENSE)
    assert labels.label(OffensiveCategory.RUN_RIGHT) == "RR"
    assert labels.label(OffensiveCategory.PASS_LONG_LEFT) == "Pass Long Left"
    assert labels.label(DefensiveCategory.RUN_RIGHT) == "RunRight"
    assert labels.label(DefensiveCategory.PASS_LONG) == "Pass Long"
    assert labels.label(SpecialOffensiveCategory.PUNT) == "Punt"


def test_no_labels_uses_game_names_everywhere() -> None:
    labels = CategoryLabels()
    assert labels.label(OffensiveCategory.RUN_RIGHT) == "Run Right"
    assert labels.offense_by_label("Run Right") is None
    assert labels.offense_by_label("RR") is None


def test_by_label_resolves_within_its_side() -> None:
    labels = CategoryLabels.from_tables(OFFENSE, DEFENSE)
    assert labels.offense_by_label("PSR") is OffensiveCategory.PASS_SHORT_RIGHT
    assert labels.defense_by_label("PassShort") is DefensiveCategory.PASS_SHORT
    assert labels.offense_by_label("PassShort") is None
    assert labels.defense_by_label("PSR") is None
    # A game name is not a label.
    assert labels.offense_by_label("Pass Short Right") is None


def test_same_label_on_both_sides_is_allowed() -> None:
    labels = CategoryLabels.from_tables({"Run Right": "RR"}, {"Run Right": "RR"})
    assert labels.offense_by_label("RR") is OffensiveCategory.RUN_RIGHT
    assert labels.defense_by_label("RR") is DefensiveCategory.RUN_RIGHT


def test_label_may_equal_the_other_sides_game_name() -> None:
    labels = CategoryLabels.from_tables({}, {"Run Right": "Pass Short Right"})
    assert labels.defense_by_label("Pass Short Right") is DefensiveCategory.RUN_RIGHT


@pytest.mark.parametrize(
    ("offense", "defense", "message"),
    [
        (
            {"Run Rite": "RR"},
            {},
            "Unknown key 'Run Rite' in section 'categories.offense'.",
        ),
        (
            {},
            {"Pass Short Right": "PSR"},
            "Unknown key 'Pass Short Right' in section 'categories.defense'.",
        ),
        (
            {"Run Right": 1},
            {},
            "Invalid 'Run Right=1' in section 'categories.offense'.",
        ),
        (
            {"Run Right": ""},
            {},
            "Invalid 'Run Right=' in section 'categories.offense'.",
        ),
        (
            {"Run Right": " "},
            {},
            "Invalid 'Run Right= ' in section 'categories.offense'.",
        ),
        (
            {"Run Right": "Run Left"},
            {},
            "Invalid 'Run Right=Run Left' in section 'categories.offense'.",
        ),
        (
            {},
            {"Run Right": "Pass Long"},
            "Invalid 'Run Right=Pass Long' in section 'categories.defense'.",
        ),
        (
            {"Run Right": "X", "Run Left": "X"},
            {},
            "Invalid 'Run Left=X' in section 'categories.offense'.",
        ),
    ],
)
def test_from_tables_rejects(
    offense: dict[str, object], defense: dict[str, object], message: str
) -> None:
    with pytest.raises(ConfigFileError) as exc:
        CategoryLabels.from_tables(offense, defense)
    assert str(exc.value) == message


def test_from_tables_names_every_problem_names_first() -> None:
    with pytest.raises(ConfigFileError) as exc:
        CategoryLabels.from_tables({"Run Right": "", "Run Rite": "RR"}, {"Nope": "x"})
    assert exc.value.errors == [
        "Unknown key 'Run Rite' in section 'categories.offense'.",
        "Unknown key 'Nope' in section 'categories.defense'.",
        "Invalid 'Run Right=' in section 'categories.offense'.",
    ]


def test_from_tables_names_the_file() -> None:
    with pytest.raises(ConfigFileError) as exc:
        CategoryLabels.from_tables({"Nope": "x"}, {}, Path("league.toml"))
    assert str(exc.value) == (
        "league.toml: Unknown key 'Nope' in section 'categories.offense'."
    )
    assert exc.value.path == Path("league.toml")
