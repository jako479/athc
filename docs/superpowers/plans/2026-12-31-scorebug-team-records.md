# Team records on the score bug: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** every network's score bug shows each team's record where the real one has it,
and the logos, names and timeouts make the room for it that the owner approved.

**Architecture:** a record is one more text that the drawing is fed: two new fields of
`Display`. A bar says where its record goes with one more `Words` on each `Side`. What
only one network needs (a dark line, a squeezed text, a tag, a see-through rectangle, a
color rule) is one more field that is off for all others.

**Tech Stack:** Python 3.13, Pillow, NumPy, OpenCV, pytest, ruff, pyright, uv.

**Spec:** [docs/superpowers/specs/2026-12-31-scorebug-team-records-design.md](../specs/2026-12-31-scorebug-team-records-design.md)

## Global Constraints

- Work in this worktree, on the branch `worktree-scorebug-show-records`. No other
  worktree, no merge, nothing on `main`.
- All places and sizes are in pixels of a bar's plate, as everywhere in `bars.py`. The
  spec's numbers are the owner's and are never changed to make a test pass.
- An empty record draws nothing at all, not even what lies behind it on Prime and ESPN,
  and moves nothing.
- 1998 logos and helmets keep their size and place on every network. A team without a
  modern logo keeps its 1998 logo's.
- Nothing finds out a team's record here. `scorebug.py` is not changed.
- No rule names a team. The Jets' logo is "more than 2.5 times as wide as high".
- The bars' team colors stay as they are, and so does the plain text style (Basic).
- `bars.py` comments explain why, in the plain English of the file. A new setting of Roboto
  Flex is a constant with its entry in `FONT_SETTINGS` and in `OWN_FONTS`.
- Run only `uv run pytest --no-cov tests/unit/scorebug/test_bars.py`, and in Task 1 also
  `test_bar_overlay.py` and `test_changes.py`. Never `uv run pytest` alone. One command per call.
- `uv run ruff check .`, `uv run ruff format .` and `uv run pyright` run once, after the
  last edit, review fixes included. `tools/scorebug` is left out of ruff: no formatter may
  touch it.
- Every text file is UTF-8 with CRLF and a final newline.
- A commit after each task: one short line of about 60 characters, no body, nothing about
  any AI tool. Never `git add -A`: the spec folder holds untracked PNG copies.
- In the docs the thing on the screen is the "score bug", and "scorebug" is the program.

## Review Focus

- **Only one of the two records is known:** it shows, and the other half of the bar is as
  without any. Pinned in Task 1, for every network.
- **The longest record, `10-3-1`, beside two-digit scores and the widest logo:** nothing
  runs into a score or a timeout on any network. Pinned in each network's task.
- **Small sizes:** a record at `LEAST_WIDTH` draws without an error, squeezed texts
  included, and CBS's logos never share a row with a record at any width. Pinned in Task 1.
- **A record that arrives in the middle of a game,** while a new down comes in: it is
  simply there, and the change goes on. Pinned in Task 1.
- **A color that Netflix's faint tint cannot be read on:** black, navy and dark brown.
  Pinned in Task 4, with the limit on both sides.

---

### Task 1: A record is fed in and drawn, and CBS has it

**Files:**
- Modify: `src/athc/scorebug/display.py` (`Display`), `src/athc/scorebug/bars.py`
- Test: `tests/unit/scorebug/test_bars.py`, `tests/unit/scorebug/test_bar_overlay.py`

**Interfaces, produced for all later tasks:**
- `Display.away_record: str = ""`, `Display.home_record: str = ""`, the last two fields.
- `Side.record: Words | None = None`.
- `Bar.logo_foot: float | None = None`: the row that no modern logo reaches below.
- `record_color(bar: Bar, color: Color) -> Color`: the color of a record for a team of this
  color. Here it is always `bar.white`.
- `_Canvas.record(side: Side, text: str, color: Color) -> None`: first
  `self.record_ground(side, text, color)`, then `self.write(...)` with `record_color`, unless
  the `Words` have a color of their own. `color` is the team's.
- `_Canvas.record_ground(side, text, color) -> None`: what lies behind a record. Here nothing.
- `draw_layers` draws the records right after both logos and before the scores.
- In the tests: `RECORDED = [style for style in NETWORKS if BARS[style].away.record]` and
  `record_area(style, team, text) -> tuple[float, float, float, float]`: left, top, right
  and foot of the letters in plate pixels. From a bar drawn 4 times as wide as its plate and
  laid on black, with and without this record, where the two differ by more than half of
  their greatest difference, with `record_ground` patched to do nothing. So a faint record
  counts, and a dark line around the letters does not.

- [ ] **Step 1: Write the failing tests** in `test_bars.py`

