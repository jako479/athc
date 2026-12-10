# Game Text in the Windows ANSI Code Page Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every text field athc reads from or writes to a game file goes through one helper that uses the Windows ANSI code page (Python's `mbcs`), strict both ways, instead of ASCII.

**Architecture:** A new module `athc/gametext.py` holds the codec name and `decode`/`encode`/`encodable`. Each library reader replaces its `.decode("ASCII", errors="replace")` with the helper and turns a decode failure into its own invalid-file error at the same place it raises its other field errors; each `validate()` that checked ASCII checks that the text encodes and counts encoded bytes; the writers encode through the helper. The play pool skips, with a `WARN`-style issue line, a play whose path inside the pool cannot be stored, and the pool folder's own name is checked once by `play_dir()` and by `playpool check`.

**Tech Stack:** Python 3.13, Click, pytest; no new dependencies.

**Spec:** `docs/superpowers/specs/2026-10-26-ansi-code-page-design.md`

## Global Constraints

- Codec: `mbcs`, strict both ways; no stand-in code page. Windows only.
- Validation wording: `Must be in the Windows ANSI code page`; a length check counts encoded bytes and says `bytes` where it said `characters`.
- Reader wording for a bad byte: `... byte 0xNN ... is not in the Windows ANSI code page.`, each in that reader's own message shape (exact texts per task).
- Play pool line: `<path>: Name has a character the game cannot store. Skipped.`; folder line: `The folder name has a character the game cannot store.`
- Block IDs and chunk tags (`G95`, `J95`, `S98`, `F95`, `I95`, the `.lge` tags), the `.pln` map filename constant and the `.lge` tag display stay ASCII.
- Nothing printed changes apart from the new issue line, the new folder error and the validation messages that said ASCII.
- Tests build their game bytes with `.encode("mbcs")`; a test that needs a byte the code page lacks does `monkeypatch.setattr(gametext, "CODEC", "ascii")` and feeds `0xE9`; a test that needs a character the code page lacks uses `"\U0001F600"` (an emoji). The stock fixtures in `tests/integration/data` and the unit `data` folders must still read.
- Every new text file is UTF-8 with CRLF line endings and a final newline; a tool that writes LF is corrected before the file is left (`.py` and `.md` alike).
- Ruff format at 88 columns, double quotes; full type hints; `from __future__ import annotations`.
- Before each commit and at the end: `uv run pytest`, `uv run ruff check .`, `uv run ruff format .`, `uv run pyright`, one command per call, all green; coverage stays at or above 92%.
- Commit messages are one line, prefixed with the owning tool (`athc:`, `fbpro98_gameplan:`, `playpool:`, `convert-pdb:`); never mention Claude, Anthropic or any AI tool; no trailers.
- Never commit to `main`; the branch is `worktree-ansi-code-page`.

## Review Focus

- A play file or folder named with `É` loads into the pool, and a `.pln` filename or stock name holding `É` passes `validate()` and is written as one byte: Task 2 (model and writer tests) and Task 7 (pool test).
- A `.lg2` filename field, not only the folder field, with a bad byte is rejected naming the filename field: Task 4 (parametrized test).
- A `.pdb` tendency record's team name with a bad byte is rejected like a play record's: Task 6 (tendency test).
- A `.pdb` whose team and play names hold `É` converts to a workbook that shows them: Task 6 (workbook test).
- A stock play name shorter than 8 with `É` (`ÉLAN`) round-trips with its NUL padding stripped: Task 2 (writer test).

---

### Task 1: The game text helper

**Files:**
- Create: `src/athc/gametext.py`
- Create: `tests/unit/test_gametext.py`
- Commit also: `docs/superpowers/specs/2026-10-26-ansi-code-page-design.md`, `docs/superpowers/plans/2026-10-27-ansi-code-page.md`

**Interfaces:**
- Produces (every later task imports `from athc import gametext`):
  - `CODEC: str = "mbcs"` — read at call time by both functions, so a test can monkeypatch it.
  - `FOLDER_NAME_UNSTORABLE: str = "The folder name has a character the game cannot store."`
  - `decode(data: bytes) -> str` — strict; raises `UnicodeDecodeError` (a `ValueError`) with `.start` at the bad byte.
  - `encode(text: str) -> bytes` — strict; raises `UnicodeEncodeError` (a `ValueError`).
  - `encodable(text: str) -> bool` — True when `encode` would succeed.

- [ ] **Step 1: Write the failing tests** in `tests/unit/test_gametext.py`

```python
from athc import gametext
from athc.gametext import decode, encodable, encode

ACCENTED = "É"
EMOJI = "\U0001F600"


def test_encode_is_one_byte_per_character() -> None:
    assert encode(ACCENTED) == ACCENTED.encode("mbcs")
    assert len(encode(ACCENTED)) == 1


def test_decode_round_trips() -> None:
    assert decode(encode(ACCENTED)) == ACCENTED


def test_decode_rejects_a_byte_the_code_page_lacks(monkeypatch) -> None:
    monkeypatch.setattr(gametext, "CODEC", "ascii")
    with pytest.raises(UnicodeDecodeError) as exc:
        decode(b"Jos\xe9")
    assert exc.value.start == 3


def test_encode_rejects_a_character_the_code_page_lacks() -> None:
    with pytest.raises(UnicodeEncodeError):
        encode(EMOJI)


@pytest.mark.parametrize(
    ("text", "expected"), [(ACCENTED, True), (EMOJI, False), ("", True)]
)
def test_encodable(text: str, expected: bool) -> None:
    assert encodable(text) is expected
```

