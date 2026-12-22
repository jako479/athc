"""Display labels for profiles: game-state buckets and play categories.

Bucket strings follow the in-game UI. Category names are the profile's own
(docs/formats/prf.md section 2.3.2); defense names its three pass categories
by depth alone (`Pass Long`). Category labels, for diffs, use short names —
offense caps (`RM`, `PSL`), defense words (`PassShort`, `GLpass`) — and fall
back to the name. A category with no name renders as raw `0xNN`. These are
display labels only (presentation), not rules.
"""

from __future__ import annotations

from athc.fbpro98_profile import (
    Down,
    FieldPosition,
    GameState,
    MinutesRemaining,
    PatGameState,
    PatMinutesRemaining,
    PatPointSpread,
    PointSpread,
    ProfileCategory,
    ProfileType,
    YardsToGo,
)

_MINUTES = {
    MinutesRemaining.OVER_FIVE: ">5",
    MinutesRemaining.TWO_TO_FIVE: ">2-5",
    MinutesRemaining.ONE_TO_TWO: ">1-2",
    MinutesRemaining.FIFTEEN_SEC_TO_ONE: ">:15-1",
    MinutesRemaining.ZERO_TO_FIFTEEN_SEC: "0-:15",
}
_DOWN = {Down.FIRST: "1st", Down.SECOND: "2nd", Down.THIRD: "3rd", Down.FOURTH: "4th"}
_YARDS = {
    YardsToGo.ZERO_TO_ONE: "0-1",
    YardsToGo.TWO_TO_FIVE: "2-5",
    YardsToGo.SIX_TO_TEN: "6-10",
    YardsToGo.OVER_TEN: ">10",
}
_FIELD = {
    FieldPosition.INSIDE_DEF_5: "<DEF5",
    FieldPosition.DEF_5_TO_DEF_35: "DEF5-35",
    FieldPosition.DEF_35_TO_OFF_35: "DEF35-OFF35",
    FieldPosition.OFF_35_TO_OFF_5: "OFF35-5",
    FieldPosition.INSIDE_OFF_5: "<OFF5",
}
_SPREAD = {
    PointSpread.AHEAD_8_OR_MORE: "Ahd8+",
    PointSpread.AHEAD_4_TO_7: "Ahd4-7",
    PointSpread.AHEAD_1_TO_3: "Ahd1-3",
    PointSpread.TIED: "Tied",
    PointSpread.BEHIND_1_TO_3: "Beh1-3",
    PointSpread.BEHIND_4_TO_7: "Beh4-7",
    PointSpread.BEHIND_8_OR_MORE: "Beh8+",
}

_PAT_MINUTES = {
    PatMinutesRemaining.OVER_FIVE: ">5",
    PatMinutesRemaining.TWO_TO_FIVE: ">2-5",
    PatMinutesRemaining.ONE_TO_TWO: ">1-2",
    PatMinutesRemaining.ZERO_TO_ONE: "0-1",
}
_PAT_SPREAD = {
    PatPointSpread.AHEAD_12_OR_MORE: "Ahd12+",
    PatPointSpread.AHEAD_9_TO_11: "Ahd9-11",
    PatPointSpread.AHEAD_8: "Ahd8",
    PatPointSpread.AHEAD_6_TO_7: "Ahd6-7",
    PatPointSpread.AHEAD_5: "Ahd5",
    PatPointSpread.AHEAD_2_TO_4: "Ahd2-4",
    PatPointSpread.AHEAD_1: "Ahd1",
    PatPointSpread.TIED: "Tied",
    PatPointSpread.BEHIND_1: "Beh1",
    PatPointSpread.BEHIND_2: "Beh2",
    PatPointSpread.BEHIND_3_TO_4: "Beh3-4",
    PatPointSpread.BEHIND_5: "Beh5",
    PatPointSpread.BEHIND_6_TO_8: "Beh6-8",
    PatPointSpread.BEHIND_9_TO_12: "Beh9-12",
    PatPointSpread.BEHIND_13_OR_MORE: "Beh13+",
}