```python
# Where each network has its record: the edge that stays, and the rows. "left" is where it
# starts, "right" where it ends, "middle" that it grows to both sides.
RECORD_PLACES = [
    ("cbs", "away", "8-5", "left", 13.4, 92.85, 107.45),
    ("cbs", "home", "8-5", "right", 801.75, 92.85, 107.45),
]


@pytest.mark.parametrize(
    ("style", "team", "text", "edge", "x", "top", "foot"), RECORD_PLACES
)
def test_a_record_is_where_the_network_has_it(style, team, text, edge, x, top, foot):
    left, first, right, last = record_area(style, team, text)
    at = {"left": left, "right": right, "middle": (left + right) / 2}[edge]
    assert at == pytest.approx(x, abs=1)
    assert (first, last) == pytest.approx((top, foot), abs=1)


@pytest.mark.parametrize("style", RECORDED)
@pytest.mark.parametrize("team", ["away", "home"])
def test_one_record_alone_changes_only_its_own_side(style, team):
    shows = changed(style, **{f"{team}_record": "10-3-1"}).any(axis=0)
    half = len(shows) // 2 if style != WORLD else round(len(shows) * 490 / 1475)
    assert shows[:half].any() == (team == "away")
    assert shows[half:].any() == (team == "home")


@pytest.mark.parametrize("style", RECORDED)
@pytest.mark.parametrize("team", ["away", "home"])
def test_the_longest_record_stays_off_the_score_and_the_timeouts(style, team):
    score = getattr(BARS[style], team).score
    left, top, right, foot = record_area(style, team, "10-3-1")
    room = score.room / 2
    is_beside = right <= score.middle[0] - room or left >= score.middle[0] + room
    assert is_beside or top >= score.middle[1] + score.height / 2
    picture = Image.open(_picture(f"{BARS[style].plate}_timeouts")).convert("L")
    lit = np.asarray(picture) > 128
    assert not lit[round(top) : round(foot), round(left) : round(right)].any()


@pytest.mark.parametrize("style", RECORDED)
def test_a_record_draws_at_the_smallest_size(style):
    both = dataclasses.replace(FULL, away_record="10-3-1", home_record="0-17")
    assert pixels(style, both, LEAST_WIDTH).shape[1] == LEAST_WIDTH


@pytest.mark.parametrize("team", MODERN_TEAMS)
def test_no_modern_logo_on_cbs_shares_a_row_with_the_record(team):
    # Places are rounded to whole pixels, so every width counts.
    for width in range(200, 1900, 50):
        logo, record = cbs_rows(team, width)
        assert logo < record
```

  `MODERN_TEAMS` are the names of the pictures in `images/logos/modern`. `cbs_rows(team,
  width)` gives the last row of the logo itself (its alpha above half, without its shadow)
  and the first row of the letters of `10-3-1`. Add `test_modern_logos_on_cbs`: a wide one
  (`patriots`) is 128.5 wide, a tall one (`vikings`) 86.9 high with its middle on row 49.4,
  each within 1, and both as with a helmet's place across (73 and 740).

  In `test_bar_overlay.py`: a record that changes while a new down comes in shows in the
  next picture, and the change does not start again. Use that file's own clock and
  pictures, as its tests of a changed score do.

- [ ] **Step 2: Run them and see them fail**

Run: `uv run pytest --no-cov tests/unit/scorebug/test_bars.py -k "record or cbs"`
Expected: FAIL, `Display` has no `away_record`.

- [ ] **Step 3: Implement**

  - The fields and functions as above.
  - CBS: `logo_size=(128.5, 86.9)`, `logo=(73, 49.4)` and `(740, 49.4)`, `logo_foot=92.85`.
  - CBS's record: `CBS_RECORD = "RobotoFlex.ttf cbs record"` with
    `[32, 670, 0, 105, 0, 96, 79, 468, 712, 514, 750, -203, 738]`; away
    `Words((13.43, 100.15), 14.6, font=CBS_RECORD, before=0, closer=0.02)`, home the same at
    801.75 with `before=1`.
  - `logo_foot`: `_Canvas.emblem` puts a modern logo no lower than
    `floor(logo_foot * scale) - its height`. Helmets and 1998 logos are not touched by it.

- [ ] **Step 4: Run the tests of the three files**

Run: `uv run pytest --no-cov tests/unit/scorebug/test_bars.py tests/unit/scorebug/test_bar_overlay.py tests/unit/scorebug/test_changes.py`
Expected: PASS

- [ ] **Step 5: Commit** — `git commit -m "scorebug: records can be fed in, and CBS shows them"`

---

### Task 2: Fox