- [ ] **Step 2: Run them to verify they fail**

Run: `uv run pytest tests/unit/test_gametext.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'athc.gametext'`

- [ ] **Step 3: Implement `src/athc/gametext.py`**

Module docstring: game text is the Windows ANSI code page, one byte per character, strict both ways; athc's own files stay Unicode. `decode` is `data.decode(CODEC)`, `encode` is `text.encode(CODEC)`, `encodable` tries `encode` and returns False on `UnicodeEncodeError`. The constants and the three functions exactly as the Interfaces block names them.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/unit/test_gametext.py -v`
Expected: PASS (5 tests, the parametrized one counted as 3)

- [ ] **Step 5: Make both new files CRLF, then lint, format and type-check**

Run: `uv run ruff check .`, `uv run ruff format .`, `uv run pyright`
Expected: no findings; after `ruff format .` the two files are still CRLF (check the bytes).

- [ ] **Step 6: Commit**

```bash
git add src/athc/gametext.py tests/unit/test_gametext.py docs/superpowers/specs/2026-10-26-ansi-code-page-design.md docs/superpowers/plans/2026-10-27-ansi-code-page.md
git commit -m "athc: game text helper for the Windows ANSI code page"
```

---

### Task 2: fbpro98_gameplan

**Files:**
- Modify: `src/athc/fbpro98_gameplan/model.py:70` (docstring), `:168-169` (validate docstring), `:332-340` (`_check_play_fields`), `:344-347` (`_record_size`), `:356-361` (`_check_ascii`)
- Modify: `src/athc/fbpro98_gameplan/reader.py:208`, `:224`
- Modify: `src/athc/fbpro98_gameplan/writer.py:124-128`
- Test: `tests/unit/fbpro98_gameplan/test_model.py:306-331`, `tests/unit/fbpro98_gameplan/test_reader.py:343-360`, `tests/unit/fbpro98_gameplan/test_writer.py`
- Docs: `docs/formats/pln.md:4`, `:82`, `:88`, `:216`; `docs/design/fbpro98_gameplan.md:131`

**Interfaces:**
- Consumes: `gametext.decode`, `gametext.encode` (Task 1).
- Produces: `_check_text(location: str, text: str) -> bytes` in model.py replaces `_check_ascii`: raises `ValueError(f"{location}: Must be in the Windows ANSI code page")` on `UnicodeEncodeError`, then `ValueError(f"{location}: Must not contain NUL")` as before, and returns the encoded bytes. The stock name check uses those bytes: `ValueError(f"{label}: play_name: Must be at most {_PLAY_NAME_LENGTH} bytes, got {len(data)}")`. `_record_size` counts `len(gametext.encode(play.filename)) + 1` (validate runs `_check_play_fields` on every play before it sizes the records, so the encode there cannot fail).
- Produces: in reader.py, `_bad_byte(record: int, position: int, byte: int, path: Path) -> InvalidGamePlanError` returning `InvalidGamePlanError(f"Play record at {record:#x}: byte {byte:#04x} at {position:#x} is not in the Windows ANSI code page.", path)`; `record` is `body_start`, `position` is `body_start + e.start`.

- [ ] **Step 1: Write the failing model tests** in `test_model.py`: delete `test_validate_rejects_a_non_ascii_filename` and `test_validate_rejects_a_non_ascii_stock_play_name`, change the over-8 message to bytes, add the rest.

```python
def test_validate_accepts_an_accented_filename():
    play = _make_custom(special_category=0)
    play.filename = "É.PLY"
    _with_normal(play).validate()


def test_validate_rejects_a_filename_outside_the_code_page():
    play = _make_custom(special_category=0)
    play.filename = "\U0001F600.PLY"
    _rejects(
        _with_normal(play),
        "Normal slot 0: filename: Must be in the Windows ANSI code page",
    )


def test_validate_accepts_an_8_byte_accented_stock_play_name():
    _with_stock(play_name="É" * 8).validate()


def test_validate_rejects_a_stock_play_name_over_8():
    _rejects(
        _with_stock(play_name="A" * 9),
        "Normal slot 0: play_name: Must be at most 8 bytes, got 9",
    )


def test_validate_rejects_a_9_byte_accented_stock_play_name():
    _rejects(
        _with_stock(play_name="É" * 9),
        "Normal slot 0: play_name: Must be at most 8 bytes, got 9",
    )


def test_validate_rejects_a_stock_play_name_outside_the_code_page():
    _rejects(
        _with_stock(play_name="\U0001F600"),
        "Normal slot 0: play_name: Must be in the Windows ANSI code page",
    )
```

- [ ] **Step 2: Write the failing reader tests** in `test_reader.py`: replace `test_non_ascii_byte_in_a_filename_raises` with these three; `test_nul_inside_a_stock_play_name_raises` stays as it is.

