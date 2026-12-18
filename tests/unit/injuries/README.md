# injuries — Test Matrix

Cases covered for the injuries command's tool package. Convention in [../../../docs/design/testing-unit.md](../../../docs/design/testing-unit.md).

One row per behavior. `[P]` = parametrized. Input: `values` = numbers given straight to a rule; `built` = players and a roster built in code. Status: ☑ done.

## rules.py

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Career-ending points and weeks shown | values | 9999, 20 | `test_constants` | ☑ |
| Status: healthy; each letter's lowest and highest points; 19, 20 and 21 weeks; career-ending and past it; the fraction dropped; EN 0 and 1 | values | `OK` `P-1` `P-2` `Q-2` `Q-3` `D-3` `D-4` `O-4` `O-19` `O-20` `O-20` `O-20` `O-20` `CEI` `CEI` `Q-3` `P-6` `P-6` | `test_status` `[P]` | ☑ |
| Healing: each EN band's lowest and highest, EN 0 and 99; Injured Reserve 15 more; down to 0, 1 left, never below 0, healthy; highest that heals, career-ending and past it never heal | values | points left | `test_healed` `[P]` | ☑ |

## table.py

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Unknown injury, no injuries line, position order | values | `Unknown`, `No injured players.`, QB HB FB WR TE C G T DT DE LB CB S K P | `test_constants` | ☑ |
| Only players with points listed | built | 2 of 3 | `test_only_injured_players_listed` | ☑ |
| Nobody injured | built | no rows | `test_no_injured_players_no_rows` | ☑ |
| Rows in position order | built | QB1, DT1, DE1, P1 | `test_rows_follow_position_order` | ☑ |
| Depth through Assigned then Open Active; none on Open Inactive or Injured Reserve | built | WR1 WR2 WR3 WR WR, TE1 | `test_depth_counts_assigned_then_open_active` | ☑ |
| Two-digit depth fills the Pos column | built | `WR10`, exact line | `test_two_digit_depth_fills_the_pos_column` | ☑ |
| Healthy players count in the depth | built | CB2 | `test_depth_counts_healthy_players` | ☑ |
| Slot labels | built | A O I IF | `test_slot_labels` | ☑ |
| One position: Assigned, Open Active, Open Inactive, then Injured Reserve | built | LB1 LB2 LB3 LB LB | `test_position_rows_go_assigned_open_inactive_then_reserve` | ☑ |
| Injury name from the list | built | `Broken leg` | `test_injury_name_from_list` | ☑ |
| Injury: the last name, one past the list, far past it | built | name, `Unknown`, `Unknown` | `test_injury_past_the_list_is_unknown` `[P]` | ☑ |
| Empty injury name | built | `Unknown` | `test_empty_injury_name_is_unknown` | ☑ |
| Score, Current and After | built | 140, P-2, P-1 | `test_score_current_and_after` | ☑ |
| Heals to healthy | built | P-1, OK | `test_heals_to_ok` | ☑ |
| Actual EN, not potential | built | Q-2, P-1 | `test_after_uses_actual_endurance` | ☑ |
| Injured Reserve heals more; other slots do not | built | Q-2 Q-2 Q-2 P-2 | `test_reserve_heals_more` `[P]` | ☑ |
| Career-ending stays | built | 9999, CEI, CEI | `test_career_ending_stays` | ☑ |
| Name trimmed; one part alone | built | `DJ Scafie` `Joe Burrow` `Pele` `Smith` `Pele` | `test_player_name_trims` `[P]` | ☑ |
| Name width: longest 3, 4, 5 | built | 4, 4, 5 | `test_name_width` `[P]` | ☑ |
| Name width counts trimmed names | built | 9 | `test_name_width_counts_trimmed_names` | ☑ |
| Name width with no players | values | 4 | `test_name_width_no_players` | ☑ |
| Roster player not in the file | built | KeyError | `test_missing_player_raises_key_error` | ☑ |
| Table lines | values | exact lines | `test_render_exact_lines` | ☑ |
| Injury column: longest 8, 7, 6, none | values | 8, 7, 7, 7 | `test_injury_column_at_least_unknown` `[P]` | ☑ |
| Name column as wide as a longer name on no roster | built | exact lines | `test_name_column_as_wide_as_longest_in_league` | ☑ |
| The team's own longest name not cut | built | exact lines | `test_longest_name_on_the_team_is_not_cut` | ☑ |
