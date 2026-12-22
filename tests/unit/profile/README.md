# profile — Test Matrix

Tool-logic unit cases (rules loader, validators, gameplan compatibility, diff, display labels, writer). Convention in [../../../docs/design/testing-unit.md](../../../docs/design/testing-unit.md). CLI cases live in [../../integration/README.md](../../integration/README.md).

One row per behavior. `[P]` = parametrized. Input: `data/` real `.prf` + `profile_rules.toml`; `tmp` = constructed TOML; `make` = `ProfileRules` built in-test; `built` = synthetic `Profile` from `conftest.make_profile`; `const` = module constants. Status: ☐ planned · ☑ done. **Implemented** — `pytest tests/unit/profile` passes.

## rules.py — `load_rules`

### Normal
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Valid file loads every top-level part | data | audibles, min, compat flag, QB exact + 6 ranged groups, both allowed lists, 15 offense / 4 defense rules | `test_load_valid_full` | ☑ |
| `disallowed` parsed | data | disallowed = {PRD}, allowed None | `test_disallowed_parsed` | ☑ |
| `disallowed = []` forbids nothing | tmp | disallowed empty, allowed None | `test_disallowed_empty_list_forbids_nothing` | ☑ |
| `mandatory` parsed | data | `( {PLR}, )` | `test_mandatory_parsed` | ☑ |
| `mandatory` flat list → AND | tmp | `( {RL}, {RM} )` | `test_mandatory_multiple_categories` | ☑ |
| Rule-level `min_categories` | tmp | `rule.min_categories == 3` | `test_min_categories_on_rule` | ☑ |
| Omitted buckets → None | tmp | all filters None | `test_omitted_buckets_are_none` | ☑ |
| Every time / down / yards / fields value → its bucket | tmp | 5 + 4 + 4 + 5 values | `test_filter_value_selects_its_bucket` `[P]` | ☑ |
| Every situation category name → its category | tmp | 13 offense, 10 defense; a defense pass name → its one category | `test_situation_category_name_selects_its_categories` `[P]` | ☑ |
| Section `allowed = []` | tmp | empty set, not None | `test_situation_allowed_empty_list_is_an_empty_set` | ☑ |
| Allowed category lists: each label → its one category | tmp | `{RL, PSR}`; `PassShort` → Pass Short alone | `test_allowed_categories_parse` | ☑ |
| Allowed offensive list takes each special category by the game's name | tmp, with and without league labels; the seven names | that category | `test_allowed_offensive_list_takes_special_categories_by_name` `[P]` | ☑ |
| Allowed defensive list takes its special categories by the game's name | tmp; the seven names | that category; `Run Clock` → "Invalid 'allowed_defensive_categories'." | `test_allowed_defensive_list_takes_its_special_categories_by_name` `[P]` | ☑ |
| A league label equal to a special name wins | `"Run Left" = "Punt"`, list `["Punt"]` | Run Left | `test_allowed_list_label_wins_over_a_special_name` | ☑ |
| Every category's league label → exactly its profile category | tmp, one label per test | 16 offense, 10 defense categories | `test_allowed_list_label_stands_for_its_categories` `[P]` | ☑ |
| Allowed lists omitted / `[]` → not enforced | tmp | both empty | `test_allowed_categories_omitted_is_empty` / `_empty_list_is_empty` | ☑ |
| Layering: later allowed list replaces / `[]` clears / omitted keeps | tmp ×2 | whole result | `test_layering_replaces_allowed_list` / `test_layering_empty_list_clears_allowed` / `test_layering_omitted_keeps_allowed` | ☑ |
| `audibles_allowed` omitted → default | tmp | True (no audibles check) | `test_audibles_allowed_defaults_when_omitted` | ☑ |
| `min_categories` omitted → default | tmp | 0 (no baseline) | `test_min_categories_defaults_when_omitted` | ☑ |
| `min_categories` = 0 (lower limit) ok | tmp | min == 0 | `test_min_categories_zero_ok` | ☑ |
| Rule `min_categories` = 0 ok | tmp | rule min == 0 | `test_rule_min_categories_zero_ok` | ☑ |
| Substitutions: one group / all 8 | tmp | parsed into `substitutions` map | `test_substitutions_single_group` / `_all_groups` | ☑ |
| Sub min/max on both sides | tmp | `PercentBound(minimum, maximum)` per side | `test_substitutions_min_max_both_sides` | ☑ |
| Sub single key (each of 6, at 0 and 100) → rest unchecked | tmp | only that bound set | `test_substitutions_single_key_leaves_rest_unchecked` `[P]` | ☑ |
| Sub exact one side, range other | tmp | mixed bounds | `test_substitutions_exact_one_side_range_other` | ☑ |
| Sub min == max ok | tmp | accepted | `test_substitutions_min_equals_max_ok` | ☑ |
| Sub out vs in not checked for ranges | tmp | accepted | `test_substitutions_out_vs_in_not_checked_for_ranges` | ☑ |
| Substitutions omitted → empty (all optional) | tmp | `{}` | `test_substitutions_omitted_is_empty` | ☑ |
| Substitutions layering | tmp ×2 | later file replaces whole group; groups accumulate | `test_substitutions_layering_override_and_accumulate` | ☑ |
| Sub percents at limits | tmp | accepted (0/100, out=in) | `test_substitutions_percent_limits_ok` `[P]` | ☑ |
| Layering overrides `min_categories` | tmp ×2 | later value wins | `test_layering_overrides_scalar` | ☑ |
| Layering overrides `audibles_allowed` | tmp ×2 | later value wins | `test_layering_overrides_audibles` | ☑ |
| Layering: same side and name replaces the rule in place; other names accumulate; offense and defense apart | tmp ×2 | whole result | `test_layering_replaces_situation_rule_by_label` | ☑ |
| `[gameplan_compatibility]` omitted → default | tmp | flag False | `test_gameplan_compatibility_defaults_when_omitted` | ☑ |
| `[gameplan_compatibility]` parses | tmp | flag as written | `test_gameplan_compatibility_parses` | ☑ |
| `[gameplan_compatibility]` unknown key | tmp | "Unknown key 'bogus' in section 'gameplan_compatibility'." | `test_gameplan_compatibility_unknown_key` | ☑ |
| `[gameplan_compatibility]` non-bool | tmp | "Invalid 'require_all_profile_categories_in_gameplan=x' in section 'gameplan_compatibility'." | `test_gameplan_compatibility_must_be_bool` | ☑ |
| `gameplan_compatibility` not a table | tmp | "Invalid 'gameplan_compatibility=true'." | `test_gameplan_compatibility_must_be_table` | ☑ |
| Layering overrides a compat flag | tmp ×2 | later value wins | `test_layering_overrides_gameplan_compatibility` | ☑ |
| Every shipped league's rules load | `config/release/` `leagues/<league>/profile.toml`, with the labels of the `league.toml` beside it | loads | `test_shipped_rules_load` `[P]` | ☑ |
| Shipped allowed lists ban the old categories | same | of the categories each side can use: offense RDR, PLL, PLM + the four randoms; defense none | `test_shipped_rules_ban_the_old_categories` `[P]` | ☑ |
| UTF-8 BOM skipped | tmp | loads | `test_bom_is_skipped` | ☑ |

