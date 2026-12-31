"""The settings file."""

import pytest

from athc import fileio
from athc.errors import ConfigFileError
from athc.scorebug import keys
from athc.scorebug.settings import (
    folder,
    load_last_used,
    load_shortcuts,
    save_last_used,
)

LOOK = {"style": "fox", "size": 75, "edge": "top"}


def test_makes_a_file_with_the_usual_shortcuts(tmp_path):
    file = tmp_path / "new folder" / "scorebug.toml"
    assert load_shortcuts(file) == keys.USUAL
    assert all(text in file.read_text(encoding="utf-8") for text in keys.USUAL.values())
    # And reads it back.
    assert load_shortcuts(file) == keys.USUAL


def test_takes_the_users_shortcuts(tmp_path):
    file = tmp_path / "scorebug.toml"
    file.write_text('[shortcuts]\nbigger = "Ctrl+Up"\n', encoding="utf-8-sig")
    assert load_shortcuts(file) == keys.USUAL | {keys.BIGGER: "Ctrl+Up"}


def test_adds_the_shortcuts_that_are_not_in_the_file(tmp_path):
    file = tmp_path / "scorebug.toml"
    mine = '# Mine.\n[shortcuts]\nbigger = "Ctrl+Up"  # like it was\n'
    last = '\n[last_used]\nstyle = "fox"\n'
    file.write_text(mine + last, encoding="utf-8")
    chosen = load_shortcuts(file)
    text = file.read_text(encoding="utf-8")
    assert text.startswith(mine)
    assert all(f"\n{name} = " in text for name in keys.USUAL)
    assert load_last_used(file) == {"style": "fox"}
    # Once is enough.
    assert load_shortcuts(file) == chosen
    assert file.read_text(encoding="utf-8") == text


def test_a_file_that_still_has_the_field_clocks_shortcut_is_fine(tmp_path):
    file = tmp_path / "scorebug.toml"
    lines = [f'{name} = "{text}"\n' for name, text in keys.USUAL.items()]
    # Under both of its names it does no harm.
    lines.append('use_field_clocks = "Ctrl+Alt+F"\n')
    lines.append('ignore_field_clocks = "Ctrl+Alt+C"\n')
    last = '\n[last_used]\nstyle = "fox"\nhide_at_snap = true\nsizes = {fox = 75}\n'
    text = "# Mine.\n[shortcuts]\n" + "".join(lines) + last
    file.write_text(text, encoding="utf-8")
    assert load_shortcuts(file) == keys.USUAL
    assert file.read_text(encoding="utf-8") == text


def test_a_file_from_when_v_and_t_did_something_else(tmp_path):
    file = tmp_path / "scorebug.toml"
    lines = [
        f'{name} = "{text}"\n'
        for name, text in keys.USUAL.items()
        if name not in ("position", "transparency")
    ]
    lines += [
        'left = "Ctrl+Alt+Left"\n',
        'right = "Ctrl+Alt+Right"\n',
        'top_or_bottom = "Ctrl+Alt+T"\n',
        'scoreboard_visibility = "Ctrl+Alt+V"\n',
    ]
    mine = "# Mine.\n[shortcuts]\n" + "".join(lines)
    last = '\n[last_used]\nstyle = "fox"\nedge = "top"\n'
    file.write_text(mine + last, encoding="utf-8")
    assert load_shortcuts(file) == keys.USUAL
    new = 'position = "Ctrl+Alt+V"\ntransparency = "Ctrl+Alt+T"\n'
    assert file.read_text(encoding="utf-8") == mine + new + last


