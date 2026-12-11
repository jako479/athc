# fbpro98_stats — Test Matrix

Cases covered for the `.dat` stats file library. Convention in [../../../docs/design/testing-unit.md](../../../docs/design/testing-unit.md).

One row per behavior. `[P]` = parametrized over variants. Input: `make_dat()` = constructed bytes (records from `make_record()`, deleted slots from `make_deleted()`), `records` = built `Record`s (`_record()`, placed in slots by `_data()`) given to `stats_of`, `golden` = real files in `data/` from the 2047 PNFL season: `PNFL-after-week1.dat` (1,703 deleted slots) and its `PNFL-after-week1.lge`, `PNFL-after-week9.dat` (no deleted slots), `PNFL-after-week16.dat`, `PNFL-after-super-bowl.dat`; the last two are checked against `../fbpro98_lge/data/PNFL-after-week16.lge` and `PNFL-after-super-bowl.lge`. Other seasons' regular-season ends, for the fbpro98_standings tests' net touchdowns and the agreement test here: `PNFL-2044-after-week16.dat`, `PNFL-2045-after-week16.dat`, `PNFL-2046-after-week16.dat` and `PNFL-2048-after-week16.dat` (each with its `.lge` in `../fbpro98_lge/data/`; the 2048 pair is also the integration tests' league); `PNFL-before-week1.dat`, 2047 before any game (read by the integration tests); and two finished seasons for the fbpro98_standings and scheduler tests: `PNFL-2046-after-super-bowl.dat` and the PCFL's `PCFL-after-super-bowl.dat` (each with its `.lge` in `../fbpro98_lge/data/`). Golden expected values are the bytes at the offset each test names, a count over the file's live slots (record, block and honor counts), or the `.lge`. Status: ☐ planned · ☑ done. **Implemented** — `pytest tests/unit/fbpro98_stats` → 233 passing (45 in `ctree/`, 188 in `football/`).

The test folders mirror the layers. No `test_schema.py` in either layer: the reader tests pin every constant (the builders use the spec's literal offsets, not the schema's). No `test_model.py` in `ctree/`, whose model has no logic; `football/test_model.py` holds the football model's one rule, `TeamStats.touchdowns`.

## ctree/reader.py — `parse_data_file` / `read_data_file`

The database layer: the file as a header and raw records, no football. Each check's own test compares the whole reason and the default path, `<buffer>`.

### Real files
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Header fields, 4 files | golden | the six fields at 0x00, 0x04, 0x08, 0x14, 0x18, 0x2C | `test_header_fields` `[P]` | ☑ |
| `read` returns `DataFile`; `parse == read` | golden | equal | `test_read_returns_data_file_and_matches_parse` | ☑ |
| `read` accepts a `str` path | golden | equal to `Path` | `test_read_accepts_str_path` | ☑ |
| Records are the live slots in slot order, 4 files | golden | Entries records; offsets rising by whole slots from 140 to the last live slot | `test_records_are_the_live_slots_in_slot_order` `[P]` | ☑ |
| Slot 0, week 16 | golden | `Record(140, 73, 1272, ...)` with its eight values | `test_first_record_of_week_16` | ☑ |

### Header → `InvalidDataFileError`
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Header alone (a fresh stock league) | make_dat | `DataFile(Header(139, 0, 139, 0, 0, 20))` | `test_header_alone_is_an_empty_data_file` | ☑ |
| 139 bytes | make_dat | "shorter than the 140-byte header" | `test_shorter_than_the_header_rejected` | ☑ |
| File end size − 2, size / size − 1 | make_dat | "File end" / accepted | `test_file_end_must_be_the_size_less_one` `[P]` / `test_header_alone_is_an_empty_data_file` | ☑ |
| Record size 19, 21 | make_dat | "Record size" | `test_record_size_must_be_20` `[P]` | ☑ |
| Used end 138 / 139 | make_dat | "below" / accepted | `test_used_end_below_the_header_rejected` / `test_header_alone_is_an_empty_data_file` | ☑ |
| Used end 139 + 39, 139 + 41 / 139 + 40 | make_dat | "whole" / both records read | `test_used_end_not_whole_slots_rejected` `[P]` / `test_used_end_at_whole_slots_accepted` | ☑ |
| Used end one byte and one slot past the file end / at its last byte | make_dat | "past" / accepted | `test_used_end_past_the_file_end_rejected` `[P]` / `test_used_end_at_whole_slots_accepted` | ☑ |
| `0xFF` or `0x00` bytes after the slots | make_dat | ignored; the header read | `test_bytes_after_the_slots_ignored` `[P]` | ☑ |

### Slots
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Live, deleted, live | make_dat | records at 140 and 180; delete stack 160 | `test_deleted_slot_skipped` | ☑ |
| Entries live + 1, live − 1 | make_dat | "Entries" | `test_entries_must_match_live_slots` `[P]` | ☑ |
| Same type and id twice / other id, other type | make_dat | "repeats" at the slot, naming the first / both read | `test_duplicate_record_rejected` / `test_other_id_or_other_type_is_another_record` `[P]` | ☑ |
| `0xFFFF`, `0x8000`, `0x7FFF` | make_dat | −1, −32,768, 32,767 | `test_values_are_signed` `[P]` | ☑ |
| Values 1-8 | make_dat | (1, ..., 8) | `test_all_eight_values_read_in_order` | ☑ |
| Ids 0, 65,535 | make_dat | read | `test_ids_at_both_ends_are_read` `[P]` | ☑ |
| Types 0, 65,534 | make_dat | read: no stats types here | `test_any_type_is_read` `[P]` | ☑ |
| Two problems: file end and record size, record size and used end, used end not whole and past the end, used end and a repeat, a repeat and entries | make_dat | the first in check order | `test_first_problem_in_check_order_reported` `[P]` | ☑ |
| Error names the path first | a broken file in a tmp folder, through `read` | "<path>: ..." and `.path` | `test_error_names_the_path_first` | ☑ |

## football/reader.py — `parse_stats` / `read_stats` / `stats_of`

The football layer: the records' meaning. Built records go to `stats_of`; built bytes go through `parse_stats` or `read_stats` where the test is about what the bytes add. What the database layer alone settles (the bytes after the slots, signed values, ids at both ends) is tested there only; a missing file is tested here only, on the built path.

### Real files
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| `read` returns `StatsFile`; `parse == read` | golden | equal | `test_read_returns_stats_file_and_matches_parse` | ☑ |
| `read` accepts a `str` folder | golden | equal to `Path` | `test_read_accepts_str_league_dir` | ☑ |
| Every record read, 4 files | golden | the header's record count | `test_every_record_is_read` `[P]` | ☑ |
| Ids per block, 4 files | golden | hand-counted sizes | `test_block_sizes` `[P]` | ☑ |
| A quarterback's season and career | golden | whole `PlayerStats`, week 16 | `test_player_season_record` / `test_player_career_record` | ☑ |
| A player's last game, with a penalty | golden | whole `PlayerStats`, week 1 | `test_player_last_game_record` | ☑ |
| A career total past 32,767 | golden | player 550's passing yards read −22,826 | `test_career_total_past_32767_reads_negative` | ☑ |
| A team's season, own and opponents' | golden | whole `TeamStats`, every category | `test_team_and_opponents_season_record` `[P]` | ☑ |
| Players of the Game, week 1 | golden | ids 1-9 and the Player of the Week | `test_players_of_the_game_after_week_one` | ☑ |
| No Player of the Game after the Super Bowl | golden | empty | `test_no_players_of_the_game_after_the_super_bowl` | ☑ |
| Coach of the Year, 4 files | golden | 2, 2, 7, 7 | `test_coach_of_the_year` `[P]` | ☑ |
| All-Pro team | golden | 68 picks, three whole | `test_all_pro_team` | ☑ |
| Awards | golden | 84; the six of 2047 whole | `test_awards` | ☑ |
| Hall of Fame nominees, elected and not | golden | whole `HallOfFameNominee` | `test_hall_of_fame_nominee` `[P]` | ☑ |
| Passing and receiving touchdowns, the 4 files of 2047 and the 4 other seasons' week-16 files, both season blocks | golden | equal for every team | `test_passing_and_receiving_touchdowns_agree` `[P]` | ☑ |
| Season points, week 1 | golden + `.lge` | each team's points for and against, from `touchdowns` and the other scoring stats | `test_season_points_match_the_lge_after_week_one` | ☑ |
| Last-game teams, week 16 and the Super Bowl | golden | all 18 / teams 4 and 17 | `test_last_game_block_holds_the_last_games_teams` `[P]` | ☑ |
| Last game, week 16 and the Super Bowl | golden + `.lge` | every team of the last week or round: opponent and both scores | `test_last_game_matches_the_lge` `[P]` | ☑ |
| Playoffs touch last game only | golden | season, career and honors unchanged | `test_playoffs_leave_season_and_career_unchanged` | ☑ |

### The database layer → `InvalidStatsError`
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Header alone (a fresh stock league) | make_dat | `StatsFile()` | `test_header_alone_is_an_empty_stats_file` | ☑ |
| Live, deleted, live | make_dat | both decoded | `test_records_either_side_of_a_deleted_slot_decoded` | ☑ |
| A database problem | make_dat | `InvalidStatsError` in the database layer's words, with the path, caused by `InvalidDataFileError` | `test_database_error_is_an_invalid_stats_error` | ☑ |
| A bad type, then a repeat | make_dat | "repeats": every database check first | `test_repeated_record_before_a_bad_type` | ☑ |
| Two problems: the header and a slot, entries and a slot | make_dat | the database check | `test_first_problem_in_check_order_reported` `[P]` | ☑ |
| Error names the file and the slot: a bad type, a bad honor id, each after a deleted slot | a file in a tmp folder, through `read_stats` | "<path>: Record at 0xb4: ..." and `.path` | `test_error_names_the_file_and_the_slot` `[P]` | ☑ |
| Missing file | league + tmp folder | `OSError` naming `<league_dir>/<league>.dat` | `test_missing_file_raises_oserror_for_built_path` | ☑ |

### Records
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Categories 0-13 and 17, player and team | records | each stat class; punting value 3 skipped | `test_player_category_decoded` / `test_team_category_decoded` `[P]` | ☑ |
| Each of the 7 blocks | records | its own mapping, the rest empty | `test_each_block_fills_its_own_mapping` `[P]` | ☑ |
| Two categories, one id | records | one `PlayerStats` | `test_records_of_one_id_group_together` | ☑ |
| Field goal range `0x00FF`, `0xFF00` (−256 as read) | records | (255, 0), (0, 255) | `test_field_goal_range_bytes_read_unsigned` `[P]` | ☑ |
| Values past a category | records | ignored | `test_values_past_a_category_are_ignored` | ☑ |
| Deleted slot holding a whole record | make_dat | not read | `test_deleted_slot_skipped` | ☑ |
| Ids 7, 2, 5 | records | keys 2, 5, 7 | `test_mappings_are_in_id_order` | ☑ |
| Categories 0 and 17 at each block's ends | records | read | `test_stats_types_accepted` `[P]` | ☑ |
| One before and one past each block, type 48, `0xFFFE` | records | "not a stats type" at the slot, the default path named | `test_other_types_rejected` `[P]` | ☑ |
| An honor id that does not decode and a bad type, either first | records | the first one's problem | `test_first_problem_in_slot_order_reported` `[P]` | ☑ |

### Categories 14-16 and honors
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Hall of Fame points, 3 player blocks | records | `HallOfFamePoints` | `test_hall_of_fame_points_in_each_player_block` `[P]` | ☑ |
| Penalties, player last game | records | count | `test_penalties_in_player_last_game` | ☑ |
| Nominee year elected 0 / 2047 | records | `None` / 2047; value 0 ignored | `test_hall_of_fame_nominee_in_player_career` `[P]` | ☑ |
| First downs, downs, game details, 4 team blocks | records | each class | `test_team_categories_14_to_16_in_each_team_block` `[P]` | ☑ |
| Score `0x1E18`, `0x00FF`, `0xFF00` | records | (30, 24), (0, 255), (255, 0) | `test_game_score_split` `[P]` | ☑ |
| Possession `0x8001` (−32,767 as read) | records | −32,767, kept signed | `test_possession_past_32767_reads_negative` | ☑ |
| Player of the Game ids 1, 98, 99 / 0, 100 | records | games 0, 97, `None` / "Player of the Game id", the default path named | `test_player_of_the_game` `[P]` / `test_player_of_the_game_id_out_of_range_rejected` `[P]` | ☑ |
| All-Pro ids `0x0001`, `0x04FF` / pick 5, position + 1 of 0, both, 4097 | records | (0, 0, 0), (14, 15, 4) / "pick 5, above 4", "a position + 1 of 0", the pick first, "pick 16, above 4" | `test_all_pro_pick_decoded` `[P]` / `test_all_pro_id_rejected` `[P]` | ☑ |
| Coach of the Year | records | team number | `test_coach_of_the_year_decoded` | ☑ |
| Award codes 90-94, 99 / 89, 95, 98, 100 | records | kind and conference / the whole "Award id ... not an award code" reason | `test_award_decoded` `[P]` / `test_award_code_rejected` `[P]` | ☑ |
| Honors out of order | records | each list in id order | `test_players_of_the_game_in_id_order` / `test_all_pro_in_id_order` / `test_awards_in_id_order` | ☑ |
| Edit by assignment | golden | a team's stats replaced, a category cleared, awards dropped | `test_stats_are_edited_by_assignment` | ☑ |

## football/model.py — `TeamStats.touchdowns`

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Each of the six scoring categories alone, touchdowns 4 among other values | built `TeamStats` | 4 | `test_touchdowns_counts_the_category` `[P]` | ☑ |
| All six, touchdowns 1, 2, 4, 8, 16, 32 | built `TeamStats` | 63 | `test_touchdowns_adds_every_category` | ☑ |
| Receiving 3 with passing 3 / receiving 3 alone | built `TeamStats` | 3 / 0 | `test_touchdowns_leaves_receiving_out` `[P]` | ☑ |
| No records | `TeamStats()` | 0 | `test_touchdowns_without_records_is_zero` | ☑ |
