# fbpro98_gameplan — Test Matrix

Covers reader / model / writer for the `.pln` gameplan library. Convention in [../../../docs/design/testing-unit.md](../../../docs/design/testing-unit.md). **Implemented** — `pytest tests/unit/fbpro98_gameplan` → 122 passing. Status: ☑ done. `[P]` = parametrized.

Inputs: game-saved `offense.pln` / `defense.pln` in `data/` (+ `data/expected/*_normal_by_slot.txt`, the 64-slot name dumps); the error tests mutate or cut a copy of the offense bytes (`offense_bytes` in `conftest.py`) at offsets from the tests' own copy of the pln.md layout. `both_sides` in `conftest.py` runs a test on both files. Writer tests split the written bytes at the pln.md offsets and compare them with the real files' bytes and hand-written records and counts; nothing is read back.

## reader.py — `test_reader.py`

### Valid (both fixtures unless noted)
| Area | Status |
|---|---|
| `profile_type` per side | ☑ |
| Normal plays: exact slot layout vs `expected/*_normal_by_slot.txt` | ☑ |
| Custom special plays of categories 1-10 (expected names inline) | ☑ |
| Clock categories 11/12: offense `RUNCLOCK` / `STOPCLOK` stock records in full; defense empty | ☑ |
| `parse_gameplan(bytes)` and `read_gameplan(path)` each give offense.pln's slots, its hand-read special records and its profile type; `InvalidGamePlanError` is an `AthcError` | ☑ |

### Error → `InvalidGamePlanError`
| Case | Status |
|---|---|
| Path first in the message; audible bytes printed as hex; nonexistent path → `OSError` | ☑ |
| Truncation at each block's limit and one byte short `[P]`: header + offsets, G95 past EOF, J95, S98 header, S98 data past EOF | ☑ |
| G95 size one past EOF; exactly EOF passes on to the J95 check `[P]` | ☑ |
| Truncated play header; truncated stock play record (G95 end moved into the last record) | ☑ |
| Bad G95 / J95 / S98 block id, each naming its offset | ☑ |
| Play offset below the records; at the G95 end | ☑ |
| Missing null terminator; a byte outside ASCII in a filename; a NUL inside a stock play name; stock flag 2; an unrecognized special category (`0x0D`); a normal play with a category code outside the tables (`0x3F`) read; custom record in a clock slot (`validate()` error wrapped, `<buffer>` path) | ☑ |
| J95 size 6 / 8 `[P]`; profile type 2; J95 count mismatch | ☑ |
| S98 size 11 / 13 `[P]`; S98 content | ☑ |
| Wrong parity, offense and defense `[P]` | ☑ |

## model.py — `test_model.py` (constructed `GamePlan`)
| Area | Status |
|---|---|
| Editing by assignment, then `validate()`; a deep copy edits apart | ☑ |
| `validate()`: profile type −1 / 2 rejected `[P]`; slot counts (normal 63 / 65 and special 11 / 13 rejected `[P]`); stock-only clock categories by side; custom/stock typing; `special_category` alignment; side-of-ball parity (normal/special); special-in-normal-slot | ☑ |
| `validate()` field widths: a category byte 0 / 255 accepted, −1 / 256 rejected; a category code outside the tables (`0x3E`) accepted; a non-ASCII or NUL-holding filename; a stock play name of 8 / 9 characters, non-ASCII; `data_offset` and `data_size` at their maximum / one past; other audible bytes; another map filename; a record offset of 65,535 / 65,536 | ☑ |
| Properties `is_offense` / `is_defense` | ☑ |
| `custom_special_plays` view (10 entries, correct slots) | ☑ |
| `CustomPlayRef.name` stem extraction `[P]` | ☑ |
| `new_gameplan` per side `[P]`: validates, every normal and custom special slot empty, stock specials equal the game-saved file's | ☑ |
| `new_gameplan` per side `[P]`: build then parse gives it back | ☑ |
| `new_gameplan` file size follows the side (offense even, defense odd) | ☑ |
| Two `new_gameplan` results edit apart | ☑ |
| `normal_slot_label` `[P]`: slot 0 `1-1`, slot 3 `1-4`, slot 4 `2-1`, slot 63 `16-4` | ☑ |

## writer.py — `test_writer.py`
| Area | Status |
|---|---|
| `build_gameplan` reproduces the file; `write_gameplan` round trip byte-identical (both fixtures); no temp file left | ☑ |
| Special plays survive a normal-plays write: offense.pln's special records unchanged after the new normal record | ☑ |
| `build_gameplan` refuses an invalid plan; `write_gameplan` refuses one and writes nothing | ☑ |
| Empty slot → zero offset in the offsets table; `<64` slots filled, the rest empty; all 64 filled: offsets, record bytes and counts as written by hand | ☑ |
| J95 counts follow the normal plays; a stock play in a normal slot counts as stock; custom special plays set the special count (records in slot order, by hand) | ☑ |
| Pad to the side's parity (offense even, defense odd) `[P]` | ☑ |

No `test_schema.py`: the reader and writer tests pin every constant.
