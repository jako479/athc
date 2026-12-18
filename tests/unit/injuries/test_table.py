"""The injured players' rows and the table, on rosters built in code."""

from __future__ import annotations

from collections.abc import Sequence

import pytest

from athc.fbpro98_lge import Record, RosterPlayer, Team
from athc.fbpro98_pyr import Injury, Player, Position, Ratings
from athc.injuries import (
    NO_INJURIES,
    POSITION_ORDER,
    UNKNOWN_INJURY,
    Row,
    injured_rows,
    name_width,
    player_name,
    render,
)
from tests.unit.fbpro98_lge.conftest import build_empty_roster

NAMES = ["Sore knee", "Broken leg", "Sprained ankle"]
"""Injury names for the tests: the column is 14 wide."""

Slots = Sequence[int | None]


def _player(
    player_id: int,
    position: Position,
    points: int = 0,
    *,
    endurance: int = 90,
    injury: int = 0,
    first: str = "Al",
    last: str | None = None,
) -> Player:
    def ratings() -> Ratings:
        return Ratings(50, 50, 50, endurance, 50, 50, 50, 50)

    return Player(
        id=player_id,
        first_name=first,
        last_name=f"P{player_id}" if last is None else last,
        position=position,
        group=0,
        years=1,
        injury=Injury(level=points, injury=injury, week=0),
        height=0,
        weight=0,
        potential=ratings(),
        actual=ratings(),
        skin_color=0,
        nfl_team=0,
        nfl_jersey=0,
        unknown=bytes(3),
    )


def _team(
    *,
    assigned: Slots = (),
    open_active: Slots = (),
    open_inactive: Slots = (),
    injured_reserve: Slots = (),
) -> Team:
    """A team whose first slots of each status hold these player ids; None
    leaves a slot empty."""
    roster = build_empty_roster(1)
    for group, ids in (
        (roster.assigned, assigned),
        (roster.open_active, open_active),
        (roster.open_inactive, open_inactive),
        (roster.injured_reserve, injured_reserve),
    ):
        for index, player_id in enumerate(ids):
            if player_id is not None:
                group[index] = RosterPlayer(player_id=player_id, jersey=0)
    return Team("Denver", "Broncos", Record(0, 0, 0, 0, 0), roster)


def _by_id(*players: Player) -> dict[int, Player]:
    return {player.id: player for player in players}


def test_constants() -> None:
    assert UNKNOWN_INJURY == "Unknown"
    assert NO_INJURIES == "No injured players."
    P = Position
    assert POSITION_ORDER == (
        *(P.QB, P.HB, P.FB, P.WR, P.TE, P.C, P.G, P.T),
        *(P.DT, P.DE, P.LB, P.CB, P.S, P.K, P.P),
    )


def test_only_injured_players_listed() -> None:
    players = _by_id(
        _player(100, Position.LB, 1),
        _player(101, Position.LB, 0),
        _player(102, Position.LB, 200),
    )
    team = _team(assigned=[100, 101, 102])

    rows = injured_rows(team, players, NAMES)

    assert [row.name for row in rows] == ["Al P100", "Al P102"]


def test_no_injured_players_no_rows() -> None:
    players = _by_id(_player(100, Position.QB, 0))

    assert injured_rows(_team(assigned=[100]), players, NAMES) == []


def test_rows_follow_position_order() -> None:
    players = _by_id(
        _player(100, Position.P, 10),
        _player(101, Position.QB, 10),
        _player(102, Position.DE, 10),
        _player(103, Position.DT, 10),
    )
    team = _team(assigned=[100, 101, 102, 103])

    rows = injured_rows(team, players, NAMES)

    assert [row.position for row in rows] == ["QB1", "DT1", "DE1", "P1"]


def test_depth_counts_assigned_then_open_active() -> None:
    players = _by_id(
        _player(100, Position.WR, 10),
        _player(101, Position.TE, 10),
        _player(102, Position.WR, 10),
        _player(103, Position.WR, 10),
        _player(104, Position.WR, 10),
        _player(105, Position.WR, 10),
    )
    # Assigned slots 6 and 8, a TE between them.
    team = _team(
        assigned=[None, None, None, None, None, 100, 101, 102],
        open_active=[103],
        open_inactive=[104],
        injured_reserve=[105],
    )

    rows = injured_rows(team, players, NAMES)

    assert [(row.position, row.slot) for row in rows] == [
        ("WR1", "A"),
        ("WR2", "A"),
        ("WR3", "O"),
        ("WR", "I"),
        ("WR", "IF"),
        ("TE1", "A"),
    ]