def test_tells_every_mistake_at_once(tmp_path):
    file = tmp_path / "scorebug.toml"
    text = '[shortcuts]\nbigger = "B"\nsmaller = 5\nlouder = "Ctrl+L"\n'
    file.write_text(text, encoding="utf-8")
    with pytest.raises(ConfigFileError) as caught:
        load_shortcuts(file)
    # The names that nobody knows come first, as in athc.
    assert str(caught.value).splitlines() == [
        f"{file}: Unknown key 'louder' in section 'shortcuts'.",
        f"{file}: Invalid 'bigger=B' in section 'shortcuts'.",
        f"{file}: Invalid 'smaller=5' in section 'shortcuts'.",
    ]
    # Nothing is added to a file that has to be put right first.
    assert file.read_text(encoding="utf-8") == text


def test_ignores_a_shortcut_that_is_gone(tmp_path):
    file = tmp_path / "scorebug.toml"
    text = '[shortcuts]\nshow_on_scoreboard = "Ctrl+Alt+A"\nbigger = "Ctrl+Up"\n'
    file.write_text(text, encoding="utf-8")
    assert load_shortcuts(file) == keys.USUAL | {keys.BIGGER: "Ctrl+Up"}
    assert "show_on_scoreboard" not in keys.USUAL
    # It is the user's, so the line stays.
    assert file.read_text(encoding="utf-8").startswith(text)


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("shortcuts = 5", "Invalid 'shortcuts=5'."),
        ("louder = true", "Unknown key 'louder'."),
        ("[loud]", "Unknown section 'loud'."),
        ("[shortcuts.loud]", "Unknown section 'shortcuts.loud'."),
        ("[shortcuts]\nbigger = true", "Invalid 'bigger=true' in section 'shortcuts'."),
        ("[shortcuts]\nbigger = ['B']", "Invalid 'bigger' in section 'shortcuts'."),
        (
            "[shortcuts",
            "Invalid TOML: Expected ']' at the end of a table declaration (at end of "
            "document).",
        ),
    ],
)
def test_tells_what_is_wrong_with_the_file(tmp_path, text, reason):
    file = tmp_path / "scorebug.toml"
    file.write_text(text, encoding="utf-8")
    with pytest.raises(ConfigFileError) as caught:
        load_shortcuts(file)
    assert str(caught.value) == f"{file}: {reason}"
    # It is the user's, so it stays as it is.
    assert file.read_text(encoding="utf-8") == text


def test_keeps_the_look_and_leaves_the_rest_alone(tmp_path):
    # A folder of its own: athc's tests keep their settings folder in tmp_path too.
    tmp_path = tmp_path / "own"
    tmp_path.mkdir()
    file = tmp_path / "scorebug.toml"
    mine = '# My keys.\n[shortcuts]\nbigger = "Ctrl+Up"  # like it was\n'
    # Notepad may put a mark at the start.
    file.write_text(mine, encoding="utf-8-sig")
    save_last_used(file, LOOK)
    assert load_last_used(file) == LOOK
    # What the user changes in the meantime stays.
    text = file.read_text(encoding="utf-8").replace("Ctrl+Up", "Ctrl+F9")
    file.write_text(text, encoding="utf-8")
    save_last_used(file, LOOK | {"style": "nbc"})
    assert load_last_used(file)["style"] == "nbc"
    text = file.read_text(encoding="utf-8")
    assert text.startswith(mine.replace("Ctrl+Up", "Ctrl+F9"))
    # It does not grow, and leaves nothing else behind.
    save_last_used(file, LOOK | {"style": "nbc"})
    assert file.read_text(encoding="utf-8") == text
    assert list(tmp_path.iterdir()) == [file]


def test_keeps_the_look_when_there_is_no_file(tmp_path):
    file = tmp_path / "new folder" / "scorebug.toml"
    save_last_used(file, LOOK)
    assert load_last_used(file) == LOOK
    assert load_shortcuts(file) == keys.USUAL


