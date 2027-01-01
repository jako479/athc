# Integration — Test Matrix

CLI end-to-end cases. Convention in [../../docs/design/testing-integration.md](../../docs/design/testing-integration.md).

One row per behavior. `[P]` = parametrized. Input: `data/` real `.prf` + rules; `tmp` = constructed. Exit: 0 done / 1 findings / 2 error / 130 Ctrl-C. Expected names the stream: results, `OK` / `SKIP` lines and tallies on stdout; progress, `WARN` / `FAIL` lines and Click's usage text on stderr. A stream of one line is pinned whole (`== "...\n"`); a substring only picks a line out of many. Status: ☐ planned · ☑ done. **Implemented** — `pytest tests/integration` passes.

The batch commands' shared path handling (`collect_files`: file / folder / tree / missing / other kind / empty / repeats / wildcards, `**` included) is tested once, in [tests/unit/test_cli_files.py](../unit/test_cli_files.py).

## `athc profile check` — `check_file`
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Offense violations format | data | head + indented details; "offense", "FG range" | `test_check_file_offense_format` | ☑ |
| Defense violations format | data | "defense" head | `test_check_file_defense_format` | ☑ |
| Clean, no rules | data | `(0, "<path>: offense, FG range 36")` | `test_check_file_clean` | ☑ |
| Malformed `.prf` | tmp | raises `InvalidProfileError` naming the file; the loop catches it | `test_check_file_malformed_raises` | ☑ |
| **Golden report (real)** | data ↔ expected | byte-equal report (path normalized) | `test_check_file_matches_golden` `[P]` | ☑ |

## `athc profile check` — command (CliRunner)
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| No path given | cwd + league | current directory checked; `-r` recurses; empty dir: exit 0, stderr `WARN .: No .prf files.`, stdout the tally | `test_cli_no_path_checks_current_directory` / `test_cli_no_path_recursive` / `test_cli_no_path_empty_directory` | ☑ |
| `--rules` removed | option | exit 2; stderr: Click's "No such option" | `test_cli_rules_option_removed` | ☑ |
| `--gameplan` removed | option | exit 2; stderr: Click's "No such option" | `test_cli_gameplan_option_rejected` | ☑ |
| Violations | data + league | exit 1; stdout: headline, details, "1 file checked" tally | `test_cli_violations_exit_1` | ☑ |
| Multiple files | data + league | exit 1; stdout: "2 files checked" tally | `test_cli_multiple_files` | ☑ |
| Directory / `-r` | tmp + league | exit 1; stdout tally | `test_cli_directory` / `test_cli_recursive` | ☑ |
| Wildcard PROFILE | `Off*.prf` in tmp + league | athc expands it: the two matches only; exit 1; "2 files checked" | `test_cli_wildcard_path` | ☑ |
| Clean | data + league with an empty `profile.toml` | exit 0; stdout: `OK   <file>: offense, FG range 36` and the tally; stderr empty | `test_cli_clean_exit_0` | ☑ |
| Missing path | tmp | exit 2; stderr: `FAIL <path>: The system cannot find the file specified.`; stdout: the tally | `test_cli_missing_path` | ☑ |
| Malformed `.prf` | tmp + league | exit 2; stderr: `FAIL <file>: ...` | `test_cli_malformed_prf` | ☑ |
| Bug in one file, batch goes on | two files; the reader raises `RuntimeError` for one | exit 2; stderr: `FAIL <file>: Unexpected error. See <log> for details.`; the other checked | `test_cli_bug_in_one_file_keeps_the_batch_going` | ☑ |
| Continues past bad file | tmp + league | exit 2; stderr: `FAIL` for the bad file; stdout: the good file's line and the tally | `test_cli_continues_past_bad` | ☑ |
| Bug in one file | reader raises for one of two (monkeypatched) | exit 2; stderr: `FAIL <file>: Unexpected error. See <log> for details.`; the other file checked; the traceback in the log | `test_cli_bug_in_one_file_keeps_the_batch_going` | ☑ |
| Help screens | `--help` on `profile check` / `profile`; bare `profile` | stdout == the plan's screen (78 columns); bare group: its help on stderr, exit 2 | `test_help_screen` / `test_group_help_screen` / `test_bare_group_shows_its_help_on_stderr` | ☑ |
| A profile key | `off2`, `team = 'Denver'` | that file checked; "1 file checked" | `test_cli_key_checks_that_file` | ☑ |
| Two keys | `off1 def1` | exit 1; both files, in order; "2 files checked, 2 with violations, 0 failed" | `test_cli_two_keys` | ☑ |
| Key among paths | DEF1, `off1`, OFF1 | reports in PROFILE order | `test_cli_key_keeps_path_order` | ☑ |
| Missing key file | `off2 off1`, DEN-OFF2 deleted | exit 2; stderr: `FAIL <file>: The system cannot find the file specified. Run 'athc config set ppp_path FOLDER' or pass a .prf file.`; off1 checked; "1 failed" | `test_cli_missing_key_file_counts_failed` | ☑ |
| No PROFILE, `team` set | cwd + league | the current folder, not the team's files | `test_cli_no_path_with_team_set` | ☑ |
| `--team` with a key | `def1 --team Raiders` | Las Vegas's file | `test_cli_team_option_with_a_key` | ☑ |
| `--team` with no PROFILE | `--team Denver` | exit 2; stderr ends `Error: --team requires a profile key (off1, def1, off2 or def2).` | `test_cli_team_option_without_path` | ☑ |

The "league" input is a selected league folder whose `profile.toml` is the test rules file. The key rows use `build_teams` from [conftest.py](conftest.py): Denver and Las Vegas with their four profiles at their league locations, run from an empty folder.

## `athc profile check` — rules / config resolution
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| No league configured | empty config | exit 2; stderr: `FAIL League is not set ...` | `test_cli_no_league` | ☑ |
| League folder without rules | `leagues/<NAME>/` | exit 2; stderr: `FAIL No rules configured ...` | `test_cli_no_rules_in_league_folder` | ☑ |
| Rules from the league folder | `leagues/<NAME>/profile.toml` + `[athc] league` | exit 1 | `test_cli_rules_from_league_folder` | ☑ |
| Allowed lists read with the league's labels | every PNFL offense label but GLP, then every special category by the game's name + league.toml labels | exit 1; whole stdout: the 42 `TST-OFF1.prf` situations that weight Goal Line Pass, written by hand | `test_cli_allowed_lists_use_the_league_labels` | ☑ |
| `--league` picks the folder | two leagues | exit 1 | `test_cli_league_flag_picks_folder` | ☑ |
| `profile_rules` list | relative to the league folder | exit 1 | `test_cli_profile_rules_list_relative_to_league_folder` | ☑ |
| `profile_rules` layering | base + overlay with `min_categories = 4` | exit 1; the overlay read last: the report `check_file` gives with both files in order | `test_cli_rules_layering` | ☑ |
| Bad rules TOML | league `profile.toml` bad | exit 2; stderr: `FAIL <file>: Invalid TOML: ...` | `test_cli_bad_rules_toml` | ☑ |
| Several rules problems | `min_categories = -1`, `offense = 5` | exit 2; stderr: one `FAIL <file>: ...` line each; stdout empty | `test_cli_each_rules_problem_is_a_line` | ☑ |
| Missing listed rules file | `profile_rules` → absent file | exit 2; stderr: `FAIL` naming the path | `test_cli_missing_rules` | ☑ |
| Malformed `athc.toml` | bad TOML | exit 2; stderr: `FAIL <athc.toml>: Invalid TOML: ...` | `test_cli_malformed_toml` | ☑ |

## `athc profile check` — Packaging check (real subprocess)
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| The installed `athc` script runs `profile check` | data + league | exit 1; report on stdout | `test_entry_point_subprocess` | ☑ |

---

# `athc gameplan check`

In [test_gameplan_check.py](test_gameplan_check.py). Inputs: real `data/offense.pln` (O_64_06a) + `data/defense.pln` (D_50_09), the curated `data/plays/` pool both resolve against, and the test rules `data/gameplan_rules.toml`. Covers collect / check_file / exit codes, golden reports, pinned counts, plays looked up at their saved paths, pool build, league/config resolution, and the game plan keys.

## `check_file`
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Offense violations format | data | head + indented details; "offense", "normal" | `test_check_file_offense_format` | ☑ |
| Defense violations format | data | "defense" head | `test_check_file_defense_format` | ☑ |
| Clean, no rules | data | `(0, "<path>: offense, 64 normal")` | `test_check_file_clean` | ☑ |
| Malformed `.pln` | tmp | raises `InvalidGamePlanError` naming the file; the loop catches it | `test_check_file_malformed_raises` | ☑ |
| **Golden report (real)** | data ↔ expected | byte-equal report (path normalized) | `test_check_file_matches_golden` `[P]` | ☑ |

## a play pool that does not match the game plan

`offense.pln` and `defense.pln` save each play as the test pool lays it out (`PNFL\<side>\<category>\<name>.ply`). Each case checks a game plan, with no rules, against a play pool of its own: a copy with one play changed, or a flat one. `[P]` rows run for both game plans. `defense.pln` always has its own finding, a duplicate play.

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Play folder of another name | the pool copied to a folder not called `PNFL` | nothing new | `test_play_pool_folder_of_any_name_changes_nothing` `[P]` | ☑ |
| Play not at its saved path | slot 1's play moved to another folder of the pool / deleted | `<play>`: "In slot 1 (1-1), but <saved path> does not exist." | `test_play_not_at_its_saved_path_does_not_exist` `[P]` | ☑ |
| File at the saved path is not a play | slot 1's file overwritten with three bytes | `<play>`: "In slot 1 (1-1), but <saved path> cannot be read." | `test_play_file_that_is_not_a_play_cannot_be_read` `[P]` | ☑ |
| Play file's category changed | `OR45RL01.ply` replaced by a Run Middle play's file | `OR45RL01`: "Run Left in the game plan, but Run Middle in the play file." | `test_play_file_whose_category_changed` | ☑ |
| Custom special play deleted | the game plan's first custom special play | `<play>`: "In the <slot's game name> slot, but <saved path> does not exist." | `test_custom_special_play_must_exist` `[P]` | ☑ |
| Flat play pool | every play in one folder; the game plan saved for it (`flat\<name>.ply`) / as the league lays it out | nothing new / every custom play "does not exist." | `test_flat_play_pool_with_a_game_plan_saved_for_it` `[P]` | ☑ |
| Through the command | league `play_path` = a pool copy with `OR45RL01.ply` moved to `RM` | exit 1; whole stdout: the one "does not exist." line and the tally | `test_cli_reports_a_moved_play` | ☑ |

## command (CliRunner)
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| No GAME_PLAN given | cwd + league | current directory checked; `-r` recurses; empty dir: exit 0, stderr `WARN .: No .pln files.`, stdout the tally | `test_cli_no_path_checks_current_directory` / `test_cli_no_path_recursive` / `test_cli_no_path_empty_directory` | ☑ |
| Removed options rejected | `--play-path`, `--playpool-rules`, `--rules` | exit 2; stderr: Click's "No such option" | `test_cli_removed_options_are_rejected` `[P]` | ☑ |
| Violations | data + league | exit 1; stdout: headline, details, "1 file checked" tally | `test_cli_violations_exit_1` | ☑ |
| Multiple files | data + league | exit 1; stdout: "2 files checked" tally | `test_cli_multiple_files` | ☑ |
| Directory / `-r` | tmp + league | exit 1; stdout tally | `test_cli_directory` / `test_cli_recursive` | ☑ |
| Wildcard GAME_PLAN | `Off*.pln` in tmp + league | athc expands it: the two matches only; exit 1; "2 files checked" | `test_cli_wildcard_path` | ☑ |
| Clean | data + league with an empty `gameplan.toml` | exit 0; stdout: `OK   <file>: offense, 64 normal` and the tally; stderr empty | `test_cli_clean_exit_0` | ☑ |
| Play-pool issue | a pool copy with a Run Left play in the `RM` folder | exit 0; stderr: `WARN Offense/RM/MISFILE.ply: Run Left play in a Run Middle folder.` | `test_cli_pool_issue_is_a_warning` | ☑ |
| Missing path | tmp + league | exit 2; stderr: `FAIL <path>: The system cannot find the file specified.`; stdout: the tally | `test_cli_missing_path` | ☑ |
| Locked file, batch goes on | two files; the reader raises `PermissionError` for one | exit 2; stderr: `FAIL <file>: Access is denied.`; tally `2 files checked, 1 with violations, 1 failed` | `test_cli_locked_file_is_access_denied_and_the_batch_goes_on` | ☑ |
| Bug in one file, batch goes on | two files; the reader raises `RuntimeError` for one | exit 2; stderr: `FAIL <file>: Unexpected error. See <log> for details.`; the other checked; the log holds the line at `ERROR`, then the traceback | `test_cli_bug_in_one_file_keeps_the_batch_going` | ☑ |
| Malformed `.pln` | tmp + league | exit 2; stderr: `FAIL <file>: ...` | `test_cli_malformed_pln` | ☑ |
| Continues past bad file | tmp + league | exit 2; stderr: `FAIL` for the bad file; stdout: the good file's line and the tally | `test_cli_continues_past_bad` | ☑ |

The "league" input is a selected league folder holding the test pool (`play_path`) and `gameplan.toml`.

## pool / rules / config resolution
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Missing play path | league `play_path` absent | exit 2; stderr: `FAIL <play path>: The system cannot find the path specified. Run 'athc config set play_path FOLDER'.` | `test_cli_missing_play_path` | ☑ |
| `play_path` not set | league.toml without it | exit 2; stderr: `FAIL <league.toml>: Play pool folder is not set. Run 'athc config set play_path FOLDER'.` | `test_cli_play_path_not_set` | ☑ |
| `--league NOPE` | a missing path too | exit 2; stderr: `FAIL League 'NOPE' not found ...` only | `test_cli_league_that_does_not_exist_fails_first` | ☑ |
| League folder without rules | `--league` + folder | exit 2; stderr: `FAIL No rules configured ...` | `test_cli_no_rules_in_league_folder` | ☑ |
| Rules file with two problems | league `gameplan.toml` with two errors | exit 2; stderr: two `FAIL <gameplan.toml>: ...` lines, each a sentence; both logged | `test_cli_rules_file_with_two_problems_is_two_fail_lines` | ☑ |
| Bad rules TOML | league `gameplan.toml` bad | exit 2; stderr: `FAIL <file>: Invalid TOML: ...` | `test_cli_bad_rules_toml` | ☑ |
| No league resolvable | no config | exit 2; stderr: `FAIL League is not set ...` | `test_cli_no_league` | ☑ |
| Resolves from the league folder | `[athc] league` + `leagues/<NAME>/` | exit 1 | `test_cli_resolves_from_league_folder` | ☑ |
| `gameplan_rules` list | base + overlay allowing `RL` only | exit 1; the overlay read last: offense.pln's three base-rule violations, then every category but Run Left as not allowed, with its play count, written by hand | `test_cli_gameplan_rules_list_layers_in_order` | ☑ |
| League rollout margin | `gameplan_rules` = base + `gameplan_rules_one_rollout.toml` (Pass Short Middle and Pass Medium Left at one rollout); `rollout_margin` not set / 0 | exit 1; stdout: `expected/offense.report.txt` / `expected/offense.rollout_margin.report.txt` (KC2BMNR1, LV2Z2out and AT4Aqp01, whose QBs pass 50, 90 and 50 units outside the tackle, become rollouts; KC4ZqukB, exactly on it, does not), then the summary | `test_cli_league_rollout_margin_matches_golden` `[P]` | ☑ |
| Listed rules file missing | `gameplan_rules` → absent file | exit 2; stderr: `FAIL` naming the path | `test_cli_missing_listed_rules_file_is_reported` | ☑ |
| Attribute caps apply (attributes from the play files) | league | exit 1; stdout: "timed passes" | `test_cli_attribute_caps_apply` | ☑ |

## game plan keys and `--team`

The "team" input is a built league (`lg2_league`) whose one team, Denver, names its game plans `OFF1.pln`, `DEF1.pln`, `OFF2.pln`, `DEF2.pln`; the first two are at its league location.

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| A key | `off1`, `team = Denver` | that game plan checked; `1 file checked` | `test_cli_key_checks_that_game_plan` | ☑ |
| A key and a path | `DEF1`, a `.pln`, `def1` | left to right, each file once; `2 files checked` | `test_cli_key_and_a_path` | ☑ |
| A key's game plan missing | `off2 off1` | exit 2; stderr ends `FAIL <folder>\OFF2.pln: The system cannot find the file specified. Run 'athc config set ppp_path FOLDER' or pass a .pln file.`; tally `1 failed` | `test_cli_key_missing_is_a_failed_item` | ☑ |
| `--team` with a key | `off1 --team Broncos`, no `team` | that game plan checked | `test_cli_key_team_option` | ☑ |
| A key, no team | `off1`, no `team` | exit 2; stderr: `FAIL <league.toml>: Team is not set. Run 'athc config set team NAME' or pass --team or a .pln file.` | `test_cli_key_team_not_set` | ☑ |
| `--team` without a key | no GAME_PLAN / a file / a folder | exit 2; stderr ends `Error: --team requires a game plan key (off1, def1, off2 or def2).`; stdout empty | `test_cli_team_without_a_key_is_a_usage_error` `[P]` | ☑ |
| Folder / file named `off1` | in the cwd | the folder searched / exit 2, `FAIL off1: Not a .pln file.`, the tally | `test_cli_folder_named_like_a_key_is_searched` / `test_cli_file_named_like_a_key_is_that_file` | ☑ |
| Four keys only | `def1` / `off3` | that game plan / exit 2, `FAIL off3: The system cannot find the file specified.` | `test_cli_four_keys_only` `[P]` | ☑ |

## Packaging check (real subprocess)
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| The installed `athc` script runs `gameplan check` | data + league | exit 1; report on stdout | `test_entry_point_subprocess` | ☑ |

---

# `athc gameplan list-normals` / `list-specials`

In [test_gameplan_list.py](test_gameplan_list.py). Reads `data/offense.pln` / `data/defense.pln` (no pool or rules; `list-normals` reads a selected league carrying the PNFL category labels, set up by an autouse fixture); stdout compared to `expected/{offense,defense}_normals_{slot,name,category}.txt` and `expected/{offense,defense}_specials.txt`, which match a decode of the two game plans made from the `.pln` and `.ply` specs alone (slots, names and category bytes). File mode prepends a `:: <source>` header line. The key rows use a built league (`.lg2`/`.lge` in tmp: Denver's `OFF1.pln`, `DEF1.pln`, `OFF2.pln`, `DEF2.pln` at its league location; Las Vegas's never there); `list-specials` reads the league only for a key. The categories the real files lack (Pass Long Left/Middle, Razzle Dazzle Run, User Specific) come from a constructed offense gameplan written to tmp.

