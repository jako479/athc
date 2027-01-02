"""The world feed's new score.

The old points roll up and out of the bar, their place is empty for a moment, and the
new ones roll in from below. All else on the bar stays, and no "+6" is shown.
"""

import numpy as np

from athc.scorebug.bars import Part
from athc.scorebug.changes import Table, at, lay, moved
from athc.scorebug.new_score.parts import ScoreChange, Stage


def _by_picture(*places: tuple[float, float]) -> Table:
    """Return a table by seconds from one by pictures of a broadcast, of 30 a second."""
    return tuple((picture / 30, place) for picture, place in places)


# How far the old points are above their place: they get faster until they are out. Four
# touchdowns were measured, two of them half a picture later than the others.
OLD_UP = _by_picture(
    *((0, 0), (1, 0.8), (2, 2), (2.5, 3.3), (3, 5.5), (3.5, 8), (4, 10.8)),
    *((4.5, 14.1), (5, 18.2), (5.5, 22.1), (6, 27.3), (6.5, 32.5), (7, 38)),
    *((7.5, 44), (8, 51.2), (9, 67)),
)
# How far the new ones are below it: they get slower until they are there.
NEW_DOWN = _by_picture(
    *((15, 75), (16, 56), (16.5, 50), (17, 44.3), (17.5, 38.9), (18, 33)),
    *((18.5, 28.2), (19, 23), (19.5, 18.7), (20, 14.2), (20.5, 11.4), (21, 8.2)),
    *((21.5, 5.9), (22, 3.6), (22.5, 2.2), (23, 0.9), (23.5, 0.3), (24, 0)),
)
OLD_GONE = OLD_UP[-1][0]
NEW_COMES = NEW_DOWN[0][0]
LASTS = NEW_DOWN[-1][0]


def paint(picture: np.ndarray, stage: Stage) -> np.ndarray:
    """Return the bar with the score on its way to the new one."""
    painted = picture.copy()
    if stage.seconds >= LASTS:
        return painted
    old, new = stage.text(str(stage.old)), stage.text(str(stage.new))
    columns = _find_columns(stage, old, new)
    box = stage.without(Part.POINTS)[:, columns]
    if not box.size:
        return painted
    shown, ground = box, box[..., 3] / np.float32(255)
    for text, down, is_there in (
        (old, -at(OLD_UP, stage.seconds), stage.seconds < OLD_GONE),
        (new, at(NEW_DOWN, stage.seconds), stage.seconds > NEW_COMES),
    ):
        if is_there:
            # Nothing of it is seen where the bar ends.
            there = moved(text[:, columns], 0, down * stage.scale)
            shown = lay(shown, there, ground)
    painted[:, columns] = np.rint(shown).astype(np.uint8)
    return painted


def _find_columns(stage: Stage, *texts: np.ndarray) -> slice:
    """Return the columns of pixels that these texts take in the place of the points."""
    words = stage.side.score
    left = int((words.middle[0] - words.room / 2) * stage.scale) - 1
    left, right = max(left, 0), left + int(words.room * stage.scale) + 4
    written = [(text[:, left:right, 3] > 0).any(axis=0) for text in texts]
    taken = np.flatnonzero(np.any(written, axis=0))
    if not len(taken):
        return slice(left, left)
    return slice(left + int(taken[0]), left + int(taken[-1]) + 1)


NEW_SCORE = ScoreChange(paint, lambda points: LASTS)