```python
def test_accented_byte_in_a_filename_reads(offense_bytes: bytearray) -> None:
    body = _record_offset(offense_bytes, 0) + G95_PLAY_HEADER.size
    offense_bytes[body] = 0xE9
    play = parse_gameplan(bytes(offense_bytes)).normal_plays[0]
    assert isinstance(play, CustomPlayRef)
    assert play.filename[0] == b"\xe9".decode("mbcs")


def test_byte_outside_the_code_page_in_a_filename_raises(
    offense_bytes: bytearray, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gametext, "CODEC", "ascii")
    body = _record_offset(offense_bytes, 0) + G95_PLAY_HEADER.size
    offense_bytes[body] = 0xE9
    with pytest.raises(InvalidGamePlanError) as exc:
        parse_gameplan(bytes(offense_bytes))
    assert str(exc.value) == (
        f"<buffer>: Play record at {body:#x}: byte 0xe9 at {body:#x} is not in "
        "the Windows ANSI code page."
    )


def test_byte_outside_the_code_page_in_a_stock_play_name_raises(
    offense_bytes: bytearray, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gametext, "CODEC", "ascii")
    body = _record_offset(offense_bytes, LAST_SLOT) + G95_PLAY_HEADER.size
    offense_bytes[body + 4] = 0xE9
    with pytest.raises(InvalidGamePlanError) as exc:
        parse_gameplan(bytes(offense_bytes))
    assert str(exc.value) == (
        f"<buffer>: Play record at {body:#x}: byte 0xe9 at {body + 4:#x} is not "
        "in the Windows ANSI code page."
    )
```

- [ ] **Step 3: Write the failing writer tests** in `test_writer.py` (after `test_all_64_slots_filled`)

```python
def test_accented_filename_round_trips() -> None:
    original = read_gameplan(OFFENSE_PATH)
    edited = _with_normals(original, [_make_play("É")])
    data = build_gameplan(edited)
    assert "plays\\Offense\\PSR\\É.ply".encode("mbcs") + b"\x00" in data
    assert parse_gameplan(data) == edited


def test_accented_stock_play_name_round_trips() -> None:
    original = read_gameplan(OFFENSE_PATH)
    stock = copy.copy(STOCK_NORMAL)
    stock.play_name = "ÉLAN"
    edited = _with_normals(original, [stock])
    data = build_gameplan(edited)
    assert "ÉLAN".encode("mbcs").ljust(8, b"\x00") in data
    assert parse_gameplan(data) == edited
```

- [ ] **Step 4: Run the three files to verify the new tests fail**

Run: `uv run pytest tests/unit/fbpro98_gameplan -v`
Expected: the new and changed tests FAIL (`Must be ASCII` raised, `UnicodeEncodeError` from the writer, `NameError: gametext`); the rest PASS.

- [ ] **Step 5: Implement model.py**

`_check_text` as the Interfaces block says; `_check_play_fields` calls it for the filename and, for a stock play, keeps its bytes for the length check; `_record_size` encodes. Docstrings: `StockPlayRef.play_name` says "at most eight bytes in the Windows ANSI code page"; the `validate()` docstring says "a filename in the Windows ANSI code page without NUL, a stock play name of at most 8 bytes".

- [ ] **Step 6: Implement reader.py**

Both decodes become `gametext.decode(...)` inside `try`/`except UnicodeDecodeError as e`, raising `_bad_byte(body_start, body_start + e.start, buffer[body_start + e.start], path) from None`. The stock name keeps `.rstrip("\x00 ")` after decoding all eight bytes. Block IDs and the S98 data (`:145`, `:246`, `:271`, `:288`) stay as they are.

- [ ] **Step 7: Implement writer.py**

`_build_play` encodes `play.filename` and `play.play_name` with `gametext.encode`; the comment at `:125` says "validate() keeps the name to 8 bytes". `_build_s98` stays ASCII.

- [ ] **Step 8: Run the tests to verify they pass**

Run: `uv run pytest tests/unit/fbpro98_gameplan -v`
Expected: PASS

- [ ] **Step 9: Update the docs**

- `docs/formats/pln.md:4`: `- **Encoding:** Integers are little-endian; strings are in the Windows ANSI code page, one byte per character, unless noted.`
- `:82` description: `NUL-terminated play file path in the Windows ANSI code page (cstr = bytes ending in `0x00`)`
- `:88` description: `Fixed 8-byte name in the Windows ANSI code page (NUL-padded)`
- `:216`: `- A byte outside the Windows ANSI code page in a custom play filename or a stock play name, or a NUL inside a stock play name`
- `docs/design/fbpro98_gameplan.md:131`: `a custom play's `filename` is in the Windows ANSI code page without NUL; a stock play's `play_name` is at most 8 bytes in that code page, its `map_offset` fits a u32 and its `map_size` a u16`

- [ ] **Step 10: Lint, format, type-check, then commit**

Run: `uv run ruff check .`, `uv run ruff format .`, `uv run pyright`
Expected: no findings

```bash
git add src/athc/fbpro98_gameplan tests/unit/fbpro98_gameplan docs/formats/pln.md docs/design/fbpro98_gameplan.md
git commit -m "fbpro98_gameplan: play names and paths in the Windows ANSI code page"
```

---

### Task 3: fbpro98_lge

**Files:**
- Modify: `src/athc/fbpro98_lge/reader.py:295-318` (`_take_conference`, `_take_division`, `_take_team`), `:331-336` (`_read_text`)
- Test: `tests/unit/fbpro98_lge/test_reader.py:333-338`
- Docs: `docs/formats/lge.md:4`, `docs/formats/cities.md:4`

