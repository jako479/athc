# fbpro98-injury

Library for reading the injury names from Front Page Sports Football Pro '98's `injury.dat`.

## Features

- `injury.dat` reader: every injury name, in file order
- The name for a `.pyr` injury byte n is `names[n]`
- A mutable model with `validate()`, which checks every rule the spec states
- In-memory parser (`parse_injury`)

## Setup

```bash
uv sync
```

## Usage

```python
from athc.fbpro98_injury import read_injury
from athc.fbpro98_pyr import read_pyr

injury = read_injury(r"E:\SIERRA\FbPro98")       # reads injury.dat in that folder
injury.names[25]                                 # "Broken leg"

player = read_pyr("PNFL", r"E:\SIERRA\FbPro98").players[3422]
injury.names[player.injury.injury]               # "Broken leg"
player.injury.level                              # 167: injured, so the name holds
```

The injury byte stays after a player heals (pyr.md section 6), so its name means something only while `injury.level` is not 0.

The values shown are the game's `injury.dat` and the PNFL's after week 6 of 2049. `parse_injury(buffer)` is the bytes-in entry point; `read_injury` builds the path from the game folder and wraps file I/O.

## API

- `read_injury(game_dir)` reads `<game_dir>/injury.dat` and returns an `InjuryFile`; `parse_injury(buffer, path)` parses raw bytes, `path` only naming the source in errors (`<path>: <reason>`).
- `InjuryFile`: `names`, every string in file order; the game's file holds 34, the last one empty.
- The model is mutable: assign or edit `names`, then `validate()`. `validate()` raises `ValueError` on the first rule broken, naming the field (`names[2]: Must hold no NUL character`).
- `validate()` checks: at least one name; each name in the Windows ANSI code page, holding no NUL; the whole file fitting the u16 size field (2 + 2 per name + each name's bytes and its NUL at most 65,535).
- `InvalidInjuryError`, the first problem in file order: empty file; shorter than the 4-byte header; a size field that is not the file size less 2; a group count that is not 1; no room for the first offset; a first offset that is odd or below 4; an offset table past the file end; an offset not right after the previous string; a string with no NUL before the file end; a byte the Windows ANSI code page lacks; bytes after the last string; then whatever `validate()` finds.

## Testing

```bash
uv run pytest
```

## How it works

### Module layout

```
src/athc/fbpro98_injury/
├── __init__.py    # public API re-exports
├── model.py       # InjuryFile; validate()
├── schema.py      # header and offset table offsets, structs
└── reader.py      # read_injury / parse_injury; InvalidInjuryError
```

The model is one file object holding the names as a list of strings. It is mutable, edited by assignment ([architecture.md](architecture.md#file-libraries)), and checked by `InjuryFile.validate()`, which the reader calls last; a model built or edited in Python is checked the same way.

### What this package does

- Reads the game's `injury.dat` into a list of names, in file order.
- Knows the file name: `read_injury(game_dir)` reads `<game_dir>/injury.dat`.
- Checks the header (the size field and the group count), takes the string count from the first offset (spec section 3), then walks the strings: each offset must point right after the previous string's NUL, each string must end in a NUL before the file end, and nothing may follow the last one.
- Reads each name through the Windows ANSI code page; a byte it lacks is an error naming the string and its offset, never a guessed character.

### What this package does NOT do

- Write `injury.dat`.
- Name an injury byte past the list, or find a player's injury; the caller looks up `names[n]`.
- Know where the game folder is; the caller supplies it.
- Read `msg.dat` on purpose: it has the same layout, and the tests read it only to show the reader is not tuned to `injury.dat`.

See [formats/injury.md](../formats/injury.md) for the format.

### Testing

- `tests/unit/fbpro98_injury/test_reader.py` — real fixtures (the game's `injury.dat`, the spec's sample, its names pinned; `msg.dat`, the same layout), the names the injury screen showed for three `.pyr` injury bytes, built bytes for each check and limit.
- `tests/unit/fbpro98_injury/test_model.py` — `validate()`, each rule at its limit and one past it on models built in Python.

Fixtures in `tests/unit/fbpro98_injury/data/` are real game files.
