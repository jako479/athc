# scheduler — Test Matrix: Phase 1 (Matchups)

Cases for `matchup_builder.py`, in `test_matchups.py`. Convention in [../../../docs/design/testing-unit.md](../../../docs/design/testing-unit.md). Design: [scheduler-phase-1-matchups.md](../../../docs/design/scheduler-phase-1-matchups.md).

Every row runs for each distinct league (two divisional standings variants, the conference league) unless noted. Status: ☑ covered · ☐ no test yet. The phase-1 solve is multithreaded and fast (about 2 s at worst), so every row runs in the default suite. Expected pairs, counts, ranks and targets are written by hand from conftest's tables, never read from athc's league or builder code.

### Structure
| Case | Expected | Test | Status |
|---|---|---|---|
| Total inventory | `weeks × 9` pairings, `weeks` per team | `test_inventory_totals` | ☑ |
| Divisional twice, conference once, non-conference ≤ once | per pair | `test_divisional_twice_conference_once_nonconference_at_most_once` | ☑ |
| Non-conference degree | distinct opponents per team: 5 (4-team division) or 4 (5-team division) of 16 weeks; 4 of the conference league's 12 | `test_nonconference_degree_matches_the_league` | ☑ |
| Canonical pair ordering | (lower-metro, higher-metro) | `test_inventory_uses_canonical_pair_ordering` | ☑ |
| Deterministic | same inventory each run | `test_inventory_is_deterministic` | ☑ |
| Fewer weeks (no divisions) | 10 weeks: 2 non-conference games per team | `test_fewer_weeks_give_fewer_nonconference_games` | ☑ |

### Solver
| Case | Expected | Test | Status |
|---|---|---|---|
| Shared solver setup | phase 1 runs `make_solver` with its seed, `phase1_time_limit` and workers (once, one league) | `test_solve_runs_the_shared_solver_with_its_seed_time_limit_and_workers` | ☑ |
| Solve through the helper | phase 1 solves through `run_solver` | `test_solve_goes_through_the_solve_helper` | ☑ |
| Default width | no `workers` given → `DEFAULT_SOLVER_WORKERS` (multithreaded) | `test_solve_defaults_to_the_pinned_worker_count` | ☑ |
| Config reaches phase 1 | the scheduler passes `solver_workers` and `phase1_time_limit` | `test_scheduler_runs_phase_1_with_the_configured_solver_workers` | ☑ |
| `"auto"` resolved once | both phases run fast threads minus 2; the result carries the count | `test_scheduler_resolves_auto_workers_once_and_returns_the_count` | ☑ |
| `[phase1]` reaches phase 1 | the scheduler passes `difficulty_slope` and `random_nonconference` | `test_scheduler_passes_the_phase1_settings_to_phase_1` | ☑ |

### Fixed non-conference games
| Case | Expected | Test | Status |
|---|---|---|---|
| Fixed pairs | the 17 same-place pairs (divisional leagues) or Oklahoma–Texas, the one cross-conference rivalry (conference league); canonical; all in the inventory | `test_fixed_pairs_are_same_place_pairs_and_cross_rivalries` | ☑ |
| Same-place rule | each place vs the same place in every other-conference division that has it: the 17 pairs; cross-conference; none without divisions | `test_same_place_pairs_match_the_divisions` | ☑ |
| Two 4-team + two 5-team divisions | 17 pairs | `test_same_place_pair_count_for_two_4_and_two_5_team_divisions` | ☑ |
| Fixed degree per team | 2 for places 1-4, 1 for the 5th places (Las Vegas, Seattle); 1 for Oklahoma and Texas, 0 for the rest of the conference league | `test_fixed_pair_degree_follows_the_places` | ☑ |
| Standings drive the pairs | division place used, not conference rank: the 17 pairs of the test's own finishes | `test_fixed_pairs_follow_division_standings_not_rank` | ☑ |

### Difficulty line
| Case | Expected | Test | Status |
|---|---|---|---|
| Teams near their target | each team's opponent rank sum within 4 of its target (5 a game, plus slope × (rank − 5) over the 4 tilted games) at slope 0 / 1.8 / 2.5 | `test_difficulty_is_near_line_target` | ☑ |
| Difficulty ordered by rank | top seed's avg < bottom's, both conferences | `test_orders_difficulty_by_conference_rank` | ☑ |
| Slope changes the matchups | at slope 2.5 vs 0, each conference's best team gets harder opponents and its worst team easier ones | `test_slope_changes_the_matchups` | ☑ |
| Target sums | ranks 1/5/9: 10/20/30 over 4 games, 15/25/35 over 5; 0 flat; symmetric; rising with rank | `test_difficulty_target_sums` | ☑ |
| Extreme slopes (-5, 20) | a full inventory; the solve gets as close as it can | `test_extreme_slopes_still_build_a_full_inventory` | ☑ |

### Random non-conference games
| Case | Expected | Test | Status |
|---|---|---|---|
| Inventory and fixed pairs | full inventory; every fixed pair kept; the non-conference degrees above | `test_random_nonconference_keeps_the_inventory_and_fixed_pairs` | ☑ |
| Same seed | the same non-conference games | `test_random_nonconference_repeats_for_a_seed` | ☑ |
| Any worker count | 1 and 4 workers give the same games for a seed | `test_random_nonconference_repeats_at_any_worker_count` | ☑ |
| Other seeds | seeds 0-2 do not all give the same games | `test_random_nonconference_changes_with_the_seed` | ☑ |
| Slope ignored | slope 0 and 2.5 give the same games | `test_random_nonconference_ignores_the_slope` | ☑ |

### Error
| Case | Expected | Test | Status |
|---|---|---|---|
| CP-SAT drops a forced pair / unfilled slots / infeasible model | raises | — | ☐ |

## Gaps

Untested: the forced-pair / totals / infeasibility error paths (hard to trigger without mocking the solver). The CLI maps a `SchedulerError` to exit 1 (`test_cli.py`).