**Files:** Modify `src/athc/scorebug/bars.py`; test `tests/unit/scorebug/test_bars.py`

**Interfaces:**
- Consumes: Task 1.
- Produces: `Words.line: tuple[float, float] | None = None`, a hard dark line around the
  letters: how wide in plate pixels, and how dark up to 1. With it a text has no other
  soft edge, whatever the bar's `text_edge`.

- [ ] **Step 1: Write the failing tests**

  Rows for `RECORD_PLACES`: `("fox", "away", "9-4", "middle", 224.5, 149, 163)` and
  `("fox", "home", "7-6", "middle", 646, 149, 163)`.

```python
def test_a_record_on_fox_touches_no_modern_logo():
    # The Chargers on the right come closest to the longest one.
    for team in MODERN_TEAMS:
        for side, records in (("away", "away_record"), ("home", "home_record")):
            assert not meets_logo("fox", team, side, "10-3-1"), (team, side)


def test_fox_keeps_its_logos_and_its_two_timeouts_in_overtime():
    bar = BARS["fox"]
    assert bar.logo_size == (184.5, 141)
    assert len(bar.away.overtime_timeouts) == len(bar.home.overtime_timeouts) == 2
    # And the record stays where it is then.
    usual, overtime = (
        changed("fox", dataclasses.replace(FULL, quarter=quarter), 871, away_record="9-4")
        for quarter in (4, OVERTIME)
    )
    assert (usual == overtime).all()
```

  `meets_logo(style, team, side, text) -> bool`: whether a pixel of the letters, their line
  left out, lies on the logo itself, at the plate's own size.

- [ ] **Step 2: Run them and see them fail** — `-k "fox"`; expected: no record on `fox`.

- [ ] **Step 3: Implement**

  - `FOX_RECORD = "RobotoFlex.ttf fox record"` with
    `[14, 750, 0, 50, 0, 96, 79, 385, 712, 514, 750, -203, 680]`.
  - `Words((224.5, 155.9), 14.2, (250, 251, 250), font=FOX_RECORD, gap=0.08, line=(1, 0.73))`,
    home at 646.
  - The line: the shape of the letters 4 times as large, dilated by an ellipse of
    `2 * round(4 * width * scale) + 1`, made smaller again by area, times how dark it is, in
    black under the letters.

- [ ] **Step 4: Run** `test_bars.py`; expected: PASS
- [ ] **Step 5: Commit** — `git commit -m "scorebug: Fox shows team records"`

---

### Task 3: NBC

**Files:** Modify `src/athc/scorebug/bars.py`; test `tests/unit/scorebug/test_bars.py`

**Interfaces:**
- Produces: `class RecordInk(Enum)` with `PLAIN`, the bar's white, and `TINTED`, and
  `Bar.record_ink: RecordInk = RecordInk.PLAIN`. `record_color` goes by it. Task 4 adds
  `FAINT`, and Task 6 `TEAM`.

- [ ] **Step 1: Write the failing tests**

  Rows: `("nbc", "away", "8-5", "right", 273, 78, 91.75)` and
  `("nbc", "home", "8-5", "left", 691, 78, 91.75)`.

```python
def test_nbc_raises_its_names_with_or_without_a_record():
    for side in (BARS["nbc"].away, BARS["nbc"].home):
        assert side.name.middle[1] == 60
        assert side.name.height == 28


def test_nbc_writes_a_record_in_white_with_a_little_of_the_teams_color():
    # 28 percent of the tint that its arrows have.
    bar = BARS["nbc"]
    for color in ((0, 53, 148), (211, 188, 141), (0, 0, 0)):
        mixed = [
            round(0.72 * white + 0.28 * tint)
            for white, tint in zip(bar.white, _tint(color), strict=True)
        ]
        assert record_color(bar, color) == tuple(mixed)
```

  Also `test_a_record_on_nbc_stays_off_the_logo_the_arrow_and_the_down`: `10-3-1` with
  every modern team on both sides, with `meets_logo`, and no changed pixel in `down_shape` or
  where the arrow beside the name lies.

- [ ] **Step 2: Run them and see them fail** — `-k "nbc"`

- [ ] **Step 3: Implement**

  - The names' middle goes from row 65 to 60 on both sides.
  - `NBC_RECORD = "RobotoFlex.ttf nbc record"` with
    `[36, 800, 0, 140, 0, 96, 79, 520, 712, 514, 750, -203, 738]`; away
    `Words((273, 84.85), 13.8, font=NBC_RECORD, before=1, gap=0.16)`, home at 691 with
    `before=0`; `record_ink=RecordInk.TINTED`.

- [ ] **Step 4: Run** `test_bars.py`; expected: PASS
- [ ] **Step 5: Commit** — `git commit -m "scorebug: NBC shows team records under raised names"`