### Error → `RulesFileError`
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Empty path list | — | "at least one" | `test_empty_paths` | ☑ |
| Missing file | — | "<path>: The system cannot find the file specified." | `test_missing_file` | ☑ |
| TOML parse error | tmp | "Invalid TOML" | `test_toml_parse_error` | ☑ |
| Not UTF-8 | tmp, saved as ANSI | "Invalid TOML: Not UTF-8." | `test_not_utf8_is_an_error` | ☑ |
| Negative `min_categories` | tmp | "Invalid 'min_categories=-1'." | `test_negative_min_categories_rejected` | ☑ |
| Negative rule `min_categories` | tmp | "Invalid 'min_categories=-1' in section 'offense.x'." | `test_negative_rule_min_categories_rejected` | ☑ |
| Multiple problems collected (one file) | tmp | all 3 lines, in file order | `test_collects_multiple_errors` | ☑ |
| Unknown names first, then bad values | tmp | every line, names first | `test_names_first_then_values` | ☑ |
| Multiple problems collected (across files) | tmp ×2 | each file's line under its path | `test_collects_errors_across_files` | ☑ |
| Unknown top-level key | tmp | "Unknown key 'bogus'." | `test_unknown_top_key` | ☑ |
| Misspelled top-level key | `audibles_allowd` | "Unknown key 'audibles_allowd'." | `test_misspelled_top_key` | ☑ |
| `schema_version` is an unknown top-level key | tmp | "Unknown key 'schema_version'." | `test_schema_version_is_an_unknown_key` | ☑ |
| Section not a table, rest still checked | tmp | that error and the next section's | `test_section_not_a_table_keeps_the_others` | ☑ |
| `audibles_allowed` not a boolean | tmp | "Invalid 'audibles_allowed=1'." | `test_audibles_allowed_must_be_bool` | ☑ |
| Unreadable file, the next still read | missing + tmp | "<file>: The system cannot find the file specified." and the next file's error | `test_unreadable_file_still_checks_the_others` | ☑ |
| Unknown situation key | tmp | "Unknown key 'bogus' in section 'offense.x'." | `test_unknown_situation_key` | ☑ |
| Misspelled situation key | `tme` | "Unknown key 'tme' in section 'offense.goal_line'." | `test_misspelled_situation_key` | ☑ |
| Situation has no constraint | tmp | "Invalid section 'offense.empty'." | `test_situation_needs_constraint` | ☑ |
| Bad `time` value | tmp | "Invalid 'time=halftime' in section 'offense.x'." | `test_bad_time` | ☑ |
| Filter not a string | tmp | "Invalid 'time=5' in section 'offense.x'." | `test_filter_must_be_a_string` | ☑ |
| `allowed` + `disallowed` | tmp | "Invalid section 'offense.x'." | `test_allowed_and_disallowed_exclusive` | ☑ |
| Unknown category | tmp | "Invalid 'allowed' in section 'offense.x'." | `test_unknown_category` | ☑ |
| Category entry not a string | tmp | "Invalid 'allowed' in section 'offense.x'." | `test_category_entries_must_be_strings` | ☑ |
| `mandatory` not a list | tmp | "Invalid 'mandatory=RL' in section 'offense.x'." | `test_mandatory_must_be_list` | ☑ |
| `disallowed` not a list | tmp | "Invalid 'disallowed=PRD' in section 'offense.x'." | `test_disallowed_must_be_list` | ☑ |
| `allowed` not a list | tmp | "Invalid 'allowed=RL' in section 'offense.x'." | `test_allowed_must_be_list` | ☑ |
| The other side's label in a section | tmp | "Invalid 'allowed' in section 'offense.x'." | `test_situation_rejects_the_other_sides_label` `[P]` | ☑ |
| `fields` empty | tmp | "Invalid 'fields' in section 'offense.x'." | `test_fields_must_be_a_non_empty_list` | ☑ |
| `mandatory` unknown category | tmp | "Invalid 'mandatory' in section 'offense.x'." | `test_mandatory_unknown_category` | ☑ |
| Allowed list: game name rejected | tmp | "Invalid 'allowed_offensive_categories'." | `test_allowed_categories_reject_game_name` | ☑ |
| Allowed list: other side's label rejected | tmp | "Invalid 'allowed_defensive_categories'." | `test_allowed_categories_reject_unknown_defense_label` | ☑ |
| Allowed list: User Specific label rejected | tmp | "Invalid 'allowed_offensive_categories'." | `test_allowed_categories_reject_user_specific_label` | ☑ |
| Allowed list: a random category's name rejected, either side | tmp; the four names | "Invalid '<key>'." | `test_allowed_list_rejects_a_random_category` `[P]` | ☑ |
| Allowed list: league with no labels | tmp | "Invalid 'allowed_offensive_categories'." | `test_allowed_categories_without_league_labels` | ☑ |
| Allowed list not a list / non-string entry | tmp | "Invalid 'allowed_offensive_categories=RL'." / "Invalid 'allowed_offensive_categories'." | `test_allowed_categories_must_be_list` / `_entries_must_be_strings` | ☑ |
| Unknown field name | tmp | "Invalid 'fields' in section 'offense.x'." | `test_unknown_field_name` | ☑ |
| Field entry not a string | tmp | "Invalid 'fields' in section 'offense.x'." | `test_field_entries_must_be_strings` | ☑ |
| `offense` / `defense` not a table | tmp | "Invalid 'offense=5'." and "Invalid 'defense=5'." (a list: its key only), both collected | `test_side_must_be_a_table` `[P]` | ☑ |
| Section not a table | tmp | "Invalid 'x=5' in section 'offense'." only | `test_situation_must_be_a_table` `[P]` | ☑ |
| Sub percent below 0 / above 100, every key | tmp | "Invalid '<key>=<value>' in section 'substitutions.QB'." | `test_substitutions_percent_out_of_range` `[P]` | ☑ |
| Sub percent in a `[substitutions.QB]` section | `in_percent = 200` | "Invalid 'in_percent=200' in section 'substitutions.QB'." | `test_substitutions_dotted_section` | ☑ |
| Sub exact + min/max on one side | tmp | "Invalid section 'substitutions.QB'." | `test_substitutions_exact_with_bound_same_side_rejected` `[P]` | ☑ |
| Sub min > max, either side | tmp | "Invalid section 'substitutions.QB'." | `test_substitutions_min_above_max_rejected` `[P]` | ☑ |
| Sub exact out one above in | tmp | "Invalid section 'substitutions.QB'." | `test_substitutions_out_above_in_rejected` | ☑ |
| Sub group with no key | tmp | "Invalid section 'substitutions.QB'." | `test_substitutions_empty_group_rejected` | ☑ |
| Sub unknown position | tmp | "Unknown section 'substitutions.zz'." | `test_substitutions_unknown_position` | ☑ |
| Sub unknown group key | tmp | "Unknown key 'foo' in section 'substitutions.QB'." | `test_substitutions_unknown_group_key` | ☑ |
| `[substitutions]` not a table | tmp | "Invalid 'substitutions=5'." | `test_substitutions_not_a_table` | ☑ |
| Sub position not a table | tmp | "Invalid 'QB=5' in section 'substitutions'." | `test_substitutions_position_not_a_table` | ☑ |
| Sub non-integer, every key | tmp | "Invalid '<key>=x' in section 'substitutions.QB'." | `test_substitutions_non_integer` `[P]` | ☑ |
| Sub float / bool | tmp | "Invalid 'min_out_percent=<value>' in section 'substitutions.QB'." | `test_substitutions_float_or_bool_rejected` `[P]` | ☑ |

