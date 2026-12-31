# Other grounds for FOX's bar, kept beside the one in use

## Why

FOX's bar lies on the picture of a real field, field 6, where it is beside the game's
picture. That stays. Four plain greens were close runners-up, and they are kept in the
project so that a later change of mind is one line.

## What this does

Four more ground pictures go next to the one in use, each one plain green and as large as
FOX's plate, 871 by 183:

| File in `src/athc/scorebug/images/bars` | Green | Where it is from |
| --- | --- | --- |
| `fox_ground.png` | the picture of a field | field 6, **in use**, unchanged |
| `fox_ground_a.png` | (83, 91, 50) | green A of the samples: a real FOX picture, Texans at Browns |
| `fox_ground_e.png` | (96, 102, 64) | green E of the samples: a real FOX picture, Saints at Buccaneers |
| `fox_ground_k.png` | (84, 108, 41) | green K of the samples: the green of field 6 itself |
| `fox_ground_strip.png` | (101, 118, 74) | the green of the new strip: the middle green of the small piece of its grass that was picked by hand |

## How to switch

In `src/athc/scorebug/bars.py`, FOX's bar has the line `ground="bars/fox_ground.png"`. Naming
another of the five files there is the whole change.

## What it leaves alone

- The program's code: nothing in `src` changes but the four new pictures.
- The time box. It is see-through on the game's picture and beside it alike, as the same
  drawn bar is used in both places; beside the picture the ground is only laid behind it.
  That is how it is coded now, checked in `BarOverlay.show` and `lay_on_ground`.
- The tab for the down, the scores, and every other bar.

## Approaches

| | Approach | For | Against |
| --- | --- | --- | --- |
| 1 | **Picked.** Plain greens as picture files beside the field picture | A switch is one file name; no new code and nothing new to test | Four small files more |
| 2 | Colors in the code, and a ground that is either a picture or a color | No files | New code and tests for something that is not used |
| 3 | A setting in the program to pick the ground | A switch without touching code | A feature with its own design, far more than asked |

## The tool

`tools/scorebug/fox_ground.py` makes the field picture today. It also makes the four plain ones,
from a list of their names and greens, so that one more is one line there. It trims a shot
of any shape to the plate's, so another field is a new shot in `tools/scorebug/inputs` and one run.

## Tests

None new: no code in `src` changes, and no test checks a shade or a color.

## Documents

- `docs/design/scorebug-new-season.md`, step 2, item 7: the five grounds, and the line that picks one.
- `TODO.md`: one ticked line.

## Where it is built

On the branch `worktree-docs-pictures`, which is rebased onto main and not merged yet.

## Decided

- **The new strip's green:** a plain green, (101, 118, 74), from the small piece that was
  picked by hand. The whole strip gives (101, 118, 76), which the eye cannot tell from it.

## My reading, to check

- **Names:** the letters A, E and K are the ones of the samples.