---

### Task 4: Netflix

**Files:** Modify `src/athc/scorebug/bars.py`; test `tests/unit/scorebug/test_bars.py`

**Interfaces:**
- Produces: `RecordInk.FAINT`, and `Words.squeeze: bool = False`: a text wider than its `room` gets narrower, and
  keeps its height. Used by World too.

- [ ] **Step 1: Write the failing tests**

  Rows: `("netflix", "away", "6-4", "middle", 166.2, 37.4, 54)` and
  `("netflix", "home", "6-4", "middle", 723.1, 37.4, 54)`.

```python
@pytest.mark.parametrize("style", SQUEEZED)  # ["netflix"] here, World joins in Task 5
def test_a_long_record_gets_narrower_and_never_lower(style):
    _, top, _, foot = record_area(style, "away", "6-4")
    left, first, right, last = record_area(style, "away", "10-3-1")
    assert right - left <= BARS[style].away.record.room + 1
    assert (first, last) == pytest.approx((top, foot), abs=0.5)


def test_netflix_has_the_logos_of_the_games_with_records():
    bar = BARS["netflix"]
    assert bar.logo_size == (137, 97)
    assert (bar.away.logo, bar.home.logo) == ((60, 52), (823, 55))
    assert bar.away.logo_part == (9, 8, 134, 106)
    assert bar.home.logo_part == (752, 8, 877, 106)


@pytest.mark.parametrize(
    ("color", "written"),
    [
        # Usually 40 lighter than the team.
        ((0, 53, 148), (40, 93, 188)),
        ((32, 55, 49), (72, 95, 89)),
        ((252, 76, 2), (255, 116, 42)),
        # Black cannot be read so: it gets lighter until it can.
        ((0, 0, 0), (83, 83, 83)),
    ],
)
def test_netflix_writes_a_record_faintly_but_to_be_read(color, written):
    assert record_color(BARS["netflix"], color) == written


def test_every_record_on_netflix_can_be_read():
    for pair in (*PNFL_COLORS.values(), *NFL_CLASSIC_COLORS.values(), *NFL_MODERN_COLORS.values()):
        written = record_color(BARS["netflix"], pair.primary)
        usual = tuple(min(part + 40, 255) for part in pair.primary)
        contrast = netflix_contrast(usual, pair.primary)
        # At the limit it stays as it is; below it, it gets lighter than Netflix's own.
        assert (written == usual) == (contrast >= 2.0)
        assert netflix_contrast(written, pair.primary) >= (2.0 if written == usual else 2.6)
```

  `netflix_contrast(ink, color)` is the contrast of WCAG (`(lighter + 0.05) / (darker +
  0.05)` of the relative luminance) between the ink and the average of the painted plate
  under the record: rows 38 to 54, columns 145 to 189 and 702 to 746, the lower of the two.
  The code has the same function as `_record_contrast(bar, ink, color)`; the test may use it.

  `test_both_sides_mirror_each_other` compares the logos' rows: Netflix's own are 52 and 55,
  so that check takes `abs=3` for the logos.

- [ ] **Step 2: Run them and see them fail** — `-k "netflix or narrower"`

- [ ] **Step 3: Implement**

  - The logos as in the test.
  - `Words((166.2, 45.7), 16.6, room=46, font=FLEX, closer=-0.0625, squeeze=True)`, home at
    723.1; `record_ink=RecordInk.FAINT`.
  - `FAINT`: 40 more in red, green and blue, at most 255. If its contrast is under 2.0, one
    more at a time until it is 2.6. Cached by color, as it paints a plate.
  - `squeeze`: the text is drawn 4 times as large on a layer of its own, made narrower with
    `cv2.warpAffine` at its exact place, and made smaller again by area, so that it does not
    jump by whole pixels. `_fit` leaves its height alone. It works with `gap` and `closer`.

- [ ] **Step 4: Run** `test_bars.py`; expected: PASS
- [ ] **Step 5: Commit** — `git commit -m "scorebug: Netflix shows records and has smaller logos"`

---

### Task 5: World, the NFL's and the PNFL's

**Files:**
- Modify: `src/athc/scorebug/bars.py`, `src/athc/scorebug/images/bars/world_timeouts.png`
- Test: `tests/unit/scorebug/test_bars.py`

**Interfaces:**
- Consumes: `Words.squeeze`.
- Produces: `Bar.word_logo: tuple[float, float] | None = None`: how wide a logo more than 2.5
  times as wide as high is, and its middle row. It then starts at the left end of
  `logo_part`. Without it the rule of today stays, as on Prime, ESPN and Netflix.