def test_two_digit_depth_fills_the_pos_column() -> None:
    """The widest Pos: ten receivers through Assigned slots 6-10 and the
    first five Open Active slots, the tenth injured."""
    players = _by_id(
        *(_player(100 + n, Position.WR, 10 if n == 9 else 0) for n in range(10))
    )
    team = _team(
        assigned=[None, None, None, None, None, 100, 101, 102, 103, 104],
        open_active=[105, 106, 107, 108, 109],
    )

    rows = injured_rows(team, players, NAMES)
    _, _, line = render(rows, name_width=7, injury_names=NAMES)

    assert line == "Al P109  WR10  O        10  Sore knee       P-1      OK"


def test_depth_counts_healthy_players() -> None:
    players = _by_id(_player(100, Position.CB, 0), _player(101, Position.CB, 10))
    team = _team(assigned=[100], open_active=[101])

    rows = injured_rows(team, players, NAMES)

    assert [row.position for row in rows] == ["CB2"]


def test_slot_labels() -> None:
    players = _by_id(
        _player(100, Position.QB, 10),
        _player(101, Position.HB, 10),
        _player(102, Position.FB, 10),
        _player(103, Position.WR, 10),
    )
    team = _team(
        assigned=[100], open_active=[101], open_inactive=[102], injured_reserve=[103]
    )

    rows = injured_rows(team, players, NAMES)

    assert [(row.position, row.slot) for row in rows] == [
        ("QB1", "A"),
        ("HB1", "O"),
        ("FB", "I"),
        ("WR", "IF"),
    ]


def test_position_rows_go_assigned_open_inactive_then_reserve() -> None:
    players = _by_id(*(_player(100 + n, Position.LB, 10) for n in range(6)))
    team = _team(
        injured_reserve=[None, 100],
        open_inactive=[101],
        open_active=[None, None, 102],
        assigned=[103, None, 104],
    )

    rows = injured_rows(team, players, NAMES)

    assert [(row.name, row.position, row.slot) for row in rows] == [
        ("Al P103", "LB1", "A"),
        ("Al P104", "LB2", "A"),
        ("Al P102", "LB3", "O"),
        ("Al P101", "LB", "I"),
        ("Al P100", "LB", "IF"),
    ]


def test_injury_name_from_list() -> None:
    players = _by_id(_player(100, Position.QB, 10, injury=1))

    (row,) = injured_rows(_team(assigned=[100]), players, NAMES)

    assert row.injury == "Broken leg"


@pytest.mark.parametrize(
    ("injury", "name"),
    [(2, "Sprained ankle"), (3, "Unknown"), (255, "Unknown")],
    ids=["last name", "one past the list", "far past the list"],
)
def test_injury_past_the_list_is_unknown(injury: int, name: str) -> None:
    players = _by_id(_player(100, Position.QB, 10, injury=injury))

    (row,) = injured_rows(_team(assigned=[100]), players, NAMES)

    assert row.injury == name


def test_empty_injury_name_is_unknown() -> None:
    players = _by_id(_player(100, Position.QB, 10, injury=1))

    (row,) = injured_rows(_team(assigned=[100]), players, ["Sore knee", ""])

    assert row.injury == "Unknown"


def test_score_current_and_after() -> None:
    players = _by_id(_player(100, Position.QB, 140, endurance=90))

    (row,) = injured_rows(_team(assigned=[100]), players, NAMES)

    # 140 at EN 90: 2 weeks; 20 left after healing 120: 1 week.
    assert (row.score, row.current, row.after) == (140, "P-2", "P-1")


def test_heals_to_ok() -> None:
    players = _by_id(_player(100, Position.QB, 120, endurance=90))

    (row,) = injured_rows(_team(assigned=[100]), players, NAMES)

    assert (row.current, row.after) == ("P-1", "OK")


def test_after_uses_actual_endurance() -> None:
    player = _player(100, Position.QB, 200, endurance=90)
    player.potential.endurance = 30

    (row,) = injured_rows(_team(assigned=[100]), _by_id(player), NAMES)

    # Actual EN 90 heals 120, leaving 80; potential EN 30 would leave 170.
    assert (row.current, row.after) == ("Q-2", "P-1")


@pytest.mark.parametrize(
    ("slots", "after"),
    [
        ({"assigned": [100]}, "Q-2"),
        ({"open_active": [100]}, "Q-2"),
        ({"open_inactive": [100]}, "Q-2"),
        ({"injured_reserve": [100]}, "P-2"),
    ],
    ids=["assigned", "open active", "open inactive", "injured reserve"],
)
def test_reserve_heals_more(slots: dict[str, Slots], after: str) -> None:
    players = _by_id(_player(100, Position.QB, 285, endurance=90))

    (row,) = injured_rows(_team(**slots), players, NAMES)

    # 285 at EN 90: Q-3. Healing 120 leaves 165 (Q-2); on IR 135 leaves 150 (P-2).
    assert (row.current, row.after) == ("Q-3", after)