## list-normals
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Invalid `--sort` | tmp copy | exit 2; stderr: `Error: Invalid value for '--sort': 'bogus' is not one of ...`; nothing written | `test_normals_rejects_invalid_sort` | ☑ |
| `--force` / `--output` removed | option | exit 2; stderr: Click's "No such option" | `test_normals_removed_options_rejected` `[P]` | ☑ |
| Default: `<name>.normals.txt` next to the `.pln` | tmp copy | header + plays | `test_normals_default_writes_next_to_gameplan` | ☑ |
| `-` prints, slot order | data | stdout: 64 lines match fixture | `test_normals_dash_offense_slot` / `..._defense_slot` | ☑ |
| `-` prints, `--sort name` | data | stdout: sorted, blanks dropped | `test_normals_dash_sort_name` | ☑ |
| `--sort name`: blanks and mixed case | tmp (constructed) | `Alpha`, `bravo`, `CHARLIE`: blanks dropped, case ignored | `test_normals_sort_name_drops_blanks_and_ignores_case` | ☑ |
| `-` prints, `--sort category` | data | stdout: grouped under `:: <label>` headers, league order, blanks dropped | `test_normals_dash_sort_category_offense` / `..._defense` | ☑ |
| `--sort category`: no league label | tmp (constructed) | game-name headers; Pass Long L/M before PLR, Razzle Dazzle Run before PRD, User Specific last; no header for an empty category; slot order within | `test_normals_sort_category_game_name_without_label` | ☑ |
| `--sort category`: league without labels | league.toml rewritten | every header a game name | `test_normals_sort_category_without_league_labels` | ☑ |
| `--league` picks the league | second league | that league's labels | `test_normals_league_option_picks_league` | ☑ |
| `--league NOPE` | a missing game plan too | exit 2; stderr: `FAIL League 'NOPE' not found ...` only | `test_normals_league_that_does_not_exist_fails_first` | ☑ |
| No league set | athc.toml without league | exit 2; stderr: `FAIL League is not set ...`; stdout empty | `test_normals_no_league_exit_2` | ☑ |
| Malformed league.toml | bad TOML | exit 2; stderr: `FAIL <league.toml>: ...` | `test_normals_bad_league_toml_exit_2` | ☑ |
| Output file: header + plays | data + out | line 1 `::`, rest match | `test_normals_file_writes_header_and_plays` | ☑ |
| Output file: `--sort name` | data + out | rest match name fixture | `test_normals_file_sort_name` | ☑ |
| Output file: `--sort category` | data + out | rest match category fixture | `test_normals_file_sort_category` | ☑ |
| `--sort category` count skips headers | data + out | stdout: `OK   <file>: 64 normal plays` | `test_normals_file_sort_category_counts_plays_not_headers` | ☑ |
| Existing file replaced | existing out | exit 0; rewritten | `test_normals_overwrites_existing_file` | ☑ |
| Missing folder created | `lists\plays.txt`, no `lists\` | exit 0; file written | `test_normals_creates_missing_folder` | ☑ |
| Missing folders created in full | `lists\2049\plays.txt`, no `lists\` | exit 0; whole chain created | `test_normals_creates_missing_folders_in_full` | ☑ |
| Output folder is a file | `lists` is a file | exit 2; stderr: `FAIL` naming the folder | `test_normals_output_folder_is_a_file_exit_2` | ☑ |
| Logs count + path | data + out | stdout: `OK   <file>: 64 normal plays` | `test_normals_file_logs_count` | ☑ |
| Missing gameplan | tmp | exit 2; stderr: `FAIL <path>: The system cannot find the file specified.`; stdout empty | `test_normals_missing_gameplan` | ☑ |
| Malformed, output file | tmp | exit 2; stderr: `FAIL ...`; no file written | `test_normals_malformed_file_mode_no_output` | ☑ |

## list-specials
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| `--force` / `--output` removed | option | exit 2; stderr: Click's "No such option" | `test_specials_removed_options_rejected` `[P]` | ☑ |
| Default: `<name>.specials.txt` next to the `.pln` | tmp copy | header + plays | `test_specials_default_writes_next_to_gameplan` | ☑ |
| `-` prints (source order) | data | stdout: lines match fixture | `test_specials_dash_offense` / `..._defense` | ☑ |
| Output file: header + plays | data + out | line 1 `::`, rest match | `test_specials_file_writes_header_and_plays` | ☑ |
| Existing file replaced | existing out | exit 0; rewritten | `test_specials_overwrites_existing_file` | ☑ |
| Missing folder created | `lists\spec.txt`, no `lists\` | exit 0; file written | `test_specials_creates_missing_folder` | ☑ |
| Missing folders created in full | `lists\2049\spec.txt`, no `lists\` | exit 0; whole chain created | `test_specials_creates_missing_folders_in_full` | ☑ |
| Logs count + path | data + out | stdout: `OK   <file>: 6 special plays` | `test_specials_file_logs_count` | ☑ |
| Missing gameplan | tmp | exit 2; stderr: `FAIL <path>: The system cannot find the file specified.`; stdout empty | `test_specials_missing_gameplan` | ☑ |
| Malformed, output file | tmp | exit 2; stderr: `FAIL ...`; no file written | `test_specials_malformed_file_mode_no_output` | ☑ |

## arguments, `--league` and game plan keys
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| `OUTPUT` an existing folder | `lists` there | exit 0; `lists\<name>.normals.txt` / `.specials.txt` | `test_output_folder_gets_the_default_name` `[P]` | ☑ |
| `OUTPUT` ending in `\` | `lists\`, no `lists\` | exit 0; folder created; the default name inside | `test_output_ending_in_a_backslash_is_a_new_folder` `[P]` | ☑ |
| `OUTPUT` without an extension | `plays` | exit 0; `plays.txt` written | `test_output_without_an_extension_gets_txt` `[P]` | ☑ |
| No GAME_PLAN | — (both) | exit 2; stderr ends `Error: Missing argument 'GAME_PLAN'.` | `test_bare_is_missing_game_plan` `[P]` | ☑ |
| Extra argument | `list-normals <pln> out.txt extra` | exit 2; stderr ends `Error: Got unexpected extra argument (extra).`; nothing written | `test_normals_extra_argument_rejected` | ☑ |
| `--team` with a path | `<pln> - --team Denver` (both) | exit 2; stderr ends `Error: --team requires a game plan key (off1, def1, off2 or def2).` | `test_team_with_a_path_is_a_usage_error` `[P]` | ☑ |
| list-specials `--league` with a path | that league's league.toml broken | exit 0; nothing read from it | `test_specials_league_with_a_path_reads_nothing_from_it` | ☑ |
| list-specials `--league NOPE` with a path | — | exit 2; stderr: `FAIL League 'NOPE' not found ...`; stdout empty | `test_specials_league_that_does_not_exist_fails_even_with_a_path` | ☑ |
| list-specials, a path, no athc.toml | — | exit 0 | `test_specials_path_without_any_settings` | ☑ |
| list-specials, a key, no league selected | `off1` | exit 2; stderr: `FAIL League is not set ...` | `test_specials_key_needs_a_league` | ☑ |
| Each key, any case | `off1` / `def1` / `off2` / `DEF2` | `<name>.normals.txt` beside the game plan; stdout `OK   <full path>: N normal plays` | `test_normals_key_writes_beside_the_game_plan` `[P]` | ☑ |
| A key to the console | `list-specials def1 -` | stdout: the defense fixture | `test_specials_key_to_the_console` | ☑ |
| Two keys, one shared game plan | `off1`, then `off2` (both `OFF.pln`) | the same `OFF.normals.txt` written twice | `test_two_keys_one_shared_game_plan_write_one_file_twice` | ☑ |
| A key from `ppp_path` | `off1`; `ppp_path` holds `off1.PLN` | found without case; `off1.normals.txt` in `ppp_path` | `test_key_from_ppp_path` | ☑ |
| A key, `--team` another team | `off1 - --team "Las Vegas"` | exit 2; stderr: `FAIL <folder>\RAIDEROFF.pln: The system cannot find the file specified.` (no hint) | `test_key_team_option_names_another_team` | ☑ |
| A key's game plan missing at your league location | `off2 -` | exit 2; stderr: `FAIL <folder>\OFF2.pln: The system cannot find the file specified. Run 'athc config set ppp_path FOLDER' or pass a .pln file.`; stdout empty | `test_key_missing_at_your_league_location` | ☑ |
| Same, team folder absent | `off1 -` | the path phrase, same hint | `test_key_missing_folder_is_the_path_phrase` | ☑ |
| Same, in `ppp_path` | `off1 -`, empty `ppp_path` | exit 2; stderr: `FAIL <ppp_path>\OFF1.pln: The system cannot find the file specified.` (no hint) | `test_key_missing_in_ppp_path` | ☑ |
| A key, no team / no `path` | `off1 -` | exit 2; stderr: `FAIL <league.toml>: Team is not set. ... or pass --team or a .pln file.` / `League files folder is not set. ... or pass a .pln file.` | `test_key_team_not_set` / `test_key_path_not_set` | ☑ |
| Folder / file named `off1` | in the cwd | exit 2, `FAIL off1: Access is denied.` / that file listed | `test_folder_named_like_a_key_is_that_folder` / `test_file_named_like_a_key_is_that_file` | ☑ |
| Four keys only | `def2` / `off3` | listed / exit 2, `FAIL off3: The system cannot find the file specified.` | `test_four_keys_only` `[P]` | ☑ |

---

# `athc gameplan find-play`

In [test_gameplan_find_play.py](test_gameplan_find_play.py). Pure helpers (`find_in_gameplan`, `format_hit_line`) on constructed gameplans; CLI tier on real game plans (`data/offense.pln`, `data/defense.pln`, `data/empty_slots/defense.pln`) and copies of them in tmp, through `--path`; the team tier on `pnfl_league` (`PNFL.lg2` + `PNFL.lge`, Denver's and Las Vegas's 2049 plans at their league locations) or a built league (`lg2_league`). Normal hits read `'OR45RL01' found in slots 1-3, 16-2` (no category); special hits read `'BCFGPAT' found in special slot 1 (Field Goal/PAT)`. A single game plan without the play prints `not found`; a set prints nothing for a miss. No pool or rules; with a path no league either. The team rows stand for all three batch commands; matching a team by name, nickname or both, and the match-count and team-count limits, are check-ppp's tests of the same resolver.

## helpers (constructed gameplans)
| Case | Expected | Test | Status |
|---|---|---|---|
| find: no match / normal / case-insensitive | correct `(normal, special)` hits | `test_find_no_match_returns_empty` / `test_find_matches_normal_slot` / `test_find_case_insensitive` | ☑ |
| find: one play in many slots / many plays in one gameplan | hits | `test_find_multiple_in_one_gameplan` / `test_find_multiple_different_plays` | ☑ |
| find: custom special; skips stock-special + clock | special hit / no hit | `test_find_matches_custom_special` / `test_find_skips_stock_special_slots` / `..._clock_slots` | ☑ |
| Format — normal in 1 slot (singular, no category) | `'OR45RL01' found in slot 1-1` | `test_format_normal_one_slot` | ☑ |
| Format — normal in 2 / 3 slots (plural, comma-separated) | `'DUP' found in slots 1-1, 2-2` / `…, 16-4` | `test_format_normal_two_slots` / `test_format_normal_three_slots` | ☑ |
| Format — offense / defense special (long cat at the end) | `… found in special slot N (cat)` | `test_format_offense_special` / `test_format_defense_special` | ☑ |

## command (CliRunner)
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Bare | — | exit 2; stderr ends `Error: Missing argument 'PLAY...'.` | `test_cli_bare_is_missing_play` | ☑ |
| `--path .` with `-r`; empty folder | tmp (cwd) | recursive hit + summary; empty folder: exit 1, stderr `WARN .: No .pln files.` | `test_cli_single_arg_recursive` / `test_cli_single_arg_empty_directory_exit_1` | ☑ |
| Every argument is a play | two plays + `--path .` | exit 0; both found in the cwd file | `test_cli_every_argument_is_a_play` | ☑ |
| `--verbose` (removed) | data | usage error on stderr, exit 2 | `test_cli_verbose_option_is_rejected` | ☑ |
| Wildcard `--path` | `Off*.pln` in tmp | athc expands it: the two matches, then the tally, as a folder; exit 0 | `test_cli_wildcard_path_works_like_a_folder` | ☑ |
| Single file hit (normal / special) | data | stdout: the slots; special adds category; no summary | `test_cli_single_file_hit` / `test_cli_finds_custom_special` | ☑ |
| Single file miss | data | exit 1; stdout: `<file>: 'play' not found` | `test_cli_single_file_miss_exit_1` | ☑ |
| Case-insensitive | data | hit | `test_cli_single_file_case_insensitive` | ☑ |
| Several plays over a dir; one play in 2 slots of a gameplan that holds 2 of them; summary | copies of `defense.pln` (MN31PL02 @ 11-4, 12-4; NY31rlNS @ 1-2) and `empty_slots/defense.pln` (NY31rlNS @ 1-4) | exit 0; stdout: per-play "found N instances in M game plans": MN31PL02 2 in 1, NY31rlNS 2 in 2 | `test_cli_multiple_plays_all_hit` | ☑ |
| Multiple plays, one found (grep rule) | data | exit 0 | `test_cli_one_play_found_exit_0` | ☑ |
| Multiple plays, none found | data | exit 1 | `test_cli_no_play_found_exit_1` | ☑ |
| Directory: hit in one file, miss in the other | tmp | exit 0; stdout: hit line only; no `not found` line; footer | `test_cli_directory_reports_hits_only` | ☑ |
| Directory: no hits | tmp | exit 1; stdout: the tally only | `test_cli_directory_with_no_hits_prints_only_the_tally` | ☑ |
| Directory: instance/file counts | tmp | stdout: "found N instances in M game plans"; exit 0 when any play found | `test_cli_directory_summary_counts_multiple_hits` / `..._per_play_summary` | ☑ |
| Recursive subdir | tmp | exit 0; found | `test_cli_recursive_finds_in_subdir` | ☑ |
| Missing path / malformed `.pln` | tmp | exit 2; stderr: `FAIL <path>: ...`; stdout empty (no tally) | `test_cli_missing_path_exit_2` / `test_cli_malformed_pln_exit_2` | ☑ |
| Bug in one file, batch goes on | two files; the reader raises `RuntimeError` for one | exit 2 though found; stderr: `FAIL <file>: Unexpected error. See <log> for details.`; the other's hit and the tally | `test_cli_bug_in_one_file_keeps_the_batch_going` | ☑ |

## `--league`
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| With a path: resolved, nothing read | `--path <pln> --league <other>`, its league.toml broken | exit 0; the hit | `test_league_with_a_path_reads_nothing_from_it` | ☑ |
| `--league NOPE` with a path | — | exit 2; stderr: `FAIL League 'NOPE' not found ...`; stdout empty | `test_league_that_does_not_exist_fails_even_with_a_path` | ☑ |
| A path, no settings at all | no athc.toml | exit 0 | `test_path_without_any_settings` | ☑ |
| Default scope, no league selected | — | exit 2; stderr: `FAIL League is not set ...` | `test_default_scope_needs_a_league` | ☑ |

## your team's game plans (the three batch commands)
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Default scope: your team's four | `team = Denver`; a `.pln` in the cwd | the hits among Denver's four at their league location, `.lg2` order, then the tally; the cwd not searched | `test_default_scope_is_your_teams_game_plans` | ☑ |
| Default scope from `ppp_path` | `ppp_path` = a copy of Denver's folder | the two offense hits from `ppp_path`; no `WARN` | `test_default_scope_from_ppp_path` | ☑ |
| `ppp_path` names without case; relative `ppp_path` | lowercase copies; `ppp_path = 'mine'` | found, shown as the folder spells them; under the league folder | `test_ppp_path_names_ignore_case` / `test_relative_ppp_path_is_in_the_league_folder` | ☑ |
| `ppp_path` missing / a file | — | exit 2; stderr: `FAIL <ppp_path>: The system cannot find the path specified. Run 'athc config set ppp_path FOLDER'.` / `The directory name is invalid. ...`; stdout empty | `test_ppp_path_not_a_folder` `[P]` | ☑ |
| Shared game plan once | `--team "Las Vegas"` | the hit in `RAIDEROFF.pln`, searched once; `RAIDERDEF.pln` prints nothing; then the tally | `test_shared_game_plan_once` | ☑ |
| Each key, any case | `--path off1` / `def1` / `off2` / `def2` / `OFF1` / `Def2` | that `.lg2` entry; one file, no tally | `test_key_is_one_game_plan` `[P]` | ☑ |
| Two keys, one shared game plan | `--path off1` / `off2`, `--team "Las Vegas"` | both `RAIDEROFF.pln` | `test_two_keys_one_shared_game_plan` | ☑ |
| Four keys only | `--path def2` / `off3` | `DEN-DGP2.pln` / exit 2, `FAIL off3: The system cannot find the file specified.` | `test_four_keys_only` `[P]` | ☑ |
| Folder / file named `off1` | in the cwd | the folder searched, with the tally / exit 2, `FAIL off1: Not a .pln file.` | `test_folder_named_like_a_key_is_searched` / `test_file_named_like_a_key_is_that_file` | ☑ |
| Team by name, nickname, both, any case | `team` or `--team`: `Denver`, `Broncos`, `Denver Broncos`, `dENVER bRONCOS` | Denver's two offense hits | `test_team_by_name_nickname_or_both` `[P]` | ☑ |
| `team` / `--team` matches no team | `Denvr` | exit 2; stderr: `FAIL <league.toml>: Invalid 'team=Denvr' in section 'league'.` / `Error: Invalid value for '--team': no team named 'Denvr'.` | `test_team_matches_no_team` / `test_team_option_matches_no_team` | ☑ |
| `team` matches two teams | `New York` (built `.lge`) | exit 2; stderr: `FAIL <league.toml>: Invalid 'team=New York' in section 'league'.` | `test_team_matches_two_teams` | ☑ |
| `--team` match count: one / none / two | `Giants` / `Raiders` / `New York` | accepted / `Error: Invalid value for '--team': ...` | `test_team_option_match_count` `[P]` | ☑ |
| `team` blank / an array | `'  '` / `['Denver']` | exit 2; `Team is not set. ... or pass --team or --path.` / `Invalid 'team' in section 'league'.` | `test_team_blank_is_not_set` / `test_team_array` | ☑ |
| `--team` beats `team` | `team = Denver`, `--team "Las Vegas"` | Las Vegas's game plans | `test_team_option_beats_team` | ☑ |
| `ppp_path` is for your team | `ppp_path` set; `--team Broncos` / `--team "Las Vegas"` | from `ppp_path` / at the league location | `test_ppp_path_is_for_your_team` `[P]` | ☑ |
| `--team` without your team | `team` unset / `Denvr`; `ppp_path` set | `--team Denver` at the league location; no `FAIL` | `test_team_option_without_your_team` `[P]` | ☑ |
| Team not set | no `team`, no `path`: default scope / `--path off1` | exit 2; stderr: `FAIL <league.toml>: Team is not set. Run 'athc config set team NAME' or pass --team or --path.` / `... or a .pln file.` | `test_team_not_set` `[P]` | ☑ |
| `path` not set | `team` set: default scope / `--path off1` | exit 2; stderr: `FAIL <league.toml>: League files folder is not set. Run 'athc config set path FOLDER' or pass --path.` / `... or pass a .pln file.` | `test_path_not_set` `[P]` | ☑ |
| `--team` with a path | `--path` a file / `.` / `*.pln` | exit 2; stderr ends `Error: --team requires --path to be a game plan key (off1, def1, off2 or def2) or left out.`; stdout empty | `test_team_with_a_path_is_a_usage_error` `[P]` | ☑ |
| `.lge` / `.lg2` missing; stock league | built league | exit 2; stderr: `FAIL <file>: The system cannot find the file specified.` / `FAIL <lg2>: Stock league not supported.` | `test_lge_missing` / `test_lg2_missing` / `test_stock_league` | ☑ |
| League location: one game plan missing | `DEN-OGP2.pln` removed | exit 2; stderr: `FAIL <folder>\DEN-OGP2.pln: The system cannot find the file specified.`; the other three searched | `test_league_one_game_plan_missing` | ☑ |
| League location: `-r` ignored | `-r` | the same output | `test_league_recursive_is_ignored` | ☑ |
| League location: none, your team | folder absent / empty | exit 2; stderr: `FAIL <folder>: The system cannot find the path specified.` / `No Denver game plans.`, then ` Run 'athc config set ppp_path FOLDER' or pass --path.`; stdout: the zero tally | `test_league_no_game_plans_for_your_team` `[P]` | ☑ |
| League location: none, another team | `--team "Las Vegas"`, folder absent / empty | the same line, no hint | `test_league_no_game_plans_for_another_team` `[P]` | ☑ |
| League location: none / one there | 0 / 1 of the four | the one folder line / a `FAIL` per missing game plan, no folder line | `test_league_no_game_plans_limit` `[P]` | ☑ |
| `ppp_path`: one game plan missing | `DEN-OGP2.pln` removed | exit 0; stderr: `WARN <ppp_path>\DEN-OGP2.pln: The system cannot find the file specified.` | `test_ppp_path_one_game_plan_missing` | ☑ |
| `ppp_path`: none / one there | 0 / 1 of the four | exit 1, `WARN <ppp_path>: No Denver game plans. The league file names DEN-OGP1.pln, DEN-DGP1.pln, DEN-OGP2.pln, DEN-DGP2.pln.`, zero tally / a `WARN` per missing game plan | `test_ppp_path_no_game_plans_limit` `[P]` | ☑ |
| `ppp_path`: each name once | Las Vegas, empty `ppp_path` | `... The league file names RAIDEROFF.pln, RAIDERDEF.pln.` | `test_ppp_path_no_game_plans_names_each_once` | ☑ |
| `ppp_path` tree (`-r`) | `week1` all four, `week2` one | each folder on its own; `WARN`s for `week2`'s missing three only; one tally | `test_ppp_path_tree` | ☑ |
| `ppp_path` tree with none / no `-r` | empty subfolders / the four in a subfolder | one `WARN` for the whole tree, exit 1 / subfolders not searched: the scope `WARN` | `test_ppp_path_tree_with_no_game_plans` / `test_ppp_path_without_recursive_skips_subfolders` | ☑ |
| A key's game plan missing | `--path off1`: your league location / `--team "Las Vegas"` / `ppp_path` | exit 2; `FAIL <file>: The system cannot find the file specified.` with ` Run 'athc config set ppp_path FOLDER' or pass a .pln file.` / no hint / no hint; no tally | `test_key_missing_at_your_league_location` / `test_key_missing_for_another_team` / `test_key_missing_in_ppp_path` | ☑ |

---

# `athc gameplan set-normals`

In [test_gameplan_set_normals.py](test_gameplan_set_normals.py). Operates on a tmp copy of `data/offense.pln` with the curated pool (a selected league whose `play_path` is `data/plays`). Edits in place, no backup; `check` validates. The key rows add a built `.lg2`/`.lge` (Denver's game plans named after their keys, `OFF1.pln` there) to that league. Exit 0 = updated, 2 = usage or error (nothing written). Results are read back by their bytes at pln.md's offsets (slot records, J95/S98, parity); a record set-normals writes starts its path with the pool folder `plays\`, offense.pln's with `PNFL\`.

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| A path alone | `<pln>` | exit 2; stderr ends `Error: Missing argument 'INPUT_FILE'.` | `test_requires_play_list` | ☑ |
| Bare / a key alone | — / `off1` | exit 2; stderr ends `Error: Missing argument 'GAME_PLAN'.` / `'INPUT_FILE'.` | `test_bare_is_missing_game_plan` / `test_key_alone_is_missing_input_file` | ☑ |
| A `.pln` as the play list | `<pln> offense.pln` | exit 2; stderr: `FAIL <list>: Not a valid play list.`; untouched | `test_play_list_not_text` | ☑ |
| `--team` with a path | `<pln> plays.txt --team Denver` | exit 2; stderr ends `Error: --team requires a game plan key (off1, def1, off2 or def2).` | `test_team_with_a_path_is_a_usage_error` | ☑ |
| Removed options rejected | `--stdin`, `--no-backup`, `--play-path`, `--playpool-rules` | exit 2; stderr: Click's "No such option" | `test_removed_options_rejected` `[P]` | ☑ |
| Writes normals from file | tmp | slot 1-1 holds the play's record, the other 63 are empty, specials as in offense.pln; J95 counts 1, 0, 6; even size | `test_writes_from_file` | ☑ |
| List saved with a BOM | UTF-8 with BOM | first play placed | `test_a_list_saved_with_a_bom_reads_its_first_play` | ☑ |
| Slot path starts with the play pool's folder name | tmp | `<pool folder>\Offense\RL\<play>.ply` | `test_slot_path_starts_with_play_pool_folder` | ☑ |
| No backup | tmp | stdout: `OK` line; no `.bak` | `test_writes_no_backup` | ☑ |
| Skips `::` / strips ` ::` / `name::` fails | tmp | parsed / parsed / exit 2, `FAIL <list>: line 1: 'OR45RL01::comment' is not in the play pool (slot 1-1).` | `test_skips_comment_lines` / `test_strips_inline_comments` / `test_inline_comment_requires_space` | ☑ |
| Blank lines leave their slots empty | A, blank, B, blank, blank, C; LF and CRLF | A, B and C in slots 1, 3 and 6; `OK   <file>: updated (3 normal plays)` | `test_blank_lines_leave_their_slots_empty` `[P]` | ☑ |
| Only blank and `::` lines | tmp | every slot cleared; `OK   <file>: updated (0 normal plays)` | `test_only_blank_lines_clear_every_slot` | ☑ |
| Last play on slot 64 / 65 | 63 / 64 blank lines, then a play | exit 0, slot 64 set / exit 2, `FAIL <list>: Too many plays (65). The most is 64.`, untouched | `test_last_play_on_slot_64_accepted` / `test_last_play_on_slot_65_rejected` | ☑ |
| 64 plays, then blank lines | tmp | exit 0; `OK   <file>: updated (64 normal plays)` | `test_trailing_blank_lines_after_64_plays_accepted` | ☑ |
| A `list-normals` slot listing read back | `data/empty_slots/defense.pln` (saved by the game, 14 empty slots) with its plays in `data/empty_slots/plays/`; listed to `-`, set from `-` into a copy of `defense.pln` | the same slots | `test_slot_listing_reads_back_to_the_same_slots` | ☑ |
| `-q` rejected; `-` reads the console | tmp | exit 2, stderr ends `Error: No such option '-q'.`, untouched / exit 0, set | `test_quiet_is_rejected` / `test_dash_reads_from_console` | ☑ |
| `-` input errors name no file | tmp | exit 2; stderr: `FAIL line 1: ...`, no `- ` | `test_dash_input_errors_name_no_file` | ☑ |
| Error lines name the real line | `-` with CRLF, a blank and a `::` line / a file | `FAIL line 3: ...` / `FAIL <list>: line 4: ... (slot 1-3).` | `test_dash_input_line_is_the_real_line` / `test_file_input_line_is_the_real_line` | ☑ |
| Special play rejected (untouched) | tmp | exit 2; stderr: `FAIL` naming set-specials | `test_rejects_special_play` | ☑ |
| A special play and other bad lines (untouched) | a missing play, a special play, a defense play | exit 2; a `FAIL` for each of the three lines, in order, the special one naming set-specials | `test_special_play_does_not_hide_other_bad_lines` | ☑ |
| Missing play aborts (untouched) | tmp | exit 2; stderr: `FAIL` | `test_missing_play_aborts` | ☑ |
| Several bad lines (untouched) | a missing play, a good one, a defense play | exit 2; one `FAIL <list>: line <n>: ...` per bad line, in order; stdout empty | `test_every_bad_line_is_a_fail_line` | ☑ |
| Names in any case | `or45rl01` | exit 0; `OR45RL01` set | `test_play_names_match_any_case` | ☑ |
| Malformed `.pln` | tmp | exit 2; stderr: `FAIL <pln>: File too small ...`; untouched | `test_malformed_game_plan` | ☑ |
| `--league NOPE` | a missing game plan and list too | exit 2; stderr: `FAIL League 'NOPE' not found ...` only | `test_league_that_does_not_exist_fails_first` | ☑ |
| >64 plays / league `play_path` missing | tmp | exit 2; stderr: `FAIL` | `test_too_many_plays_rejected` / `test_invalid_play_path` | ☑ |
| 64 plays accepted; >64 from the console | tmp | exit 0, `OK   <file>: updated (64 normal plays)` / exit 2, `FAIL Too many plays (65). The most is 64.` | `test_as_many_plays_as_slots_accepted` / `test_too_many_plays_from_the_console_names_no_file` | ☑ |
| Missing `.pln` / missing play list | tmp | exit 2; stderr: `FAIL <path>: The system cannot find the file specified.` only | `test_missing_pln` / `test_missing_play_list` | ☑ |
| A key | `off1 plays.txt`, `team = Denver` | Denver's `OFF1.pln` set; stdout `OK   <full path>: updated (1 normal play)` | `test_key_sets_your_game_plan` | ☑ |
| A key's game plan missing | `off2 plays.txt` | exit 2; stderr: `FAIL <folder>\OFF2.pln: The system cannot find the file specified. Run 'athc config set ppp_path FOLDER' or pass a .pln file.` | `test_key_missing_names_the_game_plan` | ☑ |
| Setup order: a path | `<pln>` + 65 plays, no league selected | the `Too many plays` line; no league read | `test_too_many_plays_with_a_path_fail_before_the_league` | ☑ |
| Setup order: a key | `off1` + 65 plays, no `team` | `FAIL <league.toml>: Team is not set. ... or pass --team or a .pln file.`, before the list | `test_key_reads_the_league_before_the_list` | ☑ |

# `athc gameplan set-specials`

In [test_gameplan_set_specials.py](test_gameplan_set_specials.py). Tmp copies of `offense.pln` / `defense.pln`, with the curated pool from a selected league (`play_path` = `data/plays`). Merge semantics; your team's four by default, `--path` for a file, key, folder, tree or wildcard; wrong-side files skipped by size parity; no backup. The team rows add a built `.lg2`/`.lge` (Denver's game plans named after their keys, all four there) to that league. Exit 0 = all updated, 2 = usage, setup error or a failed file. Results are read back by their bytes at pln.md's offsets.

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Needs INPUT_FILE / a `.pln` as the list / no `-q` | — / `<pln>` alone / `-q` | exit 2: `Error: Missing argument 'INPUT_FILE'.` / `FAIL <pln>: Not a valid play list.`, untouched / `Error: No such option '-q'.`, untouched | `test_requires_input_file` / `test_play_list_not_text` / `test_no_quiet_option` | ☑ |
| `--league NOPE` | a missing list too | exit 2; stderr: `FAIL League 'NOPE' not found ...` only | `test_league_that_does_not_exist_fails_first` | ☑ |
| Removed options rejected | `--stdin`, `--no-backup`, `--play-path`, `--playpool-rules` | exit 2; stderr: Click's "No such option" | `test_removed_options_rejected` `[P]` | ☑ |
| Writes special from file; merge preserves others | tmp | Kickoff's custom slot (66) holds `plays\Special\LIONKICK.ply`; every other record as in offense.pln; J95/S98 unchanged | `test_writes_special_from_file` / `test_merge_preserves_other_categories` | ☑ |
| List saved with a BOM | UTF-8 with BOM | first play placed | `test_a_list_saved_with_a_bom_reads_its_first_play` | ☑ |
| No backup | tmp | no `.bak`; no backup note | `test_writes_no_backup` | ☑ |
| Comments; `-` reads the console | tmp | parsed; set | `test_skips_and_strips_comments` / `test_dash_reads_from_console` | ☑ |
| Blank lines skipped | blanks around one play | exit 0; the play set; two blanks are not a duplicate | `test_blank_lines_are_skipped` | ☑ |
| `-` input errors name no file | tmp | exit 2; stderr: `FAIL line 1: ...`, no `- ` | `test_dash_input_errors_name_no_file` | ☑ |
| A play a game plan cannot take | file / `-` | exit 2; stderr: `FAIL <pln>: 'NOPEPLAY' is not in the play pool (<list> line 3).` / `(play list line 1).` | `test_gameplan_problem_names_the_gameplan_and_the_list_line` / `test_gameplan_problem_from_the_console` | ☑ |
| Normal play / duplicate / >10 rejected (untouched) | tmp | exit 2; stderr: `FAIL ...` | `test_rejects_normal_play` / `test_rejects_duplicate_play` / `test_too_many_plays_rejected` | ☑ |
| Two plays for one category (untouched) | `LIONKICK`, `CIN-KR` | exit 2; `FAIL <list>: line 2: 'CIN-KR' targets special category 2, already filled by 'LIONKICK'.` | `test_rejects_two_plays_for_one_category` | ☑ |
| A defense play in an offense list (untouched) | `LIONKICK`, `SKINPRW6` | exit 2; `FAIL <pln>: 'SKINPRW6' is a defensive special play, but the game plan is offensive (<list> line 2).`; tally `1 failed` | `test_other_side_play_fails_the_game_plan` | ☑ |
| 10 plays pass the count | `LIONKICK` 10 times (the pool has no ten offense specials of different categories) | past the count to the duplicate check: exit 2, a `FAIL <list>: line N: Duplicate play 'LIONKICK' (already on line 1).` for lines 2-10 | `test_as_many_plays_as_slots_pass_the_count` | ☑ |
| 10 / 11 plays with a blank line after each | tmp | past the count (the duplicate lines, for lines 3-19) / exit 2, `FAIL <list>: Too many plays (11). The most is 10.` | `test_blank_lines_do_not_count_toward_the_limit` / `test_eleven_plays_between_blank_lines_rejected` | ☑ |
| Missing target | tmp | exit 2; stderr: `FAIL <pln>: The system cannot find the file specified.`; tally `0 files processed, ..., 1 failed` | `test_missing_target` | ☑ |
| League `play_path` missing | tmp | exit 2; stderr: `FAIL <play path>: The system cannot find the path specified. Run 'athc config set play_path FOLDER'.` | `test_invalid_play_path` | ☑ |
| Missing play list | tmp | exit 2; stderr: `FAIL <path>: The system cannot find the file specified.` only | `test_missing_play_list` | ☑ |
| Directory top-level / recursive | tmp | stdout: "2 files processed" tally | `test_directory_top_level_only` / `test_directory_recursive` | ☑ |
| Offense input skips defense files | tmp | "1 file processed"; def untouched | `test_offense_input_skips_defense_files` | ☑ |
| Defense input skips offense files | `CIN-KR` | `OK <def>: updated (9 special plays)`, `SKIP <off>: offense game plan`; off untouched | `test_defense_input_skips_offense_files` | ☑ |
| Continues past a failed file | tmp | exit 2; stderr: `FAIL` for the bad file; stdout tally: 1 updated, 1 failed | `test_continues_past_failed_file` | ☑ |
| Bug in one file, batch goes on | two files; the reader raises `RuntimeError` for one | exit 2; stderr: `FAIL <file>: Unexpected error. See <log> for details.`; that file untouched, the other updated | `test_bug_in_one_file_keeps_the_batch_going` | ☑ |
| Wildcard `--path` | `Off*.pln` in tmp | the match only; `1 file processed, 1 updated, 0 skipped, 0 failed` | `test_wildcard_path` | ☑ |
| Setup order: the list before the league | 11 plays, no league selected | `FAIL <list>: Too many plays (11). The most is 10.` | `test_too_many_plays_fail_before_the_league` | ☑ |
| Default scope: your team's four | offense list, `team = Denver`; four game plans / one per side | `OK` for the offense ones, `SKIP <file>: defense game plan` for the others, `.lg2` order; `4 files processed, 2 updated, 2 skipped, 0 failed` / `2 files processed, 1 updated, 1 skipped, 0 failed` | `test_default_scope_is_your_teams_game_plans` `[P]` | ☑ |
| A key keeps its tally | `--path off2` | the `OK` line; `1 file processed, 1 updated, 0 skipped, 0 failed` | `test_key_keeps_its_tally` | ☑ |
| `ppp_path` with none of the four | empty `ppp_path` | exit 0; the scope `WARN`; zero tally | `test_ppp_path_with_no_game_plans` | ☑ |
| League location: one missing | `DEF2.pln` removed | exit 2; `FAIL <folder>\DEF2.pln: ...`; `3 files processed, 2 updated, 1 skipped, 1 failed` | `test_league_location_missing_game_plan_counts_as_failed` | ☑ |
| `--team` with a path | `--path <pln> --team Denver` | exit 2; stderr ends `Error: --team requires --path to be a game plan key (off1, def1, off2 or def2) or left out.` | `test_team_with_a_path_is_a_usage_error` | ☑ |

# `athc gameplan create`

In [test_gameplan_create.py](test_gameplan_create.py). A new game plan in tmp from a normals list and a specials list, with the curated pool from a selected league (`play_path` = `data/plays`). The existing-file rows put a copy of `offense.pln` at the target. The key rows add a built `.lg2`/`.lge` (Denver's game plans named after their keys, none there unless the row says so) to that league. Exit 0 = created, 2 = usage or error (nothing written, no folder made, an existing file untouched). Results are read back with `read_gameplan`.

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Bare / no specials list | — / `<pln> normals.txt` | exit 2; stderr ends `Error: Missing argument 'GAME_PLAN'.` / `'SPECIALS_FILE'.` | `test_bare_is_missing_game_plan` / `test_requires_specials_file` | ☑ |
| Another extension | `new.txt` | exit 2; stderr ends `Error: Invalid value for 'GAME_PLAN': must have a .pln extension.`; nothing written | `test_wrong_extension_is_a_usage_error` | ☑ |
| A folder | an existing folder / a path ending in `\` | exit 2; stderr: `FAIL <folder>: Access is denied.`; nothing created | `test_folder_is_access_denied` `[P]` | ☑ |
| `-` as the game plan | `-` | exit 2; stderr ends `Error: Invalid value for 'GAME_PLAN': must be a file, not -.`; nothing written | `test_dash_game_plan_is_a_usage_error` | ☑ |
| `-` as a list | normals `-` | exit 2; stderr: `FAIL -: The system cannot find the file specified.` | `test_dash_is_a_file_name` | ☑ |
| `--team` with a path | `<pln> ... --team Denver` | exit 2; stderr ends `Error: --team requires a game plan key (off1, def1, off2 or def2).` | `test_team_with_a_path_is_a_usage_error` | ☑ |
| Offense game plan | one normal, one special | exit 0; `OK   <pln>: created (1 normal play, 1 special play)`; offense; the play in slot 1-1, the special in Kickoff's slot; stock specials as in `offense.pln` | `test_creates_an_offense_game_plan` | ☑ |
| Defense game plan | a defense normal and special | exit 0; defense; odd size | `test_creates_a_defense_game_plan` | ☑ |
| No extension / `.PLN` | `new` / `NEW.PLN` | `new.pln` written and named / `NEW.PLN` written as given | `test_no_extension_adds_pln` / `test_uppercase_extension_accepted` | ☑ |
| Missing folders | `a\b\new.pln` | exit 0; folders made, file written | `test_missing_folders_are_created` | ☑ |
| Blank lines in the normals list | A, blank, B | slots 1 and 3; `(2 normal plays, 1 special play)` | `test_blank_lines_leave_their_slots_empty` | ☑ |
| Side from the specials list | empty normals list, a defense special | exit 0; defense | `test_side_from_the_specials_list` | ☑ |
| 64 / 65 normals | tmp | exit 0, `(64 normal plays, 1 special play)` / exit 2, `FAIL <normals>: Too many plays (65). The most is 64.`, nothing written | `test_64_normals_accepted` / `test_65_normals_rejected` | ☑ |
| 10 / 11 specials | `LIONKICK` 10 / 11 times | past the count (a duplicate `FAIL` for lines 2-10) / exit 2, `FAIL <specials>: Too many plays (11). The most is 10.` | `test_10_specials_pass_the_count` / `test_11_specials_rejected` | ☑ |
| 10 / 11 specials with a blank line after each | tmp | past the count (the duplicate lines, for lines 3-19) / exit 2, `FAIL <specials>: Too many plays (11). The most is 10.` | `test_blank_lines_do_not_count_toward_the_special_limit` / `test_eleven_specials_between_blank_lines_rejected` | ☑ |
| No plays in either list | only blank and `::` lines | exit 2; stderr: `FAIL No plays in either list.`; nothing written | `test_no_plays_in_either_list` | ☑ |
| Every bad play in both lists | a missing, a special and a defense play / a normal, a defense special and a missing play | exit 2; stdout empty; a `FAIL <list>: line N: ...` per bad line, normals first, the misplaced ones saying which list they go in | `test_every_bad_play_in_both_lists_is_reported` | ☑ |
| No play in the pool | `NOPE1` / `NOPE2` | exit 2; a `not in the play pool` line for each list | `test_no_play_in_the_pool` | ☑ |
| Offense normals, defense specials | `OR45RL01` / `CIN-KR` | exit 2; `FAIL <specials>: line 1: 'CIN-KR' is a defensive special play, but the game plan is offensive.` | `test_offense_normals_with_defense_specials` | ☑ |
| Duplicate special | `LIONKICK` twice | exit 2; set-specials' duplicate line | `test_duplicate_special_as_set_specials_says` | ☑ |
| A bad play, target in a new folder | `new\x.pln` | exit 2; `new` not made | `test_bad_play_creates_no_folder` | ☑ |
| The write fails | `new`, with a folder `new.pln` there | exit 2; `FAIL <folder>: Access is denied.`; stdout empty; the folder left empty | `test_write_error_is_a_fail_line` | ☑ |
| The write fails in new folders | `kept\a\b\new.pln`, only `kept` there | exit 2; `FAIL <file>: Access is denied.`; `a` and `b` taken away, `kept` stays | `test_write_error_takes_away_the_new_folders` | ☑ |
| A `.pln` as a list / a missing list | `offense.pln` / `nope.txt` | exit 2; `FAIL <list>: Not a valid play list.` / `FAIL <list>: The system cannot find the file specified.` | `test_list_not_text` / `test_missing_normals_list` | ☑ |
| `--league NOPE` | the lists missing too | exit 2; stderr: `FAIL League 'NOPE' not found ...` only | `test_league_that_does_not_exist_fails_first` | ☑ |
| Existing file, no `--force` | tmp / the lists missing too | exit 2; `FAIL <pln>: Cannot create a file when that file already exists. Use --force to replace it.` only; untouched | `test_existing_file_refused_without_force` / `test_existing_file_checked_before_the_lists` | ☑ |
| `--force` / `-f` | tmp | exit 0; replaced | `test_force_replaces` `[P]` | ☑ |
| `--force` with a bad play | tmp | exit 2; untouched | `test_force_with_a_bad_play_leaves_the_file` | ☑ |
| A key | `off2`, `team = Denver` | exit 0; `OK   <folder>\OFF2.pln: created (...)`; the folder made | `test_key_creates_your_game_plan` | ☑ |
| A key's game plan there | `off1`, `OFF1.pln` there | exit 2; the `Cannot create a file when that file already exists.` line naming it; untouched | `test_key_existing_needs_force` | ☑ |
| A defense key, offense plays | `def1` | exit 2; a `FAIL` per list: an offensive play / special play, but the game plan is defensive | `test_def_key_rejects_offense_plays` | ☑ |
| A key with `ppp_path` | `off2`, `ppp_path` set | written in `ppp_path`, not at the league location | `test_key_with_ppp_path_writes_there` | ☑ |
| A key with `--team` | `off2 --team Denver`, `ppp_path` set, no `team` | written at the league location, not in `ppp_path` | `test_key_with_team_writes_at_the_league_location` | ☑ |

---

# `athc gameplan replace-play`

In [test_gameplan_replace_play.py](test_gameplan_replace_play.py). `pick_replacement`, `replace_in_gameplan` / `format_replacement_lines` helpers on constructed offense/defense gameplans; CLI tier on tmp copies of real game plans (`offense.pln`; `defense.pln` and Denver's `DEN-OGP1.pln` where noted), against `data/plays` plus `data/replace_play/plays`, real plays copied from `data/48W17-plays` that those game plans lack (a selected league whose `play_path` is that pool, built in tmp); results are read back by their bytes at pln.md's offsets; the team rows add a built `.lg2`/`.lge` (Denver's game plans named after their keys). The location is `--path`; nothing else is positional. Finds the target like `find-play` (normal + custom-special, case-insensitive), swaps each hit for the first replacement (each must be in the pool) not already in the game plan and with which it passes `check`. A play's normal hits collapse to one line, slots listed in order at the end — `Replaced 'OLD' (cat) with 'NEW' (cat) in slots 1-3, 4-2` (`slot` for one); specials print one line each — `Replaced 'OLD' (cat) with 'NEW' (cat) in special slot N`; short category; a skipped replacement is a `SKIP` line. The GamePlan model validates each swap (side; special category). Rules from the league's `gameplan.toml` when present. Exit 0 = clean, 1 = nothing replaced or no valid replacement, 2 = usage, setup error or a failed file.

## `pick_replacement` (constructed gameplans, curated pool)
| Case | Expected | Test | Status |
|---|---|---|---|
| First replacement already in the game plan | skipped; second used | `test_pick_skips_play_already_in_gameplan` | ☑ |
| First replacement breaks a rule | skipped with the `check` text; second used | `test_pick_skips_play_breaking_a_rule` | ☑ |
| None fits | no update; both skipped | `test_pick_none_fits` | ☑ |
| Another play of the game plan does not exist | skipped with the `check` text (`GHOST: In slot 2 (1-2), but plays\GHOST.PLY does not exist.`); not replaced | `test_pick_game_plan_with_a_play_that_does_not_exist_is_not_replaced` | ☑ |
| Play not in the gameplan | nothing | `test_pick_no_hits` | ☑ |
| Plan still fails `check` after the swap | skipped with the `check` text; none fits | `test_pick_plan_still_failing_check_is_not_replaced` | ☑ |
| Swap fixes what made the plan fail | used | `test_pick_swap_that_fixes_the_plan_is_used` | ☑ |
| Play replaced by itself | not "already in the game plan" | `test_pick_play_replaced_by_itself` | ☑ |
| Model refuses the only replacement | `refused`, the model's text | `test_pick_model_refusal_keeps_the_text_for_one_replacement` | ☑ |
| Model refuses a later one of several | `refused` names it; earlier skips kept | `test_pick_refused_later_replacement_named_and_skips_kept` | ☑ |
| Defense: first already in the game plan | skipped; second used | `test_pick_defense_skips_play_already_in_gameplan` | ☑ |

## `replace_in_gameplan` (constructed gameplans)
| Case | Expected | Test | Status |
|---|---|---|---|
| No match → unchanged | no hits; same gameplan | `test_replace_no_match_unchanged` | ☑ |
| Offense normal, multiple slots; bystander kept | hits @ 0/5/63; all swapped | `test_replace_offense_normal_multiple_slots` | ☑ |
| Defense normal; bystander kept | hit @ 0; swapped | `test_replace_defense_normal` | ☑ |
| Offense special slot; others preserved | special hit @ 1; other special intact | `test_replace_offense_special` | ☑ |
| Defense special slot; others preserved | special hit @ 2; other special intact | `test_replace_defense_special` | ☑ |
| Case-insensitive target | hit @ 7 | `test_replace_case_insensitive_target` | ☑ |
| Special into a normal-slot hit | `AthcError` | `test_replace_special_into_normal_raises` | ☑ |
| Wrong special category | `AthcError` | `test_replace_wrong_special_category_raises` | ☑ |
| Wrong-side replacement | `AthcError` | `test_replace_wrong_side_raises` | ☑ |
| Error names the path first | special into a normal hit, `Path("x.pln")` | `AthcError` text starts `x.pln: Normal slot 0 ...`; `.path` set | `test_replace_error_names_the_path_first` | ☑ |

## `format_replacement_lines` (short category; normal vs special phrasing)
| Case | Expected | Test | Status |
|---|---|---|---|
| Normal slot line | `Replaced 'OLDRUN' (RL) with 'NEWRUN' (RM) in slot 1-1` | `test_format_lines_normal_slot` | ☑ |
| One normal slot says `slot` | hit at 1-3 | `Replaced 'OLD' (RM) with 'NEW' (RM) in slot 1-3` | `test_replace_one_normal_slot_says_slot` | ☑ |
| Many normal slots → one line, listed in order at end | `Replaced 'DUP' (RM) with 'NEW' (RM) in slots 1-3, 4-2` | `test_format_lines_multiple_normal_slots` | ☑ |
| Special slot line | `Replaced … (Field Goal/PAT) with … in special slot 1` | `test_format_lines_special_slot` | ☑ |

## command — usage / replacement resolution (CliRunner)
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| No args / one name | — / `OLD` | exit 2; stderr ends `Error: Missing argument 'PLAY'.` / has `Missing argument 'REPLACEMENT...'.` | `test_cli_bare_is_missing_play` / `test_cli_one_name_is_usage_error` | ☑ |
| Every name is a play | a replacement that is also a folder in the cwd; `--path <pln>` | exit 0; replaced with it | `test_cli_every_name_is_a_play` | ☑ |
| A replacement listed again, any case | `NEW new OTHER` | one `SKIP` for `NEW`, then `OTHER` used / the tally names `NEW` once | `test_cli_repeated_replacement_tried_once` / `test_cli_repeated_replacement_named_once_in_the_tally` | ☑ |
| Every replacement must be in the pool | data + flags | exit 2; stderr: `FAIL` "is not in the play pool"; unchanged | `test_cli_every_replacement_must_be_in_pool` | ☑ |
| `-q` not offered | offense.pln + flags | exit 2; stderr ends `Error: No such option '-q'.`; unchanged | `test_cli_no_quiet_option` | ☑ |
| `--league NOPE` | a missing `--path` too | exit 2; stderr: `FAIL League 'NOPE' not found ...` only | `test_cli_league_that_does_not_exist_fails_first` | ☑ |
| Replacement not in pool | offense.pln + flags | exit 2; stderr: `FAIL` "is not in the play pool" | `test_cli_replacement_not_in_pool_exit_2` | ☑ |
| Replacement case-insensitive | offense.pln + flags | exit 0; resolves | `test_cli_replacement_case_insensitive` | ☑ |

## command — single file
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Replaces a normal play; the rest kept | offense.pln | `Replaced 'OR45RL01' (RL) with 'AF23RM02' (RM) in slot 1-1`; every other record kept | `test_cli_single_file_replaces_normal` | ☑ |
| Play in several slots | defense.pln (MN31PL02 @ 11-4, 12-4) | the duplicate fails `check`: a `SKIP` line, not replaced; exit 1; unchanged | `test_cli_play_in_several_slots_not_replaced` | ☑ |
| Output without league labels | league.toml with no `[categories]` | `(Run Left)` / `(Run Middle)` | `test_cli_output_uses_game_names_without_league_labels` | ☑ |
| Replaces a custom-special play; others kept | offense.pln | `Replaced 'LIONKICK' (Kickoff) with 'CIN-KO' (Kickoff) in special slot 2`; every other record kept | `test_cli_single_file_replaces_special` | ☑ |
| Case-insensitive target | offense.pln | replaced | `test_cli_single_file_target_case_insensitive` | ☑ |
| Miss (untouched) | offense.pln | exit 1; stdout: "not found"; unchanged | `test_cli_single_file_miss_exit_1` | ☑ |

## command — backup replacements and league rules
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| First already in the game plan | offense.pln | `SKIP … already in the game plan`, then `OK` with the second; exit 0 | `test_cli_backup_used_when_first_already_in_plan` | ☑ |
| First breaks a `gameplan.toml` rule | offense.pln (10 RM); `[offense.RM] max_count = 10` | `SKIP … fails check: Run Middle: 11 plays; allows at most 10.`, then `OK`; exit 0 | `test_cli_backup_used_when_first_breaks_rule` | ☑ |
| Rollout cap uses the play file | offense.pln (2 of 7 PSL roll out); `[offense.PSL] max_rollouts_count = 2` | the rollout (KC1AHwgR) skipped, `has 3 of 8 rollouts`; JJ1AdrgZ used | `test_cli_rollout_cap_uses_the_play_file` | ☑ |
| Swap across categories, both landing on their limits | offense.pln (7 PSL, 7 PML); `[offense.PSL] min_count = 6`, `[offense.PML] max_count = 8` | `OK … Replaced … (PSL) with … (PML)`; exit 0 | `test_cli_cross_category_swap_within_limits` | ☑ |
| Swap across categories leaves the losing category short | offense.pln; `[offense.PSL] min_count = 7` | `SKIP … has 6 plays; requires at least 7.`, not replaced; exit 1; unchanged | `test_cli_cross_category_swap_leaves_losing_category_short` | ☑ |
| None fits, single file | offense.pln; `[offense.RM] max_count = 10` | `SKIP` lines, `<file>: 'OR45RL01' not replaced, no valid replacement`; exit 1; unchanged | `test_cli_no_valid_replacement_single_file` | ☑ |
| None fits in one of two | offense.pln + DEN-OGP1.pln | tally `… 0 failed, 1 not replaced`; exit 1 | `test_cli_directory_counts_not_replaced` | ☑ |
| Later replacement refused by the model | offense.pln | `SKIP` line, then `FAIL <file>: 'NEW' does not fit: …`; exit 2; unchanged | `test_cli_refused_later_replacement_names_it` | ☑ |
| Wildcard `--path` | `*.pln` over offense.pln + defense.pln | athc expands it; works like a folder: tally, miss silent | `test_cli_wildcard_path_works_like_a_folder` | ☑ |
| Malformed `gameplan.toml` | league | exit 2; `FAIL <gameplan.toml>: TOML parse error …`; unchanged | `test_cli_bad_rules_file_exit_2` | ☑ |

## command — no backups
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| No backup written or reported | data | no `.bak`; no backup line | `test_writes_no_backup` | ☑ |
| `--no-backup` removed | option | exit 2; stderr: Click's "No such option" | `test_no_backup_option_removed` | ☑ |

## command — directory / tree
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Directory updates matching files + summary | two offense.pln | exit 0; stdout tally "replaced 2 … in 2 game plans" | `test_cli_directory_updates_matching_files` | ☑ |
| Other-side file has no hit → untouched | offense.pln + defense.pln | exit 0; stdout tally "in 1 game plan"; def unchanged | `test_cli_directory_leaves_other_side_untouched` | ☑ |
| No hits anywhere | offense.pln | exit 1; stdout tally "replaced 0 … in 0 game plans" | `test_cli_directory_no_hits_exit_1` | ☑ |
| Recursive subdir | offense.pln in a subfolder | exit 0; replaced | `test_cli_recursive_replaces_in_subdir` | ☑ |

## command — validation / errors (target left untouched)
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Special replacement for a normal hit | offense.pln; CIN-KO (Kickoff) | exit 2; stderr: `FAIL … (special_category=2) …`; no `.bak`; unchanged | `test_cli_replacement_special_for_normal_fails` | ☑ |
| Wrong-side replacement | offense.pln | exit 2; stderr: `FAIL`; no `.bak`; unchanged | `test_cli_replacement_wrong_side_fails` | ☑ |
| Wrong special category | offense.pln | exit 2; stderr: `FAIL`; no `.bak`; unchanged | `test_cli_replacement_wrong_special_category_fails` | ☑ |
| Missing `--path` file | tmp + flags | exit 2; stderr: `FAIL <path>: ...`; no tally | `test_cli_missing_path_exit_2` | ☑ |
| Malformed `.pln` | tmp + flags | exit 2; stderr: `FAIL <file>: ...` | `test_cli_malformed_pln_exit_2` | ☑ |
| League `play_path` missing | tmp | exit 2; stderr: `FAIL <play path>: The system cannot find the path specified. Run 'athc config set play_path FOLDER'.` | `test_cli_invalid_play_path_exit_2` | ☑ |
| `--play-path` removed | option | exit 2; stderr: Click's "No such option" | `test_cli_play_path_option_removed` | ☑ |
| Continues past a failed file | offense.pln + a bad file | exit 2; stderr: `FAIL` for the bad file; stdout tally: 1 replaced, 1 failed | `test_cli_continues_past_failed_file` | ☑ |
| Bug in one file, batch goes on | two copies of offense.pln; the reader raises `RuntimeError` for one | exit 2; stderr: `FAIL <file>: Unexpected error. See <log> for details.`; that file untouched, the other replaced | `test_cli_bug_in_one_file_keeps_the_batch_going` | ☑ |

## command — your team's game plans
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Default scope | `team = Denver`; offense.pln as `OFF1.pln` and `OFF2.pln`, defense.pln as the defense ones; a plan in the cwd | the two offense plans replaced in `.lg2` order, misses silent, tally `replaced 2 instances in 2 game plans`; the cwd plan untouched | `test_cli_default_scope_is_your_teams_game_plans` | ☑ |
| Shared game plan once | off1 = off2 = `OFF.pln` | one `OK` line; `replaced 1 instance in 1 game plan` | `test_cli_shared_game_plan_once` | ☑ |
| A key is one file | `--path off2` / `DEF1` | the `OK` line / `<file>: 'OR45RL01' not found`, exit 1; no tally; off1 untouched | `test_cli_key_is_one_file` `[P]` | ☑ |
| League location: one missing | `OFF2.pln` removed | exit 2; `FAIL <folder>\OFF2.pln: ...`; tally `1 failed` | `test_cli_league_location_missing_game_plan_counts_as_failed` | ☑ |
| `ppp_path` with none of the four | empty `ppp_path` | exit 1; the scope `WARN`; zero tally | `test_cli_ppp_path_with_no_game_plans` | ☑ |
| `--team` typo before the pool | `--team Denvr` | exit 2; no pool `WARN`; `Error: Invalid value for '--team': no team named 'Denvr'.` | `test_cli_team_typo_shows_before_the_pool` | ☑ |
| `--team` with a path | `--path <pln> --team Denver` | exit 2; stderr ends `Error: --team requires --path to be a game plan key (off1, def1, off2 or def2) or left out.` | `test_cli_team_with_a_path_is_a_usage_error` | ☑ |

---

# `athc profile diff`

In [test_profile_diff.py](test_profile_diff.py). Inputs: real `TST-OFF1/OFF2/DEF1.prf` plus a synthetic `diff_base.prf` / `diff_modified.prf` pair (the modified one touches every differable field). Goldens in `expected/diff_{all_fields,identical}.{txt,csv}` (paths normalized). No rules needed. Key rows use `build_teams` from [conftest.py](conftest.py).

## command (CliRunner)
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Identical | OFF1 ×2 | exit 0; stdout: "are identical." | `test_cli_identical_exit_0` | ☑ |
| Differs | OFF1 vs OFF2 | exit 1; stdout: head + `Situations:` + summary | `test_cli_differs_exit_1` | ☑ |
| Cross-side | OFF1 vs DEF1 | exit 2; stderr: `FAIL Cannot compare <a> (offense) with <b> (defense).`; stdout empty | `test_cli_cross_side_exit_2` | ☑ |
| Missing / malformed input | tmp | exit 2; stderr: `FAIL <path>: The system cannot find the file specified.` / `FAIL <file>: ...` | `test_cli_missing_path_exit_2` / `test_cli_malformed_prf_exit_2` | ☑ |
| Help screen | `--help` | stdout == the plan's screen (78 columns) | `test_help_screen` | ☑ |
| Operand count | 0 / 1 / 2 / 3 operands | 2 accepted; else exit 2: `Missing argument 'PROFILE1'.` / `Missing argument 'PROFILE2'.` / `Got unexpected extra argument (<x>).` | `test_cli_takes_two_operands` `[P]` | ☑ |
| Two keys | `off1 off2` | exit 1; stdout starts `<DEN-OFF1> -> <DEN-OFF2>` | `test_cli_two_keys` | ☑ |
| Key and a file | `off1 <OFF2>` | exit 1; the report names the key's file | `test_cli_key_and_a_file` | ☑ |
| Missing key file | `off1 off2`, DEN-OFF2 deleted | exit 2; stderr: `FAIL <file>: The system cannot find the file specified. Run 'athc config set ppp_path FOLDER' or pass a .prf file.`; stdout empty | `test_cli_missing_key_file` | ☑ |
| `--team` with two files | OFF1 OFF2 `--team Denver` | exit 2; stderr ends `Error: --team requires a profile key (off1, def1, off2 or def2).`; stdout empty | `test_cli_team_option_with_two_files` | ☑ |
| `--league` with two files | broken athc.toml and league.toml | exit 0; neither read | `test_cli_league_option_with_two_files_reads_nothing_else` | ☑ |

## `--output`
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| `.txt` equals stdout | OFF1 vs OFF2 | file == no-`-o` stdout; stdout empty | `test_output_txt_matches_stdout` | ☑ |
| `.txt` identical | OFF1 ×2 | exit 0; stdout: "are identical." | `test_output_txt_identical_exit_0` | ☑ |
| `.csv` rows + CRLF | base/mod | `\r\n`; provenance + header + rows | `test_output_csv_rows_and_crlf` | ☑ |
| Unknown extension | `.json` | exit 2; stderr ends `Error: Invalid value for '-o' / '--output': must have a .txt or .csv extension.`; no file written | `test_output_unknown_extension_is_a_usage_error` | ☑ |
| Missing folder created | `reports\report.csv`, no `reports\` | exit 1; file written | `test_output_creates_missing_folder` | ☑ |
| Missing folders created in full | `reports\2049\report.txt`, no `reports\` | exit 1; whole chain created | `test_output_creates_missing_folders_in_full` | ☑ |
| Write failure | folder is a file | exit 2; stderr: `FAIL ...` | `test_output_write_failure_exit_2` | ☑ |
| **Golden `.txt`/`.csv` (all fields / identical)** | base/mod ↔ expected | byte-equal (path normalized) | `test_all_fields_output_matches_golden` `[P]` / `test_identical_output_matches_golden` `[P]` | ☑ |

## render / render_csv (direct)
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| `_infer_format` | name | txt / csv in any case / None | `test_infer_format` `[P]` | ☑ |
| Defense direction → hex (txt / csv) | built diff | `0x0D ... 0x0F`; `0x0D:3` cells | `test_render_defense_direction_shows_hex` / `test_render_csv_defense_direction_hex` | ☑ |
| CSV slot cells | built diff | `RM:3`→`RM:8`, `RM:3`→`RR:3` | `test_render_csv_slot_cell_formats` | ☑ |

## Packaging check (real subprocess)
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| The installed `athc` script runs `profile diff` | OFF1 vs OFF2 | exit 1; report on stdout | `test_entry_point_subprocess` | ☑ |

---

# `athc profile copy`

In [test_profile_copy.py](test_profile_copy.py). Inputs: real profiles: `TST-OFF1/DEF1.prf` as targets; as sources `TST-OFF2.prf` (stop clocks, goal-line situations), `tests/unit/fbpro98_profile/data/TST-DEF2.prf` (defense stop clocks), Denver's `DEN-OFF1.prf` (PAT table, FG range 38) and `DEN-OFF2.prf` (substitutions). Results are checked by bytes at prf.md's offsets: the source's in the copied range, the target's elsewhere. No rules (validate afterward with `check`). `ProfileWriter` unit tests live in `tests/unit/profile/test_writer.py`. Key rows use `build_teams` from [conftest.py](conftest.py).

## command (CliRunner)
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| No copy option | SOURCE TARGET | exit 2; stderr ends `Error: At least one copy option is required (--stop-clock, --substitutions, --field-goal-range, --fourth-down, --goal-line, --pat-logic).` | `test_cli_no_copy_flag_is_a_sentence` | ☑ |
| TARGET count | 0 / 1 targets | one accepted; none: exit 2, `Missing argument 'TARGET...'.` | `test_cli_takes_one_or_more_targets` `[P]` | ☑ |
| No SOURCE | `--stop-clock` only | exit 2; `Missing argument 'SOURCE'.` | `test_cli_missing_source_argument` | ☑ |
| `--sub-percent` removed | option | exit 2; stderr: Click's "No such option '--sub-percent'" | `test_cli_sub_percent_option_removed` | ☑ |
| Help screen | `--help` | stdout == the plan's screen (78 columns) | `test_help_screen` | ☑ |
| Wildcard TARGET | `Off*.prf` in tmp | athc expands it: the two matches updated, the other untouched; exit 0 | `test_cli_wildcard_target` | ☑ |
| Copy stop-clock (offense / defense) | TST-OFF2 / TST-DEF2 | exit 0; bits copied | `test_cli_copies_stop_clock_offense` / `_defense` | ☑ |
| Copy substitutions / field-goal-range | TST-OFF2 with hand-set substitutions / DEN-OFF1 | exit 0; field copied; stdout: "updated (substitutions)" | `test_cli_copies_sub_percent` / `_field_goal_range` | ☑ |
| Goal-line + stop-clock combined | TST-OFF2; `--goal-line --stop-clock` | exit 0; both applied; stdout: `OK   <file>: updated (stop-clock, goal-line)`, the help's order | `test_cli_copies_goal_line_and_stop_clock_combined` | ☑ |
| Copy fourth-down | TST-OFF2 | exit 0; only the 4th-down situations copied; stdout: "updated (fourth-down)" | `test_cli_copies_fourth_down` | ☑ |
| Copy pat-logic | DEN-OFF1 | exit 0; PAT table copied; stdout: "updated (pat-logic)" | `test_cli_copies_pat_logic` | ☑ |
| Updated line + summary | TST-OFF2 | stdout: `OK   <file>: updated (stop-clock)`; tally | `test_cli_prints_updated_line_and_summary` | ☑ |
| Every copy option at once | TST-OFF2; all six, given in reverse | exit 0; stdout: `updated (stop-clock, substitutions, field-goal-range, fourth-down, goal-line, pat-logic)` | `test_cli_updated_line_names_every_copy_in_order` | ☑ |

## no backups / bulk / failures
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| No backup written or reported | TST-OFF2 | no `.bak`; no backup note | `test_cli_writes_no_backup` | ☑ |
| `--no-backup` removed | option | exit 2; stderr: Click's "No such option" | `test_cli_no_backup_option_removed` | ☑ |
| Directory top-level / `-r` | dir | exit 0; stdout tally: 2 processed | `test_cli_directory_top_level_only` / `test_cli_directory_recursive` | ☑ |
| Offense source skips defense targets | dir mix | wrong side untouched | `test_cli_offense_source_skips_defense_targets` | ☑ |
| Single wrong-side target skipped | DEF1 target | exit 0; 1 processed, 1 skipped; untouched | `test_cli_single_wrong_side_target_skipped` | ☑ |
| Defense source skips an offense target | OFF1 target | exit 0; `SKIP <target>: offense profile`; untouched | `test_cli_defense_source_skips_offense_target` | ☑ |
| Target one byte short or long fails | source cut or padded (15543/15545 offense, 15544/15546 defense) | exit 2; stderr: `FAIL <target>: Trailer length ...`; never skipped; untouched | `test_cli_target_of_the_wrong_size_fails` | ☑ |
| Continues past failed file | dir + bad | exit 2; stderr: `FAIL` for the bad file; stdout tally: 1 updated, 1 failed | `test_cli_continues_past_failed_file` | ☑ |
| Malformed source | tmp | exit 2; stderr: `FAIL <source>: File too small to contain F95 block.`; stdout empty; target untouched | `test_cli_malformed_source_touches_nothing` | ☑ |
| File onto itself | `source.prf` as SOURCE and, spelled differently, TARGET | exit 2; stderr: `FAIL source.prf: The file cannot be copied onto itself.`; stdout empty; untouched | `test_cli_file_onto_itself_exit_2` | ☑ |
| Folder holding the source | `<folder>` with the source in it | exit 0; the other file updated, `SKIP <file>: the source profile`; tally 1 updated, 1 skipped | `test_cli_folder_holding_source_skips_it` | ☑ |
| Bug in one file, batch goes on | two targets; the writer raises `RuntimeError` for one | exit 2; stderr: `FAIL <file>: Unexpected error. See <log> for details.`; that file untouched, the other updated | `test_cli_bug_in_one_file_keeps_the_batch_going` | ☑ |
| Missing source / target | tmp | exit 2; stderr: `FAIL <path>: The system cannot find the file specified.`; target untouched / the tally `1 failed` | `test_cli_missing_source_exit_2` / `test_cli_missing_target_exit_2` | ☑ |
| Target in a missing folder | tmp | exit 2; stderr: `FAIL <path>: The system cannot find the path specified.`; folder not created | `test_cli_missing_target_folder_not_created_exit_2` | ☑ |

## profile keys
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| 1st half to 2nd half | `off1 off2 --stop-clock` | exit 0; stdout: `OK   <DEN-OFF2>: updated (stop-clock)` and the tally; bits copied | `test_cli_key_to_key` | ☑ |
| File to two keys | `DEN-OFF2.prf off1 off2 --substitutions` | exit 0; both `updated (substitutions)`; subs copied | `test_cli_file_to_two_keys` | ☑ |
| Offense key to defense keys | `off1 def1` / `off1 def1 def2` | exit 0; one `SKIP <file>: defense profile` per target; untouched | `test_cli_offense_key_to_defense_keys` `[P]` | ☑ |
| Key onto itself | `off1 off1` | exit 2; stderr: `FAIL <file>: The file cannot be copied onto itself.`; stdout empty; untouched | `test_cli_key_onto_itself` | ☑ |
| Key onto itself and another | `off1 off1 off2` | exit 0; `SKIP <file>: the source profile`, off2 updated; tally 1 updated, 1 skipped | `test_cli_key_onto_itself_and_another` | ☑ |
| Folder and key | `<folder> off2` | exit 0; the folder's files sorted, then off2's | `test_cli_folder_and_key` | ☑ |
| Key repeated | `off2 OFF2` | one update; "1 file processed" | `test_cli_key_repeated_once` | ☑ |
| Missing key target | `off2 off1`, DEN-OFF2 deleted | exit 2; stderr: `FAIL <file>: ... or pass a .prf file.`; off1 updated; "1 failed" | `test_cli_missing_key_target_counts_failed` | ☑ |
| Missing key source | `off1 off2`, DEN-OFF1 deleted | exit 2; the `FAIL` line with the hint; stdout empty; target untouched | `test_cli_missing_key_source_touches_nothing` | ☑ |

---

# Profile keys (`profile check`, `diff`, `copy`)

In [test_team.py](test_team.py). `build_teams` in [conftest.py](conftest.py) builds the selected league with Denver, then Las Vegas (with `lg2_league` and `team`), each with its four profiles (`DEN-OFF1.prf` and the rest, copies of the TST files) at its league location; runs start in an empty folder. The `test_profile_*` modules import these helpers from conftest.py too. The team-name matching limits are check-ppp's tests of the same resolver.

## which operand is a key
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Each key, any case | `OFF1` / `Def1` / `oFF2` / `def2` | Denver's file for that key | `test_each_key_in_any_case` `[P]` | ☑ |
| Other words | `off` / `o1` / `off0` / `off3` | exit 2; stderr: `FAIL <word>: The system cannot find the file specified.` | `test_other_words_are_paths` `[P]` | ☑ |
| Extension or separator | `off1.prf` / `.\off1` | a missing path: the same line | `test_an_extension_or_a_separator_makes_a_path` `[P]` | ☑ |
| A file named `off1` | check / copy target / diff / copy source | exit 2; `FAIL off1: Not a .prf file.` (check, copy target); the reader's line (diff, copy source) | `test_a_file_named_like_a_key_is_that_file` `[P]` | ☑ |
| A folder named `off1` | check / empty / copy target | its `.prf` checked; `WARN off1: No .prf files.`, exit 0; its files updated | `test_check_a_folder_named_like_a_key` / `test_check_an_empty_folder_named_like_a_key` / `test_copy_into_a_folder_named_like_a_key` | ☑ |
| A folder named `off1` as one profile | diff / copy source | exit 2; stderr: `FAIL off1: Access is denied.` | `test_one_profile_from_a_folder_named_like_a_key` `[P]` | ☑ |
| Run from another folder | `off1` folder elsewhere | the key: Denver's file | `test_a_key_run_from_another_folder` | ☑ |

## where a key's profile is
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| `ppp_path` | `off1 def2`, absolute `ppp_path` | the files in `ppp_path` | `test_ppp_path_holds_your_profiles` | ☑ |
| Relative `ppp_path` | `ppp_path = 'mine'` | under the league folder | `test_relative_ppp_path_is_under_the_league_folder` | ☑ |
| `ppp_path` with `--team` | `--team` naming the `team` team / another team / `team` unset / `team` matching none | `ppp_path` / that team's league location / Denver's league location (last two) | `test_ppp_path_with_team_option` `[P]` | ☑ |
| `--team` beats `team` | `team = 'Denver'`, `--team "Las Vegas"` | Las Vegas's file | `test_team_option_beats_team` | ☑ |
| `ppp_path` not a folder | missing / a file | exit 2; stderr: `FAIL <ppp_path>: The system cannot find the path specified. Run 'athc config set ppp_path FOLDER'.` / `The directory name is invalid.` with the same ending; stdout empty | `test_ppp_path_must_be_a_folder` `[P]` | ☑ |

## a key whose profile is not there
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Your team, league location | `off2` by `team` / `--team Broncos` | exit 2; stderr: `FAIL <file>: The system cannot find the file specified. Run 'athc config set ppp_path FOLDER' or pass a .prf file.` | `test_missing_at_your_league_location_has_the_hint` `[P]` | ☑ |
| Its folder missing too | Denver's folder deleted | the path phrase, with the hint | `test_missing_folder_is_the_path_phrase` | ☑ |
| Another team | `--team Raiders` | the file phrase, no hint | `test_missing_for_another_team_has_no_hint` | ☑ |
| In `ppp_path` | empty `ppp_path` | `FAIL <ppp_path>\DEN-OFF2.prf: The system cannot find the file specified.`, no hint | `test_missing_in_ppp_path_has_no_hint` | ☑ |

## setup
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Team not set | a key run of check / diff / copy | exit 2; stderr: `FAIL <league.toml>: Team is not set. Run 'athc config set team NAME' or pass --team or a .prf file.`; stdout empty | `test_team_not_set` `[P]` | ☑ |
| Team before `path` | neither set | the "Team is not set" line | `test_team_not_set_shows_before_path` | ☑ |
| `--team`, `team` unset | `--team Denver` | Denver's file | `test_team_option_with_team_unset` | ☑ |
| Setup before the files | `diff nope.prf off1`, `team` unset | the "Team is not set" line, not the missing file | `test_setup_comes_before_the_files` | ☑ |
| `path` not set | a key run of check / diff / copy | `FAIL <league.toml>: League files folder is not set. Run 'athc config set path FOLDER' or pass a .prf file.` | `test_path_not_set` `[P]` | ☑ |
| `.lge` missing | a key run of check / diff / copy | `FAIL <lge>: The system cannot find the file specified.` | `test_lge_missing` `[P]` | ☑ |
| Stock `.lg2` | a key run of check / diff / copy | `FAIL <lg2>: Stock league not supported.` | `test_stock_lg2` `[P]` | ☑ |
| `team` matches no team | `Denvr` | `FAIL <league.toml>: Invalid 'team=Denvr' in section 'league'.` | `test_team_matches_no_team` | ☑ |
| `--team` matches no team | `--team Denvr` | `Error: Invalid value for '--team': no team named 'Denvr'.` | `test_team_option_matches_no_team` | ☑ |
| `team` an array | `['Denver']` | `FAIL <league.toml>: Invalid 'team' in section 'league'.` | `test_team_array` | ☑ |

## --team and --league
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| `--team` with no key | check: no PROFILE / a path / a wildcard; diff; copy | exit 2; stderr ends `Error: --team requires a profile key (off1, def1, off2 or def2).`; stdout empty | `test_team_option_needs_a_key` `[P]` | ☑ |
| `--league NOPE` | plain and key runs of check / diff / copy | exit 2; the league-not-found line | `test_unknown_league` `[P]` | ☑ |
| No league, plain files | no athc.toml, no league folder | diff and copy run, exit 0 | `test_plain_files_need_no_league` | ☑ |
| The team layer's names on `athc.cli` | `resolve_team`, `team_not_set`, `TEAM_KEY` | the same objects as the private module's | `test_team_layer_names_are_public` | ☑ |

---

# `athc check-ppp`

In [test_check_ppp.py](test_check_ppp.py). Same real `.prf` / `.pln` / pool as `profile check` and `gameplan check`; every rule comes from a tmp league folder (`build_league` in [conftest.py](conftest.py), `full_league`). Folder cases copy the TST files under their own names into tmp folders and build the `.lg2` from name pairs, with a `.lge` of real team names beside it (`lg2_league`, `team`, `lge` in conftest.py), so the goldens still apply. In a folder that holds any of a team's files every file its record names must be there, so `only` in the test file builds a team record that names only the test's files. The real-data cases use `pnfl_league` (conftest.py). Reports are compared to the existing `profile check` / `gameplan check` goldens in `expected/` (path normalized). Exit 0 clean / 1 findings / 2 error.

## arguments
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| No path, no team | `full_league` | exit 2; stderr: `FAIL <league.toml>: Team is not set. Run 'athc config set team NAME' or pass --team or --all-teams.` | `test_cli_requires_a_path` | ☑ |
| One file | profile / game plan alone | exit 2; stderr: `FAIL <path>: No game plan given. Run 'athc profile check' to check a profile alone.` (the game plan's names `athc gameplan check`); stdout empty | `test_cli_one_file_is_an_error` `[P]` | ☑ |
| One file of another kind | `plan.txt` | exit 2; stderr: `FAIL <path>: The directory name is invalid. Pass one profile and one game plan, or a folder.`; stdout empty | `test_cli_one_file_of_another_kind_is_an_error` | ☑ |
| One missing path | tmp | exit 2; stderr: `FAIL <path>: The system cannot find the path specified.` | `test_cli_one_missing_path` | ☑ |
| Path count | 2, 3, 4 paths | two are a pair; `Error: Got unexpected extra argument (x).` / `arguments (x y).`, exit 2 | `test_cli_path_count` `[P]` | ☑ |
| `--team` with `--all-teams` | both flags | exit 2; `Error: --team and --all-teams cannot be used together.` | `test_cli_team_and_all_teams_together` | ☑ |
| A team flag with two files | `--team` / `--all-teams` + a pair | exit 2; `Error: --team and --all-teams cannot be used with files.` | `test_cli_team_flag_with_two_files` `[P]` | ☑ |
| Help screen | `--help` | the whole help screen (in [test_cli_help.py](test_cli_help.py)) | `test_help_screen` `[P]` | ☑ |
| Usage line | `-h` | `[OPTIONS] [FOLDER \| FILE FILE]` | `test_usage_is_clicks_own` (test_cli_root.py) | ☑ |
| Usage line on a usage error | three paths | stderr opens with `Usage: athc check-ppp [OPTIONS] [FOLDER \| FILE FILE]` | `test_cli_usage_error_shows_the_usage_line` | ☑ |
| Examples | `--help` | `athc check-ppp`, `athc check-ppp handed-in` | `test_examples_close_the_help` (test_cli_help.py) | ☑ |

## both files
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Both = `profile check --gameplan` + `gameplan check` (profile setting on) | OFF1 + offense.pln / DEF1 + defense.pln | exit 1; stdout: both goldens + one tally | `test_cli_both_matches_existing_reports` `[P]` | ☑ |
| Order does not matter | gameplan first | same stdout | `test_cli_file_order_does_not_matter` | ☑ |
| Clean both | `compat_off_clean.prf` + offense.pln, no other rule; cross-check off / on | exit 0; stdout: two `OK` lines; the profile's ends `; game plan compatible` only with the cross-check on | `test_cli_both_clean_exit_0` `[P]` | ☑ |
| Cross-check follows the league settings | profile setting on / off | missing categories count only when required; no `warning` lines; both files have findings either way | `test_cli_cross_check_follows_league_settings` `[P]` | ☑ |
| Cross-check counts only the plays that exist | offense / defense; a pool copy with every play of one category the profile calls deleted | exit 1; the profile gets `<category>  error    No custom play in the game plan.`; the game plan one "does not exist." line per deleted play | `test_cross_check_counts_only_the_plays_that_exist` `[P]` | ☑ |
| Cross-check needs the special play to exist | offense.pln's custom Field Goal/PAT play deleted from a pool copy | exit 1; whole stdout: the profile's `Field Goal/PAT` issue and the game plan's "In the Field Goal/PAT slot, but <saved path> does not exist." | `test_cross_check_needs_the_special_play_to_exist` | ☑ |
| Side mismatch, both ways | OFF1 + defense.pln / DEF1 + offense.pln | exit 2; stderr: the mismatch `FAIL` line only; stdout empty | `test_cli_side_mismatch_stops_the_checks` `[P]` | ☑ |

## input and file errors
Argument errors check nothing, since both files are required.
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Missing file | tmp + offense.pln | exit 2; stderr: `FAIL <path>: The system cannot find the file specified.`; stdout empty | `test_cli_missing_file` | ☑ |
| Every input error reported | missing + `.txt` | both `FAIL` lines on stderr | `test_cli_reports_every_input_error` | ☑ |
| Wrong extension | OFF1 + `.txt` | exit 2; stderr: `FAIL <file>: not a .prf or .pln file`; stdout empty | `test_cli_wrong_extension` | ☑ |
| Directory next to a file | tmp dir + offense.pln | exit 2; stderr: `FAIL <path>: Access is denied.`; stdout empty | `test_cli_directory_next_to_a_file_is_not_a_file` | ☑ |
| Extension case-insensitive | `.PRF` + `.PLN` | exit 1 | `test_cli_extension_is_case_insensitive` | ☑ |
| Second file of a kind | 2 `.prf` / 2 `.pln` | exit 2; stderr: `FAIL` "pass one profile and one game plan"; stdout empty | `test_cli_second_file_of_a_kind_is_an_error` `[P]` | ☑ |
| Bad input checks nothing | OFF1 + `.txt` | exit 2; stderr: `FAIL`; stdout empty | `test_cli_bad_input_checks_nothing` | ☑ |
| File of the other kind | profile as `.pln`, gameplan as `.prf` | exit 2; stderr: `FAIL <file>: Invalid header 'F95:' at 0x0.` / `File too small to contain F95 block.` | `test_cli_file_of_the_other_kind_is_an_error` `[P]` | ☑ |
| Bad profile, gameplan still checked | tmp + data | exit 2; gameplan golden | `test_cli_bad_profile_still_checks_gameplan` | ☑ |
| Bad gameplan, profile still checked | data + tmp | exit 2; profile golden, no cross-check | `test_cli_bad_gameplan_still_checks_profile` | ☑ |
| Bad gameplan, clean profile | data + tmp, empty profile rules | exit 2; stdout: plain `OK` line; stderr: `FAIL` line | `test_cli_bad_gameplan_clean_profile_is_ok` | ☑ |
| Both unreadable | tmp | exit 2; both `FAIL` lines on stderr | `test_cli_both_unreadable_reports_both` | ☑ |

## league / rules config
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| No league | empty config | exit 2; stderr: `FAIL League is not set ...`, once | `test_cli_no_league` | ☑ |
| Rules from `[athc] league` | league folder | exit 1 | `test_cli_rules_from_league_set_in_athc_toml` | ☑ |
| No profile / gameplan rules | league folder | exit 2; stderr: `FAIL No rules configured ...`; no `--rules` hint; neither file checked | `test_cli_no_profile_rules_in_league` / `test_cli_no_gameplan_rules_in_league` | ☑ |
| Rules error stops before the files | no profile rules; OFF1 + defense.pln | exit 2; stderr: `FAIL No rules configured ...` only, no mismatch line; stdout empty | `test_cli_rules_error_stops_before_the_files` | ☑ |
| Config error stops before the files | no league; OFF1 + broken.pln | exit 2; stderr: `FAIL League is not set ...` only; stdout empty | `test_cli_config_error_stops_before_the_files` / `test_cli_first_config_error_stops_the_run` | ☑ |
| No `play_path` / not a directory | league folder | exit 2; stderr: `FAIL`; no `--play-path` hint | `test_cli_no_play_path` / `test_cli_play_path_not_a_directory` | ☑ |
| Bad rules TOML | profile / gameplan | exit 2; stderr: `FAIL <file>: Invalid TOML: ...`; neither file checked | `test_cli_bad_rules_toml` `[P]` | ☑ |
| Profile allowed lists read with the league's labels | every PNFL offense label but GLP, then every special category by the game's name + league.toml labels | exit 1; the banned-category lines of the 42 situations that weight GLP, written by hand | `test_cli_profile_allowed_lists_use_the_league_labels` | ☑ |
| Rule lists in `league.toml` | `profile_rules` + `gameplan_rules` arrays | exit 1 | `test_cli_rule_lists_in_league_toml` | ☑ |
| Rollouts follow the league's margin | OFF1 + offense.pln; `gameplan_rules` = base + `gameplan_rules_one_rollout.toml`; `rollout_margin` not set / 0 | exit 1; no rollout line / the Pass Short Middle and Pass Medium Left lines of `expected/offense.rollout_margin.report.txt` | `test_cli_rollouts_follow_the_leagues_margin` `[P]` | ☑ |
| Listed rules file missing | `*_rules` → absent file | exit 2; stderr: `FAIL` naming the path | `test_cli_missing_listed_rules_file` `[P]` | ☑ |
| Malformed `athc.toml` | bad TOML | exit 2; stderr: `FAIL <athc.toml>: Invalid TOML: ...` | `test_cli_malformed_toml` | ☑ |
| Two files need no `path` | `full_league` (none set) | every two-file case above | — | ☑ |

## a directory: the league file's pairs
Every case passes `--all-teams` unless it says otherwise; the tally adds `N teams with no files`.
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Pairs in `.lg2` order, as two-file mode prints them | offense + defense pairs | exit 1; four goldens, offense first; "4 files" | `test_dir_checks_each_pair_in_league_file_order` | ☑ |
| Clean | `compat_off_clean.prf` + offense.pln, no other rule; cross-check off / on | exit 0; stdout: two `OK` lines + tally; the profile's ends `; game plan compatible` only with the cross-check on | `test_dir_clean_exit_0` `[P]` | ☑ |
| Teams in `.lg2` order | defense team, then offense team | defense goldens first | `test_dir_teams_in_league_file_order` | ☑ |
| 2nd-half pairs | TST-OFF1.prf named for the 2nd half only, with the 1st half's game plan | exit 1; that profile reported after the 1st-half files; "5 files" | `test_dir_second_half_pairs` | ☑ |
| Names ignore case | `.lg2` upper, file lower | exit 1; "2 files" | `test_dir_names_ignore_case` | ☑ |
| Missing file | profile without its gameplan | exit 2; the profile checked alone; `FAIL <dir>\offense.pln: The system cannot find the file specified.`; no `WARN`; `4 files checked, 3 with violations, 1 failed` | `test_dir_missing_file_is_a_fail_and_its_partner_is_checked_alone` | ☑ |
| Unlisted files ignored | extra `.prf` / `.pln` | only the listed pair | `test_dir_unlisted_files_are_ignored` | ☑ |
| Shared gameplan once | one gameplan, two profiles | gameplan report once; 2nd profile's report as worked out by hand (156 violations, 0 game plan issues) | `test_dir_shared_gameplan_is_reported_once` | ☑ |
| Profile in two pairs | one profile, two gameplans | profile reported twice; "4 files" | `test_dir_profile_in_two_pairs_is_reported_twice` | ☑ |
| Same pair twice | two teams list it | checked once | `test_dir_same_pair_twice_is_checked_once` | ☑ |
| `.lg2` folders ignored | other folder in `.lg2` | exit 1 | `test_dir_league_file_folders_are_ignored` | ☑ |
| Subfolders not searched | pair in a subfolder | exit 0; stderr: `WARN <dir>: No files for 1 team: Denver.`; stdout: the tally | `test_dir_subfolders_are_not_searched` | ☑ |
| Empty directory | tmp | exit 0; stderr: the `WARN` "No files for 1 team" line; stdout: the tally | `test_dir_empty` | ☑ |
| Unreadable directory | walk error | skipped silently, so the `WARN` "No files for 1 team" line on stderr; exit 0 | `test_dir_unreadable_directory_has_no_pairs` | ☑ |
| Side mismatch is that pair's error | OFF1 + defense.pln, then DEF1 + defense.pln | exit 2; stderr: the mismatch `FAIL` line; stdout: DEF1 + defense goldens, tally | `test_dir_side_mismatch_is_that_pairs_error` | ☑ |
| Unreadable file | broken.prf + offense.pln | exit 2; stderr: `FAIL` line; stdout: offense golden | `test_dir_unreadable_file` | ☑ |
| Unreadable shared gameplan | two profiles, one broken.pln | exit 2; one `FAIL` line on stderr; both profiles on stdout | `test_dir_unreadable_shared_gameplan_is_reported_once` | ☑ |
| Expected error naming no file | stub check raises `AthcError` | exit 2; `FAIL <profile> + <gameplan>: <reason>` | `test_dir_expected_error_in_a_pair_is_its_fail_line` | ☑ |
| Bug in one pair, run goes on | the profile check raises `RuntimeError` for the offense pair | exit 2; `FAIL <profile> + <gameplan>: Unexpected error. See <log> for details.`; the defense pair's goldens; tally `1 failed` | `test_dir_bug_in_one_pair_keeps_the_run_going` | ☑ |
| Setup error stops before the pairs / files | no profile rules | exit 2; stderr: `FAIL No rules configured ...` only; stdout empty | `test_dir_setup_error_stops_before_the_pairs` / `test_dir_setup_error_stops_before_the_files` | ☑ |
| No league | empty config | exit 2; stderr: `FAIL League is not set ...`, once | `test_dir_no_league` | ☑ |
| No `path` | `full_league` | exit 2; stderr: `FAIL <league.toml>: League files folder is not set. Run 'athc config set path FOLDER' or pass the folder.` | `test_dir_no_path` | ☑ |
| `team` read first | no `team`, `path` or profile rules; no team flag | exit 2; stderr: the "Team is not set" line only | `test_dir_first_setup_error_stops_the_run` | ☑ |
| Bad league file | invalid bytes | exit 2; stderr: `FAIL` with the library message naming the file | `test_dir_bad_league_file` | ☑ |
| Stock league file | old / modern stock `.lg2` | exit 2; stderr: `FAIL <file>: Stock league not supported.`; stdout empty | `test_dir_stock_league_file` `[P]` | ☑ |
| League file missing | `path` folder without `<league>.lg2` | exit 2; stderr: `FAIL` naming the file | `test_dir_league_file_missing` | ☑ |
| Relative `path` | `lg2` folder (`.lg2` and `.lge`) inside the league folder | exit 1 | `test_dir_relative_path_is_in_the_league_folder` | ☑ |

## a folder: missing files and teams with none
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Missing profile, clean game plan | clean game plan, its profile missing | exit 2; `FAIL` for the profile; the game plan's `OK` line; `2 files checked, 0 with violations, 1 failed` | `test_dir_missing_profile_fails_the_run_with_a_clean_game_plan` | ☑ |
| Shared game plan missing once | two profiles, their game plan missing | exit 2; one `FAIL`; both profiles checked alone; `3 files checked, 2 with violations, 1 failed` | `test_dir_shared_gameplan_missing_once` | ☑ |
| Failed profile of two pairs once | one profile, missing / not a profile, named with a different game plan for each half | exit 2; one `FAIL` for the profile; each game plan checked alone; `3 files checked, 2 with violations, 1 failed` | `test_dir_failed_profile_of_two_pairs_is_reported_once` `[P]` | ☑ |
| Whole pair missing | the team's offense pair there, its defense pair absent | exit 2; one `FAIL` for each missing file; `4 files checked, 2 with violations, 2 failed` | `test_dir_whole_pair_missing_is_a_fail_for_each_file` | ☑ |
| Missing file in the league file's spelling | `.lg2` upper case, profile missing | `FAIL <dir>\TST-OFF1.PRF: ...`; the found file in its on-disk spelling | `test_dir_missing_file_in_league_file_spelling` | ☑ |
| Your team with no files | other teams' files present / folder empty | exit 2; one `FAIL <dir>: No Las Vegas files. The league file names ...`; `0 files checked, 0 with violations, 1 failed`; no team flag | `test_dir_your_team_with_no_files` `[P]` | ☑ |
| Your team with one file | only its offense profile in the folder | exit 2; a `FAIL` for each other file the league file names, in `.lg2` order; the profile checked alone; `4 files checked, 1 with violations, 3 failed` | `test_dir_your_team_with_one_file_fails_each_of_the_rest` | ☑ |
| Each name once | Las Vegas (one game plan per side) | the names line lists `RAIDEROFF.pln` and `RAIDERDEF.pln` once | `test_dir_no_files_names_each_file_once` | ☑ |
| `--all-teams`: one line | 3 teams, one with files | `WARN <dir>: No files for 2 teams: Denver, Jacksonville.`; `2 teams with no files` | `test_dir_all_teams_with_no_files_on_one_line` | ☑ |
| `--all-teams`, real league | `Denver (Brian)` | the 17 other teams in `.lge` order | `test_dir_all_teams_real_league` | ☑ |
| The tree is the scope | files in `week1`, `-r` | exit 1 and no `FAIL`: the top folder, which holds none of them, is passed over; for another team exit 2 and one `FAIL` naming the top folder | `test_tree_is_the_scope_for_no_files` | ☑ |

## a tree (`-r`)
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Pairs in subfolders | pair in `week1` | exit 1; "2 files" | `test_tree_finds_pairs_in_subfolders` | ☑ |
| Folder order | top, `_x`, `a week`, `a week\z`, `B week` | that order (by name, ignoring case; depth first), not the file system's | `test_tree_folder_order` | ☑ |
| Pair split across folders | profile on top, gameplan in a subfolder | each half checked alone in its own folder, its partner a `FAIL` there; `4 files checked, 2 with violations, 2 failed`; exit 2 | `test_tree_pair_split_across_folders_is_not_found` | ☑ |

## league files
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| `.lge` missing | `.lge` deleted | exit 2; `FAIL <league>.lge: The system cannot find the file specified.` | `test_league_lge_missing` | ☑ |
| `.lg2` errors first | bad / stock `.lg2`, `.lge` missing | the `.lg2` line, no `.lge` line | `test_league_lg2_errors_come_first` `[P]` | ☑ |
| Team counts | `.lg2` of 2 / 1 / 3 teams, `.lge` of 2 | equal accepted; `FAIL <lg2>: Lists 1 team, but test_league.lge has 2.` (and 3) | `test_league_team_counts` `[P]` | ☑ |

## the team
`pnfl_league` unless it says otherwise; `team` added to its `league.toml`.
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Name, nickname, both, any case | `team` / `--team` | Denver's 8 files at the league location | `test_team_by_name_nickname_or_both` `[P]` | ☑ |
| `team` matches no team | `Denvr` | `FAIL <league.toml>: Invalid 'team=Denvr' in section 'league'.` | `test_team_matches_no_team` | ☑ |
| `--team` matches no team | `Denvr` | `Error: Invalid value for '--team': no team named 'Denvr'.` | `test_team_option_matches_no_team` | ☑ |
| `team` matches two teams | built `.lge`, two New York teams | `FAIL <league.toml>: Invalid 'team=New York' in section 'league'.` | `test_team_matches_two_teams` | ☑ |
| Match count | `--team` Giants / Raiders / New York | one match accepted (the run goes on to `FAIL <dir>: No New York files.`); none and two rejected (usage errors) | `test_team_option_match_count` `[P]` | ☑ |
| Blank `team` | `'  '` | the "Team is not set" line | `test_team_blank_is_not_set` | ☑ |
| `team` an array | `['Denver']` | `FAIL <league.toml>: Invalid 'team' in section 'league'.` | `test_team_array` | ☑ |
| `--team` beats `team` | `team = 'Denver'`, `--team "Las Vegas"` | Las Vegas's files | `test_team_option_beats_team` | ☑ |
| `--team` without your team | `team` unset / matching no team | `--team Denver` checks Denver at the league location | `test_team_option_without_your_team` `[P]` | ☑ |

## where the files come from
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| `ppp_path` | `team` + `ppp_path` | the files there | `test_source_ppp_path` | ☑ |
| League locations | `team`, no `ppp_path` | the files where the league file puts them; three-field tally | `test_source_league_locations_without_ppp_path` | ☑ |
| `.` | the current folder, `ppp_path` set | the files there, by name | `test_source_current_folder` | ☑ |
| A folder | `ppp_path` set elsewhere | the folder's files | `test_source_folder` | ☑ |
| `ppp_path` for your team only | `--team Broncos` / `--team "Las Vegas"` / `--all-teams` | `ppp_path` / league locations / league locations | `test_source_ppp_path_is_for_your_team` `[P]` | ☑ |
| Relative `ppp_path` | `mine` | under the league folder | `test_source_relative_ppp_path` | ☑ |
| `ppp_path` not a folder | missing / a file | exit 2; `FAIL <ppp_path>: <Windows' phrase> Run 'athc config set ppp_path FOLDER'.` | `test_source_ppp_path_not_a_folder` `[P]` | ☑ |

