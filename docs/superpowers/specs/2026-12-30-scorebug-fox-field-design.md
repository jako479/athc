# A field behind FOX's bar

## Why

FOX's bar is see-through, made to lie on a green field. Beside the game's picture there is
no field, so today it gets a strip in the two teams' colors there. That strip never looked
right, in any shade or blend that was tried.

## What this does

Beside the picture, above it or under it, FOX's bar lies on a picture of a real field in
place of the strip. It is the same picture for every game, every team and every kind of
logo.

## What it leaves alone

- On the picture, FOX's bar stays see-through, as it is.
- The tab for the down keeps the primary color of the team with the ball. FOX's own does
  the same: on a real picture from each of 21 games, it has that team's main color in 19.
- No other bar gets a ground.
- Washington stays two teams, the Redskins and the Commanders.
- The alternates stay defined and unused.

## Approaches

| | Approach | For | Against |
| --- | --- | --- | --- |
| 1 | **Picked.** A picture of a real field behind the bar | It looks like FOX on a broadcast, and the scores read well on it | One more picture ships with the program |
| 2 | A plain green, from the game's turf or a broadcast | Nothing to ship | Flat, and unlike a broadcast |
| 3 | The strip in the teams' colors, as today, in another shade or blend | It names the teams twice | Tried many ways: too strong at full color, dull when muted |

## The picture

- **Which:** the sixth of the seven field shots that were tried: grass with a white line and
  a blue line left of the clock, a piece of a painted 0 at the far left and a white mark at
  the far right.
- **Where it is today:**
  `<scratchpad 981431028568>\fox-pairs\shot-6-original.png`,
  675 by 146 pixels. That folder can be cleared at any time, so copying it into the project
  is the first step.
- **In the project:** the shot as it is goes to `tools/scorebug/inputs/fox-ground-shot.png`. The
  picture the program uses is `src/athc/scorebug/images/bars/fox_ground.png`: the shot without
  its top two and bottom two rows, made as large as FOX's plate, 871 by 183.
- **How it looks:**
  `<scratchpad 981431028568>\fox-pairs\fox-field-6.png`
  shows every team on it, in all three kinds of logo.

## The code

- `Bar.ground` names the picture, `"bars/fox_ground.png"` for FOX, where it has the two
  columns of the blend today. It stays `None` for every other bar.
- `lay_on_ground` lays that picture behind the bar, as wide as the bar is drawn and as high
  as its rows. It no longer needs the teams or the kind of logo.
- The picture is made that size once for a width, not for every frame.
- `ground_color`, `_draw_ground` and the five `GROUND_` numbers go, with the tests of the
  strip's colors and shades.

## Tests

Tests of a look go, and none like them is written: no test checks a shade or a color.

Gone, with nothing in their place, the eight tests of the strip's colors and shades in
`tests/unit/scorebug/test_bars.py`:

- `test_fox_has_a_strip_behind_it_from_one_team_to_the_other`
- `test_each_side_of_the_strip_has_only_its_own_color`
- `test_the_strip_gets_darker_from_its_top_to_its_bottom`
- `test_the_strip_is_never_lighter_than_a_color_can_be`
- `test_the_strip_is_the_same_whoever_has_the_ball`
- `test_the_strip_has_the_colors_that_go_with_the_logos`
- `test_how_dark_a_color_is_behind_the_bar`
- `test_no_team_is_black_behind_the_bar`

Gone as well: `test_the_colors_that_were_decided` in `tests/unit/scorebug/test_teams.py`, which only
repeats five numbers of the color lists.

Kept or new, the ordinary kind, that a feature is on where it should be and off elsewhere:

- FOX has the field picture behind it beside the picture, and not on it.
- No other bar has a ground.
- It is the same picture whoever has the ball, whichever teams play and whichever logos
  show.
- The three tests in `tests/unit/scorebug/test_bar_overlay.py` that FOX has its ground only beside the
  picture, keeps it with every new down, and keeps it while the ball goes over. They
  compare with the field picture where they compare with the strip's colors today.

## Documents

- `docs/design/scorebug.md`: the lines on FOX's strip say the field picture instead.
- `docs/design/scorebug-new-season.md`: step 2, item 7, says a bar without a ground of its own gets a
  picture of a field.
- `TODO.md`, `README.md`: where they name what changed.
- The pictures in `docs/images` that show FOX beside the picture are redrawn with
  `uv run python tools/scorebug/redraw.py`.

## Where it is built

On the branch `worktree-docs-pictures`, on top of the team colors and the tools, which are
built there and not merged yet.

## Left to the builder

- How the picture is scaled and kept for a width.
- Which of the old tests are rewritten and which are replaced.

## Proposed, not yet confirmed

- **Names:** `fox_ground.png` and `fox-ground-shot.png`.
- **The shot kept in `tools/scorebug/inputs`** next to the picture made from it.
- **The old branch `worktree-scorebug-fox-strip`:** it holds only uncommitted edits of the
  strip's shade, which this replaces. They are dropped, and the branch goes at the hand-off.