**Interfaces:**
- Consumes: `gametext.decode` (Task 1).
- Produces: `_read_text(chunks: _Chunks, where: str, data: bytes, offset: int, size: int) -> str`; on `UnicodeDecodeError` it raises `chunks.error(f"{where} byte {b:#04x} is not in the Windows ANSI code page.")`, `b` the plain (unmasked) byte. `where` is built by the caller from the chunk offset read with `chunks.offset` *before* its `take`: `f"{_tag_name(ID_C03)} chunk at {offset:#x}: conference name"`, `... D03 ...: division name`, `... T03 ...: team name`, `... T03 ...: nickname`. `_tag_name` stays latin-1 (a tag display, not game text).

- [ ] **Step 1: Write the failing tests**: replace `test_non_ascii_byte_decodes_as_replacement` with these two.

```python
def test_accented_names_read(
    make_chunks,
    make_chunk,
    make_conference_data,
    make_division_data,
    make_team_data,
    make_lge,
):
    chunks = make_chunks()
    chunks[C03] = make_chunk(ID_C03, make_conference_data(1, "Élite".encode("mbcs")))
    chunks[D03] = make_chunk(ID_D03, make_division_data(1, "Été".encode("mbcs")))
    chunks[T03] = make_chunk(
        ID_T03, make_team_data(1, "Montréal".encode("mbcs"), "Équipe".encode("mbcs"))
    )
    lge = parse_lge(make_lge(chunks))
    conference = lge.conferences[0]
    assert (conference.name, conference.divisions[0].name) == ("Élite", "Été")
    assert _names(_only_team(lge)) == ("Montréal", "Équipe")


def test_byte_outside_the_code_page_rejected(
    make_chunks, make_chunk, make_team_data, make_lge, monkeypatch
):
    monkeypatch.setattr(gametext, "CODEC", "ascii")
    chunks = make_chunks()
    chunks[T03] = make_chunk(ID_T03, make_team_data(1, b"Montr\xe9al"))
    offset = len(b"".join(chunks[:T03]))
    with pytest.raises(InvalidLgeError) as exc:
        parse_lge(make_lge(chunks))
    assert str(exc.value) == (
        f"<buffer>: T03 chunk at {offset:#x}: team name byte 0xe9 is not in the "
        "Windows ANSI code page."
    )
```

- [ ] **Step 2: Run them to verify they fail**

Run: `uv run pytest tests/unit/fbpro98_lge/test_reader.py -v -k "accented or outside_the_code_page"`
Expected: FAIL (replacement characters read; `NameError: gametext`)

- [ ] **Step 3: Implement reader.py** as the Interfaces block says.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/unit/fbpro98_lge -v`
Expected: PASS, the real-file tests included

- [ ] **Step 5: Update the docs**

- `docs/formats/lge.md:4`: `- **Encoding:** Integers little-endian; strings in the Windows ANSI code page, one byte per character, NUL-terminated, with leftover text after the NUL. Team and roster chunks are masked (section 8).`
- `docs/formats/cities.md:4`: `- **Encoding:** Integers little-endian; strings in the Windows ANSI code page, one byte per character, NUL-terminated, with leftover text after the NUL. Not masked.`

- [ ] **Step 6: Lint, format, type-check, then commit**

Run: `uv run ruff check .`, `uv run ruff format .`, `uv run pyright`
Expected: no findings

```bash
git add src/athc/fbpro98_lge tests/unit/fbpro98_lge docs/formats/lge.md docs/formats/cities.md
git commit -m "fbpro98_lge: names in the Windows ANSI code page"
```

---

### Task 4: fbpro98_lg2

**Files:**
- Modify: `src/athc/fbpro98_lg2/reader.py:125-131` (`_read_string`)
- Test: `tests/unit/fbpro98_lg2/test_reader.py:339-342`
- Docs: `docs/formats/lg2.md:4`

**Interfaces:**
- Consumes: `gametext.decode` (Task 1).
- Produces: `_read_string` keeps its signature; on `UnicodeDecodeError` it raises `InvalidLg2Error(f"Byte {b:#04x} at {offset + e.start:#x} in {label} field is not in the Windows ANSI code page.", path)`.

- [ ] **Step 1: Write the failing tests**: replace `test_non_ascii_byte_decodes_as_replacement` with these two (`FOLDER_SIZE` comes from `athc.fbpro98_lg2.schema`).

```python
def test_accented_byte_reads(make_entry, make_team, make_entries):
    entries = make_entries(0, make_entry(folder="José".encode("mbcs")))
    lg2 = parse_lg2(make_team(entries))
    assert lg2.teams[0].first_half.offense.profile == "José\\O1.prf"


@pytest.mark.parametrize(
    ("field", "entry", "at"),
    [
        ("folder", {"folder": b"Jos\xe9"}, 3),
        ("filename", {"filename": b"\xe9.prf"}, FOLDER_SIZE),
    ],
)
def test_byte_outside_the_code_page_rejected(
    make_entry, make_team, make_entries, monkeypatch, field: str, entry: dict, at: int
):
    monkeypatch.setattr(gametext, "CODEC", "ascii")
    with pytest.raises(InvalidLg2Error) as exc:
        parse_lg2(make_team(make_entries(0, make_entry(**entry))))
    assert str(exc.value) == (
        f"<buffer>: Byte 0xe9 at {at:#x} in {field} field is not in the Windows "
        "ANSI code page."
    )
```

- [ ] **Step 2: Run them to verify they fail**

Run: `uv run pytest tests/unit/fbpro98_lg2 -v -k "accented or outside_the_code_page"`
Expected: FAIL

- [ ] **Step 3: Implement reader.py** as the Interfaces block says.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/unit/fbpro98_lg2 -v`
Expected: PASS