def test_career_ending_stays() -> None:
    players = _by_id(_player(100, Position.QB, 9999, endurance=99))

    (row,) = injured_rows(_team(injured_reserve=[100]), players, NAMES)

    assert (row.score, row.current, row.after) == (9999, "CEI", "CEI")


@pytest.mark.parametrize(
    ("first", "last", "name"),
    [
        ("DJ", "Scafie ", "DJ Scafie"),
        (" Joe", "Burrow", "Joe Burrow"),
        ("Pele", "", "Pele"),
        ("", "Smith", "Smith"),
        ("Pele", "  ", "Pele"),
    ],
    ids=["trailing space", "leading space", "no last", "no first", "blank last"],
)
def test_player_name_trims(first: str, last: str, name: str) -> None:
    assert player_name(_player(100, Position.QB, first=first, last=last)) == name


@pytest.mark.parametrize(
    ("longest", "width"),
    [(3, 4), (4, 4), (5, 5)],
    ids=["shorter than Name", "as long as Name", "longer than Name"],
)
def test_name_width(longest: int, width: int) -> None:
    players = [
        _player(100, Position.QB, first="A", last=""),
        _player(101, Position.QB, first="B" * longest, last=""),
    ]

    assert name_width(players) == width


def test_name_width_counts_trimmed_names() -> None:
    players = [_player(100, Position.QB, first="DJ", last="Scafie ")]

    assert name_width(players) == len("DJ Scafie")


def test_name_width_no_players() -> None:
    assert name_width([]) == len("Name")


def test_missing_player_raises_key_error() -> None:
    players = _by_id(_player(100, Position.QB, 10))

    with pytest.raises(KeyError) as caught:
        injured_rows(_team(assigned=[100, 101]), players, NAMES)

    assert caught.value.args == (101,)


def test_render_exact_lines() -> None:
    rows = [
        Row("Joe Burrow", "QB1", "A", 300, "Sore knee", "Q-3", "Q-2"),
        Row("Al Li", "LB", "IF", 9999, "Sprained ankle", "CEI", "CEI"),
    ]

    lines = render(rows, name_width=10, injury_names=NAMES)

    assert lines == [
        "Name        Pos   Slot  Score  Injury          Current  After",
        "----------  ----  ----  -----  --------------  -------  -----",
        "Joe Burrow  QB1   A       300  Sore knee       Q-3      Q-2",
        "Al Li       LB    IF     9999  Sprained ankle  CEI      CEI",
    ]


@pytest.mark.parametrize(
    ("names", "dashes"),
    [
        (["Hip", "Turf toe"], 8),
        (["Hip", "Sore ne"], 7),
        (["Hip", "Sore n"], 7),
        ([], 7),
    ],
    ids=["longer than Unknown", "as long as Unknown", "shorter", "no names"],
)
def test_injury_column_at_least_unknown(names: list[str], dashes: int) -> None:
    rows = [Row("Al Li", "LB", "IF", 1, UNKNOWN_INJURY, "P-1", "OK")]

    _, dash_line, row = render(rows, name_width=5, injury_names=names)

    assert dash_line.split("  ")[4] == "-" * dashes
    assert row == f"Al Li  LB    IF        1  {'Unknown':<{dashes}}  P-1      OK"


def test_name_column_as_wide_as_longest_in_league() -> None:
    burrow = _player(100, Position.QB, 300, injury=0, first="Joe", last="Burrow")
    longer = _player(101, Position.QB, 0, first="Christopher", last="Longname")
    players = _by_id(burrow, longer)
    team = _team(assigned=[100])  # the longer name is on no roster here

    rows = injured_rows(team, players, NAMES)
    lines = render(rows, name_width=name_width(players.values()), injury_names=NAMES)

    assert lines == [
        "Name                  Pos   Slot  Score  Injury          Current  After",
        "--------------------  ----  ----  -----  --------------  -------  -----",
        "Joe Burrow            QB1   A       300  Sore knee       Q-3      Q-2",
    ]


def test_longest_name_on_the_team_is_not_cut() -> None:
    players = _by_id(
        _player(100, Position.QB, 0, first="Joe", last="Burrow"),
        _player(101, Position.K, 151, injury=1, first="Christopher", last="Longname"),
    )
    team = _team(assigned=[100, *[None] * 31, 101])

    rows = injured_rows(team, players, NAMES)
    lines = render(rows, name_width=name_width(players.values()), injury_names=NAMES)

    assert lines == [
        "Name                  Pos   Slot  Score  Injury          Current  After",
        "--------------------  ----  ----  -----  --------------  -------  -----",
        "Christopher Longname  K1    A       151  Broken leg      Q-2      P-1",
    ]
