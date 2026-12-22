# check-ppp

Check coaching profiles (`.prf`) against their game plans (`.pln`), as the
league file pairs them: each file against the league rules, and each pair for
how it fits. Replaced `profile check --gameplan`.

Usage, where the files come from, what it checks, lines and exit codes:
[usage/check-ppp.txt](../usage/check-ppp.txt).

## Code

`src/athc/cli/check_ppp.py` is a leaf command. It takes nothing from
`gameplan check` or `profile check` but the finding-line layout they all
share (`src/athc/cli/_findings.py`): reading, rules loading, pairing and
reports live in it. Which team, and where its files are, comes from the
shared team layer `src/athc/cli/_team.py` (the league files, the team
resolver, each team's files and where each one is, and the team checks and
lines the commands share). It uses the `profile`,
`gameplan`, `fbpro98_lg2` and `fbpro98_lge` libraries and the gameplan
group's `build_pool`. Tests: `tests/integration/test_check_ppp.py`.

- The cross-check runs only when the league's profile rules turn it on
  (`[gameplan_compatibility] require_all_profile_categories_in_gameplan`);
  only then does a clean profile's line say `game plan compatible`. It gets
  the game plan as its play files make it (`loaded_gameplan`,
  [gameplan.md](gameplan.md#check)): each play's category from its play file,
  plays that do not fit their slots left out.
- Where a folder holds any of a team's files (a folder given, `ppp_path` or
  a league location), each of the team's files missing there is its own
  `FAIL`, counted as checked and failed, and its partner is checked alone.
- A file two pairs share is reported once (`Seen`): a game plan its own
  report or its missing line, a profile that is missing or unreadable its
  one `FAIL`. A readable profile is reported with each game plan, since each
  report holds its own cross-check.
- In a folder given or `ppp_path`, a folder that holds none of a team's
  files is passed over. A team with no file in the whole folder (the whole
  tree with `-r`) is one `FAIL` for the folder; with `--all-teams` those
  teams are one `WARN` line and a tally field instead.