## validators.py — `validate_profile`
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Audibles fires when on | OFF-AUD + make | only `Audibles`: "Must be unchecked." | `test_audibles_fires` | ☑ |
| Audibles clean when off | OFF1 + make | no `AUDIBLES_UNCHECKED` | `test_audibles_passes_when_off` | ☑ |
| Audibles allowed → skip | OFF-AUD + make | no violation | `test_audibles_allowed_never_fires` | ☑ |
| Audibles omitted → no check either state | OFF1/OFF-AUD + tmp | no `AUDIBLES_UNCHECKED` | `test_audibles_omitted_allows_either_state` | ☑ |
| Substitution fires when mismatched, every group | built + make | `SUBSTITUTION` | `test_substitution_fires_when_mismatched` `[P]` | ☑ |
| Substitution clean when matched, every group | built + make | no violation | `test_substitution_passes_when_matched` `[P]` | ☑ |
| Substitution skipped on opposite side, every group | built + make | no violation | `test_substitution_skipped_on_other_side` `[P]` | ☑ |
| Exact: each unmet side is its own violation | built + make | `Quarterbacks`: "Out percent must be 70, got 80." + in line | `test_substitution_exact_reports_each_side` | ☑ |
| Exact: matched side silent | built + make | in line only | `test_substitution_exact_matched_side_is_silent` | ☑ |
| Exact: value-1, value, value+1 | built + make | "must be 70, got 69" / none at 70 / "must be 70, got 71" | `test_substitution_exact_at_the_value_and_one_past` `[P]` | ☑ |
| Range bounds: min-1, min, max, max+1 | built + make | ">= 70" at 69 / none at 70 and 80 / "<= 80" at 81 | `test_substitution_range_bounds_inclusive` `[P]` | ☑ |
| Min only / max only, at the bound and one past | built + make | fires at 84 / 86; clean at 85 | `test_substitution_min_only` / `_max_only` | ☑ |
| Unchecked side accepts any value | built + make | no violation | `test_substitution_unchecked_side_accepts_any_value` | ☑ |
| Exact one side + range other | built + make | one line per unmet side | `test_substitution_exact_and_range_mixed` | ☑ |
| Bound on defense group | built + make | fires on defense, skipped on offense | `test_substitution_bound_on_defense_group` | ☑ |
| Multiple groups each fire | built + make | two `SUBSTITUTION` | `test_substitution_multiple_groups_each_fire` | ☑ |
| No substitutions → no violation | OFF1 + make | no `SUBSTITUTION` | `test_no_substitutions_no_violation` | ☑ |
| Min-categories at the limit and one past | built + make | 2 categories: clean at min 2; every situation "has 2 …; requires 3." at min 3 | `test_min_categories_at_the_limit_and_one_past` `[P]` | ☑ |
| Weight 1 counts a category, weight 0 does not | built + make | flagged at weight 0 only | `test_weight_one_counts_a_category_and_weight_zero_does_not` `[P]` | ☑ |
| Rule `min_categories` raises the baseline where it matches, with or without one | built + make | exactly the 504 `>5:00` situations, "requires 3" | `test_rule_min_categories_raises_the_baseline_where_it_matches` `[P]` | ☑ |
| Baseline wins over lower rule | built + make | every situation "requires 3" | `test_min_categories_baseline_wins_over_lower_rule` | ☑ |
| Strictest of several matching rules wins | built + make | rules 2, 4, 3 → "requires 4" | `test_min_categories_strictest_matching_rule_wins` | ☑ |
| Waived only for exempt categories, each special and random category alone | built + make | waived: FG, punt (+ run clock on offense); fakes, randoms, a run not waived | `test_min_categories_waived_only_for_exempt_categories` `[P]` | ☑ |
| Exempt combination waived | built + make | punt+punt+kick waived at min 3 | `test_exempt_combination_waived` | ☑ |
| Exempt + non-exempt obeys minimum | built + make | punt+punt+PSL: fires @3, ok @2 | `test_exempt_plus_non_exempt_obeys_minimum` | ☑ |
| Not waived with a non-exempt category | built + make | min fires | `test_min_categories_not_waived_with_non_exempt_category` | ☑ |
| All-zero weights → 0 categories | built + make | min fires (never waived) | `test_min_categories_fires_on_all_zero_weights` | ☑ |
| No baseline → single category passes | built + make | no min violation | `test_no_minimum_passes_single_category` | ☑ |
| Matrix rule fires in non-OVER_FIVE bucket | built + make | flags TWO_TO_FIVE sit, not OVER_FIVE | `test_matrix_rule_fires_in_non_over_five_bucket` | ☑ |
| Omitted buckets match all | built + make | matches whole time bucket | `test_omitted_buckets_match_all` | ☑ |
| Each filter must hold; `fields` any one listed | rule | matches / not, per filter and all together | `test_rule_matches_each_filter` `[P]` | ☑ |
| Each side's rules stay on that side | built + make | the other side's rules and list never applied | `test_rules_apply_to_their_own_side_only` `[P]` | ☑ |
| Multiple `mandatory` each required | built + make | situations 8-14 each flagged once, for the missing category only | `test_multiple_mandatory_categories_each_required` | ☑ |
| Defense `mandatory` pass met by its one category | built + make; Pass Short, Pass Short Middle, Pass Short Right | met by Pass Short only; else "Missing a mandatory category (one of: Pass Short).", every situation | `test_defense_mandatory_pass_is_met_by_its_one_category` `[P]` | ☑ |
| Same `mandatory` in two matching rules | built + make | one violation per situation | `test_mandatory_category_of_two_matching_rules_reported_once` | ☑ |
| Two matching rules' `allowed` intersect | built + make | RM+PSL and RM+PML → "Uses disallowed categories: Pass Medium Left, Pass Short Left.", every situation | `test_two_matching_rules_allowed_intersect` | ☑ |
| Category outside the allowed list banned | built + make | `Situation N`: "Uses banned categories: Run Middle.", every situation | `test_category_outside_allowed_list_is_banned` | ☑ |
| Allowed list clean when every used category listed | built + make | no violation | `test_allowed_list_clean_when_every_used_category_is_listed` | ☑ |
| Empty allowed list enforces nothing, both sides | built + make | no violation | `test_empty_allowed_list_enforces_nothing` `[P]` | ☑ |
| Allowed list bans every category it leaves out, every category each side can use | built + make, a list naming Run Middle only | every other category banned in every situation, the special ones too; under the side's rule name | `test_allowed_list_bans_every_category_it_leaves_out` `[P]` | ☑ |
| Allowed list applies in every time bucket, both sides | built + make | Run Middle banned in all 504 situations of each of the five buckets | `test_allowed_list_applies_in_every_time_bucket` `[P]` | ☑ |
| Allowed list bans every PAT category it leaves out, every category a PAT of each side can use | built + make | `PAT situation N`: "Uses banned categories: <name>.", every PAT; a listed one clean | `test_allowed_list_bans_every_pat_category_it_leaves_out` `[P]` | ☑ |
| Empty allowed list bans nothing in a PAT, both sides | built + make | no violation | `test_empty_allowed_list_bans_nothing_in_a_pat` `[P]` | ☑ |
| Rule `disallowed` fires only where the rule matches | built + make | sit 11 flagged, sit 515 not | `test_rule_disallowed_fires_only_where_the_rule_matches` | ☑ |
| Rule `disallowed` leaves unlabeled categories alone | built + make | Pass Long Left not flagged | `test_rule_disallowed_leaves_unlabeled_categories_alone` | ☑ |
| Rule `disallowed` + allowed list → one violation | built + make | `Situation 11`: "Uses banned categories: Run Middle, Pass Short Left." | `test_rule_disallowed_combines_with_allowed_list` | ☑ |
| Two matching rules' `disallowed` union | built + make | one violation listing both names | `test_two_matching_rules_disallowed_union` | ☑ |
| Banned categories named in category order | built + make; defense, Pass Long and Run Left banned | "Uses banned categories: Run Left, Pass Long." | `test_banned_categories_are_named_in_category_order` | ☑ |
| A category the side cannot use is invalid in every situation, every category of each side | built, no rules | `Situation N`: "Uses invalid categories: <name>.", every situation; a category the side can use clean | `test_category_the_side_cannot_call_is_invalid_in_every_situation` `[P]` | ☑ |
| A category a PAT cannot use is invalid in every PAT, every category of each side | built, no rules | `PAT situation N`: "Uses invalid categories: <name>."; Punt, the fake punts and Run Clock too | `test_category_a_pat_cannot_call_is_invalid_in_every_pat` `[P]` | ☑ |
| Invalid categories named in full, in category order | built; defense Run Clock, Pass Long Right, Pass Long Middle | "Uses invalid categories: Pass Long Middle, Pass Long Right, Run Clock." | `test_invalid_categories_are_named_in_category_order` | ☑ |
| An invalid category is reported as invalid only | built + make; allowed list, a rule's `allowed` and `disallowed` | one invalid line per situation, nothing else | `test_invalid_category_is_reported_as_invalid_only` | ☑ |
| An invalid category does not count toward the minimum | built + make; defense, three categories, some invalid, at the minimum and one short | counted by the valid ones only | `test_invalid_category_does_not_count_toward_the_minimum` `[P]` | ☑ |
| An invalid category beside an exempt one keeps the waiver | built + make; defense FG + Pass Long Middle, min 3 | the invalid line only | `test_invalid_category_beside_an_exempt_one_keeps_the_waiver` | ☑ |
| PAT with no category, both sides | built, no rules; weights all 0 / one weight of 1 | `PAT situation 7`: "No category selected." / clean | `test_pat_with_no_category_is_an_error` `[P]` | ☑ |
| PAT with only an invalid category | built; offense, Punt | "Uses invalid categories: Punt.", not "No category selected." | `test_pat_with_only_an_invalid_category_is_invalid_not_empty` | ☑ |
| PAT invalid and banned categories each reported | built + make; PAT 60 with Fake Punt Run, Fake FG Run and FG/PAT | one invalid line, one banned line | `test_pat_invalid_and_banned_categories_are_each_reported` | ☑ |
| A PAT takes no situation rule, both sides | built + make; a rule with every constraint, min 3 | every violation is a regular situation's | `test_pat_takes_no_situation_rule` `[P]` | ☑ |
| PAT violations follow the situations' | built; defense | `Situation 2520`, then `PAT situation 1` to `60` | `test_pat_violations_follow_the_situations` | ☑ |
| All issues reported, under the profile's side | built + make | the side's disallowed, allowed, mandatory and min rule names | `test_all_issues_reported_under_the_profiles_side` `[P]` | ☑ |
| Full offense rules | OFF1 + data | 18, each situation and rule pinned | `test_offense_full_rules` | ☑ |
| Full defense rules | DEF1 + data | DL, LB, DB "Out percent must be <= 95, got 96." + 7 min-categories, then the six cells of seven situations that hold a Right pass: an invalid line each, and a min-categories line where too few valid categories are left | `test_defense_full_rules` | ☑ |