- [ ] **Step 1: Write the failing tests**

  Rows: `("world", "away", "8-5", "middle", 292.8, 31.6, 49.8)` and
  `("world", "home", "8-5", "middle", 647.8, 31.6, 49.8)`; `"world"` joins `SQUEEZED`.

```python
@pytest.mark.parametrize(("team", "right"), [("away", 0), ("home", 355)])
def test_world_feed_makes_room_for_the_record(team, right):
    side = getattr(BARS["world"], team)
    assert side.logo == (191 + right, 37)
    assert side.name.middle[0] == 354 + right
    assert (side.name.height, side.name.room) == (30.5, 72.5)
    assert side.timeouts[0][0] == 278 + right


@pytest.mark.parametrize(("team", "right"), [("away", 0), ("home", 355)])
def test_world_feed_starts_a_word_logo_at_the_edge_of_its_team(team, right):
    left, top, end, foot = word_logo_area("world", team)  # the Jets', the logo itself
    assert left == pytest.approx(135 + right, abs=1)
    assert end - left == pytest.approx(137.4, abs=1)
    assert (top + foot) / 2 == pytest.approx(35, abs=1)


def test_world_feed_has_its_timeouts_where_the_feed_has_them():
    lit = np.asarray(Image.open(_picture("world_timeouts")).convert("L")) > 128
    columns = np.nonzero(lit.any(axis=0))[0]
    assert (columns.min(), columns.max()) == pytest.approx((283, 727), abs=1)
```

  The last one takes the place of `test_world_feed_has_the_timeouts_right_below_the_name`,
  which no longer holds: on the feed they are under the record and the name together. In
  `test_the_jets_logo_shows_whole`, World's logo may start exactly at its edge
  (`part[0] <= left`). Add: `WAS` is at most 72.5 wide and as high as `SEA`; `NY` and `KC`
  have their middle on 354; and all of it is the same in `BARS[WORLD_PNFL]`.

- [ ] **Step 2: Run them and see them fail** — `-k "world"`

- [ ] **Step 3: Implement**

  - Logos 14 further left, `logo_size` as today; `word_logo=(137.4, 35)`.
  - Names `Words((354, 35.45), 30.5, room=72.5, font="bahnschrift.ttf", squeeze=True)`, home
    at 709.
  - `WORLD_RECORD = "RobotoFlex.ttf world record"` with
    `[40, 630, 0, 114, 0, 96, 79, 468, 712, 514, 750, -203, 738]`;
    `Words((292.8, 40.7), 18.2, room=47.5, font=WORLD_RECORD, gap=0.09, squeeze=True)`, home
    at 647.8.
  - The timeouts: `_row(278, 31.7, 61)` and `_row(633, 31.7, 61)`, and the whole of
    `world_timeouts.png` 12 to the left, black at its right end, in the same mode. Both in
    this one commit: with only one of them the marks are cut off.

- [ ] **Step 4: Run** `test_bars.py`; expected: PASS
- [ ] **Step 5: Commit** — `git commit -m "scorebug: World shows records before the short names"`

---

### Task 6: Prime, the network's and the PNFL's

**Files:** Modify `src/athc/scorebug/bars.py`; test `tests/unit/scorebug/test_bars.py`

**Interfaces:**
- Produces: `RecordInk.TEAM`, the team's own color, and
  `@dataclass(frozen=True) class RecordTag` (`Tag` is the one of a two-point play) with
  `away: tuple[float, float]` and `home: tuple[float, float]` (its outer edge at its top and
  at its foot), `top`, `foot`, `wider: float`, and `away_middle`, `home_middle`, the record's
  middle on the wide one. `Bar.record_tag: RecordTag | None = None`.
- `_is_wide(is_home: bool, text: str) -> bool`: more than 4 characters on the left, more
  than 3 on the right.

- [ ] **Step 1: Write the failing tests**

  Rows: `("prime", "away", "3-2", "middle", 156.5, 68.9, 81.8)`,
  `("prime", "home", "3-2", "middle", 737.5, 68.9, 81.8)`,
  `("prime", "away", "5-2-1", "middle", 147.6, 68.9, 81.8)` and
  `("prime", "home", "5-2-1", "middle", 744.5, 68.9, 81.8)`.

