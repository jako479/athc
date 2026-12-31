"""Changing the look and remembering it."""

import pytest

from athc.scorebug.bars import ARTS, BARS, WORLD, WORLD_PNFL
from athc.scorebug.look import (
    BASIC,
    GONE,
    LEAST,
    MOST,
    STEP,
    STYLES,
    TRANSPARENCY_STEP,
    Look,
    load_look,
)
from athc.scorebug.picture import ABOVE, GAME_WIDTH, ON, PLACES, UNDER


def test_goes_through_every_style_and_starts_over():
    look = Look()
    seen = []
    for _ in STYLES:
        seen.append(look.style)
        assert not look.hidden
        look.next_style()
    assert seen == list(STYLES)
    # Hiding comes after the last one.
    assert look.hidden
    look.next_style()
    assert not look.hidden
    assert look.style == STYLES[0]


def test_all_styles_have_one_size_and_place():
    look = Look("fox")
    look.zoom(-2)
    look.next_place()
    for _ in STYLES:
        assert (look.size, look.edge) == (96, UNDER)
        look.next_style()
    look.reset()
    assert (look.size, look.edge) == (100, ON)


def test_there_are_three_places_from_the_top_down():
    assert PLACES == (ABOVE, ON, UNDER)
    assert Look().edge == ON


def test_goes_through_every_place_and_starts_over():
    look = Look()
    for place in (UNDER, ABOVE, ON, UNDER):
        look.next_place()
        assert look.edge == place


@pytest.mark.parametrize("place", [ABOVE, ON, UNDER])
def test_resetting_puts_it_on_the_picture(place):
    look = Look(edge=place)
    look.reset()
    assert look.edge == ON


def test_goes_fifty_steps_up_and_down_from_the_usual_size():
    look = Look()
    assert look.size == 100
    for step in range(1, 51):
        look.zoom(1)
        assert look.size == 100 + 2 * step
    look.zoom(1)
    assert look.size == 200
    look.zoom(-1)
    assert look.size == 198
    look.reset()
    for step in range(1, 51):
        look.zoom(-1)
        assert look.size == 100 - 2 * step
    # It still shows, but it goes no further.
    look.zoom(-1)
    assert look.size == 0
    look.zoom(1)
    assert look.size == 2


@pytest.mark.parametrize(("size", "steps", "after"), [(199, 1, 200), (1, -1, 0)])
def test_an_odd_size_goes_no_further_than_the_end(size, steps, after):
    look = Look("fox", size)
    look.zoom(steps)
    assert look.size == after


@pytest.mark.parametrize(
    ("style", "size", "share"),
    [
        ("fox", 0, 0.25),
        ("fox", 50, 0.625),
        (BASIC, 100, 1),
    ],
)
def test_a_style_starts_at_a_quarter_of_its_usual_size(style, size, share):
    assert Look(style, size).share == pytest.approx(share)


@pytest.mark.parametrize(
    ("style", "size", "part"),
    [(WORLD, 0, 0.5), (WORLD, 100, 0.75), (WORLD_PNFL, 0, 0.5)],
)
def test_the_world_feeds_bar_starts_at_half_the_games_width(style, size, part):
    width = BARS[style].width * Look(style, size).share
    assert width == pytest.approx(part * GAME_WIDTH)


@pytest.mark.parametrize("style", ["cbs", WORLD])
def test_every_press_shows_up_to_the_games_width(style):
    sizes = range(LEAST, MOST + 1, STEP)
    widths = [BARS[style].width * Look(style, size).share for size in sizes]
    assert widths == sorted(set(widths))
    assert widths[-1] == pytest.approx(GAME_WIDTH)


def test_every_bar_has_the_same_logos():
    look = Look("fox")
    seen = []
    for _ in ARTS:
        seen.append(look.logos)
        look.next_logo()
    assert seen == list(ARTS)
    assert look.logos == ARTS[0]


def test_a_copy_goes_its_own_way():
    look = Look("fox", 90, ABOVE, "modern", True, 40)
    copy = look.copy()
    assert copy == look
    before = repr(look)
    copy.zoom(-1)
    copy.next_place()
    assert repr(look) == before
    assert (copy.size, copy.edge) == (88, ON)


def test_hiding_makes_no_other_look():
    assert Look("fox").is_like(Look("fox", hidden=True))


@pytest.mark.parametrize(
    "other",
    [
        Look("cbs"),
        Look("fox", 95),
        Look("fox", edge=ABOVE),
        Look("fox", edge=UNDER),
        Look("fox", logos="modern"),
        Look("fox", hide_at_snap=True),
        Look("fox", transparency=2),
    ],
)
def test_every_choice_makes_a_look_another_one(other):
    assert not Look("fox").is_like(other)
    assert not other.is_like(Look("fox"))


def test_a_copy_of_a_hidden_look_shows():
    look = Look("world", hidden=True)
    assert look.copy() == Look("world")
    assert look.hidden