- [ ] **Step 5: Update the doc**

`docs/formats/lg2.md:4`: `- **Encoding:** Strings in the Windows ANSI code page, one byte per character.`

- [ ] **Step 6: Lint, format, type-check, then commit**

Run: `uv run ruff check .`, `uv run ruff format .`, `uv run pyright`
Expected: no findings

```bash
git add src/athc/fbpro98_lg2 tests/unit/fbpro98_lg2 docs/formats/lg2.md
git commit -m "fbpro98_lg2: file names in the Windows ANSI code page"
```

---

### Task 5: fbpro98_pyr

**Files:**
- Modify: `src/athc/fbpro98_pyr/reader.py:124-139` (`_parse_header`), `:184-186` (`_parse_player` names), `:208-212` (`_read_text`)
- Modify: `src/athc/fbpro98_pyr/model.py:208-212` (`_check_length`) and its three callers
- Test: `tests/unit/fbpro98_pyr/test_reader.py:374-376`, `tests/unit/fbpro98_pyr/test_model.py:80`, `:143-150`
- Docs: `docs/formats/pyr.md:4`

**Interfaces:**
- Consumes: `gametext.decode`, `gametext.encode` (Task 1).
- Produces: `_read_text(field: bytes, label: str) -> str` raising `ValueError(f"{label}: Byte {b:#04x} is not in the Windows ANSI code page")`; `_parse_player` passes `"first_name"` / `"last_name"` (its caller already wraps a `ValueError` as `Record {index} at {offset:#x}: {e}.`); `_parse_header` passes `"name"` and wraps a `ValueError` as `InvalidPyrError(f"Header: {e}.", path)`.
- Produces: `_check_text(location: str, text: str) -> None` in model.py replaces `_check_length`: `ValueError(f"{location}: Must be in the Windows ANSI code page")` on `UnicodeEncodeError`, else `ValueError(f"{location}: Must be at most {NAME_SIZE} bytes, got {size}")` when the encoded size is over `NAME_SIZE`.

- [ ] **Step 1: Write the failing reader tests**: replace `test_non_ascii_byte_decodes_as_replacement` with these three.

```python
def test_accented_byte_reads(make_record, make_pyr):
    record = make_record(100, first="José".encode("mbcs"))
    assert parse_pyr(make_pyr([record])).players[100].first_name == "José"


def test_byte_outside_the_code_page_in_a_name_rejected(
    make_record, make_pyr, monkeypatch
):
    monkeypatch.setattr(gametext, "CODEC", "ascii")
    record = make_record(100, first=b"Jos\xe9")
    _rejects(
        make_pyr([record]),
        "Record 0 at 0x3c: first_name: Byte 0xe9 is not in the Windows ANSI "
        "code page.",
    )


def test_byte_outside_the_code_page_in_the_header_name_rejected(
    make_header, make_pyr, monkeypatch
):
    monkeypatch.setattr(gametext, "CODEC", "ascii")
    _rejects(
        make_pyr(header=make_header(name=b"Jos\xe9")),
        "Header: name: Byte 0xe9 is not in the Windows ANSI code page.",
    )
```

- [ ] **Step 2: Write the failing model tests**: change the two `characters` messages (`:80`, `:149`) to `bytes`; add these two.

```python
@pytest.mark.parametrize("field", ["first_name", "last_name"])
def test_accented_name_limits(field: str):
    _pyr_file(_player(100, **{field: "É" * 13})).validate()
    _rejects(
        _pyr_file(_player(100, **{field: "É" * 14})),
        f"player 100: {field}: Must be at most 13 bytes, got 14",
    )


def test_name_outside_the_code_page_rejected():
    _rejects(
        _pyr_file(_player(100, first_name="\U0001F600")),
        "player 100: first_name: Must be in the Windows ANSI code page",
    )
```

- [ ] **Step 3: Run them to verify they fail**

Run: `uv run pytest tests/unit/fbpro98_pyr -v`
Expected: the new and changed tests FAIL; the rest PASS.

- [ ] **Step 4: Implement reader.py and model.py** as the Interfaces block says.

- [ ] **Step 5: Run the tests to verify they pass**

Run: `uv run pytest tests/unit/fbpro98_pyr -v`
Expected: PASS, the four real files included

- [ ] **Step 6: Update the doc**

`docs/formats/pyr.md:4`: `- **Encoding:** Integers little-endian; strings in the Windows ANSI code page, one byte per character. Every byte after the header is coded (section 3).`

- [ ] **Step 7: Lint, format, type-check, then commit**

Run: `uv run ruff check .`, `uv run ruff format .`, `uv run pyright`
Expected: no findings

```bash
git add src/athc/fbpro98_pyr tests/unit/fbpro98_pyr docs/formats/pyr.md
git commit -m "fbpro98_pyr: names in the Windows ANSI code page"
```

---

### Task 6: pdbtoexcel (`convert-pdb`)

**Files:**
- Modify: `src/athc/pdbtoexcel/pdb.py:185-216` (`_read_play`, `_read_tendency`)
- Modify: `src/athc/pdbtoexcel/excel_workbook.py:140`, `:475`, `:479`, `:525`, `:529`, `:589`, `:593`
- Modify: `src/athc/pdbtoexcel/workbook_creator.py:173-174`, `:227`, `:238`
- Test: `tests/unit/pdbtoexcel/conftest.py:59-60`, `:78`; `tests/unit/pdbtoexcel/test_pdb.py`; `tests/unit/pdbtoexcel/test_workbook_creation.py`
- Docs: `docs/formats/pdb.md:4`