```python
@pytest.mark.parametrize(
    ("team", "text", "edges"),
    [
        ("away", "3-2", (130.0, 138.7)),
        ("away", "12-1", (130.0, 138.7)),
        ("away", "5-2-1", (114.0, 122.7)),
        ("home", "3-2", (762.7, 753.9)),
        ("home", "2-11", (778.7, 769.9)),
        ("home", "5-2-1", (778.7, 769.9)),
    ],
)
def test_prime_has_a_slanted_tag_of_two_widths(team, text, edges):
    top, foot = tag_edges(team, text)  # its outer edge on rows 64 and 85
    assert (top, foot) == pytest.approx(edges, abs=1.5)


def test_primes_tag_lies_on_the_logo():
    # The Giants' logo is under it on the left.
    light = tag_light("giants", "10-3-1")
    assert light.min() > 200


@pytest.mark.parametrize("art", ["helmet", "classic", "modern"])
def test_prime_writes_a_record_in_the_color_of_its_team(art):
    bar = BARS[PRIME]
    for name in ("saints", "giants"):
        color = team_color(bar, find_team(CITY[name], name), art)
        assert record_color(bar, color) == color
```

  Also: without a record no pixel of the tag shows, the modern logos on the right have their
  middle at 794 and those on the left at 88, and all of it is the same in
  `BARS[PRIME_PNFL]`.

- [ ] **Step 2: Run them and see them fail** — `-k "prime"`

- [ ] **Step 3: Implement**

  - Home `logo=(794, 47)`. The Jets' logo keeps the middle of its `logo_part` by itself.
  - `PRIME_RECORD = "RobotoFlex.ttf prime record"` with
    `[40, 650, 0, 120, 0, 96, 79, 468, 712, 514, 750, -203, 738]`;
    `Words((156.5, 75.35), 12.9, font=PRIME_RECORD, gap=0.085)`, home at 737.5;
    `record_ink=RecordInk.TEAM`.
  - `RecordTag(away=(130.0, 138.7), home=(762.7, 753.9), top=63, foot=86, wider=16,
    away_middle=147.6, home_middle=744.5)`.
  - The tag reaches from its outer edge to the line between the logo and the score, which
    `prime_logos.png` has: its shape is the polygon times that picture (twice its value, at
    most 255). It is the same for every team. With `d` the distance from that line in plate
    pixels and `down` from 0 at its top to 1 at its foot:

```python
near = np.exp(-((d / 14) ** 1.75))
solid = 0.90 - 0.17 * near
seen = 233 - near * (92 - 52 * down)
light = (seen - (1 - solid) * (105 - 45 * near)) / solid
color = light[..., None] + np.array([-1, -0.3, 2.5])
```

    The line's column on each row comes from a parabola through the edge of
    `prime_logos.png` at half, on the rows from 58 down.

- [ ] **Step 4: Run** `test_bars.py`; expected: PASS
- [ ] **Step 5: Commit** — `git commit -m "scorebug: Prime shows records on its slanted tag"`

---

### Task 7: ESPN

**Files:** Modify `src/athc/scorebug/bars.py`; test `tests/unit/scorebug/test_bars.py`

**Interfaces:**
- Produces: `Words.dash: str | None = None`, the font that the `-` of a text comes from, if
  not its own; `@dataclass(frozen=True) class RecordStrip`, the see-through rectangle and the
  line on its top; `Bar.record_strip: RecordStrip | None = None`.

- [ ] **Step 1: Write the failing tests**

  Rows: `("espn", "away", "8-5", "left", 15.2, 81.5, 95)` and
  `("espn", "home", "8-5", "right", 973, 81.5, 95)`.

```python
@pytest.mark.parametrize("team", ["away", "home"])
def test_espn_darkens_the_corner_under_a_record_and_fades_out(team):
    share = strip_share(team, "8-5")  # with it against without it, row 88, by the outer end
    assert share[10] == pytest.approx(0.25, abs=0.08)
    assert share[20] < share[60] < share[95] < 1
    assert share[106] == pytest.approx(1, abs=0.02)


@pytest.mark.parametrize("team", ["away", "home"])
def test_espns_rectangle_is_as_long_for_every_record(team):
    assert (strip_share(team, "8-5")[70:] == strip_share(team, "10-3-1")[70:]).all()


def test_espn_has_a_line_in_the_teams_color_on_the_rectangle():
    before, after = line_color("Green Bay")  # row 76.5, 30 from the outer end
    assert after[1] - before[1] > 20
    assert after[1] > after[0]


@pytest.mark.parametrize(("team", "logo"), [("away", (106.5, 54.3)), ("home", (876.5, 54.3))])
def test_espn_has_its_modern_logos_where_the_network_has_them(team, logo):
    assert getattr(BARS["espn"], team).logo == logo
    assert BARS["espn"].logo_size == (168, 129)
```

  Also: without a record neither the rectangle nor the line shows; and with the two-point
  tab the bar below it is the same as without the tab, records included
  (`test_the_bar_below_a_tab_is_as_without_it` gets records).

- [ ] **Step 2: Run them and see them fail** — `-k "espn"`