## compat.py — `check_gameplan_compatibility` (constructed `Profile` + `GamePlan`)
One row per behavior. Input: `built` = `Profile`/`GamePlan` constructed in-test.
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| A custom play of each category backs exactly its profile category | built, profile using every normal category | the rest its side can use missing, each by name; defense's Middle and Right passes never reported | `test_custom_play_backs_exactly_its_profile_categories` `[P]` | ☑ |
| Offense normal missing | built | subject `Goal Line Run`, "No custom play in the game plan." | `test_offense_normal_missing` | ☑ |
| Each special category needs a custom play in its own slot | built | covered by its slot only; else subject the special's name, "No custom play in the game plan." | `test_special_category_needs_a_custom_play_in_its_slot` `[P]` | ☑ |
| Stock-only special not enough | built | missing (custom required) | `test_special_stock_only_is_not_enough` | ☑ |
| Defense: a category it cannot use is skipped | built; each Middle and Right pass, Run Clock, each random; no play at all | no issues | `test_category_defense_cannot_call_is_skipped` `[P]` | ☑ |
| Defense: a pass play backs its one category | built; Pass Long and the invalid Pass Long Middle, a Pass Long play | no issues | `test_defense_pass_play_backs_its_one_category` | ☑ |
| Defense: Pass Long missing, beside the invalid Pass Long Middle | built, 0x07 + 0x08 | one issue `Pass Long`, category 0x07 | `test_missing_defense_pass_is_reported_once` | ☑ |
| Defense normal / special missing | built | `MISSING_NORMAL` (GLpass) / `MISSING_SPECIAL` (FG/PAT) | `test_defense_normal_missing` / `test_defense_special_missing` | ☑ |
| User Specific play covers nothing | built | RM still flagged | `test_user_specific_normal_play_covers_nothing` | ☑ |
| Clock / random skipped | built | no issues | `test_clock_and_random_categories_are_skipped` | ☑ |
| Category used from weight 1, not at weight 0 | built | GLR flagged at 1 only | `test_category_is_used_from_weight_one` `[P]` | ☑ |
| Multiple issues sorted (normal then special) | built | ascending categories | `test_multiple_issues_sorted_normal_then_special` | ☑ |
| PAT-only category checked | built | FG/PAT flagged | `test_pat_only_category_is_checked` | ☑ |
| A category a PAT cannot use, used by PATs only, is skipped | built, both sides; Punt, Fake Punt Run, Fake Punt Pass; no custom special play | no issues | `test_category_a_pat_cannot_call_is_skipped_when_only_pats_use_it` `[P]` | ☑ |
| The same category used by a situation is still checked | built, both sides; Punt in every situation and PAT | Punt missing | `test_category_a_pat_cannot_call_is_still_checked_for_a_situation` `[P]` | ☑ |
| Fully compatible | built | empty | `test_fully_compatible_returns_empty` | ☑ |