**Interfaces:**
- Consumes: `gametext.decode`, `gametext.encode` (Task 1).
- Produces: in `_read_play`, after `is_valid()` passes, `play_name` and `team_name` come from `gametext.decode`; a `UnicodeDecodeError` becomes `InvalidPDBError(f"Play data at {offset:#x}: {field} byte {b:#04x} is not in the Windows ANSI code page.", Path(self.filename))`, `field` being `play name` or `team name` and `offset` the record's (as the warning line computes it). The renamed play is stored with `gametext.encode(play_name)`. `_read_tendency`, after `is_valid()`, decodes `team_name` once the same way: `Tendency data at {offset:#x}: team name byte ...`. Every other `.decode("ASCII")` in the package becomes `gametext.decode(...)` (they run on bytes the reader already accepted).
- The test builders `make_play_data` and `make_tendency` encode with `gametext.encode`.

- [ ] **Step 1: Write the failing reader tests** in `test_pdb.py`

```python
def test_accented_names_read(tmp_path: Path) -> None:
    play = make_play_data(PLAY_DATA.PLAY_TYPE.RUN, "Équipe", "ÉLAN01", play_count=1)
    pdb = PDB(str(write_pdb(tmp_path / "accented.pdb", plays=[play])))
    assert ("Équipe", "ÉLAN01") in pdb.plays[PLAY_DATA.PLAY_TYPE.RUN]


@pytest.mark.parametrize(
    ("attribute", "field"), [("play_name", "play name"), ("team_name", "team name")]
)
def test_byte_outside_the_code_page_in_a_play_record_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, attribute: str, field: str
) -> None:
    monkeypatch.setattr(gametext, "CODEC", "ascii")
    play = make_play_data(PLAY_DATA.PLAY_TYPE.RUN, "Team", "PLAY")
    setattr(play, attribute, b"\xe9")
    path = write_pdb(tmp_path / "bad.pdb", plays=[play])
    with pytest.raises(InvalidPDBError) as exc:
        PDB(str(path))
    assert str(exc.value) == (
        f"{path}: Play data at 0x1: {field} byte 0xe9 is not in the Windows ANSI "
        "code page."
    )


def test_byte_outside_the_code_page_in_a_tendency_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gametext, "CODEC", "ascii")
    tendency = make_tendency("Team")
    tendency.team_name = b"\xe9"
    path = write_pdb(tmp_path / "bad.pdb", tendencies=[tendency])
    with pytest.raises(InvalidPDBError) as exc:
        PDB(str(path))
    assert str(exc.value) == (
        f"{path}: Tendency data at 0x1: team name byte 0xe9 is not in the Windows "
        "ANSI code page."
    )
```

- [ ] **Step 2: Write the failing workbook test** in `test_workbook_creation.py`

```python
def test_accented_names_reach_the_workbook(tmp_path: Path) -> None:
    plays = [make_play_data(PASS, "Équipe", "ÉLAN01", play_count=1, total_yards=7)]
    wb = _build(tmp_path, plays, [make_record("ÉLAN01")])
    values = {c.value for ws in wb.worksheets for row in ws.iter_rows() for c in row}
    assert {"Équipe", "ÉLAN01"} <= values
```

- [ ] **Step 3: Run them to verify they fail**

Run: `uv run pytest tests/unit/pdbtoexcel -v -k "accented or outside_the_code_page"`
Expected: FAIL (`UnicodeEncodeError` from the ASCII builders, `UnicodeDecodeError` escaping `PDB`)

- [ ] **Step 4: Implement** `conftest.py`, `pdb.py`, `excel_workbook.py` and `workbook_creator.py` as the Interfaces block says.

- [ ] **Step 5: Run the tests to verify they pass**

Run: `uv run pytest tests/unit/pdbtoexcel -v`
Expected: PASS, the real-file snapshot included

- [ ] **Step 6: Update the doc**

`docs/formats/pdb.md:4`: `- **Encoding:** Integers little-endian; strings in the Windows ANSI code page, one byte per character (NUL-padded fixed buffers).`

- [ ] **Step 7: Lint, format, type-check, then commit**

Run: `uv run ruff check .`, `uv run ruff format .`, `uv run pyright`
Expected: no findings

```bash
git add src/athc/pdbtoexcel tests/unit/pdbtoexcel docs/formats/pdb.md
git commit -m "convert-pdb: team and play names in the Windows ANSI code page"
```

---

### Task 7: The play pool and the pool folder's name

**Files:**
- Modify: `src/athc/playpool/reader.py:176-195` (`_read_play_file`)
- Modify: `src/athc/config.py:481-488` (`play_dir`)
- Modify: `src/athc/cli/playpool/check.py:57-63` (the given-folder branch)
- Test: `tests/unit/playpool/test_reader.py`, `tests/integration/test_config.py:1247-1268`, `tests/integration/test_playpool_check.py`
- Docs: `docs/design/playpool.md:12`, `:54`, `:100-101`, `:123`; `docs/design/gameplan.md:116`; `docs/usage/playpool.txt`