- [ ] **Step 3: Implement**

  - The logos as in the test.
  - `Words((15.2, 88.25), 13.5, font=WIDE, before=0, closer=0.05, dash=FLEX)`, home
    `(973, 88.25)` with `before=1`.
  - The order is logo, line and rectangle, record. All distances are from the outer end of
    the bar, mirrored on the right. Colors run from 0 to 1, and an edge that ends within a
    pixel counts for its share of it.
    - **Line**, rows 75.4 to 77.7, from 7.5: strength 0.95 up to 40, then evenly to 0 at 106.
      Over the logo itself, without its shadow, 0.95 up to 15, then evenly to 0 at 82. Its
      color is what the bar has at its outer end: the plate at column 10, row 72, painted in
      the team's color. `after = before + (1 - before) * strength * color`.
    - **Rectangle**, rows 78.5 to 99.3, from 7.5: `a` is 0.89 there and falls evenly to 0 at
      104. `after = before * (1 - a) / (1 - 0.78 * a * before)`.

- [ ] **Step 4: Run** `test_bars.py`; expected: PASS
- [ ] **Step 5: Commit** — `git commit -m "scorebug: ESPN shows records on its dark rectangle"`

---

### Task 8: The pictures and the documents

**Files:**
- Modify: `tools/scorebug/network_documents.py`, `tools/scorebug/score_teams.py`,
  `tools/scorebug/score_styles.py`, `tools/scorebug/score_possession.py`,
  `tools/scorebug/score_play_clock.py` (only where they make a `Display`)
- Modify: `docs/images/scorebug/**` by `redraw.py`, `docs/design/scorebug.md`,
  `docs/design/scorebug-new-season.md`, `docs/usage/scorebug.txt`, `docs/usage/CHANGELOG.txt`,
  `STATUS.md`, `WORKLOG.md`, `tests/unit/scorebug/README.md`

- [ ] **Step 1: Give the real pictures their records.** In `network_documents.py` a new table
  `RECORDS`, by the game without its number, and `Game.display` and `VERSUS_OURS` take them
  from it. A game that is not in it has none: week 1 is not.

