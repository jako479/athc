# TODO

## Upcoming release

- [ ] athc: refactor the TODO list
- [ ] athc: refactor the CHANGELOG
- [ ] scorebug: simplify AI-driven test: use installed game, reduce steps

## 1.0.0

- [ ] scorebug: PCFL teams' short names, colors, logos, video titles
- [ ] scorebug: standings from the stadium screen, by template matching
- [ ] scorebug: highlight penalties in video processing
- [ ] scorebug: record the score bug with OBS, as a source of its own beside the game; see [docs/design/TODO/scorebug-obs-support.md](docs/design/TODO/scorebug-obs-support.md)
- [ ] scorebug: on Prime, write the down in a team's alternate color when its own reads as black or the two teams look alike
- [ ] scorebug: show a player's stats for the game in a pop-up, as the networks do; see [docs/design/TODO/scorebug-player-stat-pop-ups.md](docs/design/TODO/scorebug-player-stat-pop-ups.md#to-start)
- [ ] scorebug: player stat pop-ups beyond the game's own stats, such as season averages and stats by half, drive or third down; see [docs/design/TODO/scorebug-player-stat-pop-ups.md](docs/design/TODO/scorebug-player-stat-pop-ups.md#for-later)
- [ ] scorebug: completely rewrite game detection for YouTube and the game; see [docs/design/TODO/scorebug-rewrite-game-detection.md](docs/design/TODO/scorebug-rewrite-game-detection.md)
- [ ] scorebug: count on with our own clock over the scoreboard while its game clock or play clock cannot be read; see [docs/design/TODO/scorebug-own-clock-over-the-scoreboard.md](docs/design/TODO/scorebug-own-clock-over-the-scoreboard.md)
- [ ] scorebug: style images in a folder per season, starting with 2026
- [ ] scorebug: modern icons for each team, by broadcaster and season
- [ ] scorebug: shortcut to cycle each team's icons
- [ ] scorebug: standings and playoff seed from the league files
- [ ] scorebug: down and distance from the play results text
- [ ] scorebug: try it on a Discord stream; its window may not have "Discord" in the title
- [ ] scorebug: swap the modern logos for ones cut from real broadcasts
- [ ] athc: File Explorer context menu integration
- [ ] standings, fpi: league setting for the PCFL's league-wide wild cards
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
- [ ] athc: rename path parameters to the `<something>_dir` convention (`play_path`, `league_path`, ...)
- [ ] RELEASE!!!
  - [ ] upload installer to Google Drive
  - [ ] post in forum
  - [ ] send email

## 2.0.0

- athc: PCFL team art — give the college teams their own end zones, logos, helmets and banners; see [docs/design/TODO/pcfl-team-art.md](docs/design/TODO/pcfl-team-art.md)
- athc: stat corrections — fix stats the game records wrong in `<league>.dat`; see [docs/design/TODO/game-stats-correction.md](docs/design/TODO/game-stats-correction.md)
- gameplan: set-normals checks the resulting game plan and, if it fails, asks for confirmation before replacing
- athc: tests: remove the help description length test (`test_description_fits_the_range`)
- playpool: add a `playpool find-play` command
- playpool: add a `playpool show` command
- convert-pdb: change the data to a table so it's easy to filter data by value, such as by YPC
- gameplan-check: rule for excluded files [ME ONLY?]
- playpool-check: check that each play's name matches its play category
- playpool-check: count plays by file name type
- libraries: game-specific library under gameplan, profile, play, etc. with common categories??
- athc: tests: add ruff's `PT` rule group (pytest style); 117 findings today, 111 auto-fixable under `--unsafe-fixes`
- autocontinue: work with Dean to determine usability requirements
- profile: revisit edit\copy options
- generate-schedule: review and simplify the ruleset — 50 `[phase2]` keys, some redundant; consider simple vs. full ruleset switch. Reasoning and plan in [STATUS.md](STATUS.md)
- generate-schedule: quirk budget — allow a few rare NFL-style one-offs per season; see [docs/design/TODO/quirk-budget.md](docs/design/TODO/quirk-budget.md). Do the ruleset simplification first