## the league locations
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| One file missing | `DEN-OGP2.pln` deleted | exit 2; `FAIL <folder>\DEN-OGP2.pln: The system cannot find the file specified.`; `DEN-OFF2.prf` checked alone; `1 failed` | `test_league_one_file_missing` | ☑ |
| Shared game plan missing once | `RAIDEROFF.pln` deleted | one `FAIL` line; `1 failed` | `test_league_shared_gameplan_missing_once` | ☑ |
| `-r` ignored | `-r` | the same files | `test_league_recursive_is_ignored` | ☑ |
| Your team with no files | folder absent / empty | exit 2; one `FAIL <folder>: <path phrase or No Denver files.> Run 'athc config set ppp_path FOLDER' or pass the folder.`; `1 failed` | `test_league_no_files_for_your_team` `[P]` | ☑ |
| No hint for other teams | `--all-teams` / another team | the line without the hint; `--all-teams` adds `1 team with no files` | `test_league_no_files_without_the_hint` `[P]` | ☑ |
| Unreadable subfolder | walk error on one folder | skipped silently; the rest checked; exit 1 | `test_tree_unreadable_folder_is_skipped` | ☑ |
| `-r` with two files | OFF1 + offense.pln | ignored; exit 1 | `test_tree_flag_with_two_files_is_ignored` | ☑ |