## diff.py — `diff_profiles`
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Identical → empty | built | `is_empty` | `test_identical_profiles_have_empty_diff` | ☑ |
| Profile type recorded, both sides | built | side preserved | `test_profile_type_recorded` `[P]` | ☑ |
| FG range / audibles / sub change | built | one `ScalarChange` each: `FG range` / `Audibles` / `Quarterbacks out/in` | `test_field_goal_range_change` / `test_audibles_change` / `test_substitution_change` | ☑ |
| Stop-clock change | built | the one `SituationChange`: number 8, label `>5 1st 0-1 DEF5-35 Ahd8+`, `stop` `Stop clock` No -> Yes | `test_situation_stop_clock_change` | ☑ |
| Weight-only / category / multi-slot | built | the one `SituationChange` with its `SlotChange`s | `test_situation_weight_only_change` / `_category_change` / `_multiple_slot_changes` | ☑ |
| Unchanged excluded | built | only changed kept | `test_unchanged_situations_excluded` | ☑ |
| PAT change | built | the one PAT `SituationChange`: number 7, label `>5 Ahd1`, no `stop` | `test_pat_change` | ☑ |
| Combined counts | built | profile + situation | `test_combined_changes_counts` | ☑ |
| Cross-side raises | built | "Cannot compare a.prf (offense) with b.prf (defense)." with both paths; "Cannot compare offense with defense." with one or none | `test_type_mismatch_raises` `[P]` | ☑ |
| N-constant guard | built | sit 8 game state + baseline | `test_situation_n_game_state_and_baseline` | ☑ |