```python
RECORDS = """
c10Seahawks@Raiders 5-4 4-5 | c11Cardinals@Chiefs 3-7 7-2 | c11Steelers@Eagles 6-3 2-7
c12Jets@Dolphins 3-8 1-9 | c13Bengals@Browns 8-3 6-5 | c13Bills@Patriots 10-1 6-5
c13Chargers@Buccaneers 1-10 3-8 | c13Lions@Falcons 8-3 3-8 | c14Broncos@Jets 9-3 4-8
c14Saints@Panthers 3-9 6-6 | c14Texans@Commanders 5-7 5-6-1 | c15Bears@Bills 11-2 11-2
c15Broncos@Raiders 10-3 5-8 | c15Browns@Giants 8-5 7-5-1 | c15Colts@Titans 4-9 2-11
c15Cowboys@Rams 5-8 7-6 | c15Jaguars@Texans 9-4 5-8 | c15Ravens@Steelers 4-9 8-5
c3Ravens@Cowboys 1-1 1-1 | c4Broncos@49ers 2-1 3-0
e10Chargers@Ravens 0-8 4-5 | e11Bengals@Commanders 7-2 3-5-1 | e12Panthers@Buccaneers 5-5 3-7
e13Cowboys@Seahawks 5-7 6-5 | e14Steelers@Jaguars 8-4 8-4 | e15Patriots@Chiefs 7-6 9-4
e2Giants@Rams 1-0 0-1 | e3Eagles@Bears 2-0 1-1 | e4Colts@Commanders 1-2 1-2
e4Falcons@Saints 1-2 1-2 | e5Bills@Rams 3-1 2-2 | e6Commanders@49ers 1-3-1 5-0
e6Texans@Jaguars 1-4 4-1 | e9Bills@Vikings 6-1 6-1
f1049ers@Cowboys 7-1 4-5 | f10Patriots@Lions 5-4 6-2 | f10Texans@Browns 3-5 5-4
f12Eagles@Cowboys 3-7 5-6 | f12Falcons@Vikings 3-7 7-3 | f12Giants@Colts 6-3-1 3-8
f13Dolphins@Broncos 1-10 8-3 | f13Jaguars@Bears 8-3 9-2 | f14Buccaneers@Ravens 4-8 4-8
f14Chiefs@Bengals 9-3 8-4 | f14Rams@49ers 7-5 11-1 | f14Titans@Lions 2-10 9-3
f15Bengals@Panthers 9-4 7-6 | f15Dolphins@Packers 1-12 7-6 | f15Falcons@Commanders 3-10 6-6-1
f15Jets@Cardinals 4-9 4-9 | f15Saints@Buccaneers 3-10 5-8 | f15Seahawks@Eagles 8-5 4-9
f2Packers@Jets 0-1 1-0 | f3Chargers@Bills 0-2 2-0 | f9Raiders@49ers 4-4 6-1
n10Steelers@Bengals 6-2 6-2 | n11Vikings@49ers 7-2 8-1 | n12Raiders@Browns 4-7 6-4
n13Texans@Steelers 5-6 7-4 | n14Bills@Packers 10-2 7-5 | n15Lions@Vikings 10-3 10-3
n2Colts@Chiefs 0-1 1-0 | n3Rams@Broncos 1-1 1-1 | n4Lions@Panthers 2-1 1-2
n5Ravens@Falcons 3-1 2-2 | n7Chiefs@Seahawks 5-0 3-3 | n8Eagles@Commanders 2-5 1-4-1
n9Buccaneers@Bears 3-5 6-2
p10Commanders@Giants 2-5-1 5-2-1 | p11Colts@Texans 3-7 3-6 | p12Broncos@Steelers 8-2 6-4
p13Chiefs@Rams 8-3 7-4 | p14Vikings@Patriots 9-3 7-5 | p1549ers@Chargers 12-1 2-11
p2Lions@Bills 1-0 1-0 | p3Falcons@Packers 0-2 1-1 | p4Steelers@Browns 2-1 2-1
p5Buccaneers@Cowboys 0-4 2-2 | p6Seahawks@Broncos 3-2 3-2 | p7Patriots@Bears 4-2 4-2
p8Panthers@Packers 3-3 4-3 | p9Jaguars@Ravens 5-2 4-4
w10Chiefs@Falcons 6-2 3-6 | w11Colts@Texans 3-7 3-6 | w12Commanders@Cardinals 4-5-1 3-8
w12Saints@Bengals 3-7 7-3 | w13Bengals@Browns 8-3 6-5 | w13Bills@Patriots 10-1 6-5
w13Texans@Steelers 5-6 7-4 | w14Bills@Packers 10-2 7-5 | w14Giants@Seahawks 7-4-1 7-5
w14Texans@Commanders 5-7 5-6-1 | w1549ers@Chargers 12-1 2-11 | w15Bengals@Panthers 9-4 7-6
w15Broncos@Raiders 10-3 5-8 | w15Cowboys@Rams 5-8 7-6 | w15Jaguars@Texans 9-4 5-8
w15Lions@Vikings 10-3 10-3 | w15Seahawks@Eagles 8-5 4-9 | w2Colts@Chiefs 0-1 1-0
w5Ravens@Falcons 3-1 2-2 | w6Seahawks@Broncos 3-2 3-2 | w8Patriots@Dolphins 4-3 1-5
w9Buccaneers@Bears 3-5 6-2 | w9Jaguars@Ravens 5-2 4-4 | w9Jets@Chiefs 2-6 5-2
x12Packers@Rams 6-4 6-4
"""
```

  Two more things there: `"cbs": ("c15Bears@Bills_140", 8, 822)` joins `VERSUS_AGAIN`, since its
  first pair is still cut out of the old picture and would have no records; and
  `w15Lions@Vikings_275` has 3 timeouts for the Lions, not 2. The other four tools show
  `11-2` for the visitors and `8-4-1` for the home team in every picture.

- [ ] **Step 2: Redraw.** Run `uv run python tools/scorebug/redraw.py` in the background.
  Expected: every picture with a score bug in it is written, `team-colors.png` is the same
  file. Look at each network's sheet: real and ours line up as in the spec's pictures.

- [ ] **Step 3: Update the documents.** `docs/design/scorebug.md`, in its part on the looks:
  records and how they are fed in, what each network has, the squeezed text, CBS's row that
  no logo reaches below, Netflix's rule by contrast, the word logo; the sentence "The world
  feed has a team's record before its name. Ours has none" goes. Its table of modules and its
  known limits, if touched. `scorebug-new-season.md`: measure the record as well.
  `docs/usage/scorebug.txt`: nothing yet says that records show, as nothing feeds them in.
  CHANGELOG: no entry for the same reason. STATUS, WORKLOG and the tests' README: one entry
  each, at the top of its list. The spec stays as it is.

- [ ] **Step 4: The checks, once:** `uv run ruff check .`, `uv run ruff format .`,
  `uv run pyright`, one per call. Expected: no errors, and `git diff --stat` shows no file under
  `tools/` that the formatter changed.

- [ ] **Step 5: Commit** — `git commit -m "scorebug: pictures and documents show team records"`

- [ ] **Step 6: Report.** What was built, every place where a test's expected value changed
  and why, the remaining differences between ours and the real ones, and nothing merged.
