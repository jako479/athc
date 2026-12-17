# fbpro98_injury — Test Matrix

Cases covered for the `injury.dat` injury names library. Convention in [../../../docs/design/testing-unit.md](../../../docs/design/testing-unit.md).

One row per behavior. `[P]` = parametrized over variants. Input: `make_injury()` = constructed bytes (each string with its NUL behind a valid header and offset table; the size, group count, offsets and any bytes after the last string can be set), `golden` = real files in `data/`, from `E:\SIERRA\FbPro98`: `injury.dat` (the spec's sample, 34 strings, 560 bytes) and `msg.dat` (the game's messages, the same layout, 49 strings, 2,440 bytes). Golden expected values are the spec's table of names (docs/formats/injury.md section 5) and pyr.md section 6. `model` = an `InjuryFile` built in Python. Status: ☐ planned · ☑ done. **Implemented** — `pytest tests/unit/fbpro98_injury` → 52 passing.

## reader.py — `parse_injury` / `read_injury`

### Real files
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Every name in file order | golden | the spec's 34 strings, the last empty | `test_real_file_names` | ☑ |
| `.pyr` injury bytes checked on the injury screen | golden | 20 `Sore knee`, 22 `Knee-cartilage injury`, 25 `Broken leg` | `test_pyr_injury_bytes_name_the_screen_names` `[P]` | ☑ |
| The same layout in `msg.dat` | golden | 49 strings; the first empty; the second the `HIKE` message, holding a newline; the last the `gameXXYY` message | `test_same_layout_reads_msg_dat` | ☑ |
| `read` returns `InjuryFile`; `parse == read` | golden | equal | `test_read_returns_injury_file_and_matches_parse` | ☑ |
| `read` accepts a `str` folder | golden | equal to `Path` | `test_read_accepts_str_game_dir` | ☑ |
| Missing file | tmp folder | `OSError` naming `<game_dir>/injury.dat` | `test_missing_file_raises_oserror_for_built_path` | ☑ |

### Built files
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Three strings, one empty | make_injury | `Sore knee`, `""`, `Broken leg` | `test_built_file_parses` | ☑ |
| The smallest file: one empty string, 7 bytes | make_injury | the bytes `05 00 01 00 04 00 00`; `[""]` | `test_one_string_file_parses` | ☑ |
| Accented byte | make_injury, `Entorse é` in the code page | read as `Entorse é` | `test_accented_byte_reads` | ☑ |
| Byte outside the code page | string 1 with byte `0xe9`, the codec set to ASCII | "String 1 at 0x18: Byte 0xe9 is not in the Windows ANSI code page." | `test_byte_outside_the_code_page_rejected` | ☑ |

### Size → `InvalidInjuryError`
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Empty file | bytes | "Empty file." | `test_empty_file_rejected` | ☑ |
| 1 and 3 bytes | make_injury | "File is 3 bytes, shorter than the 4-byte header." | `test_file_shorter_than_header_rejected` `[P]` | ☑ |
| Size field 557, 559 on the real file | golden, patched | "Header size is 557, expected 558, the file size less 2." | `test_size_field_not_file_size_less_2_rejected` `[P]` | ☑ |
| 65,537 bytes (size 65,535) / 65,538 | make_injury | parsed / "Header size is 0, expected 65536, the file size less 2." | `test_size_field_limit` | ☑ |

### Header → `InvalidInjuryError`
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Group count 0, 2, `0xFFFF` | make_injury | "Header group count is 2, expected 1." | `test_group_count_not_1_rejected` `[P]` | ☑ |
| Size and group count both wrong | make_injury | the size message | `test_size_checked_before_group_count` | ☑ |

### Offset table → `InvalidInjuryError`
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| 4 and 5 bytes | make_injury | "File is 5 bytes, too short for the first string offset at 0x04." | `test_no_first_offset_rejected` `[P]` | ☑ |
| First offset 0, 2, 3, 5 | make_injury | "First string offset is 0x0003; it must be even and at least 0x0004." | `test_first_offset_odd_or_below_4_rejected` `[P]` | ☑ |
| First offset `0x0010` in an 8-byte file | make_injury | "Offset table ends at 0x12, past the file end at 0x8." | `test_offset_table_past_file_end_rejected` | ☑ |
| A 6-byte file: the table ending at the file end / one past it | make_injury | "String 0 at 0x6 has no NUL before the file end." / "Offset table ends at 0x8, past the file end at 0x6." | `test_offset_table_at_the_file_end` `[P]` | ☑ |
| Offset 1 one short / one long | make_injury | "String offset 1 at 0x6 is 0x000f, expected 0x0010, right after string 0." | `test_offset_not_after_previous_string_rejected` `[P]` | ☑ |

### Strings → `InvalidInjuryError`
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| The last string's NUL dropped, the string named / empty | make_injury, size kept true | "String 1 at 0x18 has no NUL before the file end." | `test_string_without_nul_rejected` `[P]` | ☑ |
| 1 and 2 bytes after the last string | make_injury | "1 byte after the last string, at 0x19." / "2 bytes ..." | `test_bytes_after_the_last_string_rejected` `[P]` | ☑ |
| Error names the path first | bytes | "injury.dat: ..." and `.path` | `test_error_names_the_path_first` | ☑ |
| No path given | bytes | "<buffer>: Empty file." and `.path` | `test_error_names_buffer_when_no_path_given` | ☑ |

## model.py — `InjuryFile.validate()`

Each rule at its limit and one past it; `model` = an `InjuryFile` built in Python.

| Case | Expected | Test | Status |
|---|---|---|---|
| Valid file | passes | `test_valid_file_passes` | ☑ |
| One name, empty or not / none | pass / "names: Must hold at least 1 name, got 0" | `test_one_name_is_enough` `[P]`, `test_no_names_rejected` | ☑ |
| A name outside the code page (an emoji) | "names[1]: Must be in the Windows ANSI code page" | `test_name_outside_the_code_page_rejected` | ☑ |
| A name with a NUL | "names[2]: Must hold no NUL character" | `test_name_with_nul_rejected` | ☑ |
| One name of 65,530 / 65,531 characters | passes / "names: Must fit 65535 bytes after the size field, got 65536" | `test_size_limit` `[P]` | ☑ |
| The same in accented characters | one byte each: the same limit | `test_accented_name_counts_encoded_bytes` `[P]` | ☑ |
| Three names at the limit / one byte more | passes / the size message: every offset counted | `test_size_limit_counts_every_offset` | ☑ |
| Bad names at index 0 and 3 | the first one's message | `test_first_problem_in_order_reported` | ☑ |
| A name with a NUL and the size past the limit | the name's message | `test_name_checked_before_size` | ☑ |

No `test_schema.py`: the reader tests on real files pin every constant (the builder uses the spec's literal offsets, not the schema's).