## display.py — labels
| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Category label, every category of each side | code | offense caps, defense words with the pass directions collapsed; a category without a label → its name | `test_category_label_of_every_category` `[P]` | ☑ |
| Category name, every category of each side | code | the profile's names; defense names Pass Long, Pass Medium and Pass Short by depth alone, and a category it cannot use in full; one past the last → `0x1B` | `test_category_name_of_every_category` `[P]` | ☑ |
| Situation label, every situation | every walked game state | its five bucket labels in order | `test_situation_label_of_every_situation` | ☑ |
| PAT label, every PAT situation | every walked PAT game state | its two bucket labels | `test_pat_label_of_every_pat_situation` | ☑ |
| Sub label, every group | str | `OL` … `K` | `test_sub_label_of_every_group` | ☑ |

## writer.py — `ProfileWriter.apply`

Input: source → target, the test profiles in `data/` and `../fbpro98_profile/data/`. OFF1-AUD is OFF1 with audibles on. A source is TST-OFF2 / TST-DEF2 (`src OFF` / `src DEF`) with hand-written values patched in at the docs/formats/prf.md offsets: every substitution pair, the field goal range (31 / 35), the PAT table and the named situations, plus audibles on for defense; then every situation still equal to the target's gets its stop clock flipped. So a source differs from its target in every part a copy can take, and a copy that takes more than asked shows. Expected: literals read from the targets' bytes and the patched-in values (subs, FG range, named situations and PAT situations), and the whole result against the files' bytes decoded per docs/formats/prf.md; which situations a 4th-down or goal-line copy takes comes from the prf.md layout, worked out in the test.

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| stop-clock: replace all (weights kept) | src OFF → OFF1-AUD | every situation's bit copied, weights kept (sit 908, 1023, 1041, 1513) | `test_copy_stop_clock_replaces_every_situation` | ☑ |
| stop-clock idempotent | OFF1 → OFF1 | target's bytes | `test_copy_stop_clock_idempotent_when_source_equals_target` | ☑ |
| No flags → target unchanged | src OFF → OFF1-AUD | target's bytes | `test_copy_no_flags_returns_target_unchanged` | ☑ |
| stop-clock on defense | src DEF → DEF1 | bits copied (sit 1146, 1398) | `test_copy_stop_clock_works_on_defense` | ☑ |
| sub-percent: replaces only the substitutions | src OFF → OFF1-AUD | all 8 patched pairs copied; FG 36, situations, PAT kept | `test_copy_sub_percent_replaces_only_substitutions` | ☑ |
| `apply` writes neither file | src OFF → OFF1-AUD copy | both files' bytes unchanged | `test_apply_writes_neither_file` | ☑ |
| field-goal-range: replaces only the range | src OFF → OFF1-AUD | FG 31 copied, situations kept | `test_copy_field_goal_range_replaces_only_the_range` | ☑ |
| fourth-down only / on defense | src OFF → OFF1-AUD / src DEF → DEF1 | only 4th-down situations copied whole (sit 908 / 1398) | `test_copy_fourth_down_copies_only_fourth_down_situations` / `_works_on_defense` | ☑ |
| goal-line only, both inside-5 buckets | src OFF → OFF1-AUD | only <DEF 5 and <OFF 5 copied whole (sit 1513, 1041) | `test_copy_goal_line_copies_only_goal_line_situations` | ☑ |
| fourth-down / goal-line / both slot counts | src OFF → OFF1-AUD | exactly 630 / 840 / 1260 situations changed, those of the prf.md layout, copied whole | `test_copy_fourth_down_and_goal_line_slot_counts` `[P]` | ☑ |
| pat-logic: replaces only the PAT table / on defense | src OFF → OFF1-AUD / src DEF → DEF1 | PAT table copied (PAT 1, 7 / 1, 60); subs, FG, situations kept | `test_copy_pat_logic_replaces_only_the_pat_table` / `_works_on_defense` | ☑ |
| PAT untouched without the flag | src OFF → OFF1-AUD, stop clock only | PAT 1, 7 kept | `test_copy_without_pat_logic_leaves_pat_situations_alone` | ☑ |
| Combined flags independent | src OFF → OFF1-AUD | subs, FG 31 and 4th downs copied; rest kept | `test_combined_flags_apply_each_independently` | ☑ |
| fourth-down + stop-clock combine | src OFF → OFF1-AUD | bit on every situation, 4th downs whole | `test_fourth_down_and_stop_clock_combine_cleanly` | ☑ |
| Side mismatch raises before any copy | OFF1↔DEF1, no flags | `ProfileTypeMismatchError` with both types, "<target>: Cannot copy from <source> (offense) to a defense profile." | `test_mismatch_raises_before_any_copy` | ☑ |
| Side mismatch onto offense | DEF1→OFF1 | "… (defense) to an offense profile." | `test_mismatch_onto_offense_says_an` | ☑ |