def test_transparency_goes_up_and_turns_around_only_at_the_ends():
    look = Look()
    assert (GONE, TRANSPARENCY_STEP) == (100, 1)
    assert look.transparency == 0
    seen = []
    for _ in range(202):
        look.fade()
        seen.append(look.transparency)
    assert seen[:100] == list(range(1, 101))
    assert seen[100:200] == list(range(99, -1, -1))
    assert seen[200:] == [1, 2]


@pytest.mark.parametrize(("saved", "after"), [(1, 2), (100, 99)])
def test_transparency_goes_on_from_what_was_saved(saved, after):
    look = Look(transparency=saved)
    look.fade()
    assert look.transparency == after


@pytest.mark.parametrize(("saved", "read"), [(0, 0), (100, 100), (-1, 0), (101, 0)])
def test_transparency_comes_back_only_if_it_makes_sense(tmp_path, saved, read):
    file = tmp_path / "scorebug.toml"
    text = f'[last_used]\nstyle = "fox"\nsize = 75\ntransparency = {saved}\n'
    file.write_text(text, encoding="utf-8")
    assert load_look(file) == Look("fox", 75, transparency=read)


@pytest.mark.parametrize(
    ("lines", "read"),
    [
        ("scoreboard_visibility = 7", 93),
        ("scoreboard_visibility = true", 0),
        # What is new counts more.
        ("scoreboard_visibility = 7\ntransparency = 20", 20),
    ],
)
def test_a_file_from_when_it_was_the_visibility_looks_the_same(tmp_path, lines, read):
    file = tmp_path / "scorebug.toml"
    file.write_text(f"[last_used]\n{lines}\n", encoding="utf-8")
    look = load_look(file)
    assert look.transparency == read
    look.save(file)
    assert "scoreboard_visibility" not in file.read_text(encoding="utf-8")
    assert load_look(file) == look


def test_transparency_is_the_same_for_every_style():
    look = Look()
    look.fade()
    look.next_style()
    assert look.transparency == 1
    look.reset()
    assert look.transparency == 1


def test_is_remembered(tmp_path):
    file = tmp_path / "new folder" / "scorebug.toml"
    look = Look("nbc", 85, ABOVE, "modern", hide_at_snap=True)
    look.save(file)
    assert load_look(file) == look
    look.hide_at_snap = False
    look.save(file)
    assert load_look(file) == look
    look.fade()
    look.save(file)
    assert load_look(file) == look
    assert load_look(file).transparency == 1
    Look("world", hidden=True).save(file)
    assert load_look(file) == Look("world")


@pytest.mark.parametrize("place", [ABOVE, ON, UNDER])
def test_every_place_is_remembered(tmp_path, place):
    file = tmp_path / "scorebug.toml"
    Look("fox", edge=place).save(file)
    assert load_look(file) == Look("fox", edge=place)


@pytest.mark.parametrize(
    ("line", "place"),
    [
        # From before there were three: at the top of the picture, and on it.
        ('edge = "top"', ABOVE),
        ('edge = "bottom"', ON),
        ('edge = "under"', UNDER),
        ('edge = "side"', ON),
    ],
)
def test_a_place_that_makes_no_sense_becomes_the_one_on_the_picture(
    tmp_path, line, place
):
    file = tmp_path / "scorebug.toml"
    file.write_text(f'[last_used]\nstyle = "fox"\n{line}\n', encoding="utf-8")
    assert load_look(file) == Look("fox", edge=place)


@pytest.mark.parametrize(
    "text",
    [
        None,
        "",
        "[last_used",
        "last_used = 5",
    ],
)
def test_starts_fresh_without_a_good_file(tmp_path, text):
    file = tmp_path / "scorebug.toml"
    if text is not None:
        file.write_text(text, encoding="utf-8")
    assert load_look(file) == Look()


@pytest.mark.parametrize(
    ("line", "size"),
    [
        ("size = 0", 0),
        ("size = -1", 100),
        ("size = 200", 200),
        ("size = 201", 100),
        ('size = "big"', 100),
        ("size = 75.5", 100),
        ("size = true", 100),
    ],
)
def test_a_size_that_makes_no_sense_becomes_the_usual_one(tmp_path, line, size):
    file = tmp_path / "scorebug.toml"
    file.write_text(f'[last_used]\nstyle = "fox"\n{line}\n', encoding="utf-8")
    assert load_look(file) == Look("fox", size)


def test_what_every_style_had_of_its_own_is_gone(tmp_path):
    file = tmp_path / "scorebug.toml"
    text = (
        '[last_used]\nstyle = "fox"\nsizes = {fox = 75}\n'
        'places = {fox = "clocks"}\nedges = {fox = "top"}\n'
    )
    file.write_text(text, encoding="utf-8")
    look = load_look(file)
    assert look == Look("fox")
    look.save(file)
    text = file.read_text(encoding="utf-8")
    assert not any(name in text for name in ("sizes", "places", "edges"))


def test_leaves_out_what_makes_no_sense(tmp_path):
    file = tmp_path / "scorebug.toml"
    look = Look("abc", 75, "side", "drawn", 1)  # type: ignore[arg-type]
    look.save(file)
    assert load_look(file) == Look(BASIC, 75)
