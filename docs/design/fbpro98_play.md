# fbpro98-play

Library for parsing Front Page Sports Football Pro '98 play (`.ply`) files.

## Features

- `.ply` parser
- Play / special / user category
- Player offsets, headers and logic boxes
- Game category name resolution
- Play attributes from the play's logic: timed pass, QB run, rollout, defensive front

## Setup

```bash
uv sync
```

## Usage

```python
from athc.fbpro98_play import read_play

play_file = read_play("some_play.ply")
print(play_file.play_category)
print(play_file.special_category)
print(play_file.user_category)
print(play_file.player_offsets[0])
print(play_file.player_headers[0].position)
print(play_file.is_timed_pass, play_file.is_rollout(100))
print(play_file.defensive_front)
```

## API

- `read_play(path)` reads a `.ply` and returns a `PlayFile`; `parse_play(buffer, path)` parses raw bytes, `path` only naming the source in errors (`<path>: <reason>`).
- `PlayFile`: `file_path`, `stream_length`, `player_offsets`, `player_headers`, `player_logic`, `play_category`, `special_category`, `user_category`; `is_offensive` / `is_defensive` / `is_special`; `category` (a category enum member, `UNKNOWN_CATEGORY` when the special category is unrecognized) and `category_name`.
- Play attributes on `PlayFile`, normal plays only: `is_timed_pass`, `is_qb_run`, `is_rollout(margin)` (the caller picks the margin; 90 units to a yard) and `defensive_front` (`DefensiveFront.THREE_FOUR` / `FOUR_THREE` / `TWO_DL`, or `None`); the rules: [How athc reads a play](playpool.md#how-athc-reads-a-play), whose "it's a pass play" / "it's a run play" clauses playpool applies — `PlayFile` reads the players' logic alone.
- `PlayerHeader`: `offset`, `rank`, `player_type`, `position`.
- `PlayerLogic`: `pre_snap` and `after_snap`, each a list of `LogicBox` (`x`, `y`, `commands`); `Command`: `code`, `arguments` (one or two, as the low four bits of the command's count byte say; the high four bits are ignored).
- Every class is a mutable dataclass with list fields, edited by assignment ([architecture.md](architecture.md#file-libraries)); the library has no writer, so nothing checks an edit.
- Categories: `OffensiveCategory`, `DefensiveCategory`, `SpecialOffensiveCategory`, `SpecialDefensiveCategory`; each member has `code`, `long`, `is_run`, `is_pass`. The defensive fakes carry the offense's names, as the game shows them: `Fake FG Run`, `Fake FG Pass`, `Fake Punt Run`, `Fake Punt Pass`. `resolve_category(play_category, special_category, user_category)` names one from raw bytes.
- `CategoryLabels`: a league's labels for the offense and defense categories, built from the two `league.toml` tables with `CategoryLabels.from_tables(offense, defense, path)` (`ConfigFileError` on a bad entry, naming `path` when given). `label(category)` is the league label, else the game name; `offense_by_label(label)` / `defense_by_label(label)` look a category up by its league label within one side.
- `InvalidPlayFileError`: a bad block ID (`Invalid header '<id>' at 0x0.`), or a damaged file — a size field that doesn't match the file length, a file too short for the category bytes or a player header, or a player record too short for its logic boxes — which all read `The play file is invalid or corrupted.`. `read_play` also raises it for an unrecognized special category (`Unrecognized play category (…).`), where `parse_play` returns a file whose `category` is `UNKNOWN_CATEGORY`.

## Testing

```bash
pytest
```

## How it works

### Module layout

```
src/athc/fbpro98_play/
├── __init__.py    # public API re-exports
├── model.py       # PlayFile + play attributes, PlayerHeader, PlayerLogic, category enums + resolve_category, DefensiveFront
├── reader.py      # parse_play, read_play, InvalidPlayFileError
└── schema.py      # struct layouts, P95 block identifier, command and position codes
```

`formats/ply.md` documents the on-disk byte layout.

### What this package does

- Parses `.ply` files into mutable `PlayFile` records, each player's logic boxes included
  (`player_logic`: `PlayerLogic` → `LogicBox` → `Command`)
- Tells the play attributes from the players' logic, on normal plays only:
  - offense: `is_timed_pass`, `is_qb_run` and `is_rollout(margin)` from the
    QB's boxes from the snap on (the caller picks the margin); with two QBs,
    either counts;
  - defense: `defensive_front` from the count of down linemen and the
    category (`None` when the category has no front).
- Exposes file-native classification:
  - `play_category` (raw integer from the file)
  - `special_category` (raw integer)
  - `user_category` (raw integer)
  - Properties: `is_offensive`, `is_defensive`, `is_special`
- Names play categories: four per-side enums (`OffensiveCategory`, `DefensiveCategory`,
  `SpecialOffensiveCategory`, `SpecialDefensiveCategory`), each member carrying its
  `code` and `long` (game name), plus `is_run`/`is_pass`.
  `resolve_category(play_category, special_category, user_category)` and
  `PlayFile.category` name a category from the raw bytes; `category_name` is `category.long`.
  The side comes from the play category's bit 0. A special play is named by its
  special category. A normal play is named from the bits of its user category, as
  the game names it, so every code has a category: `0xFF` or `0xFE` is User
  Specific; else Goal Line wins over the direction and Razzle Dazzle over the
  distance; a run has no distance and a defensive pass no direction.
  Only a special category outside the side's table is unrecognized: it resolves to
  `UNKNOWN_CATEGORY` (never `None`), and `read_play` rejects the file.
- Reads a command's argument count from the low four bits of its byte, so high
  bits never shift the commands after it; a count above 2 reads no arguments,
  as in the game.
- Holds a league's category labels: `CategoryLabels` (`labels.py`), built from the
  `[categories.offense]` / `[categories.defense]` tables of `league.toml` by
  `CategoryLabels.from_tables` (`ConfigFileError` on a bad entry). `label(category)` is the
  league label, else the game name; `offense_by_label` / `defense_by_label` resolve a
  label within one side. Special categories never have labels.
- Validates structural correctness of `.ply` bytes

### What this package assumes

- Input files come from FbPro '98 or another producer that follows the `.ply` format

### What this package enforces

Raise `InvalidPlayFileError` for:
- File too small to contain a header
- Invalid block magic
- Stream length / offset table not internally consistent
- A player offset inside the header or category bytes (below 25)
- Player record prefix corruption
- A player record too short for its logic boxes
- An unrecognized special category (`read_play` only)

Invalid block magic and an unrecognized special category say what was found; every
other case is one message, `The play file is invalid or corrupted.`, as most
file readers word a damaged file.

### What this package does NOT do

- Pool building, folder layout, and folder/file mismatch warnings (live in `playpool`)
- Mechanical run/pass — `is_run`/`is_pass` reflect the category *label*, not the play design

### Testing

- `tests/unit/fbpro98_play/` — parsing real `.ply` fixtures, structural error paths,
  category resolution, play attributes, league labels; the matrix:
  `tests/unit/fbpro98_play/README.md`

Fixtures are real game-produced `.ply` files, plus one zero-byte play from the pool for the damaged-file case; the real ones are the authoritative ground truth for any wire-format question.