# .prf category -> the profile's name (see module docstring).
_NAMES = (
    "Goal Line Run", "Razzle Dazzle Run", "Run Left", "Run Middle", "Run Right",
    "Goal Line Pass", "Razzle Dazzle Pass",
    "Pass Long Left", "Pass Long Middle", "Pass Long Right",
    "Pass Medium Left", "Pass Medium Middle", "Pass Medium Right",
    "Pass Short Left", "Pass Short Middle", "Pass Short Right",
    "Field Goal/PAT", "Fake FG Run", "Fake FG Pass",
    "Punt", "Fake Punt Run", "Fake Punt Pass",
    "Run Clock", "Run Random", "Pass Long Random", "Pass Medium Random",
    "Pass Short Random",
)  # fmt: skip
# A defensive pass has no direction, so defense names its three pass
# categories by depth alone.
_DEFENSE_PASS_NAMES = {
    ProfileCategory.PASS_LONG_LEFT: "Pass Long",
    ProfileCategory.PASS_MEDIUM_LEFT: "Pass Medium",
    ProfileCategory.PASS_SHORT_LEFT: "Pass Short",
}

# .prf category -> short string, per side (see module docstring).
_OFFENSE_SHORT = {
    0x00: "GLR", 0x02: "RL", 0x03: "RM", 0x04: "RR", 0x05: "GLP", 0x06: "PRD",
    0x09: "PLR", 0x0A: "PML", 0x0B: "PMM", 0x0C: "PMR",
    0x0D: "PSL", 0x0E: "PSM", 0x0F: "PSR",
}  # fmt: skip
_DEFENSE_SHORT = {
    0x00: "GLrun", 0x01: "RunDazzle", 0x02: "RunLeft",
    0x03: "RunMiddle", 0x04: "RunRight",
    0x05: "GLpass", 0x06: "PassDazzle",
    0x07: "PassLong", 0x08: "PassLong", 0x09: "PassLong",
    0x0A: "PassMedium", 0x0B: "PassMedium", 0x0C: "PassMedium",
    0x0D: "PassShort", 0x0E: "PassShort", 0x0F: "PassShort",
}  # fmt: skip

# Substitution position groups, in .prf order, with their short labels.
SUB_GROUPS: tuple[str, ...] = (
    "offensive_linemen",
    "quarterbacks",
    "running_backs",
    "receivers",
    "defensive_linemen",
    "linebackers",
    "defensive_backs",
    "kickers",
)
_SUB_LABELS = {
    "offensive_linemen": "OL",
    "quarterbacks": "QB",
    "running_backs": "RB",
    "receivers": "WR",
    "defensive_linemen": "DL",
    "linebackers": "LB",
    "defensive_backs": "DB",
    "kickers": "K",
}


def category_name(category: int, profile_type: ProfileType) -> str:
    """The profile's name for a category, or `0xNN` if it has none. A category
    the side cannot use keeps its full name, so it never reads like a valid
    one: on defense `Pass Long Middle`, not `Pass Long`."""
    if profile_type == ProfileType.DEFENSE and category in _DEFENSE_PASS_NAMES:
        return _DEFENSE_PASS_NAMES[ProfileCategory(category)]
    return _NAMES[category] if 0 <= category < len(_NAMES) else f"0x{category:02X}"


def category_label(category: int, profile_type: ProfileType) -> str:
    """Short label for a category, or its name if it has none."""
    table = _OFFENSE_SHORT if profile_type == ProfileType.OFFENSE else _DEFENSE_SHORT
    return table.get(category) or category_name(category, profile_type)


def situation_label(state: GameState) -> str:
    """`>5 3rd 2-5 DEF35-OFF35 Tied` — the five game-state buckets."""
    return (
        f"{_MINUTES[state.minutes_remaining]} {_DOWN[state.down]} "
        f"{_YARDS[state.yards_to_go]} {_FIELD[state.field_position]} "
        f"{_SPREAD[state.point_spread]}"
    )


def pat_label(state: PatGameState) -> str:
    """`>5 Tied` — the two PAT game-state buckets."""
    return f"{_PAT_MINUTES[state.minutes_remaining]} {_PAT_SPREAD[state.point_spread]}"


def sub_label(group: str) -> str:
    """Short label for a substitution position group (e.g. `quarterbacks` -> `QB`)."""
    return _SUB_LABELS[group]