**Interfaces:**
- Consumes: `gametext.encodable`, `gametext.FOLDER_NAME_UNSTORABLE` (Task 1).
- Produces: `_read_play_file` first computes `rel = file_path.relative_to(pool.root_dir)` and, when `not gametext.encodable(str(rel))`, appends `f"{file_path}: Name has a character the game cannot store. Skipped."` to the pool's issues and returns before `read_play` (the pool folder's own name is not checked here).
- Produces: `play_dir` raises `ConfigFileError(f"{FOLDER_NAME_UNSTORABLE} Run 'athc config set play_path FOLDER'.", path)` when `not gametext.encodable(path.name)`, after its folder check; its docstring says so.
- Produces: `playpool check` with a given folder raises `AthcError(FOLDER_NAME_UNSTORABLE, folder)` after its `is_dir()` check, no hint, like its other two lines.

- [ ] **Step 1: Write the failing pool tests** in `tests/unit/playpool/test_reader.py` (module constant `EMOJI = "\U0001F600"`; `shutil` and `PLAYS` are already imported)

```python
def test_accented_play_name_loads(tmp_path: Path) -> None:
    shutil.copy(next(PLAYS.glob("**/AF21rm12.ply")), tmp_path / "É.ply")
    pool = read_play_pool(tmp_path)
    assert pool.find_by_name("É") is not None
    assert pool.issues == []


def test_play_name_the_game_cannot_store_is_an_issue(tmp_path: Path) -> None:
    bad = tmp_path / f"{EMOJI}.ply"
    shutil.copy(next(PLAYS.glob("**/AF21rm12.ply")), bad)
    _copy_play("AF21rm12", tmp_path)
    pool = read_play_pool(tmp_path)
    assert pool.issues == [f"{bad}: Name has a character the game cannot store. Skipped."]
    assert pool.find_by_name(EMOJI) is None
    assert pool.find_by_name("AF21rm12") is not None


def test_play_folder_the_game_cannot_store_is_an_issue(tmp_path: Path) -> None:
    _copy_play("AF21rm12", tmp_path / EMOJI)
    pool = read_play_pool(tmp_path)
    bad = tmp_path / EMOJI / "AF21rm12.ply"
    assert pool.issues == [f"{bad}: Name has a character the game cannot store. Skipped."]
    assert pool.find_by_name("AF21rm12") is None
```

- [ ] **Step 2: Write the failing `play_dir` tests** in `tests/integration/test_config.py` after `test_play_dir_is_a_file`

```python
def test_play_dir_accented_name_is_the_folder(tmp_path: Path) -> None:
    folder = tmp_path / "É"
    folder.mkdir()
    assert play_dir(folder) == folder


def test_play_dir_name_the_game_cannot_store(tmp_path: Path) -> None:
    folder = tmp_path / "\U0001F600"
    folder.mkdir()
    with pytest.raises(ConfigFileError) as exc:
        play_dir(folder)
    assert str(exc.value) == (
        f"{folder}: The folder name has a character the game cannot store. "
        "Run 'athc config set play_path FOLDER'."
    )
```

- [ ] **Step 3: Write the failing command tests** in `tests/integration/test_playpool_check.py` (module constant `EMOJI = "\U0001F600"`)

```python
def test_accented_folder_checks(runner, tmp_path: Path) -> None:
    result = run(runner, clean_tree(tmp_path / "É"))
    assert result.exit_code == 0


def test_folder_name_the_game_cannot_store_exit_2(runner, tmp_path: Path) -> None:
    folder = clean_tree(tmp_path / EMOJI)
    result = run(runner, folder)
    assert result.exit_code == 2
    assert result.stdout == ""
    assert result.stderr == (
        f"FAIL {folder}: The folder name has a character the game cannot store.\n"
    )


def test_league_play_path_name_the_game_cannot_store_gets_the_hint(
    runner, tmp_path: Path, make_league: MakeLeague, write_config: WriteConfig
) -> None:
    play_path = clean_tree(tmp_path / EMOJI)
    league_with(make_league, LEAGUE, play_path)
    write_config(athc_toml())
    result = run(runner)
    assert result.exit_code == 2
    assert result.stdout == ""
    assert result.stderr == (
        f"FAIL {play_path}: The folder name has a character the game cannot store. "
        "Run 'athc config set play_path FOLDER'.\n"
    )
```

- [ ] **Step 4: Run them to verify they fail**

Run: `uv run pytest tests/unit/playpool tests/integration/test_config.py tests/integration/test_playpool_check.py -v -k "accented or cannot_store"`
Expected: FAIL (the emoji play loads; the folders pass)

- [ ] **Step 5: Implement** `playpool/reader.py`, `config.py` and `cli/playpool/check.py` as the Interfaces block says.

- [ ] **Step 6: Run the tests to verify they pass**

Run: `uv run pytest tests/unit/playpool tests/integration/test_config.py tests/integration/test_playpool_check.py -v`
Expected: PASS

- [ ] **Step 7: Update the docs**

- `docs/design/playpool.md:12`: add `, and plays whose name or folder the game cannot store` to the list of what is reported; `:54`, `:100-101`, `:123`: beside "invalid and unreadable files", `a play whose path inside the pool has a character the Windows ANSI code page lacks is noted and skipped the same way`.
- `docs/design/gameplan.md:116`: after the sentence on each slot's play path, add `The pool skips a play whose path the game cannot store, and `play_dir()` refuses a pool folder whose name it cannot store, so no such path reaches the game plan.`
- `docs/usage/playpool.txt`: under "What it checks" add `- A play whose name or folder has a character the game cannot store.`; in the exit-code 2 list add `a play_path or FOLDER whose name the game cannot store (FAIL <folder>: The folder name has a character the game cannot store., with the hint for a play_path)`.