@pytest.mark.parametrize(
    "text",
    [
        "last_used = 5\n",
        '[last_used]\n[last_used.sizes]\nfox = 5\n[shortcuts]\nleft = "F5"\n',
        '[last_used]\n[shortcuts]\nleft = "F5"\n[last_used.sizes]\nfox = 5\n',
    ],
)
def test_keeps_the_look_however_the_file_is_written(tmp_path, text):
    file = tmp_path / "scorebug.toml"
    file.write_text(text, encoding="utf-8")
    save_last_used(file, LOOK)
    assert load_last_used(file) == LOOK
    assert file.read_text(encoding="utf-8").count("F5") == text.count("F5")
    save_last_used(file, LOOK)
    before = file.read_text(encoding="utf-8")
    save_last_used(file, LOOK)
    assert file.read_text(encoding="utf-8") == before


def test_a_file_without_shortcuts_gets_the_usual_ones(tmp_path):
    file = tmp_path / "scorebug.toml"
    text = "[last_used]\nstyle = 'fox'\n"
    file.write_text(text, encoding="utf-8")
    assert load_shortcuts(file) == keys.USUAL
    now = file.read_text(encoding="utf-8")
    assert now.startswith(text)
    assert all(f"\n{name} = " in now for name in keys.USUAL)
    assert load_shortcuts(file) == keys.USUAL


def test_tells_that_the_file_is_no_utf_8(tmp_path):
    file = tmp_path / "scorebug.toml"
    file.write_bytes("# Größer\n[shortcuts]\n".encode("cp1252"))
    with pytest.raises(ConfigFileError) as caught:
        load_shortcuts(file)
    assert str(caught.value) == f"{file}: Invalid TOML: Not UTF-8."


def test_tells_that_windows_does_not_open_the_file(tmp_path):
    file = tmp_path / "scorebug.toml"
    file.mkdir()
    with pytest.raises(ConfigFileError) as caught:
        load_shortcuts(file)
    assert str(caught.value) == f"{file}: Access is denied."


def test_tells_that_the_file_cannot_be_made(tmp_path):
    (tmp_path / "folder").write_text("a file", encoding="utf-8")
    file = tmp_path / "folder" / "scorebug.toml"
    with pytest.raises(ConfigFileError) as caught:
        load_shortcuts(file)
    # What is in the way is the folder, which is a file.
    assert str(caught.value).startswith(f"{file.parent}: ")


def test_tells_that_the_file_cannot_be_written(tmp_path):
    # A folder of its own: athc's tests keep their settings folder in tmp_path too.
    tmp_path = tmp_path / "own"
    tmp_path.mkdir()
    file = tmp_path / "scorebug.toml"
    text = "[shortcuts]\n"
    file.write_text(text, encoding="utf-8")
    file.chmod(0o444)
    try:
        with pytest.raises(ConfigFileError) as caught:
            save_last_used(file, LOOK)
    finally:
        file.chmod(0o666)
    assert str(caught.value) == f"{file}: Access is denied."
    assert file.read_text(encoding="utf-8") == text
    # Nor is anything left behind.
    assert list(tmp_path.iterdir()) == [file]


def test_a_save_that_is_refused_is_not_tried_again(tmp_path, monkeypatch):
    # It runs on the loop that draws the score, which must never stand still.
    waits: list[float] = []
    monkeypatch.setattr(fileio.time, "sleep", waits.append)
    file = tmp_path / "scorebug.toml"
    save_last_used(file, LOOK)
    with file.open("rb"), pytest.raises(ConfigFileError):
        save_last_used(file, LOOK | {"style": "nbc"})
    assert waits == []


def test_never_writes_over_a_file_it_cannot_read(tmp_path):
    file = tmp_path / "scorebug.toml"
    text = '[shortcuts]\nbigger = "Ctrl+'
    file.write_text(text, encoding="utf-8")
    with pytest.raises(ConfigFileError) as caught:
        save_last_used(file, LOOK)
    assert str(caught.value).startswith(f"{file}: Invalid TOML: ")
    assert file.read_text(encoding="utf-8") == text
    assert load_last_used(file) == {}


def test_keeps_its_file_in_athcs_settings_folder(tmp_path, monkeypatch):
    monkeypatch.setenv("ATHC_CONFIG_DIR", str(tmp_path))
    assert folder() == tmp_path