## real league data
`pnfl_league`: `data/PNFL.lg2` and `tests/unit/fbpro98_lge/data/PNFL.lge` (the PNFL league files, copied in as the test league's) and `data/ppp/2049/Plans/`: the test set of plans and profiles under Denver's names, and the same files under Las Vegas's names (one gameplan per side for both halves), also copied where the league file puts them.
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Every team folder | `--all-teams -r data/ppp` | no ERROR; 8 Denver + 6 Las Vegas files in `.lg2` order | `test_real_tree_checks_every_team_folder` | ☑ |
| Reads as two-file mode | `--all-teams -r data/ppp` | each pair's lines = two-file mode's; shared gameplan once | `test_real_tree_reads_as_two_file_mode` | ☑ |
| One team folder | `--team Denver`, `Denver (Brian)` | its 8 files | `test_real_team_folder_alone` | ☑ |

## --league
`ATHC_LEAGUE`, an unknown `--league` and the listing in `athc --help` are [test_cli_root.py](test_cli_root.py)'s, for every command.
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| `--league` beats `athc.toml` | two leagues | exit 1 | `test_league_flag_beats_athc_toml` | ☑ |
| `--league` picks the league files too | two leagues, one folder, a `.lg2` and `.lge` named after each; `--all-teams` | the other league's pairs | `test_league_flag_picks_the_league_file` | ☑ |

## Packaging check (real subprocess)
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| The installed `athc` script runs `check-ppp` | data + league | exit 1; tally on stdout; only `WARN` lines on stderr | `test_entry_point_subprocess` | ☑ |
| Errors go to stderr | missing file | exit 2; stdout empty; stderr: `FAIL <path>: The system cannot find the file specified.`; the run log holds the `FAIL` line and `exit 2` | `test_entry_point_errors_go_to_stderr` | ☑ |

---

# `athc playpool check`

In [test_playpool_check.py](test_playpool_check.py). Loads the pool the way the other commands do and prints its warnings, word for word, as findings. With no FOLDER it checks the league's `play_path`, and a missing or unset `play_path` gets the `Run 'athc config set play_path FOLDER'` hint; a FOLDER is checked instead and `play_path` is never read. A FOLDER needs no league, but a league that resolves (`--league` / `[athc] league`) still names the category folders (the `labeled_league` fixture: the selected league with the PNFL labels and no `play_path`). Exit 0 clean / 1 issues / 2 setup error.

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Clean tree | folder | exit 0; stdout: "<folder>: 1 play checked, 0 issues" | `test_clean_exit_0` | ☑ |
| Issues printed word for word | `labeled_league` + misfiled + duplicate | exit 1; stdout: both lines, blank, summary | `test_issues_print_word_for_word_exit_1` | ☑ |
| Named league must exist | folder + `--league NOPE` | exit 2; stderr: `FAIL League 'NOPE' not found ...` | `test_dir_with_unknown_league_option_exit_2` | ☑ |
| Malformed league.toml with a folder | bad TOML + folder | exit 2; stderr: `FAIL` naming the file | `test_dir_with_malformed_league_toml_exit_2` | ☑ |
| No league: folder names mean nothing | misfiled play, no league | exit 0; 0 issues | `test_dir_without_league_knows_no_category_folders` | ☑ |
| Invalid file is an issue | bad `.ply` | exit 1; stdout: "<path>: <reason> Skipped." | `test_invalid_file_is_an_issue` | ☑ |
| Issues are results, not warnings | `labeled_league` + misfiled | exit 1; issues on stdout; stderr empty | `test_issues_are_results_not_warnings` | ☑ |
| Folder needs no league | no athc.toml, no leagues | exit 0 | `test_play_dir_needs_no_league` | ☑ |
| Default is the league's `play_path` | `[athc] league` | exit 0; path in summary | `test_default_is_current_league_play_path` | ☑ |
| `--league` picks another league | two leagues | other league's path | `test_league_option_picks_another_league` | ☑ |
| Pool read with the league's rollout margin | league with `rollout_margin = 0`: no FOLDER / FOLDER; FOLDER and no league | exit 0; the pool read with 0 / 0 / 100 | `test_pool_is_read_with_the_leagues_rollout_margin` `[P]` | ☑ |
| A FOLDER never reads `play_path` | league `play_path` missing on disk / an array + clean FOLDER | exit 0; no `FAIL`; the FOLDER in the summary | `test_folder_run_never_reads_play_path` `[P]` | ☑ |
| No folder and no league | empty config | exit 2; stderr: `FAIL League is not set ...` | `test_no_league_exit_2` | ☑ |
| League without `play_path` | league folder only | exit 2; stderr: `FAIL <league.toml>: Play pool folder is not set. Run 'athc config set play_path FOLDER' or pass the folder.` | `test_league_without_play_path_exit_2` | ☑ |
| League `play_path` not a folder | no FOLDER; `play_path` missing / a file | exit 2; stdout empty; stderr: `FAIL <play_path>: The system cannot find the path specified. Run 'athc config set play_path FOLDER'.` (`The directory name is invalid.` for a file) | `test_league_play_path_not_a_folder_gets_the_hint` `[P]` | ☑ |
| Folder missing | no such path | exit 2; stderr: `FAIL <path>: The system cannot find the path specified.`; stdout empty | `test_missing_play_dir_is_not_found_exit_2` | ☑ |
| Folder is a file | file | exit 2; stderr: `FAIL <path>: The directory name is invalid.`; stdout empty | `test_play_dir_not_a_directory_exit_2` | ☑ |
| Two FOLDERs | two clean folders | exit 2; stdout empty; stderr ends `Error: Got unexpected extra argument (<folder>).` | `test_two_folders_are_a_usage_error` | ☑ |
| No wildcard in FOLDER | `plays*` beside a `plays` folder | exit 2; stdout empty; stderr: `FAIL plays*: The system cannot find the path specified.` | `test_wildcard_folder_is_not_expanded` | ☑ |
| Read error while loading | pool reader raises | exit 2; stderr: `FAIL` with the message | `test_read_error_exit_2` | ☑ |
| Help screens | `--help` on `playpool` and `playpool check`, 78 wide as an 80-column console | exit 0; stdout: the whole screen, Examples last | `test_help_screen` `[P]` | ☑ |

---

# `athc autocontinue`

Its cases are in [test-matrix-autocontinue.md](test-matrix-autocontinue.md).

---

# `athc scorebug`

The command alone, in `test_scorebug.py`, with the tool's entry `athc.scorebug.app.run` stubbed: no window is watched and nothing is drawn. An autouse fixture makes the scorebug's name count as taken, so the real `run` can never start one on the PC that runs the tests. What the scorebug itself does: [tests/unit/scorebug/README.md](../unit/scorebug/README.md).

## command (CliRunner)
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Help | `--help`, `-h`, 78 wide as an 80-column console | exit 0; stdout: the whole screen, the summary, the description and `Examples:` last | `test_help_has_the_summary_the_description_and_the_examples` `[P]` | ☑ |
| Help starts nothing | `--help` | `run` not called | `test_help_does_not_start_the_scorebug` | ☑ |
| No other options or arguments | `--style fox`, `-x`, two files, a file with `--league` | exit 2; stderr: Click's usage error, or `Error: --league cannot be used with FILE.`; `run` not called | `test_it_has_no_other_options_and_arguments` `[P]` | ☑ |
| The league that is named | nothing; a file; `--league PCFL` | `run` gets neither; the file; the name | `test_the_league_that_is_named_reaches_the_scorebug` `[P]` | ☑ |
| A league file that is not there; one that is empty | `run` not stubbed | exit 2; stderr: one `FAIL <file>: ...` line; stdout empty | `test_a_league_file_that_is_not_there_fails_first`, `test_a_file_that_is_no_league_file_fails` | ☑ |
| The run ends (Ctrl+C while it runs) | `run` returns | exit 0; stdout: `Stopped.\n`; stderr empty | `test_a_run_that_ends_says_stopped` | ☑ |
| The callbacks reach the console | `run` says a score for the log only, a warning, a failure, a warning with its error and a progress | stderr: each line but the score, `WARN` / `FAIL` labeled; stdout: `Stopped.\n`; `athc-scorebug.log` has each line with its level, the score too, and one traceback | `test_what_it_says_goes_through_the_console` | ☑ |
| A path an old console cannot show | the league file's line with `★` in its path; standard output and standard error opened as cp1252, the way Python opens them | exit 0; stderr: the line with `\u2605` in the star's place; stdout: `Stopped.\n`; the line as it is in `athc-scorebug.log` | `test_a_path_an_old_console_cannot_show_does_not_end_the_run` | ☑ |

## what ends the start
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| A second scorebug | `run` raises the already-running error | exit 2; stderr: `FAIL Failed to start: athc scorebug is already running.\n`; in the run log, no traceback | `test_a_second_scorebug_fails` | ☑ |
| The same, `run` not stubbed | the name is taken | exit 2; the same line; it claimed `scorebug`; no `App` made | `test_the_tool_itself_refuses_a_second_scorebug` | ☑ |
| Two problems in the settings file | `run` raises a `ConfigFileError` with two lines | exit 2; stderr: two `FAIL <scorebug.toml>: ...` lines | `test_every_problem_in_the_settings_file_is_a_fail_line` | ☑ |
| The same, `run` not stubbed | a `scorebug.toml` with `shortcuts = 5`; with a shortcut that is no text beside an unknown one; that is no TOML | exit 2; stderr: its `FAIL` lines, unknown names first; never a traceback | `test_the_tool_itself_refuses_a_wrong_settings_file` `[P]` | ☑ |
| Ctrl+C before it runs | `run` raises `KeyboardInterrupt` | exit 130; stderr ends `FAIL Interrupted.\n` | `test_ctrl_c_before_it_runs_is_interrupted` | ☑ |
| A bug | `run` raises `RuntimeError` | exit 2; stderr: `FAIL Unexpected error. See <athc-scorebug.log> for details.\n`; the traceback in that log | `test_a_bug_is_unexpected_with_its_traceback_in_the_log` | ☑ |
| A missing module | `cv2` or `tkinter` cannot be imported | exit 2; stderr: `FAIL Missing <module>. Reinstall athc.\n` | `test_a_missing_module_exits_2` `[P]` | ☑ |
| A module the scorebug only imports later | `comtypes` or `windows_capture` is not there | exit 2; the same line; `run` not called | `test_a_module_that_is_only_imported_later_is_missed_at_the_start` `[P]` | ☑ |
| All of `comtypes` is gone | nothing of `comtypes` can be imported | exit 2; stderr: `FAIL Missing comtypes. Reinstall athc.\n`; `run` not called | `test_a_package_that_is_gone_as_a_whole_is_missed_too` | ☑ |
| Looking for those imports none of them | neither of the two imported yet | exit 0; still none imported | `test_looking_for_the_later_modules_imports_none_of_them` | ☑ |

## Packaging check (real subprocess)
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Installed entry point | the `athc` script, `scorebug --help` | exit 0; the usage line, the summary and the example | `test_entry_point_subprocess` | ☑ |

---

# `athc convert-pdb`

In [test_convert_pdb.py](test_convert_pdb.py). Input: a real week's `.pdb` (`48W17.pdb`); the Tendencies count uses a three-season one (`2045-2047.pdb`). Most cases use a selected league with the PNFL labels and order (`league_toml()`, and `CONVERT_PDB_TOML` in athc.toml), whose `play_path` is an empty `tmp_path` folder, so the workbook builds with populated Tendencies and empty play sheets. **A real week's workbook**: `48W17.pdb` converted against its own play pool, which holds every play in it, the PNFL labels and order, both game plans (`-o`/`-d`) and the category worksheets on; the sheet names, headers, row counts and four full rows are worked out by hand from the record bytes, the play files and the game plans, and every sheet's cells (read back with openpyxl, floats rounded to 6 places) must equal the golden file, one row per line. Regenerate the golden with `python -m tests.integration.test_convert_pdb --snapshot-update`. Per-row behavior on constructed data is in `tests/unit/pdbtoexcel/test_workbook_creation.py`. Slot-column cases use `lg2_league` (a built `.lg2` and `.lge` with `offense.pln` and `defense.pln` as Denver's four game plans) or `pnfl_league` (the real 2049 league file, with the test set of plans). Exit 0 done (warnings keep 0) / 2 usage or error.

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Help screen | `athc convert-pdb --help`, 78 columns | stdout equals the agreed screen, Examples last | `test_help_screen` | ☑ |
| No arguments | none | exit 2; stderr ends `Error: Missing argument 'PDB_FILE'.` | `test_no_arguments_is_missing_pdb_file` | ☑ |
| PDB not a `.pdb` | `in.txt` | exit 2; stderr ends `Error: Invalid value for 'PDB_FILE': must have a .pdb extension.` | `test_pdb_must_be_a_pdb` | ☑ |
| `OUTPUT` not a workbook | `-`, a second `.pdb`, a `.csv` | exit 2; stderr ends `Error: Invalid value for 'OUTPUT': must have a .xlsx or .xlsm extension.` | `test_output_must_be_a_workbook` `[P]` | ☑ |
| A game plan option not `.pln` | `-o`, `-o2`, `-d`, `-d2` with `plan.txt` | exit 2; stderr ends `Error: Invalid value for '-o' / '--pln-off': must have a .pln extension.` (each option's own hint) | `test_plan_option_takes_a_pln_only` `[P]` | ☑ |
| A game plan option names no file | each option; the `.pln` missing / a folder | exit 2; stderr: `FAIL <path>: The system cannot find the file specified.` / `Access is denied.`; nothing written | `test_plan_option_must_name_a_file` `[P]` | ☑ |
| Game plan key under `-o` | `-o off1` | exit 2; the `.pln` extension error | `test_plan_option_takes_no_game_plan_key` | ☑ |
| Removed options rejected | `--play-path`, `--playpool-rules`, `--skip-calcs` | exit 2; stderr: Click's "No such option" | `test_removed_options_are_rejected` `[P]` | ☑ |
| Missing PDB file | tmp | exit 2; stderr: `FAIL <path>: The system cannot find the file specified.` | `test_missing_pdb_exit_2` | ☑ |
| Wildcard matching nothing | `*.pdb` in an empty folder | exit 2; stderr: `FAIL *.pdb: The system cannot find the file specified.` | `test_wildcard_that_matches_nothing_is_a_missing_file` | ☑ |
| PDB is a folder | `x.pdb\` | exit 2; stderr: `FAIL <path>: Access is denied.` | `test_folder_given_for_the_pdb_exit_2` | ☑ |
| Play path not a directory | league `play_path` is a file | exit 2; stderr: `FAIL <path>: The directory name is invalid. Run 'athc config set play_path FOLDER'.`; `play_dir`, called by the command, raises `ConfigFileError` | `test_play_path_not_a_directory_exit_2` / `test_play_path_not_a_directory_is_a_config_error` | ☑ |
| Play path missing | `play_path` names no folder | exit 2; stderr: `FAIL <path>: The system cannot find the path specified. Run 'athc config set play_path FOLDER'.` | `test_play_path_missing_exit_2` | ☑ |
| No `play_path` | league folder without it | exit 2; stderr: `FAIL <league.toml>: Play pool folder is not set. Run 'athc config set play_path FOLDER'.`; no workbook | `test_no_play_path_exit_2` | ☑ |
| No category order | no `category_order` in athc.toml or league.toml; the curated pool | exit 0; `OK <workbook>: 0 plays`; no play rows on the play sheets | `test_no_category_order_exports_nothing` | ☑ |
| League overrides the order | league.toml `[convert-pdb.category_order] run = ["RM", "RL"]` over athc.toml's | within each team RM rows before RL; RR and GLR left out | `test_league_override_changes_the_order` | ☑ |
| Output folder missing, one level | `reports\w1.xlsx`, no `reports\` | exit 0; folder created; file written | `test_missing_output_folder_created` | ☑ |
| Output folders missing, several levels | `reports\2049\w1.xlsx`, no `reports\` | exit 0; whole chain created; file written | `test_missing_output_folders_created_in_full` | ☑ |
| Output folder is a file | `reports` is a file | exit 2; stderr: `FAIL ...`; nothing written | `test_output_folder_is_a_file_exit_2` | ☑ |
| Workbook can't be written | a folder holds the default name | exit 2; last stderr line `FAIL <file>: Access is denied.`; no "Unexpected error" | `test_unwritable_workbook_is_a_fail_line_not_a_bug` | ☑ |
| Invalid PDB content | tmp | exit 2; stderr: `FAIL <file>: invalid data type ...` | `test_invalid_pdb_content_exit_2` | ☑ |
| Produces `.xlsx` + sheets + tendencies | `2045-2047.pdb` + dir | exit 0; 5 sheets; 23x16 tendency rows | `test_produces_xlsx_with_sheets` | ☑ |
| Produces `.xlsm` | data + dir | exit 0; file written | `test_produces_xlsm` | ☑ |
| Default output | `GameLogs\49W6.pdb` alone | exit 0; `GameLogs\49W6.xlsm` written; `Creating` and `OK` name it | `test_default_output_is_beside_the_pdb` | ☑ |
| Default output replaced | `49W6.xlsm` already there | exit 0; a workbook again | `test_default_output_replaces_an_existing_one` | ☑ |
| Bare PDB name | `49W6.pdb` in the current folder | exit 0; `49W6.xlsm` there; stdout: `OK   49W6.xlsm: 0 plays` | `test_bare_pdb_name_writes_into_the_current_folder` | ☑ |
| `OUTPUT` wins | `reports\week6.xlsx` | exit 0; that file; no `.xlsm` beside the PDB | `test_output_file_given_wins` | ☑ |
| `OUTPUT` an existing folder | `reports` there | exit 0; `reports\49W6.xlsm`; stdout names it | `test_output_folder_gets_the_default_name` | ☑ |
| `OUTPUT` ending in `\` | `reports\`, no `reports\` | exit 0; folder created; `49W6.xlsm` inside | `test_output_ending_in_a_backslash_is_a_new_folder` | ☑ |
| `OUTPUT` without an extension | `week6` | exit 0; `week6.xlsm` written | `test_output_without_an_extension_gets_xlsm` | ☑ |
| Percentages over the setting | `calculate_percentages` true / false × no flag, `--percentages`, `--no-percentages` | exit 0; "Fumble %" header when the flag, else the setting, says so | `test_percentages_override_the_setting` `[P]` | ☑ |
| Progress and the OK line | the week's league + `-o`/`-d` | exit 0; stderr: `Creating <file>` only, no warnings; stdout: `OK   <file>: 573 plays` | `test_progress_on_stderr_and_ok_line` | ☑ |
| Empty pool | league with no plays | exit 0; stderr: `WARN Play '...' is not in the play pool.` per play; stdout: `OK   <file>: 0 plays` | `test_empty_pool_warns_per_play_and_writes_no_play_rows` | ☑ |
| No league set | no athc.toml | exit 2; stderr: `FAIL League is not set ...`, one line; stdout empty | `test_cli_no_league_is_one_line_error` | ☑ |
| Config from the league folder | `league.toml` | `play_path` resolved; a missing `play_path` is a `ConfigFileError` naming `league.toml` | `test_config_play_path_from_league_folder` / `test_config_missing_play_path_is_an_error` | ☑ |
| Rollout margin from the league folder | `rollout_margin` not set / 0 | `Config.rollout_margin` 100 / 0 | `test_config_rollout_margin_from_league_folder` `[P]` | ☑ |
| Pool read with the league's rollout margin | `rollout_margin = 0` | exit 0; the pool read once, with 0 | `test_pool_is_read_with_the_leagues_rollout_margin` | ☑ |
| The installed `athc` script runs `convert-pdb` | data + dir | exit 0; stdout: `OK   <file>: 0 plays`; stderr: `Creating <file>`, then `WARN` lines | `test_entry_point_subprocess` | ☑ |
| A real week's workbook | `48W17.pdb` + its own pool + `-o`/`-d` + category sheets | 8 sheets in order; each header; 109/202/262 team rows and 80/165/221 Total Stats rows; four rows in full, worked out by hand | `test_week_workbook_sheets_rows_and_values` | ☑ |
| Workbook matches golden | the same | every cell equal to the golden file | `test_workbook_matches_golden` | ☑ |
| `-o` alone, team set | `team` set, plans in place, `-o try3.pln` | exit 0; no plan line; offense Slot 1 shown and filled, the other three hidden | `test_plan_option_fills_its_slot_alone` | ☑ |
| Plan option reads no league file | `team` set, no `path`, `-d` | exit 0 | `test_plan_option_reads_no_league_file` | ☑ |
| `-o2` / `-d2` alone | `-o2`, `-d2` | exit 0; Slot 2 shown and filled, Slot 1 hidden | `test_second_half_option_alone_shows_slot_2` | ☑ |
| Named plan on the wrong side | defense plan under `-o`/`-o2`, offense under `-d`/`-d2` | exit 2; stderr: `FAIL <path>: Not an offense game plan.` (`Not a defense game plan.`); nothing written | `test_plan_option_on_the_wrong_side_fails` `[P]` | ☑ |
| `--team` / `--path` with a plan option | each flag alone, then with `-o` | alone exit 0; with `-o` exit 2, `Error: --team cannot be used with -o, -o2, -d or -d2.` (`--path` the same) | `test_team_and_path_never_mix_with_a_plan_option` `[P]` | ☑ |
| Both flags with a plan option | `--path`, `--team`, `-d2` | exit 2; the `--team` line | `test_team_is_checked_before_path` | ☑ |
| Team plans at the league location | `team = 'Denver'`, four plans there | exit 0; four `<path>: Denver 1st-half offense, Slot 1` lines in `.lg2` order; every Slot column shown and filled | `test_team_plans_fill_every_slot` | ☑ |
| `OUTPUT` on a file, team plans in place | `notes.xlsx\`, `notes.xlsx` a file | exit 2; stderr only `FAIL <notes.xlsx>: The directory name is invalid.`, before any plan line | `test_output_on_a_file_fails_before_the_game_plans_are_read` | ☑ |
| Real league file | `pnfl_league`, `team = 'Denver'` | Denver's four lines from its 2049 folder | `test_team_plans_from_the_real_league` | ☑ |
| Shared plan | `--team "Las Vegas"` (one plan per side) | `<path>: Las Vegas offense, both halves, Slot 1` (defense too); Slot 2 hidden | `test_shared_plan_fills_slot_1_alone` | ☑ |
| Missing plan | `DEN-OGP2.pln` gone | exit 0; `WARN <path>: The system cannot find the file specified. Offense Slot 2 is hidden. Run 'athc config set ppp_path FOLDER' or pass --path.`; that column hidden | `test_missing_plan_warns_with_the_hint` | ☑ |
| Missing 1st-half plan | `DEN-OGP1.pln` gone | offense Slot 1 hidden; Slot 2 shown and filled | `test_missing_first_half_plan_keeps_slot_2` | ☑ |
| Shared plan missing | both offense halves name `SHARED.pln`, absent | one `WARN ... Offense Slot 1 is hidden.` with the hint; both offense columns hidden | `test_shared_plan_missing_is_one_warning` | ☑ |
| Team folder absent | no league location folder | one `WARN <folder>: The system cannot find the path specified.` with the hint; every Slot column hidden | `test_team_folder_absent_is_one_warning` | ☑ |
| Team folder empty | folder, no plans | one `WARN <folder>: No Denver game plans.` with the hint | `test_team_folder_with_none_of_the_plans_is_one_warning` | ☑ |
| Defaulted plan on the wrong side | defense plan as `DEN-OGP1.pln` | `WARN <path>: Not an offense game plan. Offense Slot 1 is hidden.`; column hidden | `test_plan_on_the_wrong_side_warns` | ☑ |
| Defaulted plan unreadable | 3 bytes as `DEN-DGP2.pln` | `WARN <path>: File too small to contain PLN header and offsets table. Defense Slot 2 is hidden.` | `test_unreadable_plan_warns` | ☑ |
| Defaulted plan locked | the reader raises `PermissionError` for `DEN-OGP2.pln` | exit 0; `WARN <path>: Access is denied. Offense Slot 2 is hidden.`; that column hidden | `test_locked_plan_warns` | ☑ |
| `--path` without case | lowercase names | the four lines with the on-disk names | `test_path_finds_the_plans_without_case` | ☑ |
| `--path` missing plan | three of four | `WARN ... Defense Slot 2 is hidden.`, no hint | `test_path_missing_plan_warns_without_the_hint` | ☑ |
| `--path` with 0 or 1 plans | none; `DEN-OGP1.pln` only | 0: one `WARN <folder>: No Denver game plans. The league file names DEN-OGP1.pln, DEN-DGP1.pln, DEN-OGP2.pln, DEN-DGP2.pln.`; 1: its line plus a `WARN` per missing plan, no hint | `test_path_with_none_of_the_plans` `[P]` | ☑ |
| `--path` subfolders | plans only in `wk5\sub` | the "No Denver game plans" line | `test_path_searches_no_subfolder` | ☑ |
| `--path` beats `ppp_path` | both set | lines from `--path` | `test_path_wins_over_ppp_path` | ☑ |
| `--path` not a folder | missing; a file | exit 2; `FAIL <folder>: The system cannot find the path specified.` / `The directory name is invalid.`; nothing written | `test_path_must_be_a_folder` `[P]` | ☑ |
| `ppp_path` without case | uppercase names | the four lines from `ppp_path` | `test_ppp_path_finds_the_plans_without_case` | ☑ |
| Relative `ppp_path` | `ppp_path = 'plans'` | found under the league folder | `test_ppp_path_relative_to_the_league_folder` | ☑ |
| `ppp_path` missing plan | three of four | `WARN ... Offense Slot 1 is hidden.`, no hint | `test_ppp_path_missing_plan_warns_without_the_hint` | ☑ |
| `ppp_path` for your team only | `team = 'Denver'`, `--team "Las Vegas"` | Las Vegas's league location | `test_ppp_path_is_for_your_team_only` | ☑ |
| Your team named by `--team` | `--team Broncos` | lines from `ppp_path` | `test_ppp_path_for_your_team_named_with_the_option` | ☑ |
| `ppp_path` not a folder | missing; a file | exit 2; `FAIL <ppp_path>: <phrase> Run 'athc config set ppp_path FOLDER'.` | `test_ppp_path_must_be_a_folder` `[P]` | ☑ |
| `--team` beats `team` | `team = 'Las Vegas'`, `--team Denver` | Denver's lines | `test_team_option_beats_team` | ☑ |
| `--team` without `team` | `DEN-OGP2.pln` gone | its `WARN` has no hint (not your team) | `test_team_option_without_team` | ☑ |
| `team` matches no team | `team = 'Denvr'` | exit 2; `FAIL <league.toml>: Invalid 'team=Denvr' in section 'league'.` | `test_team_matches_no_team` | ☑ |
| `--team` matches two teams | two New York teams | exit 2; usage error naming both; no `WARN` | `test_team_option_matches_two_teams` | ☑ |
| No team, nothing asked | no `team`, no flag | exit 0; no plan line; Slot columns hidden | `test_no_team_and_nothing_asked_for_is_silent` | ☑ |
| `--path` with no team | no `team` | exit 2; `FAIL <league.toml>: Team is not set. Run 'athc config set team NAME' or pass --team.` | `test_path_without_a_team_fails` | ☑ |
| Team in play, no `path` | `team` set; `--team`; no team with `--path` | exit 2; `FAIL <league.toml>: League files folder is not set. Run 'athc config set path FOLDER' or pass a game plan with -o, -o2, -d or -d2.`; with no team, the team line comes first | `test_team_in_play_needs_path` `[P]` | ☑ |
| `.lge` missing | `.lge` deleted | exit 2; `FAIL <lge>: The system cannot find the file specified.` | `test_league_lge_missing` | ☑ |
| League files disagree | `.lg2` 2 teams, `.lge` 1 | exit 2; `FAIL <lg2>: Lists 2 teams, but test_league.lge has 1.` | `test_league_team_counts_differ` | ☑ |

---

# `athc generate-schedule`

In [test_generate_schedule.py](test_generate_schedule.py). Slow (a full solve per league) → `pytest --runslow`; not run by default. One test parametrized over two test leagues — `divisions` (the real 2048 PNFL season: `data/PNFL-2047-after-super-bowl.lge` and `data/PNFL-2048-after-week1.lge`) and `conferences` (2029: `data/conferences-previous.lge` and `data/conferences-upcoming.lge`, built by `league_files.py` from the test league's tables). For each it copies the two league files to `previous/<league>.lge` and `upcoming/<league>.lge`, with the previous season's `.dat` beside its file (the 2047 final's own; for `conferences` one built with no records), installs the league in the config dir as `leagues/<league>/` — a `league.toml` whose `path` is the `upcoming/` folder (so the upcoming file is the default `--upcoming`) and the frozen `data/<league>.scheduler.toml` as `scheduler.toml` — then runs the scheduler end-to-end via the CLI (`athc generate-schedule --league <league> --previous previous/<league>.lge`) at a fixed seed (no `--phase2-time-limit`; the rules file drives the solve). **Golden regression**: validates the produced schedule against every rule that applies to that league (`schedule_validation.py`, the one validator) using the case's hand-written facts (amounts copied from the frozen rules file, games per team, same-place pairs, rival hosts, division finishes; never athc's own league or rules code), cross-checks that the `.html` schedule encodes the same games as the `.txt`, checks every row of the written report against ranks, orderings and SOS worked out from the schedule and the case's hand-written standings (`validate_report_html`), then asserts the three output files byte-match the league's goldens in `expected/` (`schedule_<season>.*`; report run-info fields normalized). Depends on the fixed `solver_workers` reproducibility contract. Regenerate the built conference files and both golden sets with `python -m tests.integration.test_generate_schedule --snapshot-update`. Two fast tests guard the built files: they give the conference test league's hand-written conferences, team order, overall and conference orders and no divisions, and the committed bytes match the builder.

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Schedule follows every rule + matches golden, per league | the two `.lge` files; `--league`, `--season --previous --seed` | exit 0; all rules pass against the case's hand-written facts; the written report's rows match the schedule; 3 files byte-equal to that league's `expected/` goldens | `test_generate_schedule_matches_golden[divisions]` / `[conferences]` | ☑ |
| Built conference files | `league_files.py` | give the conference test league's hand-written conferences, team order, overall and conference orders, no divisions; committed bytes match | `test_conference_league_files_reproduce_the_test_league`, `test_committed_conference_league_files_match_the_builder` | ☑ |

---

# `athc.config` — league resolution (shared)

In [test_config.py](test_config.py). Direct tests of `load_league_config()` / `load_league()`, the shared resolver every `--league` tool calls. Reads an isolated `athc.toml` and `leagues/<NAME>/league.toml` (the `config_dir` / `make_league` fixtures) → integration tier, not unit. A league is a folder under `leagues/`; `[athc] league` names the default. `gameplan` / `profile` also exercise resolution through their CLIs.

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Explicit `--league` arg | `leagues/<NAME>/league.toml` | `[league]` dict | `test_resolves_explicit_league_arg` | ☑ |
| From `[athc] league` | key + folder | `[league]` dict | `test_resolves_from_configured_league` | ☑ |
| `LeagueConfig` name / dir / values | folder | as on disk; missing `league.toml` → `{}` | `test_league_config_names_folder` / `test_missing_league_toml_gives_empty_values` | ☑ |
| Relative paths in `league.toml` | `play_path = 'plays'` | resolved against the league folder | `test_path_resolves_relative_against_league_dir` | ☑ |
| Fixed rules file / rule list | `gameplan.toml`, `gameplan_rules` array | fixed file when present, else `()`; array replaces it in order | `test_rules_file_only_when_present` / `test_rule_files_*` | ☑ |
| None resolvable → lists folders | two folders | `LeagueError`; names `athc config set league`; "Available: <both names, sorted>" | `test_no_league_resolvable_lists_available` / `test_no_league_and_no_folders` | ☑ |
| Unknown league name | ask missing | `LeagueError` "not found"; lists folders | `test_unknown_league_errors` | ☑ |
| Blank `league = ""` | key empty | "League is not set" | `test_empty_league_key_is_no_league` | ☑ |
| Path segments in a name (`.`, `..`, `a\b`) | bad names | `LeagueError` "League '<name>' not found." + the available list; no folder named | `test_league_dir_rejects_path_segments` `[P]` | ☑ |
| Blank name (`""`, `"   "`) | blank | `LeagueError` "League '<name>' not found." + the available list; never the `leagues/` folder itself | `test_league_dir_rejects_blank_names` `[P]` | ☑ |
| `resolve_league()` returns the name | arg / key; none; unknown | name; `LeagueError` | `test_resolve_league_returns_the_explicit_name` / `test_resolve_league_falls_back_to_configured` / `test_resolve_league_errors_*` | ☑ |
| Blank `--league` arg | `"   "` + `[athc] league` | configured league used | `test_resolve_league_blank_arg_is_no_arg` | ☑ |
| Malformed `athc.toml` / `league.toml` | bad TOML | `ConfigFileError` names the file | `test_malformed_athc_toml_errors` / `test_malformed_league_toml_errors` | ☑ |
| `athc.toml` that is not UTF-8 | saved as ANSI with an accent | `<athc.toml>: Invalid TOML: Not UTF-8.`, not a crash | `test_an_athc_toml_that_is_not_utf8_names_the_file` | ☑ |
| `athc.toml` that cannot be opened | a folder named `athc.toml` | `<athc.toml>: Access is denied.`, never read as empty | `test_an_athc_toml_that_cannot_be_opened_fails_in_windows_words` | ☑ |
| `athc.toml` unknown names | `leauge`, `[autocontinu]`, `hot_cornr` | a line each, in file order: `Unknown key 'leauge' in section 'athc'.`, `Unknown section 'autocontinu'.`, ... | `test_athc_toml_names_every_unknown_name_in_file_order` | ☑ |
| `athc.toml` nested section | `foo = 1`, `[convert-pdb.category_order] rnu`, `[convert-pdb.filters]` | `Unknown key 'foo'.`, `Unknown key 'rnu' in section 'convert-pdb.category_order'.`, `Unknown section 'convert-pdb.filters'.` | `test_athc_toml_names_a_nested_section_by_its_dotted_name` | ☑ |
| `athc.toml` case | `Hot_Corner`, `[AutoContinue]` | both unknown: names are matched with case | `test_athc_toml_names_are_matched_with_case` | ☑ |
| Known name of the wrong kind | `autocontinue = 1`, `[athc.league]`, `category_order = 1` | loaded as written; left to the command that reads it | `test_athc_toml_known_name_of_the_wrong_kind_is_left_to_its_reader` | ☑ |
| Unchecked read | `load_config(check=False)` with `[autocontinu]` | read, no error | `test_athc_toml_unchecked_read_skips_the_check` | ☑ |
| UTF-8 BOM in `athc.toml` | BOM-prefixed file (Notepad) | skipped; the league read | `test_an_athc_toml_with_a_bom_loads` | ☑ |
| `[athc] league` not a string | `league = 1` | `<athc.toml>: Invalid 'league=1' in section 'athc'.`, not a crash | `test_league_must_be_a_string` | ☑ |
| `[athc]` written as a value | `athc = 1` | `<athc.toml>: Invalid 'athc=1'.` | `test_a_section_written_as_a_value_is_an_error` | ☑ |
| League resolution: unknown names, then a bad league | `league = 1`, `leauge` | `Unknown key 'leauge' in section 'athc'.`, then `Invalid 'league=1' in section 'athc'.` | `test_league_resolution_names_unknown_names_then_a_bad_league` | ☑ |
| A named league reads no `athc.toml` | `[autocontinu]`; `--league` given | the league; no error | `test_a_named_league_reads_no_athc_toml` | ☑ |
| Unchecked resolution | `[autocontinu]`; `check=False` | the league | `test_unchecked_resolution_skips_the_unknown_names` | ☑ |
| UTF-8 BOM in `league.toml` | BOM-prefixed file | skipped; values read | `test_bom_in_league_toml_is_skipped` | ☑ |
| `league.toml` that is not UTF-8 | saved as ANSI with an accent | `<league.toml>: Invalid TOML: Not UTF-8.`, not a crash | `test_a_league_toml_that_is_not_utf8_names_the_file` | ☑ |
| `%` in `league.toml` | `'%LOCALAPPDATA%\plays'` | loads literally (no interpolation) | `test_percent_in_league_toml_is_literal` / `test_no_interpolation_in_league_toml` | ☑ |
| `[league]` strings vs arrays | string + array | `values` / `lists` | `test_league_list_is_kept_apart_from_values` | ☑ |
| `[league]` / `[playpool]` wrong value type | int, array with int, inline table | `Invalid 'play_path=1' in section 'playpool'.` / `Invalid '<key>' in section '<section>'.`, naming the file | `test_league_value_wrong_type_errors` `[P]` | ☑ |
| `[league]` not a table | `league = 1` | `Invalid 'league=1'.` | `test_league_section_not_a_table_errors` | ☑ |
| `play_path` under `[league]` | `[league] play_path` | `Unknown key 'play_path' in section 'league'.` | `test_play_path_under_league_is_an_unknown_key` | ☑ |
| `play_path` from `[playpool]` | `[playpool] play_path` | `path("play_path")` gives it | `test_play_path_reads_from_playpool` | ☑ |
| `[playpool]` problems in file order | unknown key, bad `play_path`, then `[league] team = 1` | names first, then values, each in file order | `test_playpool_problems_in_file_order` | ☑ |
| `[playpool]` not a table | `playpool = 5` | `Invalid 'playpool=5'.` | `test_playpool_section_not_a_table_errors` | ☑ |
| `rollout_margin` | not set / no `[playpool]` / 0 / 1 / 250 / 2000 | 100 / 100 / 0 / 1 / 250 / 2000 | `test_rollout_margin` `[P]` | ☑ |
| `rollout_margin`, no `league.toml` | league folder only | 100 | `test_rollout_margin_without_league_toml_is_the_default` | ☑ |
| `rollout_margin` not a whole number from 0 to 2000 | -1, 2001, `true`, 100.5, `'100'`, `[100]` | `Invalid 'rollout_margin=<value>' in section 'playpool'.` (`'rollout_margin'` for the array), naming the file | `test_rollout_margin_not_a_whole_number_0_to_2000_errors` `[P]` | ☑ |
| `rollout_margin` problems in file order | bad `rollout_margin` before / after a bad `play_path`, an unknown key, then `[league] team = 1` | names first, then values, each in file order | `test_rollout_margin_problems_in_file_order` `[P]` | ☑ |
| Known key in the wrong shape | `play_path = ['x']`; `gameplan_rules = 'x'` | `path()` / `rule_files()` raise `Invalid 'play_path' in section 'playpool'.` / `Invalid 'gameplan_rules=x' in section 'league'.`, naming the file; the file itself still loads | `test_path_rejects_an_array_value` / `test_rule_files_rejects_a_string_value` | ☑ |
| Unknown names, then bad values | `taem`, `[categorys]`, a misspelled category, `team = 1` | a line each: names first, then values, each in file order | `test_league_toml_names_every_problem_in_file_order` | ☑ |
| `[convert-pdb]` sections in `league.toml` | `bogus`, `rnu` under `[convert-pdb.category_order]`, `[autocontinue]` | `Unknown key 'bogus' in section 'convert-pdb'.`, `Unknown key 'rnu' in section 'convert-pdb.category_order'.`, `Unknown section 'autocontinue'.`: a league overrides only convert-pdb | `test_league_toml_knows_the_convert_pdb_sections` | ☑ |
| Dotted keys | `league.taem = 'x'` | the same line as a `[league]` header | `test_dotted_keys_read_like_section_headers` | ☑ |
| Unknown top-level key | `foo = 1` | `Unknown key 'foo'.` | `test_league_toml_unknown_top_level_key` | ☑ |
| `string()` | a value, spaces around it, blank, absent | the value without its spaces; `None` for blank and absent | `test_string_value` `[P]` | ☑ |
| `string()` of an array | `team = ['x']` | `ConfigFileError` `Invalid 'team' in section 'league'.` naming the file | `test_string_rejects_an_array_value` | ☑ |
| `[categories]` load | PNFL tables | `cfg.categories` equals the PNFL tables written by hand as categories | `test_categories_load` | ☑ |
| `[categories]` absent / one side | none; defense only | `CategoryLabels()`; offense empty | `test_categories_absent_is_no_labels` / `test_one_side_only_loads` | ☑ |
| `[categories]` errors | unknown key or section, empty / non-string label, duplicate, game-name label, non-table | `Unknown key 'Run Rite' in section 'categories.offense'.`, `Invalid 'Run Right=' in section 'categories.offense'.` and the like, naming the file | `test_categories_errors_name_the_file` `[P]` | ☑ |
| `play_dir()` of a folder | folder | the folder | `test_play_dir_is_the_folder` | ☑ |
| `play_dir()` missing / a file | no such folder; a file | `ConfigFileError` `<path>: <Windows' phrase> Run 'athc config set play_path FOLDER'.` | `test_play_dir_missing` / `test_play_dir_is_a_file` | ☑ |

## Layered settings (shared)

In [test_layered_settings.py](test_layered_settings.py). `layered_settings(section, league)` on a throwaway `[tool]` table: `athc.toml`'s table with the league's `league.toml` table laid over it key by key, and the file each key came from (`source`). convert-pdb's own keys are in [tests/unit/pdbtoexcel](../unit/pdbtoexcel/README.md).

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Base alone | `athc.toml` only | its values; `source` is `athc.toml` | `test_base_alone` | ☑ |
| League alone | `league.toml` only | its values; `source` is `league.toml` | `test_league_alone` | ☑ |
| Neither file / neither has the table | none; other tables only | `{}`, no sources | `test_no_file_anywhere_is_empty` / `test_neither_file_has_the_table` | ☑ |
| League key replaces base key | `a` in both | the league's | `test_league_key_replaces_base_key` | ☑ |
| Base key kept | `a` base, `b` league | both, each from its file | `test_base_key_kept_when_league_leaves_it_out` | ☑ |
| Nested table key by key | `[tool.t]` `x`, `y` base; `x` league | `x` the league's, `y` the base's, each from its file | `test_nested_table_merges_key_by_key` | ☑ |
| Every depth | `[tool.t.u]` | merged at the third level | `test_tables_merge_at_every_depth` | ☑ |
| Inline table | `t = { x = 3 }` over `[tool.t]` | merged like a table | `test_inline_table_merges_like_a_table` | ☑ |
| Array replaces whole | `[1, 2]` base, `[3]` / `[]` league | `[3]` / `[]` | `test_array_replaces_whole` / `test_empty_array_replaces_too` | ☑ |
| Scalar replaces table / table replaces scalar | `t = 5` over `[tool.t]`, and back | the league's; the replaced table's keys have no source | `test_scalar_replaces_table` / `test_table_replaces_scalar` | ☑ |
| Empty league table | `[tool]`, `[tool.t]` empty | the base unchanged | `test_empty_league_table_changes_nothing` | ☑ |
| Unset key | `source("b")` | `KeyError` | `test_source_of_an_unset_key_is_key_error` | ☑ |
| TOML types | bool, int, float, string, array | the same types back | `test_values_are_the_toml_types` | ☑ |
| Inputs untouched | read twice | the same values; the league's table as read | `test_the_files_are_left_as_read` | ☑ |
| Table written as a value | `tool = 1` in `league.toml` / `athc.toml` | a problem, `<that file>: Invalid 'tool=1'.`; that file's table read as absent | `test_league_table_written_as_a_value_is_a_problem` / `test_base_table_written_as_a_value_is_a_problem` | ☑ |
| `athc.toml` unknown names | `leauge`, `[autocontinu]`, `tool = 1` | problems in file order: the unknown names, then `Invalid 'tool=1'.` | `test_athc_toml_unknown_names_are_problems` | ☑ |
| No problems | both files fine | `problems == ()` | `test_no_problems` | ☑ |
| Broken `athc.toml` | `[tool` | `ConfigFileError` naming the file | `test_a_broken_athc_toml_is_an_error` | ☑ |
| `invalid()` names the file that set the key | `a = 2` in `league.toml`; `x = ['p']`, `y = 'q'` in `athc.toml` `[tool.t]` | `<league.toml>: Invalid 'a=2' in section 'tool'.`; `<athc.toml>: Invalid 'x' in section 'tool.t'.` / `Invalid 'y=q' in section 'tool.t'.` | `test_invalid_names_the_league_file_for_a_league_key` / `test_invalid_names_the_base_file_and_the_dotted_section` | ☑ |
| `invalid()` of an unset key | `invalid("b")` | `KeyError` | `test_invalid_of_an_unset_key_is_key_error` | ☑ |
| `LeagueConfig.tables` | a file with two tables; no file | the whole file; `{}` without a file | `test_league_tables_hold_the_whole_file` / `test_league_tables_empty_without_a_file` | ☑ |

## `--league` (per command)

In [test_cli_root.py](test_cli_root.py). `--league` is an option on each league-aware command (the shared `league_option`), not on the root group.

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Root `--help` lists the commands | `athc --help` | exit 0; every command in pyproject.toml's `athc.commands`, in name order, but the hidden `generate-schedule` | `test_root_help_lists_every_command_but_generate_schedule` | ☑ |
| Root `--help` has no `--league` | `athc --help` | exit 0; stdout: `--league` absent | `test_root_help_has_no_league` | ☑ |
| Root rejects `--league` | `athc --league <NAME> profile check` | exit 2; stderr: Click's "No such option" | `test_root_rejects_league` | ☑ |
| Every league-aware command takes `--league` | `--help` per command | stdout: `--league NAME  League to use (default: the one set with 'athc config set league').` | `test_league_commands_take_league` `[P]` | ☑ |
| `-h` on every command and group | `-h` per command | exit 0; stdout: "Usage:" | `test_short_help_option_on_every_command` `[P]` | ☑ |
| Usage line is Click's own | `-h` on the root, a group and several commands | exact usage line: `[OPTIONS]`, then the arguments; a group ends in `COMMAND [ARGS]...` | `test_usage_is_clicks_own` `[P]` | ☑ |
| Help uses uppercase names | `--help` on `convert-pdb`, `gameplan check`, `gameplan create`, `find-play`, `replace-play`, `list-normals`, `set-normals`, `set-specials`, `generate-schedule`, `playpool check`, `profile check`, `profile copy`, `profile diff`, `check-ppp` | stdout: UPPERCASE placeholders (generate-schedule: `--season YEAR`, `--previous FILE`, `--upcoming FILE`, `--seed NUMBER`, `--phase2-time-limit LIMIT`); not the old names (generate-schedule: `INTEGER`, `--season year`) | `test_help_uses_uppercase_names` `[P]` | ☑ |
| One positional past the last | `convert-pdb`, `gameplan create`, `list-normals`, `list-specials`, `set-normals`, `set-specials`, `profile diff`, `config set`, `config get`, `config path`, `playpool check`, `generate-schedule` (with `--season 2048`), `standings`, `fpi`, each with all its positionals + `x` | exit 2; stderr ends `Error: Got unexpected extra argument (x).` (the last positional accepted: each command's own tests) | `test_one_positional_past_the_last_is_rejected` `[P]` | ☑ |
| `-r` reads the same | `--help` on every command with `-r` | stdout: `-r, --recursive  Include subfolders.` | `test_recursive_option_reads_the_same` `[P]` | ☑ |
| Each command passes `--league` on | `--league NOPE` per command | exit 2; stderr: `FAIL League 'NOPE' not found ...` | `test_league_flag_reaches_the_command` `[P]` | ☑ |
| `--league` after the command reaches `profile check` | two leagues | exit 1 (the other league's rules used) | `test_league_flag_picks_profile_rules` | ☑ |
| `ATHC_LEAGUE` is ignored | env set, no `[athc] league` | exit 2; stderr: `FAIL League is not set ...` | `test_root_ignores_athc_league_env` | ☑ |

## Help style (every command)

In [test_cli_help.py](test_cli_help.py). The ranges are checked on constructed text at their limits; the description and examples checks also run on every leaf command, and the summary check on every command and group.

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Summary limit | 55 / 56 characters | fits / does not | `test_summary_limit` `[P]` | ☑ |
| Description range | 0, 1, 4, 5 lines | fails, fits, fits, fails | `test_description_range` `[P]` | ☑ |
| Description lines are wrapped lines | one long paragraph | 2 lines at 80 columns | `test_description_counts_wrapped_lines` | ☑ |
| Examples range | 0, 1, 6, 7 examples | fails, fits, fits, fails | `test_examples_range` `[P]` | ☑ |
| No epilog | `None` | 0 examples | `test_no_epilog_has_no_examples` | ☑ |
| Examples close the help | `--help` on `check-ppp` and the gameplan subcommands but `check` | stdout ends with `Examples:` and its lines; count in range | `test_examples_close_the_help` `[P]` | ☑ |
| Every summary fits the command list | each command and group | 55 characters or fewer | `test_summary_fits_the_command_list` `[P]` | ☑ |
| Every description and example count in range | each leaf command | 1 to 4 description lines; 1 to 6 examples | `test_description_fits_the_range` / `test_examples_fit_the_range` `[P]` | ☑ |
| Argument help lines | `--help` | each argument's help in "Positional arguments", under its bare name (`GAME_PLAN`, `FOLDER`); check-ppp's two rows `FOLDER` and `FILE` | `test_argument_help_line` `[P]` | ☑ |
| Whole help screens | `--help` on `autocontinue`, `check-ppp`, `injuries`, `standings`, `fpi`, `gameplan` and each of its subcommands, 80-column console | stdout equals the screen exactly | `test_help_screen` `[P]` | ☑ |
| Windows words | `--help` on each command and group | no "directory", "glob", "config dir", "CTRL-C", "file manager" | `test_help_uses_windows_words` `[P]` | ☑ |
| Defaults one way | `--help` on each command and group | no `[default:` or "by default" | `test_help_writes_defaults_one_way` `[P]` | ☑ |
| Commands quoted | `--help` on each command and group, usage line and examples left out | no `athc <command>` outside single quotes | `test_help_quotes_commands` `[P]` | ☑ |
| Settings quoted | `--help` on each command and group, usage line and examples left out | no bare setting with an underscore (`play_path`) | `test_help_quotes_settings` `[P]` | ☑ |

## `athc config set`

In [test_config_set.py](test_config_set.py). `set_config_value` rewrites `athc.toml` and `set_league_value` the league's `league.toml`, both through tomlkit; the CLI matches the key without case and checks the league folder.

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Update keeps comments | commented `athc.toml` | value changed; every comment kept | `test_set_updates_value_and_keeps_comments` | ☑ |
| Missing key / table / file | partial or no `athc.toml` | created in place; a missing `[athc]` leads the file | `test_set_adds_missing_key` / `test_set_adds_missing_section` / `test_set_creates_missing_file` | ☑ |
| Empty file | `athc.toml` with nothing in it | `[athc]` and the key, nothing else | `test_set_fills_an_empty_file` | ☑ |
| Key above the first table, no `[athc]` | `league = "PCFL"` above `[autocontinue]`; a top-level inline table | the file kept as written, `[athc]` added at the end | `test_set_leaves_top_level_keys_where_they_are` `[P]` | ☑ |
| Inline `athc` table | `athc = { league = "x" }` | the value changed in it | `test_set_keeps_an_inline_athc_table` | ☑ |
| `athc` not a table | `athc = 1` | `ConfigFileError` `<athc.toml>: Invalid 'athc=1'.`; file left as written | `test_set_refuses_an_athc_value_that_is_not_a_table` | ☑ |
| `set league` with a bad name in `athc.toml` | `[autocontinu]` | the league written; the bad name left as is | `test_set_league_skips_the_name_check` | ☑ |
| CLI sets league | folder exists | exit 0; stdout: `OK   <athc.toml>: league = <NAME>` | `test_cli_sets_league` | ☑ |
| CLI unknown league | no folder | usage error on stderr, exit 2; "not found"; file untouched | `test_cli_rejects_unknown_league` | ☑ |
| CLI blank league | `""` | exit 2; stderr ends `Error: Invalid value for 'VALUE': league '' not found. Available: <NAME>.`; file untouched | `test_cli_rejects_blank_league` | ☑ |
| CLI malformed `athc.toml` | `[athc` broken | exit 2; stderr: `FAIL <athc.toml>: Invalid TOML: ...`, no traceback; stdout empty; file left as written | `test_cli_malformed_toml_is_clean_error` | ☑ |
| CLI unknown key | `colour` | exit 2; stderr: `Error: Invalid value for 'KEY': 'colour' is not one of 'league', 'path', 'play_path', 'team', 'ppp_path'.`; file untouched | `test_cli_rejects_unknown_key` | ☑ |
| CLI key in any case | `League <NAME>` | exit 0; `league = <NAME>` written once; stdout: `OK   <athc.toml>: league = <NAME>` | `test_cli_sets_league_in_its_canonical_spelling` | ☑ |
| CLI league without VALUE | `league` | exit 2; stderr: `Error: Missing argument 'VALUE'.`; file untouched | `test_cli_league_needs_a_value` | ☑ |
| CLI no KEY | nothing | exit 2; stderr: `Error: Missing argument 'KEY'.` | `test_cli_needs_a_key` | ☑ |
| CLI a word too many | `league <NAME> x` | exit 2; stderr: `Error: Got unexpected extra argument (x).`; file untouched | `test_cli_a_word_too_many` | ☑ |
| CLI `set league` with `--league` | `league <A> --league <B>` | exit 2; stderr: `Error: --league cannot be used with set league.`; `athc.toml` untouched | `test_cli_set_league_refuses_a_named_league` | ☑ |
| CLI sets a `league.toml` key | `path`, `play_path`, `team`, `ppp_path` + value | exit 0; stdout: `OK   <league.toml>: <key> = <value>`; written under `[league]`, `play_path` under `[playpool]`; every other line kept | `test_cli_sets_a_league_key` `[P]` | ☑ |
| CLI new `play_path` | `[playpool]` with only its header, or with a commented example | the line after the header or the example; never in `[league]` or under the next table's comment | `test_cli_adds_play_path_to_playpool` `[P]` | ☑ |
| CLI `play_path`, no `[playpool]` | `[league]` only | exit 2; stderr: `FAIL <league.toml>: The system cannot find the file specified.`; nothing changed | `test_cli_play_path_with_no_playpool_section` | ☑ |
| CLI new key after its example | each installed `config/release/leagues/<NAME>/league.toml`; `team Miami`, then `ppp_path E:\Coach\Miami` | each line right after its `# <key> = ...` example; every old line kept, in order | `test_cli_adds_a_key_after_its_example` `[P]` | ☑ |
| CLI new key, no example | `[league]` with a key, or with comments only, then a comment and the next table | the line after the last key line, or after the header; never under the next table's comment | `test_cli_adds_a_key_with_no_example` `[P]` | ☑ |
| CLI new key, no `[league]` header line | `league = { path = ... }` | written as tomlkit adds it | `test_cli_adds_a_key_to_an_inline_league_table` | ☑ |
| CLI `league.toml` key in any case | `Play_Path` | `play_path` written | `test_cli_writes_the_canonical_key` | ☑ |
| CLI folder as supplied | relative `ppp_path`; `path` that does not exist | exit 0; written as given | `test_cli_writes_a_folder_as_supplied` `[P]` | ☑ |
| CLI `--league NAME` | two leagues | that league's `league.toml` written; the other unchanged | `test_cli_league_key_in_the_named_league` | ☑ |
| CLI league key, no league set | no athc.toml | exit 2; stderr: `FAIL League is not set ...`; file unchanged | `test_cli_league_key_with_no_league_set` | ☑ |
| CLI league key, `--league NOPE` | no such folder | exit 2; stderr: `FAIL League 'NOPE' not found ...` | `test_cli_league_key_with_an_unknown_league` | ☑ |
| CLI `league.toml` missing / no `[league]` | folder only; other tables only | exit 2; stderr: `FAIL <league.toml>: The system cannot find the file specified.`; nothing created or changed | `test_cli_league_key_with_no_league_toml` / `test_cli_league_key_with_no_league_section` | ☑ |
| CLI malformed `league.toml` | `[league` broken | exit 2; stderr: `FAIL <league.toml>: Invalid TOML: ...`; file unchanged | `test_cli_league_key_with_a_malformed_league_toml` | ☑ |
| CLI `league.toml` not UTF-8 | saved as ANSI with an accent | exit 2; stderr: `FAIL <league.toml>: Invalid TOML: Not UTF-8.`; file unchanged | `test_cli_league_key_with_a_league_toml_that_is_not_utf8` | ☑ |
| Help screen | `config set --help` | stdout: the agreed screen, 78 wide; KEY lists the five keys; `--league NAME` | `test_help_screen` | ☑ |

## shipped `config/release/`

`ATHC_CONFIG_DIR` is pointed at `config/release/` itself (the `release_config_dir` fixture), so `athc.toml` and every `leagues/<NAME>/` are read exactly as installed. Every league folder runs the same tests: each loader must load, and every rule file it resolves must exist.

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| At least one league ships | config/release/ | league folders found | `test_release_ships_leagues` | ☑ |
| `[athc] league` names a shipped league | config/release/ | loads | `test_release_selected_league_loads` | ☑ |
| Every league | config/release/ | play_path and path set; category labels present | `test_release_league_loads` `[P]` | ☑ |
| `[autocontinue]` | config/release/ | loads | `test_release_autocontinue_section_loads` | ☑ |
| gameplan, every league | config/release/ | loads; rule files exist | `test_release_gameplan_config_loads` `[P]` | ☑ |
| profile, every league | config/release/ | loads; rule files exist | `test_release_profile_config_loads` `[P]` | ☑ |
| profile rules, every league | config/release/ | load with the league's category labels | `test_release_profile_rules_load_with_the_league_labels` `[P]` | ☑ |
| convert-pdb, every league | config/release/ | loads; the order (4/9/10) and deleted plays from `athc.toml` | `test_release_convert_pdb_config_loads` `[P]` | ☑ |
| `[convert-pdb]` options | config/release/ | spelled out in `athc.toml`; sacks counted as attempts | `test_release_convert_pdb_defaults` | ☑ |
| scheduler, every league | config/release/ | the rules path is the league folder's `scheduler.toml`; it loads | `test_release_scheduler_files_load` `[P]` | ☑ |

---

# `athc config`

In [test_config.py](test_config.py) (alongside the resolver tests above). Thin commands over the settings files, `athc.toml` and a league's files; app / Explorer launches are mocked.

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| `path` prints the file path | config_dir | stdout: the full `athc.toml` path | `test_path_prints_config_file` | ☑ |
| `reveal` selects the file | existing `athc.toml` | `launch(<athc.toml>, locate=True)` | `test_reveal_selects_existing_file` | ☑ |
| `reveal` opens the folder if absent | config_dir | `launch(<dir>)` | `test_reveal_opens_folder_when_absent` | ☑ |
| `reveal` / `edit`, first run | no settings folder yet | the folder made; `launch(<folder>)` / an empty `athc.toml` made and opened | `test_reveal_creates_a_missing_settings_folder` / `test_edit_creates_a_missing_settings_folder` | ☑ |
| `edit` opens the default app | config_dir | file created; `os.startfile(<athc.toml>)` | `test_edit_opens_associated_app` | ☑ |
| `edit` ignores `$VISUAL`/`$EDITOR` | both set | `os.startfile(<athc.toml>)`; no `edit` | `test_edit_ignores_editor_env` | ☑ |
| `edit` keeps existing file | existing `athc.toml` | content unchanged | `test_edit_preserves_existing_file` | ☑ |
| `path`, `edit`, `reveal` with a bad `athc.toml` | `[autocontinu]` in `athc.toml` | exit 0, no line: `athc.toml`'s names are not checked | `test_path_edit_and_reveal_skip_the_athc_toml_check` `[P]` | ☑ |
| `edit`, no app for the file | `os.startfile` raises winerror 1155 | exit 2; stderr: `FAIL <athc.toml>: No application is associated with the specified file for this operation.` | `test_edit_reports_a_file_windows_cannot_open` | ☑ |
| `edit` a league keyword, file missing | `league` / `gameplan` / `profile` / `scheduler`, league folder only | exit 2; stderr: `FAIL <file>: The system cannot find the file specified.`; nothing created or opened | `test_edit_missing_league_file_fails` `[P]` | ☑ |
| `edit athc`, first run | no settings folder yet | an empty `athc.toml` made and opened | `test_edit_athc_keyword_creates_athc_toml` | ☑ |
| `edit league` | file present | exit 0; `os.startfile(<league.toml>)`; content kept | `test_edit_league_toml_opens_it` | ☑ |
| `reveal` a league keyword | `league`, file present / each league keyword, file missing | `launch(<league.toml>, locate=True)` / `launch(<league folder>)` | `test_reveal_league_toml_selects_it` / `test_reveal_missing_league_file_opens_the_league_folder` `[P]` | ☑ |
| `athc`, any case, or no KEYWORD | `athc` / `ATHC` / none | stdout: the `athc.toml` path | `test_athc_keyword_is_athc_toml` `[P]` | ☑ |
| A league keyword, any case | `league` / `gameplan` / `profile` / `scheduler` / `Gameplan`, league set | stdout: that file's path in the league in use | `test_league_keyword_is_the_league_in_use` `[P]` | ☑ |
| `path` a league keyword, file missing | each league keyword, league folder only | exit 0; stdout: the path; nothing created | `test_path_missing_league_file_prints_the_path` `[P]` | ☑ |
| `gameplan` / `profile` with a rules list | `gameplan_rules` / `profile_rules` = `['other.toml']` | stdout: the folder's `gameplan.toml` / `profile.toml` | `test_rules_keyword_ignores_the_rules_list` `[P]` | ☑ |
| KEYWORD none of the five | `PCFL` / `league.toml` / `athc.toml` | exit 2; stderr: `Error: Invalid value for 'KEYWORD': '<word>' is not one of 'athc', 'league', 'gameplan', 'profile', 'scheduler'.` | `test_keyword_rejects_another_word` `[P]` | ☑ |
| A word too many | `path`, `edit`, `reveal`, `get` + `x` | exit 2; stderr: `Error: Got unexpected extra argument (x).`; nothing launched | `test_a_word_too_many` `[P]` | ☑ |
| `--league NAME` with and without a keyword | `--league <OTHER>` / `league --league <OTHER>` / `scheduler --league <OTHER>` | stdout: the `athc.toml` path / that league's `league.toml` / `scheduler.toml` path | `test_named_league_with_a_keyword` `[P]` | ☑ |
| Blank `--league` with a league keyword | `gameplan --league ""` | stdout: the configured league's `gameplan.toml` path | `test_blank_league_with_a_league_keyword` | ☑ |
| `athc --league NAME` | a league / `NOPE` | stdout: the `athc.toml` path / exit 2; stderr: `FAIL League 'NOPE' not found ...` | `test_athc_toml_with_a_named_league_is_athc_toml` / `test_athc_toml_with_an_unknown_league_fails` | ☑ |
| `league`, no league set | empty config | exit 2; stderr: `FAIL League is not set ...` | `test_league_toml_with_no_league_set` | ☑ |
| `--league NOPE` | no such folder | exit 2; stderr: `FAIL League 'NOPE' not found ...` | `test_unknown_named_league` | ☑ |
| `--league` without a name | `--league` | exit 2; stderr: `Error: Option '--league' requires an argument.` | `test_league_without_a_name` | ☑ |
| `league`, malformed `athc.toml` | `[athc` broken | exit 2; stderr: `FAIL <athc.toml>: Invalid TOML: ...` | `test_league_toml_with_a_malformed_athc_toml` | ☑ |
| Help screens | `--help` on `config`, `path`, `edit`, `reveal`, `get` | stdout: the agreed screen, 78 wide; the group lists `get`; `--league NAME` on every verb, KEYWORD on `path`, `edit`, `reveal` | `test_help_screen` `[P]` | ☑ |

## `athc config get`

In [test_config.py](test_config.py). `league` through `resolve_league()`; the other keys from the league's `league.toml`, paths through `LeagueConfig.path()`.

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| `get league`, any case | `league` / `League` / `LEAGUE`, league set | exit 0; stdout: the name; stderr empty | `test_get_league_prints_the_league_in_use` `[P]` | ☑ |
| `get league --league NAME` | two leagues | stdout: that name | `test_get_league_named` | ☑ |
| `get league`, unset, empty or blank | no key / `league = ""` / `league = "  "` | exit 2; stderr: `FAIL League is not set ...`, the folders listed; stdout empty | `test_get_league_not_set` `[P]` | ☑ |
| `get league`, folder gone | key names a missing folder | exit 2; stderr: `FAIL League '<NAME>' not found ...` | `test_get_league_folder_gone` | ☑ |
| `get league --league NOPE` | no such folder | exit 2; stderr: `FAIL League 'NOPE' not found ...` | `test_get_league_named_unknown` | ☑ |
| `get league`, malformed `athc.toml` | `[athc` broken | exit 2; stderr: `FAIL <athc.toml>: Invalid TOML: ...` | `test_get_league_malformed_athc_toml` | ☑ |
| Unknown KEY | `colour` | exit 2; stderr: `Error: Invalid value for 'KEY': 'colour' is not one of 'league', 'path', 'play_path', 'team', 'ppp_path'.` | `test_get_rejects_an_unknown_key` | ☑ |
| No KEY | nothing | exit 2; stderr: `Error: Missing argument 'KEY'.` | `test_get_needs_a_key` | ☑ |
| `get path` / `play_path` | absolute folder | stdout: as written | `test_get_absolute_folder_as_written` `[P]` | ☑ |
| `get ppp_path`, relative | `ppp_path = 'Denver'` | stdout: `<league folder>\Denver` | `test_get_relative_ppp_path_is_under_the_league_folder` | ☑ |
| `get team` | `team = 'Las Vegas'` | stdout: as written | `test_get_team_as_written` | ☑ |
| `get path` / `play_path` / `team`, not set | no value; no `league.toml` | exit 2; stderr: `FAIL <league.toml>: <what> is not set. Run 'athc config set <key> ...'.`; stdout empty | `test_get_required_key_not_set` `[P]` | ☑ |
| `get ppp_path`, not set | no value; no `league.toml` | exit 0; stdout empty; stderr: `WARN <league.toml>: Game plan and profile folder is not set. The folders the league file names are used.` | `test_get_ppp_path_not_set_is_a_warning` `[P]` | ☑ |
| Key written as an array | `play_path` / `team` = `['x']` | exit 2; stderr: `FAIL <league.toml>: Invalid '<key>' in section '<section>'.` (`playpool` / `league`) | `test_get_array_value_fails` `[P]` | ☑ |
| `--league NAME` | two leagues | stdout: that league's value | `test_get_reads_the_named_league` | ☑ |
| League key, no league set | no athc.toml | exit 2; stderr: `FAIL League is not set ...`; stdout empty | `test_get_league_key_with_no_league_set` | ☑ |

---

# `athc injuries`

In [test_injuries.py](test_injuries.py). The selected league's `path` holds the PNFL's 2048 week 14 `PNFL.lge` and `PNFL.pyr` (`data/48PNFL14/`) as `test_league.lge` and `test_league.pyr`, and the game's `injury.dat`; `team` is Denver (an autouse fixture). Goldens in `expected/injuries_{denver,philadelphia,cincinnati}.txt`, each written once from the command and every row checked by hand against the league files, the game's screen and the week 15 files. Exit 0 done / 2 error.

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Your team | no `--team` | stdout equals the Denver golden; stderr empty | `test_your_team_matches_golden` | ☑ |
| `--team` | `Eagles`, `Bengals` | stdout equals the team's golden | `test_team_option_matches_golden` `[P]` | ☑ |
| Current as the game's screen showed it | six players on six teams | `D-3`, `D-4`, `D-4`, `O-7`, `O-8`, `O-20` | `test_current_matches_the_game_screen` `[P]` | ☑ |
| Nobody injured | `--team Raiders` | exit 0; stdout: `No injured players.` | `test_no_injured_players` | ☑ |
| `--team` with `team` unset | `--team Broncos` | the Denver golden | `test_team_option_without_team` | ☑ |
| `team` not set | no `team`, no `--team` | exit 2; stderr: `FAIL <league.toml>: Team is not set. Run 'athc config set team NAME' or pass --team.` | `test_team_not_set` | ☑ |
| `team` not set shows before `path` | neither set | the `team` line | `test_team_not_set_shows_before_path` | ☑ |
| `team` names no team | `team = 'Denvr'` | exit 2; stderr: `FAIL <league.toml>: Invalid 'team=Denvr' in section 'league'.` | `test_unknown_team` | ☑ |
| `--team` names no team | `--team Denvr` | exit 2; stderr ends `Error: Invalid value for '--team': no team named 'Denvr'.` | `test_unknown_team_option` | ☑ |
| `path` not set | `team`, `--team` | exit 2; stderr: `FAIL <league.toml>: League files folder is not set. Run 'athc config set path FOLDER'.` | `test_path_not_set` `[P]` | ☑ |
| Missing `.lge`, `.pyr` | file removed | exit 2; stderr: `FAIL <file>: The system cannot find the file specified.` | `test_missing_league_file` `[P]` | ☑ |
| Missing `injury.dat` | file removed | exit 2; stderr: `FAIL <injury.dat>: The system cannot find the file specified.` | `test_missing_injury_dat` | ☑ |
| Broken `injury.dat` | empty file | exit 2; stderr: `FAIL <injury.dat>: Empty file.` | `test_broken_injury_dat` | ☑ |
| Roster player not in the `.pyr` | `.pyr` cut after player 8483 | exit 2; stderr: `FAIL <pyr>: Player 8484 is on the roster but not in the file.` | `test_player_missing_from_pyr` | ☑ |

---

# `athc standings`

In [test_standings.py](test_standings.py). The selected league's `path` holds `tests/unit/fbpro98_lge/data/PNFL-2048-after-week16.lge` as `test_league.lge` and `tests/unit/fbpro98_stats/data/PNFL-2048-after-week16.dat` as `test_league.dat` (an autouse fixture); a second league holds `PNFL-before-week1.lge` and `PNFL-before-week1.dat`, or 2049 after week 13, 14 or 15 (`PNFL-2049-after-week{13,14,15}`), or 2047 after round 1, round 2 or the Super Bowl (`PNFL-after-round{1,2}.lge` with `PNFL-after-week16.dat`, `PNFL-after-super-bowl`). Golden in `expected/standings_console.txt` and the pages in `expected/standings_{week13,week14,week15,season_end,before_week1}.html`, each written once and checked by hand; the Rankings tab's places in `expected/standings_rankings_{season_end,round1,round2,season_over}.txt`, written by hand. Every test runs from an empty folder; an autouse fixture records the URLs the command opens, so no test opens a browser; tests that never read a chance draw 100 seasons. Exit 0 done / 2 error.

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| `-`: the division standings with `PLAYOFF %` | after week 16 | stdout equals the golden; stderr empty | `test_dash_prints_the_standings` | ☑ |
| `-` writes and opens nothing | after week 16 | the folder stays empty; nothing opened | `test_dash_writes_and_opens_nothing` | ☑ |
| Records match the file | after week 16 | W, L, T, PF, PA tallied by hand from the file's scores | `test_records_match_the_file` | ☑ |
| Before week 1 | before week 1 | every division row 0, `.000`, `0-0`, `0`, `-` | `test_before_week_one_shows_every_team_at_zero` | ☑ |
| Same file, same order | before week 1 | five runs alike | `test_same_file_same_order` | ☑ |
| `--league` picks the league | second league | its name and season in the page's title | `test_league_option_picks_the_league` | ☑ |
| Pages: 2049 after weeks 13 (estimate), 14 and 15 (exact, picture, scenarios), 2048's season end (picture), before week 1 (estimate, no mark) | each pair | page equals the golden | `test_html_pages` `[P]` | ☑ |
| Rankings tab, last: 2048 after week 16 (9 to 18 decided), 2047 after round 1 (5 to 18), round 2 (3 to 18) and the Super Bowl (all) | each pair | the tab last; its places equal the golden | `test_rankings_tab_matches_golden` `[P]` | ☑ |
| No Rankings tab while a regular-season game is left | before week 1; 2049 after week 14 (18 games left) and week 15 (9 left) | no tab, no section | `test_no_rankings_tab_while_a_regular_season_game_is_left` `[P]` | ☑ |
| The page opened; prints only its line | after week 16 | opened once, the file's URI; stdout `OK <page>: written` | `test_html_opens_the_page`, `test_html_prints_only_the_written_line` | ☑ |
| No `OUTPUT` | after week 16 | `standings.html` in the current folder, written and opened; stdout `OK standings.html: written` | `test_no_output_writes_standings_html_here` | ☑ |
| No extension | `week15` | `week15.html` written | `test_no_extension_gets_html` | ☑ |
| An HTML extension kept | `week15.html`, `week15.htm`, `WEEK15.HTML`, `week15.Htm` | that file written | `test_html_extension_kept` `[P]` | ☑ |
| Any other extension | `week15.txt`, `week15.ht`, `week15.htmlx`, `week15.html.txt` | exit 2; stderr ends `Error: Invalid value for 'OUTPUT': must have a .html or .htm extension.`; nothing written or opened | `test_other_extension_is_a_usage_error` `[P]` | ☑ |
| A folder | an existing folder | `standings.html` written in it | `test_folder_gets_standings_html` | ☑ |
| An existing page | `standings.html` holding `old` | replaced, no prompt | `test_existing_page_replaced` | ☑ |
| A missing folder, one level or two | `pages\week15.html`, `pages\2049\week15.html` | the folders created, the page written | `test_creates_missing_folder`, `test_creates_missing_folders_in_full` | ☑ |
| A file where the folder should be | `pages` is a file | exit 2; stderr: `FAIL <pages>: Cannot create a file when that file already exists.`, stdout empty, nothing opened | `test_output_folder_is_a_file` | ☑ |
| An existing folder with a dot in its name | `pages.old` | `standings.html` written in it | `test_folder_with_a_dot_gets_standings_html` | ☑ |
| The week-15 marks hold however week 16 goes | 2049 after week 15; its 9 games played each of 512 ways, winners by 1 and by 40 | every team called in is in its conference's first 4, every team called out is not, every division called won is | `test_week_15_certainties_hold_in_plain_standings` | ☑ |
| No league selected | athc.toml without league | exit 2; stderr: `FAIL League is not set ...`; stdout empty | `test_no_league_selected` | ☑ |
| `--league bogus` | no such folder | exit 2; stderr: `FAIL League 'bogus' not found ...`; stdout empty | `test_league_not_found` | ☑ |
| No `path` | league.toml without `path` | exit 2; stderr: `FAIL <league.toml>: League files folder is not set. Run 'athc config set path FOLDER'.` | `test_no_path` | ☑ |
| Missing `.lge` | both files removed | exit 2; stderr: `FAIL <lge>: The system cannot find the file specified.` (the `.lge` is read first) | `test_missing_lge` | ☑ |
| Broken `.lge` | empty file | exit 2; stderr: `FAIL <file>: Empty file.` | `test_broken_lge` | ☑ |
| Missing `.dat` | file removed | exit 2; stderr: `FAIL <dat>: The system cannot find the file specified.` | `test_missing_dat` | ☑ |
| Broken `.dat` | empty file | exit 2; stderr: `FAIL <dat>: File is 0 bytes, shorter than the 140-byte header.` | `test_broken_dat` | ☑ |
| `.dat` of another league | one record for team 19; the `.lge` has 18 teams | exit 2; stderr: `FAIL <dat>: Touchdown record for team 19: Not a team in the file (18 teams).` | `test_dat_of_another_league` | ☑ |
| The removed options | `--method game`, `--view rankings`, `--html standings.html` | `No such option '<option>'.`, exit 2 | `test_removed_options_are_gone` `[P]` | ☑ |

---

# `athc fpi`

In [test_fpi.py](test_fpi.py). The leagues are the standings tests' (their `_install` and file pairs): the selected league's `path` holds the PNFL pair after week 16 of 2048 (an autouse fixture); a second league holds `PNFL-before-week1` or `PNFL-2049-after-week15`. The pages in `expected/fpi_{season_end,before_week1,week15}.html`, each written once with the full 10,000 seasons and checked by hand: the records against the standings goldens, OFF and DEF adding up to FPI, every FPI adding up to zero, each share column adding up to its places, and the week-15 `PLAYOFF%` within a point of the standings page's; every header of both tabs was clicked twice in a browser, each order, the `--` cells and the shading checked. Every test runs from an empty folder; an autouse fixture records the URLs the command opens, so no test opens a browser; tests that never read a share draw 100 seasons. Exit 0 done / 2 error.

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Pages: 2048's season end (the field named), before week 1 (no game played), 2049 after week 15 (one week left) | each pair | page equals the golden | `test_html_pages` `[P]` | ☑ |
| Records match the file, on both tabs | after week 16 | W-L-T tallied by hand from the file's scores | `test_records_match_the_file` | ☑ |
| Season end: ranks, the field, the projected record | after week 16 | ranks 1 to 18 by falling FPI; no `REM SOS`; `PLAYOFF%` 100.0 for the eight teams round 1 names, 0.0 for the rest; `PROJ W-L` the record | `test_season_end_ranks_and_field` | ☑ |
| Before week 1 | before week 1 | every FPI, OFF and DEF `0.0`, TREND and SOS `--`, ranks in file order, `PROJ W-L` `8.0-8.0` | `test_before_week_one_every_team_is_level` | ☑ |
| Same file, same page | before week 1 | two runs alike | `test_same_file_same_page` | ☑ |
| `--league` picks the league | second league | its name and season in the page's title | `test_league_option_picks_the_league` | ☑ |
| The page opened; prints only its line | after week 16 | opened once, the file's URI; stdout `OK <page>: written`, stderr empty | `test_opens_the_page`, `test_prints_only_the_written_line` | ☑ |
| No `OUTPUT` | after week 16 | `fpi.html` in the current folder, written and opened; stdout `OK fpi.html: written` | `test_no_output_writes_fpi_html_here` | ☑ |
| No extension | `week15` | `week15.html` written | `test_no_extension_gets_html` | ☑ |
| An HTML extension kept | `week15.html`, `week15.htm`, `WEEK15.HTML`, `week15.Htm` | that file written | `test_html_extension_kept` `[P]` | ☑ |
| Any other extension | `week15.txt`, `week15.ht`, `week15.htmlx`, `week15.html.txt` | exit 2; stderr ends `Error: Invalid value for 'OUTPUT': must have a .html or .htm extension.`; nothing written or opened | `test_other_extension_is_a_usage_error` `[P]` | ☑ |
| `-` | `-` | the same usage error; nothing written or opened | `test_dash_is_a_usage_error` | ☑ |
| A folder | an existing folder | `fpi.html` written in it | `test_folder_gets_fpi_html` | ☑ |
| An existing folder with a dot in its name | `pages.old` | `fpi.html` written in it | `test_folder_with_a_dot_gets_fpi_html` | ☑ |
| An existing page | `fpi.html` holding `old` | replaced, no prompt | `test_existing_page_replaced` | ☑ |
| A missing folder, one level or two | `pages\week15.html`, `pages\2049\week15.html` | the folders created, the page written | `test_creates_missing_folder`, `test_creates_missing_folders_in_full` | ☑ |
| A file where the folder should be | `pages` is a file | exit 2; stderr: `FAIL <pages>: Cannot create a file when that file already exists.`, stdout empty, nothing opened | `test_output_folder_is_a_file` | ☑ |
| No league selected | athc.toml without league | exit 2; stderr: `FAIL League is not set ...`; stdout empty | `test_no_league_selected` | ☑ |
| `--league bogus` | no such folder | exit 2; stderr: `FAIL League 'bogus' not found ...`; stdout empty | `test_league_not_found` | ☑ |
| No `path` | league.toml without `path` | exit 2; stderr: `FAIL <league.toml>: League files folder is not set. Run 'athc config set path FOLDER'.` | `test_no_path` | ☑ |
| Missing `.lge` | both files removed | exit 2; stderr: `FAIL <lge>: The system cannot find the file specified.` (the `.lge` is read first) | `test_missing_lge` | ☑ |
| Broken `.lge` | empty file | exit 2; stderr: `FAIL <file>: Empty file.` | `test_broken_lge` | ☑ |
| Missing `.dat` | file removed | exit 2; stderr: `FAIL <dat>: The system cannot find the file specified.` | `test_missing_dat` | ☑ |
| Broken `.dat` | empty file | exit 2; stderr: `FAIL <dat>: File is 0 bytes, shorter than the 140-byte header.` | `test_broken_dat` | ☑ |
| `.dat` of another league | one record for team 19; the `.lge` has 18 teams | exit 2; stderr: `FAIL <dat>: Touchdown record for team 19: Not a team in the file (18 teams).`; nothing written or opened | `test_dat_of_another_league` | ☑ |
