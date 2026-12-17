# TODO

## 1.0.0

- [ ] autocontinue: add a static image test with the game full screen
- [ ] For each subpackage: run a code review specifically on the tests to find: gaps, non-ideal source data and goldens, and non-ideal test patterns.
  - [ ] autocontinue
  - [ ] fbpro98_standings
  - [ ] fbpro98_stats
  - [ ] pdbtoexcel
  - [ ] scheduler
- [ ] athc: go through all messages, warnings and errors for each command — messages name the file and line number, then say the problem in plain words; see [docs/design/TODO/logging-updates.md](docs/design/TODO/logging-updates.md)
- [ ] athc: create a fancy project README for GitHub
- [ ] athc: make an HTML user guide for the release
- [ ] athc: go through and clean up the project README, STATUS and WORKLOG
- [ ] gameplan: `replace-play` takes a list of play/replacement pairs to swap in one run, through an option that reads a file (`-` for the console), which makes both positionals optional
- [ ] check-ppp: league plan and profile names
- [ ] convert-pdb: add clear sort instructions on Options page
- [ ] athc: rename path parameters to the `<something>_dir` convention (`play_path`, `league_path`, ...)
- [ ] RELEASE!!!
  - [ ] upload installer to Google Drive
  - [ ] post in forum
  - [ ] send email

## 2.0.0

- athc: stat corrections — fix stats the game records wrong in `<league>.dat`; see [docs/design/TODO/game-stats-correction.md](docs/design/TODO/game-stats-correction.md)
- gameplan: set-normals checks the resulting game plan and, if it fails, asks for confirmation before replacing
- [x] athc: update the file specs and their ImHex patterns from the Sierra source findings; see [docs/research/sierra-source.md](docs/research/sierra-source.md#14-planned-spec-changes)
- athc: document the game behaviors and fix comments and code from the Sierra source findings and the updated specs; see [docs/research/sierra-source.md](docs/research/sierra-source.md#15-other-planned-changes)
- athc: tests: remove the help description length test (`test_description_fits_the_range`)
- standings: add a playoff race setting that describes what needs to happen for a team to make the playoffs
- playpool: add a `playpool find-play` command
- playpool: add a `playpool show` command
- athc: list the players who show P-1 but will still be injured for the next game after weekly healing; chart in [game behavior](docs/research/fbpro98-game-behavior.md#p-1-that-stays-injured)
- convert-pdb: Total Stats filtering (from pnfl's TODO): remove filtering via script? add filtering to config? convert to a table for filtering (greater-than, less-than)?
- gameplan-check: rule for excluded files [ME ONLY?]
- playpool-check: check that each play's name matches its play category
- playpool-check: count plays by file name type
- libraries: game-specific library under gameplan, profile, play, etc. with common categories??
- athc: tests: add ruff's `PT` rule group (pytest style); 117 findings today, 111 auto-fixable under `--unsafe-fixes`
- autocontinue: work with Dean to determine usability requirements
- profile: revisit edit\copy options
- generate-schedule: review and simplify the ruleset — 50 `[phase2]` keys, some redundant; consider simple vs. full ruleset switch. Reasoning and plan in [STATUS.md](STATUS.md)
- generate-schedule: quirk budget — allow a few rare NFL-style one-offs per season; see [docs/design/TODO/quirk-budget.md](docs/design/TODO/quirk-budget.md). Do the ruleset simplification first