- [ ] **Step 8: Lint, format, type-check, then commit**

Run: `uv run ruff check .`, `uv run ruff format .`, `uv run pyright`
Expected: no findings

```bash
git add src/athc/playpool/reader.py src/athc/config.py src/athc/cli/playpool/check.py tests/unit/playpool/test_reader.py tests/integration/test_config.py tests/integration/test_playpool_check.py docs/design/playpool.md docs/design/gameplan.md docs/usage/playpool.txt
git commit -m "playpool: skip a play the game cannot name; check the pool folder's name"
```

---

### Task 8: Cross-cutting docs and project meta

**Files:**
- Modify: `docs/design/architecture.md:36` (module tree), `:132-137` (Windows version support), `:260` (the `validate()` bullet)
- Modify: `README.md:3`, `docs/formats/prf.md:4`
- Modify: `CHANGELOG.md` (top of `## athc`), `STATUS.md` (`Updated` date, `## athc`, each library section touched, `## playpool`, `## Decisions`), `WORKLOG.md` (top entry)

- [ ] **Step 1: architecture.md**

- Module tree, after the `fileio.py` line: `gametext.py                          # decode/encode game text: the Windows ANSI code page, strict`
- Windows version support, as the section's first line: `Game text is read and written in the Windows ANSI code page through Python's `mbcs` codec, which exists only on Windows, so athc runs on Windows only.`
- The `validate()` bullet: replace the final parenthetical `(a play pool path with a character outside ASCII reaches it through `build_custom_play`, as it did before through the ASCII encode)` with `(the play pool skips a play whose path the Windows ANSI code page cannot store, so none reaches `build_custom_play`)`.
- A new bullet after **Atomic writes.**: `- **Game text.** Every text field of a game file (team, player and play names, file names) goes through `athc.gametext`: `decode` and `encode`, both strict in the Windows ANSI code page (`mbcs`), and `encodable`. A byte the code page lacks makes the file invalid on read, named by the reader's own error; a character it lacks is a `validate()` error (`Must be in the Windows ANSI code page`), and length checks count encoded bytes. Block IDs and chunk tags are ASCII constants and stay so. athc's own files (TOML, workbooks, reports) stay Unicode.`

- [ ] **Step 2: README.md and prf.md**

- `README.md`, after line 3: `athc runs on Windows only.`
- `docs/formats/prf.md:4`: `- **Encoding:** Integers little-endian; strings in the Windows ANSI code page, one byte per character, unless noted.` (the profile reader decodes block IDs only; the line describes the embedded game plan's text)

- [ ] **Step 3: CHANGELOG.md**, at the top of `## athc`, newest first

```
- athc: runs on Windows only
- playpool: a play whose name or folder the game cannot store is skipped with a warning; a play pool folder whose name the game cannot store is a config error
- athc: the game's text fields (team, player and play names, file names) are read and written in the Windows ANSI code page instead of ASCII, so a play named É works; a byte the code page lacks makes a file invalid on read, and a character it lacks is refused before a write
```

- [ ] **Step 4: STATUS.md**

- `Updated 2026-10-26.` becomes `Updated 2026-10-27.`
- Under `## athc`, a new `### Game text (2026-10-27)` subsection before `### CLI and help (1.0.0)`: one bullet saying every game-file text field goes through `athc/gametext.py` in the Windows ANSI code page, strict both ways, with a link to the architecture bullet; one bullet that athc is Windows only.
- A bullet at the top of each of `## fbpro98_gameplan`, `## fbpro98_lg2`, `## fbpro98_lge`, `## fbpro98_pyr`, `## pdbtoexcel — `convert-pdb`` and `## playpool`, dated 2026-10-27, saying what that library now does (its text fields in the code page; the gameplan and pyr `validate()` messages; the pool's skipped plays and the folder check).
- `## Decisions`, at the top: `- **Game text is in the Windows ANSI code page, strict both ways.** The game stores names one byte per character in the machine's ANSI code page and shows É from a file; athc reads and writes those fields with Python's `mbcs` codec and never replaces or guesses a byte, so athc runs on Windows only. Decided 2026-10-26.`

- [ ] **Step 5: WORKLOG.md**, at the top

```
- 2026-10-27 — **Windows ANSI code page**: the readers, writers and
  `validate()` of every file library, and convert-pdb's `.pdb` reader, moved
  from ASCII to the Windows ANSI code page through one helper
  (`athc/gametext.py`), strict both ways, because the game stores names that
  way and a play named É works in it. The play pool skips a play whose path
  the game cannot store, and `play_dir()` and `playpool check` refuse a pool
  folder whose name it cannot store. The format specs say so. athc is
  Windows only from here.
```

- [ ] **Step 6: Run everything**

Run: `uv run pytest`, `uv run ruff check .`, `uv run ruff format .`, `uv run pyright`
Expected: all green, coverage at or above 92%

- [ ] **Step 7: Commit**

```bash
git add docs/design/architecture.md README.md docs/formats/prf.md CHANGELOG.md STATUS.md WORKLOG.md
git commit -m "athc: docs for game text in the Windows ANSI code page"
```
