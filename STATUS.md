# Status

Where things stand now, per component: what is in, how it is laid out, what
is open, and the decisions behind it. The details of a change live here, not
in CHANGELOG.

Updated 2027-01-02. Task list: [TODO.md](TODO.md). History:
[WORKLOG.md](WORKLOG.md). Detail: [docs/](docs).

Game plan, profile and league tools for Front Page Sports Football Pro '98.
Twelve commands are in. 0.1.0 (2026-12-11) is the first release; 1.0.0
(2026-12-19) is the latest.

All non-scheduler work was committed in one batch on 2026-07-19, so git dates
for it are not when the work happened.

## Commands

```
athc autocontinue               DONE
athc check-ppp                  DONE
athc config edit                DONE
athc config get                 DONE
athc config path                DONE
athc config reveal              DONE
athc config set                 DONE
athc convert-pdb                DONE
athc fpi                        DONE
athc gameplan check             DONE
athc gameplan create            DONE
athc gameplan find-play         DONE
athc gameplan list-normals      DONE
athc gameplan list-specials     DONE
athc gameplan replace-play      DONE
athc gameplan set-normals       DONE
athc gameplan set-specials      DONE
athc generate-schedule          DONE
athc injuries                   DONE
athc playpool check             DONE
athc profile check              DONE
athc profile copy               DONE
athc profile diff               DONE
athc scorebug                   DONE
athc standings                  DONE
```

## scorebug

- Field goals and the wind (2027-01-02): every network's bar shows a tab with
  the distance before a field goal, and CBS, FOX and NBC the wind, all with
  their network's own motion, measured on real games. A caller sets
  `field_goal` and `wind` on a `Display`; nothing does yet, as a field goal is
  not told from the picture before the kick. Each network has a file of its
  own in `src/athc/scorebug/kick/`. On TV only NBC shows the wind on a kick.
- The whole scoreboard (2027-01-01): the yard line and whose it is, the wind, and
  each team's situation number are read and kept with the down and the clock,
  for later. Nothing shows them yet. The points per quarter are not read any
  more: the score counts if both totals are clear, which also reads half-drawn
  scoreboards.
- The log (2027-01-01) has one line for each video, with its address, and then
  only what was missed, could not be read or was wrong, with the time in the
  video and in the game. Why a score bug hid, each score and the clocks that
  were hard to read are not in it any more.
- Nothing waits for the reading (2027-01-01): the capture only copies each
  picture, one thread reads the copies, and another one the long texts: the
  results of a play, a penalty and the stadium screen. Before, reading the
  results stopped everything for 75 ms and more, and a scoreboard that was
  up for 20 to 100 ms meanwhile was missed, mostly after punts and turnovers.
  One look at the results is enough now, also when they are gone, and they
  tell the points of a touchdown, a good field goal and an extra point.
- After a time-out (2027-01-01) the down and the ball stay if the second
  scoreboard is not clear. FLAG also goes if the scoreboard was missed.
- Quarters (2027-01-01): the referee's "End of quarter", "End of half" and
  "End of regulation time" set our clock to 0:00, and it stays there. The box
  "chooses to receive" starts the 1st quarter, the 3rd and overtime at 15:00,
  with the kicker's ball. The scoreboard starts the others. Before, the end
  of a play at 0:00 went to the next one by itself, which showed the 3rd
  quarter before halftime and overtime after the last play.
- Half-drawn scoreboards (2027-01-01): what is clear on one counts also if its
  score is not.
- Scores (2027-01-01): every score that is read counts at once. A lower one
  had to be read twice, so a game that was played again kept its old score
  past the first scoreboard.
- Touchdowns (2027-01-01): every network's bar gives way to that network's own
  TOUCHDOWN, in the team's colors, and comes back. Then its points change. A caller
  sets `touchdown` on a `Display`; nothing does yet. Each network has a file of its own in
  `src/athc/scorebug/touchdown/`.
- Pictures (2027-01-01): `docs/images/scorebug` has a folder for each network,
  one for the colors, and a README that lists every picture. `redraw.py` draws
  all that show ours, the CBS games and the flags as well, in about a minute.
- Team colors (2027-01-01): with the modern logos each network's bar has that
  network's own colors, measured on its real score bug of 2026, with its
  white teams on CBS and NBC. On CBS one of two teams that are too alike
  changes its color, and the Bengals and the Browns are in their dark color
  at home: the rule was tried on the 82 games of CBS without a
  throwback, and the cutoffs fit those. What was not seen on a network is a
  guess, marked in `teams.py` and on the sheet `colors/network-colors.png`.
- New scores (2027-01-01): every network's bar changes the points its own way,
  measured on real 2026 games, such as a "+3" that grows or numbers that roll.
  A `Display` with more points is enough. Each network has a file of its own
  in `src/athc/scorebug/new_score/`. Two points were not seen on NBC, ESPN and
  the World feed, and a safety only on CBS: those go like any other score.
- Flags and penalties (2027-01-01): every network's bar shows a flag its own
  way, then names the penalty and the player and highlights the guilty team,
  all animated as on TV. A caller sets `flag` and `penalty` on a `Display`,
  with whatever is known. Each network has a file of its own in
  `src/athc/scorebug/penalty/`.
- Where team records come from (2026-12-31): each team's wins, losses and
  ties before the game that shows come from the league's `.lge`, found by the
  season and week of the video's title or else by the two teams and who is at
  home, and counted by the standings library's `weekly_standings`. Where the
  file has no answer they are read from the stadium screen by template
  matching, both together, as both teams have played as many games. The file
  wins where both have them. An unknown record is `None`, and an empty text
  in `Display`. `athc.toml`, `league.toml` and the `.lge` are only read;
  trouble with them is a `WARN`. Checked on real league files and on
  YouTube's pictures from 144p to 1080p, not on a stream in Discord or on
  the game's own window.
- `athc scorebug` (2026-12-31): a network-style score bug over the game
  itself, or over a video of it on YouTube or in Discord: the score,
  quarter, time, timeouts, down and distance, in plain text or as the bar
  of CBS, FOX, NBC, Prime, ESPN, Netflix or the world feed. A video and the
  game itself are both read from the picture of their window; the game's own
  window tells where its picture is, so nothing is searched there. Every
  window with a game has its own, all at once; keyboard shortcuts change the look
  of the active window's. It runs until Ctrl+C, which ends it with exit code 0.
  It was built as a program of its own and came into athc whole: code,
  pictures, fonts, tests, picture tools and documents.
- Penalties and the new down (2027-01-01): FLAG shows in place of the down
  while the referee has a penalty up, known by the words "please choose:"
  below him. The new down, and the team with the ball, show right after the
  results of the play come up, mostly 0.8 seconds before the scoreboard. Their
  text is read by template matching, with letters trained in athc-experiments
  and lined up by the two buttons below it. Checked on videos of every size
  that the league has: 707 of 720 plays told, none wrong. Where the mouse
  pointer lies on the down or the picture is very blurry, the scoreboard
  tells it as before. The penalty's name, the guilty team and the player are
  read from the box below the referee, and the player's name and position
  come from the two lists in `data/`; what is not clear is left out. Right on
  all six penalties of 48W1 and 48W4. Not tried yet on the game itself or in
  Discord.
- Modern logos (2026-12-31): every team's has its own size and place on every
  network's bar, in `logos.py`, measured on the real score bugs. What was not
  seen there is a guess, and the comments say where. Every one is beside the
  network's own in `docs/images/scorebug/2026/<network>/modern-logos.jpg`.
- Backgrounds (2026-12-31): as the networks have them at the end of the
  season, with CBS's large soft dots and Prime's dark ones.
- Team records (2026-12-31): every network's bar has a place for each team's
  record, where its network has it, and the names and the timeouts make the
  room for it. The drawing is fed them as two texts of `Display`.
- When things run (2026-12-31): the 15 ms loop is gone. Windows' events, the
  pictures, Chrome and the shortcuts wake the app; one timer is set for the
  next change of a clock or a text; fades and animations step at the speed of
  the monitor. Every 100 ms, only with a game, it looks for windows in front,
  and every half second for all that came without an event. At another video
  or tab the score bug is gone at once. Tried on a real window that played a
  clip, not yet on a video in Chrome, in Discord or on the game itself.
- Team names: read by template matching, on the scoreboard, the stadium
  screen and at the coin toss. Every team of the NFL, the PNFL and the PCFL
  is a line of `data/teams.txt`; the templates of the game's letters are in
  `data/templates.npz`. Windows OCR and its seven `winrt` packages are gone.
- As an athc tool: `FILE` or `--league NAME` picks the league for the teams'
  records, and all else has a shortcut; its lines go through athc's console
  into a log of its own, `athc-scorebug.log`, and the details are only there;
  a second one, a league that is named and cannot be read, a wrong name or
  value in its settings file and a missing module are a `FAIL` and exit code 2.
  The package prints nothing itself: `run` takes callbacks and hands them to
  `messages.py`, which its modules and threads speak through.
- Settings: all of them are in a file of its own, `scorebug.toml`, beside
  `athc.toml`: `[shortcuts]`, and the look used last under `[last_used]`.
  The scorebug makes the file, adds a shortcut that is missing from it and
  rewrites only the look. It is not an athc config file: nothing of it is
  in `athc.toml`, and `athc config` does not know it.
- Layout: `src/athc/scorebug/` with `video/`, the command in
  `src/athc/cli/scorebug.py`, the tests in `tests/unit/scorebug/` with their
  frames and clips in `data/`, the picture tools in
  `tools/scorebug/` and their pictures in `docs/images/scorebug/`.
- Tests: `tests/unit/scorebug` (3,431), `tests/integration/test_scorebug.py`
  for the command, and `tests/ai_driven`, a test on two games and two
  YouTube videos that is run by hand. The hand-run test passed on
  2026-12-31, before the game's own window was read by its picture: that has
  not been tried on real windows. The installer's Sandbox test has not been
  run since the move.
- Open: fourteen entries in [TODO.md](TODO.md), four with a design in
  `docs/design/TODO/`.
- Design: [docs/design/scorebug.md](docs/design/scorebug.md); a new season
  and a new color: [scorebug-new-season.md](docs/design/scorebug-new-season.md),
  [scorebug-team-colors.md](docs/design/scorebug-team-colors.md).

## fpi

- `athc fpi` (2026-12-18): an ESPN-style Football Power Index page from the
  league's current `.lge` and `.dat`, written and opened as the standings
  page is (`fpi.html` by default; no console output, so `-` is refused).
  Two tabs, every column sortable on a click. FPI: each team's
  FiveThirtyEight Elo rating as points against an average team, its rank
  and trend, the offense's and defense's parts, and the ranks of the
  schedule played and left. Projections: the projected record, and from
  10,000 seasons drawn the chance to make the playoffs, win the division,
  reach each later round and win the last. ESPN's Efficiencies tab and its
  ST and AVGWP columns are left out: they need play-by-play data. A round
  the league file does not name yet is paired best seed against worst, which
  is only checked against the PNFL's bracket. Once the file names the field
  and plays its games, the page follows the file, however the field splits
  between the conferences (the PCFL's does not split evenly). Docs:
  [fpi.md](docs/design/fpi.md).

## injuries

- `athc injuries` (2026-12-18): one team's injured players as a table, each
  one's status now and after the next weekly healing, from the league's
  `.lge` and `.pyr` and the game's `injury.dat` in the `path` folder. The
  rules are Sierra's and the manual's; more than 20 weeks out shows as 20,
  as on the game's screen. The team helpers now take the `.lge` alone, so
  the command needs no `.lg2`. Docs: [injuries.md](docs/design/injuries.md).

## standings

- Team column one width (2026-12-18): 165 pixels on every tab of both
  pages, Rankings included, a name too long for it cut off with an
  ellipsis and shown whole on hover; each table is now as wide as its
  columns.
- Number columns one width (2026-12-18): 50 pixels on Standings,
  Expanded, Vs. Division and Playoff, with W, L and T 34. Sized by
  their own text, T came out narrower than W and L.
- Sortable columns (2026-12-18): the columns ESPN's standings sort by
  sort on a click: W, L, T and PCT on Standings, Expanded and
  Vs. Division, and PF, PA, DIFF and STRK on Standings; none on Playoff.
  PLAYOFF %, which ESPN's standings do not have, sorts too, and its
  glossary line is the one ESPN's power index gives PLAYOFF%.
  The best comes first, and every section of a table sorts together. The
  sorting script and rules are the shared frame's, the ones the fpi page
  uses. The glossary uses ESPN's own words for REASON and the
  Vs. Division columns.
- Heading tooltips (2026-12-18): hovering over a column's heading shows
  its glossary line, as on ESPN. The shared frame adds them, so the fpi
  page has them too; its glossary now uses ESPN's own wording and capitals
  wherever they hold.
- Tables shrink (2026-12-18): each tab's table width is now the most it
  takes; in a narrower window the table shrinks with it, down to what its
  columns need. The rule is in the shared frame, so the fpi page has it
  too.
- Glossary (2026-12-18): an entry never splits across the glossary's
  columns; a long one wraps inside its own. The rule is in the shared
  frame, so the fpi page has it too.
- Shared with `athc fpi` (2026-12-18): the page's frame (style rules, tab
  bar, table, glossary) is `standings/frame.py`, and the command's steps
  around the page (the `OUTPUT` check, reading the `.lge` and `.dat`, the
  `FAIL` line for a `.dat` that does not fit, writing and opening) are
  `cli/_page.py`. The page and the command are unchanged. `elo.ratings`
  can stop after a number of weeks.
- Rankings tab (2026-12-18): the page's last tab lists every place, 1 to
  the last, a team at each place nothing left to play can change, for the
  draft order. It shows once the regular season is over: the teams out of
  the playoffs first, then each playoff round's losers as it is played.
  The rule is the standings library's `known_rankings()`.
  It replaces a planned `athc rankings` command that never shipped.
- Page by default (2026-12-18): `athc standings [OUTPUT]` writes and opens the
  page, `standings.html` in the current folder by default; a name with no
  extension gets `.html`, any extension but `.html` or `.htm` is a usage
  error, an existing page is replaced. `-` prints the division standings in
  the console. `--html` and `--view` are gone, and with them the rankings
  view, whose places stayed blank until nothing could change them.
- Standings page (2026-12-17): the console shows the division standings
  with `PLAYOFF %`; `--view rankings` stays, the `standings` and `division`
  views are gone. `--html FILE` writes and opens an ESPN-style page:
  Standings, Playoff, Expanded and Vs. Division tabs,
  League/Conference/Division buttons, ESPN's marks, SOS, SOV, REASON,
  surface, overtime and division records, and with two weeks left a Playoff
  Picture tab: the teams clinched and eliminated and what each team needs.
  Chances come from FiveThirtyEight's Elo, every team starting equal, no
  home edge: exact with at most 12 games that matter left, else 10,000
  seasons and marks from sound bounds.
- One rule set (2026-12-11): no `--method`; the game's tie-breakers only.
  `--view standings` (default, the game's screen), `rankings` (1 to N, a
  place shown once nothing left to play can change it), `division` (ESPN's
  tab); the conference view is gone.
- Net touchdowns (2026-10-22): the command reads the league's `.dat` beside
  its `.lge` and passes one touchdown record per team to the library; net
  touchdowns are the last step before the coin toss in the division and
  conference orders. A missing or broken `.dat`, or one that does not fit
  the `.lge`, is a `FAIL` naming the `.dat`.
- `athc standings` (2026-10-13): the league's standings as played so far,
  from its current `.lge`; one fixed coin toss. Docs:
  [standings.md](docs/design/standings.md).

## athc

Umbrella concerns: CLI, config, logging, docs, project tooling, install.

### Shared code (2026-12-18)

- Five pieces of code that were written out several times each live in one
  place: W-L-T % and what a tie is worth (`wlt_percentage` in
  `fbpro98_standings`), a normal slot's `group-column` name
  (`normal_slot_label` in `fbpro98_gameplan`), reading a TOML file and
  checking a value's kind (`athc/tomlfile.py`) with the rules-file loading on
  top (`athc/rulesfile.py`), a situation's weighted categories
  (`CategoryWeights.categories_with_weight` in `fbpro98_profile`) and a
  schedule's games by week (`Schedule.games_by_week`). Nothing athc does,
  prints or writes changed.

### Game text (2026-10-27)

- Every text field of a game file (team, player and play names, file names)
  goes through `athc/gametext.py` in the Windows ANSI code page, strict both
  ways: a byte the code page lacks makes the file invalid on read, a
  character it lacks is a `validate()` error
  ([architecture.md](docs/design/architecture.md#file-libraries)).
- athc runs on Windows only: the code page is Python's `mbcs` codec, which
  exists only there.
### Release docs

- Command guides (2026-12-11): each follows the usual command-page order:
  usage, description, arguments, options, examples, settings, exit codes,
  what to do when something goes wrong, see also. A group's guide starts
  with its subcommands. No guide lists the lines a command prints.
- `docs/usage/` (2026-12-10): README.txt (install, setup with `athc config
  set`, getting started, the four status words, exit codes, settings,
  upgrade, uninstall, troubleshooting, getting help) and one file per
  command. Patterned on the pdf-converter release docs and clig.dev.
- No per-message reference in the README: every message names its file and
  says the problem itself (clig.dev), so it explains only OK, SKIP, WARN and
  FAIL.
- Changelog (2026-12-19): `docs/usage/CHANGELOG.txt` ships from 1.0.0:
  plain text, written for coaches, one entry per version with only the major
  changes, grouped Keep a Changelog style; the steps are in
  [release.md](docs/release.md). 0.1.0 shipped none, since a first release
  has nothing to compare against. CHANGELOG.md is gone.
- USAGE_ORIGINAL.txt is gone (help from a version never released).

### CLI and help (1.0.0)

- `athc.cli` exports (2026-10-26): `resolve_team`, `team_not_set` and
  `TEAM_KEY` are public there, so another package uses the team layer
  without importing `athc.cli._team`.
- CLI tests reviewed (2026-10-23): the team plans and profiles in the test
  data are the test set; shared path and team handling is tested once; every
  batch command's bug-in-one-file path is covered; the packaging checks run
  the installed `athc` script.
- Help wording (2026-10-18): `use '-' for stdout` / `stdin`; every default as
  `(default: ...)`; commands and settings named in help in single quotes; an
  option that overrides a setting never states its value. Rules:
  [docs/design/architecture.md](docs/design/architecture.md#cli).
- `OUTPUT` (`convert-pdb`, `list-normals`, `list-specials`) takes a file or a
  folder, and a name with no extension gets the command's; `generate-schedule`
  takes `OUTPUT_FOLDER`. Rules:
  [docs/design/architecture.md](docs/design/architecture.md#output-files).
- Every command's help is in one style, Click's own (8.5): `[OPTIONS]` then
  UPPERCASE placeholders, a line per argument, a summary of 55 characters or
  fewer, a description of one to four lines, one to six examples. Rules:
  [docs/design/architecture.md](docs/design/architecture.md#cli).
- athc expands wildcards itself (Click's Windows expansion is off), and a name
  that exists is never a wildcard.
- Your team: `team` and `ppp_path` in `league.toml`, `--team NAME` for one
  run, and the keys `off1`, `def1`, `off2`, `def2` for its four game plans or
  profiles, shared by check-ppp, gameplan, profile and convert-pdb
  (`athc/cli/_team.py`); `injuries` uses `team` and `--team` too.
- Usage errors end with a period, added in the one place.

### Console, run log and errors

- Own logs (2027-01-01): `athc scorebug` and `athc autocontinue` each have a
  log file of their own, `athc-scorebug.log` and `athc-autocontinue.log`,
  beside `athc.log`, which every other command keeps. They run for hours, and
  an open log cannot be rotated by another athc. Their details, such as the
  scores and the clicks, are in the log only, written with the logger; the
  console logs every line it prints, as before.
- Check lines (2026-12-12): every line under a file in `profile check`,
  `gameplan check` and `check-ppp` reads subject, `error` or `warning`,
  message, columns lined up per file (`athc/cli/_findings.py`). Every count
  in athc's output reads singular or plural (`athc/plural.py`), never `(s)`.
- Config messages (2026-10-15): every settings and rules file reports each
  unknown section or key and each bad value in one plain form
  (`Unknown section 'x'.`, `Unknown key 'x' in section 'y'.`,
  `Invalid 'key=value' in section 'y'.`, `Invalid section 'y'.`): unknown names
  first, then bad values, each in file order, a `FAIL` line each, then exit 2.
  No valid-name lists, reasons or ranges: the shipped files' comments say what
  each key allows. `athc config path` / `edit` / `reveal` skip the check so
  they can fix the file. Helpers in `athc/errors.py`; `ConfigFileError`
  carries several lines like `RulesFileError`.
- File libraries (2026-10-26): the six `fbpro98_*` libraries share one
  shape: mutable models with list and dict fields, edited by assignment; one
  `validate()` on `GamePlan` and `Profile` covering every rule the format
  imposes, run by `parse_x` (wrapped in the library error) and `build_x`;
  `read_x` / `write_x` on files and `parse_x` / `build_x` on bytes
  (`build_gameplan`, `build_profile`); every write atomic through
  `athc.fileio.atomic_write`, the config writers included. The `.pyr`
  library follows. Rules:
  [docs/design/architecture.md](docs/design/architecture.md#file-libraries).
- Messages review (2026-10-14): the pool's per-issue `WARN` lines stay on
  purpose, `find-play` lists hits only in a set, one word and one form for
  every message, the run log is `time LEVEL message`.
- Error wording (2026-10-09): every `FAIL` and `WARN` line is a sentence in
  Windows' words (`The system cannot find the file specified.`), names its
  file once and fits on one line; `athc/errors.py` holds the phrases and
  helpers (`reason_of`, `error_line`, `sentence`); play-list errors name the
  list and the real line. A key never starts a sentence, and a config
  file athc cannot open fails instead of reading as empty. Rules:
  [docs/design/architecture.md](docs/design/architecture.md#console-run-log-and-errors).
- One console and one place for errors (2026-10-08): `athc/console.py` (Rich,
  one instance) prints every line; `athc/log.py` writes the rotating run log
  under `%LOCALAPPDATA%\athc\Logs` (`ATHC_LOG_DIR` overrides it); `athc/errors.py`
  holds `AthcError` and the shared config, league and rules errors; `main` on
  the Click command classes is the one place that turns errors into a line, a
  log entry and an exit code, under `CliRunner` too.
- Results and `OK` / `SKIP` lines on stdout; progress, `WARN` and `FAIL` on
  stderr; 0 / 1 findings / 2 error / 130 Ctrl-C in every command; a batch
  catches per item and the worst outcome wins.
- Libraries raise `AthcError` subclasses, return warnings as values and take a
  `progress` callback; nothing in a library prints, and only the scorebug and
  autocontinue log, the lines that are for the log alone.
- CLI tests assert stdout and stderr apart; console, `NO_COLOR` and run-log
  tests cover the pieces. Rules:
  [docs/design/architecture.md](docs/design/architecture.md#console-run-log-and-errors).
- Errors carry the path as data: `AthcError(reason, path)` composes
  `<path>: <reason>` itself, the readers and loaders pass the path instead of
  writing it into the message, and a batch `FAIL` line names the file once.

- Settings (2026-10-17): `athc.toml` replaces `athc.ini`: same place, same
  tables (`[athc]`, `[autocontinue]`, `[convert-pdb]`), TOML syntax, so every
  settings file is TOML; `athc config set league` writes it through tomlkit.
  A tool's settings are its table in `athc.toml`; a league may hold the same
  table in its `league.toml`, and the league's keys win, key by key, nested
  tables included; an array or a scalar replaces whole. convert-pdb is the
  first tool on it, and `pdbtoexcel.toml` is gone. Every message names the
  file a value came from. Rules:
  [docs/design/architecture.md](docs/design/architecture.md#config).
- Tests of an add, update or remove compare the whole result, not just the
  changed item; command tests keep spot checks. Rules:
  [docs/design/testing-unit.md](docs/design/testing-unit.md#expected-results).
- `docs/` is one folder per kind of doc, flat inside: one doc per module (its
  README and ARCHITECTURE merged), `formats/` (every file spec with its
  patterns), `research/` and `design/TODO/` (pending designs and plans; a
  finished pair folds into the docs and goes, the rule in AGENTS.md). Map:
  [docs/README.md](docs/README.md).
- Python 3.13 is the floor: `pyproject.toml`, ruff and pyright all target it.
- `league.toml`, the rule files and `scheduler.toml` may start with a UTF-8 BOM
  (Notepad, Excel); it is skipped.
- Every frozen dataclass, the Config ones included, uses `slots=True`; so
  does every file model, which is never frozen.
- The design docs are one `docs/design/architecture.md`: the architecture plus a
  Cross-cutting conventions section (CLI; console, run log and errors; output
  files; config); `cli.md`, `config.md` and `logging.md` are gone, their rules
  folded in. New rule: a produced file's missing folders are created in full
  (pandoc, 7-Zip, yt-dlp do the same); `convert-pdb`, `list-normals`,
  `list-specials` and `profile diff -o` follow it.
- A league's category labels come from `league.toml` (`CategoryLabels`); the
  category enum carries only codes and game names.
- A file spec holds only the layout, its validity rules and open questions; a
  library's API is in its design doc in `docs/design/`.
- A league's rule files sit beside its `league.toml`; there is no `rules\`
  subfolder.
- Tests never name a real league: test leagues get neutral names, rules come
  from the tests' own files, and shipped-file tests run once per league folder.
- The PCFL ships gameplan and profile rules, copied from the PNFL's.
- One folder per league under `leagues\`; every league-aware tool reads its
  rules there. `athc.toml` keeps only app-wide settings; a league overrides
  a tool's table key by key in its `league.toml`.
- The league in use is `[athc] league`, set by hand or with
  `athc config set league NAME`, which rewrites `athc.toml` and keeps its
  comments; `athc config get league` prints it. `config get` and `config set`
  also read and write the league file's `path`, `play_path`, `team` and
  `ppp_path` (tomlkit keeps `league.toml`'s comments), and `path`, `edit` and
  `reveal` take a keyword (2026-12-13): `athc`, the default, or a league file,
  `league`, `gameplan`, `profile` or `scheduler`; a missing league file is an
  `edit` error. `--league NAME` on a league-aware command overrides it for one run
  (`athc profile check OFF1.prf --league PCFL`, like `aws s3 ls --profile x`).
- Rule layering stays: a `gameplan_rules` / `profile_rules` array in
  `league.toml` replaces the fixed file.
- Rule files live only in league folders, never next to `athc.toml`.
- The installer seeds the tree below once; an upgrade never overwrites a file
  in it, only adds missing ones. The two exceptions: over a version before
  1.0.0 it replaces each league's `gameplan.toml`, which 1.0.0 cannot read
  (2026-12-18), and over 1.0.0 or older each league's `profile.toml`, whose
  allowed lists name no special category and would now ban every punt and
  field goal (2026-12-22).
- Unreadable config files, blank or unknown league names and a missing league
  each stop with a one-line message. No old-layout compatibility code: the
  layout predates the first release.

Config tree, identical in `config\dev\`, `config\release\` and the installed
`%LOCALAPPDATA%\athc\`:

```
athc.toml                     [athc] league, [autocontinue], [convert-pdb] (with its category order, deleted plays)
leagues\
  PNFL\
    league.toml               [league] path; [playpool] play_path, rollout_margin; [categories.*]
    gameplan.toml
    profile.toml
    scheduler.toml            rules, solver settings, [renames.<season>]
  PCFL\
    league.toml               [league] path; [playpool] play_path, rollout_margin; [categories.*]
    gameplan.toml
    profile.toml
    scheduler.toml
```

- Keys are lowercase (`play_path`) in every settings file.
- The shared exit scheme and message kinds are in architecture.md; each tool's
  README carries its own lines and what counts as a finding, where a coach
  will look.
- The `RULES_PNFL.md` docs are gone. Each tool's rules TOML is the league
  reference; a prose copy of every value went stale the moment one changed.
- The shipped `config/release/athc.toml` is loaded through every table loader in
  `test_config.py`, so a missing bundled rule file fails the suite.
- `config/dev/` is each developer's own and git-ignored; a developer creates it
  by copying `config/release/`.
- Agent instructions live in [AGENTS.md](AGENTS.md); `.claude/CLAUDE.md` points
  at it. New STATUS, WORKLOG, CHANGELOG and TODO entries go at the top of their
  section.
- Setup is `uv sync` and commands run through `uv run`. Dev tools sit in a
  `dev` dependency group and `uv.lock` is committed.
- Tests run in parallel, one worker per CPU core (pytest-xdist); the Windows
  Sandbox game tests share one worker. Coverage runs with every test run and
  fails below 92%. Slow tests are
  skipped unless `pytest --runslow` is given. Ruff gained the
  pathlib, simplify, comprehension and pycodestyle-warning groups; pytest turns
  warnings into errors.
- `.vscode/` is untracked; game data files are marked binary in
  `.gitattributes`.
- Install is a per-user `athc-<ver>-setup.exe`: a PyInstaller bundle with its
  own Python, wrapped by Inno Setup; no Python, uv or internet needed. Built
  from the exact versions in `uv.lock`. Scripts in `packaging/`; a Windows
  Sandbox test installs it, runs every command against the goldens, upgrades
  (over itself and over a faked 0.1.0) and uninstalls. The setup.exe refuses
  to install over a newer installed version; the test fakes one patch above
  the installed version, so the check holds for any setup.exe it tests.
  Design: [docs/installer.md](docs/installer.md).

## autocontinue

Working. Docs: [autocontinue.md](docs/design/autocontinue.md)

- With `drive_league_pregame` on (shipped on, off when missing), it clicks
  through the league play pre-game screen (Plans/Profiles, Visitor,
  Conditions, Venues) and clicks Game; each pause setting at 0 skips its
  click.
- Return and Game are matched at 0.6, and Venues at 0.7, so the game's own
  pointer on them does not hide them.
- Tests: real game screenshots of every button it acts on, with the pointer
  elsewhere, resting on it and lighting it, where the game has that look;
  the league pre-game driven with
  the pointer on each button, and the exhibition pre-game left alone; a test
  per setting at its default, `-1` and `0`; each match cutoff from both
  sides. Slow Windows Sandbox tests play an exhibition game while a helper
  lights, moves off or leaves the pointer on each button, and drive a league
  pre-game screen on and off; each builds its own game from the dev's install
  (`ATHC_GAME_DIR`) and the repo's test league, so the dev's own settings and
  leagues never matter. The game test's menu images live with the
  test, not in the package. Every case is
  in [the test matrix](tests/integration/test-matrix-autocontinue.md).
- Just before each click it checks the button is still on screen, still under
  the spot found, and the game still in front; otherwise no click, with a
  `... gone` or `... moved; not clicked.` line in its log. Any other failure
  in a pass is a `WARN` and a retry, never the end of the run.
- At halftime it moves the mouse to Return, waits `halftime_pause` seconds
  (8 by default) and clicks; at the end of the game it moves the mouse to
  Return and stops. One screenshot a second, checked for the Results label,
  the Halftime label, then the Continue button.
- Every `[autocontinue]` setting is optional, with the shipped defaults.
  `--continue-pause SECONDS` overrides `continue_pause` for one run;
  `-n, --dry-run` reports the button and never clicks. The status lines name
  the `athc.toml` keys and say when the game window is active; the click lands
  on the button itself.
- Its images load once at start; a missing or unreadable one stops the run
  (`Reinstall athc.`). A locked screen, screensaver or disconnected Remote
  Desktop is a `WARN` naming those causes, retried every 60 seconds.
- Focus checks and halftime assets are in; Ctrl+C is the only stop by hand.

## check-ppp

Working. Checks profiles with their gameplans, and how they fit. Docs:
[check_ppp.md](docs/design/check_ppp.md)

- Missing files and the cross-check (2026-12-22): a file missing from a
  folder is a `FAIL`, as it already was where the league file puts it, and
  the tally has no `missing` field. A team with no file in the folder is one
  `FAIL` for the folder; with `--all-teams` those teams are one `WARN` line.
  The cross-check counts each play by its play file's category and leaves
  out the plays that do not fit their slots, and a profile's line says `game
  plan compatible` only when the cross-check ran.
- Cross-check lines (2026-12-12): a missing custom play is an `error`.
- With no path, checks your team's files (`team` in `league.toml`) where the
  league file puts them, or in `ppp_path`; `--team NAME` picks another team,
  `-a/--all-teams` every team. A folder (`.` the current one, `-r` for a
  tree) is searched for the team's files by their `.lg2` names; one `.prf`
  and one `.pln` are checked as a pair.
- The league's `.lg2` and `.lge` (in the `path` folder) name each team's four
  pairs. A missing file is a `FAIL`, and its partner is checked alone. A
  gameplan used for both halves reports once, and so does a profile that is
  missing or unreadable. A stock league's `.lg2` is an error.
- Each file is checked and printed exactly as `profile check` and
  `gameplan check` do, with its own code. A pair must be the same side, and
  each side's rules decide what fails: the profile rules'
  `[gameplan_compatibility]` `require_all_profile_categories_in_gameplan` (on
  for PNFL and PCFL).
- An argument error stops the run before anything is read. Past that, every
  config and file error is reported in one run: a rules, league file or other
  setup error stops the rule checks and the summary, but bad files and
  mismatches still report. A side mismatch stops two-file mode; in a
  directory it is that pair's error line.

## fbpro98_gameplan (library)

Reads and writes `.pln` game plans. Docs:
[spec](docs/formats/pln.md)

- Spec names (2026-12-18): a stock play's `data_offset` and `data_size` say
  where its data sits in `STOCK98.DAT`; `STOCK98.MAP` is the index. A normal
  play with any category code reads; only an unrecognized special category
  is a reader error.
- Windows ANSI code page (2026-10-27): play filenames and stock play names
  are read and written in the code page, one byte per character; `validate()`
  says `Must be in the Windows ANSI code page` for a character it lacks and
  counts a stock play name in bytes (at most 8).
- Mutable model (2026-10-26): edit by assignment; `GamePlan.validate()`
  covers the slot rules and every field width (a stock play name of at most
  8 bytes, the category bytes, the data offset and size, the audible
  bytes, the map filename, the u16 offsets table); `build_gameplan` runs it
  and `write_gameplan` writes atomically. The `set-*` and `replace-play`
  commands edit the plan in place; `replace-play` tries each replacement on
  a copy.
- Unit tests reviewed: every reader error and writer branch is covered, each
  size limit at the limit and one past it; the goldens are the two slot dumps.
- One typed custom/stock slot per special category 1-12; the clock categories
  (11 Run Clock, 12 Stop Clock) are stock-only and offense-only. A play whose
  special category is unrecognized is a reader error.
- The `.pln` spec gained a whole-file map and a slot layout section of its own:
  86 offsets, slots 1-1 through 16-4, then the special plays.
- Updated for the `PlayRef` rename.

## fbpro98_injury (library)

Reads the injury names from the game's `injury.dat`; a `.pyr` injury byte n
names `names[n]`. Docs: [design](docs/design/fbpro98_injury.md),
[spec](docs/formats/injury.md).

- Used by `athc injuries` (2026-12-18) for the injury names.
- Reader in (2026-12-17), read-only, on the mutable-model shape of every
  file library; unit tests on the game's real `injury.dat` and on `msg.dat`,
  which has the same layout.

## fbpro98_lg2 (library)

Reads the profile and game plan files each team uses from a league's `.lg2`.
Docs: [spec](docs/formats/lg2.md)

- Windows ANSI code page (2026-10-27): the folder and filename fields are read
  in the code page; a byte it lacks is a reader error naming the field.
- Mutable model (2026-10-26): list fields, edited by assignment; no writer.
- Used by `check-ppp` to pair a folder's files; `path` in
  `league.toml` names the folder that holds the file.
- Team order is the league's `.lge` order (spec section 1).
- Reader in, with unit tests; reads custom and stock leagues (modern and
  old) and says which.

## fbpro98_lge (library)

Reads conference, division and team names, rosters and the games from a
league's `.lge`. Docs: [design](docs/design/fbpro98_lge.md),
[spec](docs/formats/lge.md)

- `Record.of` (2026-12-31): counts a record from a team's scores; the
  reader and the standings library both use it.
- Spec names (2026-12-18): a roster's 10 bytes at 0xBD are
  `draft_strategy_ranks` and its 60 bytes at 0x107 `rating_weights`, both
  still kept as read.
- Games left, season, stadium, overtime (2026-12-17): `unplayed_weeks` keeps
  each regular-season game not played yet with its teams (`ScheduledGame`),
  which must be teams of the file; `LgeFile.season` (base year plus seasons
  played, L03 0x0C), `Team.stadium_type` and `Game.overtime`.
- Standings gone (2026-12-11): the library no longer ranks teams; the
  standings library does. It now keeps the playoff games not played yet,
  with their teams once the game sets them, and counts the regular season's
  unplayed games apart.
- Windows ANSI code page (2026-10-27): conference, division and team names
  and nicknames are read in the code page; a byte it lacks is a reader error
  naming the chunk and field.
- Rosters (2026-10-26): each team's players by `.pyr` id with jersey
  numbers, in the roster screen's four status groups (Assigned, Open
  Active, Open Inactive, Injured Reserve) and slot order with `None` for an
  empty slot, the training camp table, and the draft strategy ranks and
  rating weights kept as read; `team_of(player_id)` finds a player's team. For a
  tool that needs each team's players and depth. `LgeFile.validate()`
  checks the roster rules the spec states (group sizes, id and jersey
  ranges, byte lengths, camp percentages 0-100 and a row at most 100) for
  an edit or a future writer; the reader does not call it, since nothing
  but the camp bytes can break a rule and a tool that never looks at
  rosters should not be refused its league over them (whether the game
  would refuse such a file is untested; no sampled file has one). The two
  built conference league files in the integration data were regenerated:
  their rosters were unmasked zeros.
- Mutable model (2026-10-26): list fields, edited by assignment; teams are
  found by identity; no writer.
- Records: each team's W-L-T, PF and PA from the schedule.
- Games: each regular-season week's and each playoff round's played games
  (winner, loser); the playoff games not played yet; how many games are
  not played yet.
- Reader in, with unit tests; every league size, 8 to 30 teams, stock and
  custom.
- Used by `generate-schedule` for the league structure, and by the standings
  library for the games.

## fbpro98 league files (specs)

Reverse engineered from the PNFL's game files; `.lge`, `.pyr` and `.dat` have
a library so far (`fbpro98_lge`, names, rosters and games; `fbpro98_pyr`,
the players; `fbpro98_stats`, the stats). Docs:
[overview](docs/formats/README.md), [lge spec](docs/formats/lge.md),
[pyr spec](docs/formats/pyr.md), [cities spec](docs/formats/cities.md),
[stats spec](docs/formats/stats.md), [FILE.DAT spec](docs/formats/file.md),
[.boa spec](docs/formats/boa.md), [notes](docs/research/pnfl-formats.md).

- `.boa` image archives decoded (2026-12-18), all but three fixed header
  values and one flag bit; the team logo, helmet and banner files are listed
  for the PCFL team art proposal.
- The research notes' other planned changes are done (2026-12-18): the game
  behavior doc carries what Sierra's source says about injuries, new
  players, camp, aging, retirement, awards, draft order and the order
  between seasons; the research decoder and `pnfl-formats.md` use the specs'
  names. Computer teams stay in the research notes only.
- Spec fixes (2026-12-18): special categories `0x0D`-`0x10` are not file
  values; a `.ply` whose first offset is `0x0018` is an older layout the
  spec does not cover; a camp row totals at most 100; a profile's
  specific-play count is invalid only without a game plan. The libraries now use the specs' names and
  rules.
- Every spec carries what Sierra's source says about its file (2026-12-17);
  the research notes' planned spec changes are done.
- `.lge`, `.rst`, `.pyr`, `.PYF`, `.dft`, `.tmn` and `.lgc` decoded in full;
  `.dat` + `.idx` with every header field named after c-tree's file header
  (a few flag meanings unknown).
- How the game updates `.dat` + `.idx` each week:
  [game behavior](docs/research/fbpro98-game-behavior.md#statistics).
- `research/pnfl_decode.py` reads them all (stdlib, read-only).

## fbpro98_play (library)

Reads `.ply` play files. Docs: [spec](docs/formats/ply.md)

- Spec rules (2026-12-18): a normal play's category is named from the bits
  of its user category, as the game names it, so every code has a category
  and only a special category outside the table is unrecognized. A
  command's argument count is the low four bits of its byte. The defensive
  fakes carry the game's names: `Fake FG Run`, `Fake FG Pass`, `Fake Punt
  Run`, `Fake Punt Pass`.
- Mutable model (2026-10-26): list fields, edited by assignment; no writer.
- Reads every player's logic boxes and tells a play's attributes from them:
  timed pass and QB run (the QB's commands), rollout (the QB gets beyond a given
  margin outside the outermost offensive lineman, C, G or T, on that side
  before he passes) and the defensive front from the down
  linemen (3-4 / 4-3 on Run Left, Middle and Right plays, 2-DL on pass
  plays). A player record too short for its logic boxes makes the file
  invalid. A damaged play file gets one message, `The play file is invalid or
  corrupted.`; only a wrong header and an unknown special category say more.
- The special category enum includes the two clock categories, Run Clock
  (`0x0B`) and Stop Clock (`0x0C`).
- The `.ply` spec gained a whole-file map and its categories were split into
  sections.
- Play category is an enum with short and long forms, resolved from the play
  file itself.
- The `Play` family renamed to `PlayRef`/`CustomPlay`/`StockPlay`.

## fbpro98_profile (library)

Reads and writes `.prf` coaching profiles. Docs:
[spec](docs/formats/prf.md)

- Categories (2026-12-22): `ProfileCategory` and the categories each side
  and a PAT can use are in `categories.py`, the one list every tool reads.
  Defense has one category per pass depth and no Run Clock or random
  category; the spec said three per depth and is fixed. The reader and
  `validate()` still take any category: the file allows it.
- Spec names (2026-12-18): the I95 fields are the specific-play count and
  the plan flag; a count other than 0 is invalid only when the plan flag is
  0, and a plan flag other than 0 is unsupported.
- Mutable model (2026-10-26): edit by assignment; `Profile.validate()`
  covers the counts, the field goal range, every substitution pair and every
  record's weights, naming the group or situation number; `build_profile`
  runs it and `write_profile` writes atomically. `profile copy` edits the
  target in place.
- A situation holds only its rules; its number and game state come from its
  place in the profile.
- Reader and writer in, with unit tests.

## fbpro98_pyr (library)

Reads the players from a league's `.pyr`: every player by id with names,
position and group, years, injury, height and weight, potential and actual
ratings. Docs: [design](docs/design/fbpro98_pyr.md),
[spec](docs/formats/pyr.md).

- Spec names and rules (2026-12-18): a record's bytes at 0x36 are
  `skin_color`, `nfl_team`, `nfl_jersey` and three unknown bytes, and the
  header, a junk record, has the same four fields there. The
  spec's limits on the injury level (9999), the key's step (1-255) and a
  player's name (12 characters) are not checked: the file is the game's, and athc
  only reads it.
- Windows ANSI code page (2026-10-27): the header name and the player names
  are read in the code page; a byte it lacks is a reader error naming the
  field; `validate()` says `Must be in the Windows ANSI code page` for a
  character it lacks and counts a name in bytes (at most 13).
- On the mutable-model shape of every file library
  ([architecture.md](docs/design/architecture.md#file-libraries)): plain
  dataclasses with `slots=True`, dicts by id, one `validate()` on the file
  object; the reader calls it last. No writer yet, but
  the header fields, the coding table and each record's bytes at 0x36 are
  kept for one.
- The coding table is learned from the record ids, as the spec describes;
  a byte the ids do not reveal is an error, never a guess.
- Not checked, because real files break them: a position paired with its
  group as the spec's table has it, potential at or above actual.
- The header's last six bytes are kept as read, like each record's, and
  never checked, so every stock file reads: `1994.PYR`, `1995.PYR`,
  `1996.PYR` and `NFLPI96E.PYR` hold `FF FF` there one byte earlier than the
  later stock files do, in the header and in every record.
- Reader in, with unit tests on the PNFL and three stock leagues. Unit tests
  reviewed 2026-10-26: each rating tied to its byte, the record arithmetic
  at a later record, every position code, the spec's four injury examples.

## fbpro98_standings (library)

Ranks a league's teams from its `.lge` files and the touchdown records of
its `.dat`: division and conference standings by the game's tie-breakers,
and the league's 1-to-N rankings. Docs:
[fbpro98_standings.md](docs/design/fbpro98_standings.md) (the design doc: how
athc applies the rules, each step's arithmetic and the readings), the
manual's rules in full in [fbpro98-tie-breaking.md](docs/specs/fbpro98-tie-breaking.md),
other leagues' [side by side](docs/research/standings-tie-breakers.md).

- Records by week (2026-12-31): `weekly_standings` gives every team's
  regular-season record as the standings stood after a week, or `None`
  while a game up to then is not played yet. `athc scorebug` uses it.
- A drawn seeding (2026-12-18): `PlayoffRace.seeding` draws one of the
  orders an imagined season allows, each conference's teams best first with
  its division winners, as likely as `chances` counts it; `playoff_rounds`
  is exported. `athc fpi` plays its brackets from them.
- Known places (2026-12-18): a playoff loser shows as soon as its place
  among its round's losers is the same however the round's other games go;
  before, it waited for its whole round to be played. Nothing shows while
  a regular-season game is left; every team out of the playoffs shows once
  the playoff teams are set. The ranking engine is `ranker.py`, the rule
  `known.py`.
- Tie-breakers stay the manual's (2026-12-18): Sierra's source has its own
  list, but the manual's gives every real PNFL playoff field and host since
  2009, so athc keeps it.
- Tie value (2026-12-18): a tie counts as a quarter of a win in every
  W-L-T %, as Sierra's source counts it; it counted as half before.
- Playoff field and tie-break reasons (2026-12-17): `bracket_of` splits the
  file's playoff field between the conferences; `PlayoffRace` gives each
  team's share of a berth, its division and a bye in one way the games left
  could go. In such a season a points tie-breaker and the coin are open: the
  level teams form a tier, in any order. `by_record` orders any teams by
  record alone; `seed_reasons` names the tie-breaker that placed each seed.
- One rule set (2026-12-11): the game's, as the manual documents it; the
  NFL's and the scheduler's methods are gone. Rankings: playoff round
  reached (a team in a playoff game not played yet has reached it), record,
  strength of schedule (every game), division finish, net points, coin
  toss. `known_rankings()` shows a place once nothing left to play can
  change it. Checked against the league's
  published 2047 and 2048 orders, the 2047 playoffs file by file, and the
  PCFL's final by hand. `touchdown_records` moved here from the command.
- Net touchdowns (2026-10-22): `Standings(..., touchdowns=)` takes one
  `TeamTouchdownRecord` per team; the step runs last before the coin toss
  in the division and conference lists. Checked against the game's own
  season-end standings of 2044, 2045, 2046 and 2048.
- One season, or last season's results for this season's divisions and
  teams, with team moves for teams whose name changed; a seeded coin toss.
- Library in, with unit tests. Used by `athc standings`, `athc fpi`,
  `athc scorebug` and `generate-schedule`.

## fbpro98_stats (library)

Reads a league's `.dat`: player, team and opponents stats for the last game,
season and career, and the honors. Docs:
[fbpro98_stats.md](docs/design/fbpro98_stats.md), [spec](docs/formats/stats.md).

- Punting value 3 is named touchdowns (2026-12-18); it is always 0 and still
  not read.
- Two layers (2026-10-22): `ctree/` reads the `.dat` as a c-tree header and
  raw records, no football; `football/` gives the records their meaning and
  adds `TeamStats.touchdowns`, every touchdown a team block counts (receiving
  left out, as it repeats passing). The rest of the public API is unchanged.
- Mutable model (2026-10-26): dict and list fields, edited by assignment;
  the writer to come builds on it.
- Reader in, with unit tests on the 2047 PNFL season (after weeks 1, 9 and
  16 and the Super Bowl), checked against the `.lge` scores, and on the
  week-16 files of 2044, 2045, 2046 and 2048.
- Read only; never touches the `.idx`. First consumer: `athc standings`, for
  the net-touchdowns tie-breaker.

## gameplan

Working. Validates and edits `.pln` game plans. Docs:
[gameplan.md](docs/design/gameplan.md) · [rules](config/release/leagues/PNFL/gameplan.toml)

- Saved paths (2026-12-22): `check` looks up each custom play, normal and
  special, at the path its game plan saved, whatever the play folder is
  called, and nowhere else; `check-ppp` and `replace-play` follow. A play
  that does not exist, cannot be read, is for the other side or does not fit
  its slot is an error and counts for nothing; a normal play whose category
  changed is reported and counted by its play file.
- `create` (2026-12-13) builds a new game plan from a normals list and a
  specials list, read as `set-normals` and `set-specials` read them; any bad
  play stops it and nothing is written; `--force` replaces an existing one.
  The blank game plan, with the game's stock special plays, is
  `new_gameplan` in fbpro98_gameplan.
- Caps (2026-12-12) show the plays allowed, whether set as a count, a
  fraction or a percent; `replace-play` lists slots as `in slots 1-3, 4-2`.
- Unit tests reviewed 2026-10-23: every rule limit and cap is tested at its
  ends, every violation is pinned whole, and the shipped rules load with each
  league's own labels.
- `set-normals` reports every bad line of a play list in one run.
- `set-normals` clears all 64 normal slots, then fills them in list order; a
  blank line leaves its slot empty. `set-specials` replaces only the listed
  plays and skips blank lines.
- The attribute caps (QB runs, rollouts, timed passes, 2-DL) count what each
  play file holds, not its name or folder.
- Rules say which categories a gameplan may contain
  (`allowed_offensive_categories` / `allowed_defensive_categories`, by the
  league's labels); a play in any other category is a violation.
- Scope: no path means the default, `.` the current folder, a path overrides
  both. `check` defaults to the current folder; `find-play`, `replace-play`
  and `set-specials` default to your team's four game plans, and `--path`
  points them at a file, a folder, a wildcard or one game plan key.
- The game plan keys `off1`, `def1`, `off2`, `def2` name your team's game
  plans on every subcommand; `--team NAME` picks another team.
- Rules can name every category: the five without a league abbreviation use
  their quoted game name (`[offense."Pass Long Left"]`).
- A required special category needs a custom play: every game plan already
  has the stock one, which never counts. Run Clock and Stop Clock have no
  custom slot, so they can't be required.
- A written play path starts with the play pool's folder name, so each league's
  gameplans point at its own plays.
- Rules and the play pool come from the league folder (`gameplan.toml`,
  `play_path` in `league.toml`); `check` has no overrides.
- Attribute caps take a count, ratio or percent form — one form per attribute,
  so a league writes its rule the way the league states it. Naming two forms
  for one attribute is a rules-file error. A ratio is written n/m only.
- PNFL 2-DL caps are 50% Pass Short and Medium, 75% Pass Long, 100% Pass
  Dazzle.
- Brian reviewed the PNFL gameplan rules against the league threads; every one
  is covered.
- `find-play` searches by play name across files and trees, reading the
  category straight from the `.pln`. `replace-play` swaps one play across
  files for the first of its replacements that is not already in the
  gameplan and leaves it passing `check`.
- `set-normals`, `set-specials` and `replace-play` write in place with no backup.
- `set-normals` has no `-q`; `> nul` hides the `OK` lines.

Open: `replace-play` should take a list of plays for bulk swaps.

## pdbtoexcel — `convert-pdb`

Working. Extracts a WinLogStats database into an Excel workbook. Docs:
[pdbtoexcel.md](docs/design/pdbtoexcel.md)

- Options sheet (2026-12-22): an example under the notes shows how to sort by
  more than one column (team, then category, then yards), and the Category
  Order heading names the files the order comes from, `athc.toml` and
  `league.toml`.
- Row highlight (2026-12-22): an `.xlsm` outlines the selected row while the
  Options sheet's Highlight Selected Row option says Yes; hold Ctrl to paste.
  Excel's Undo and Redo work.
- Windows ANSI code page (2026-10-27): the `.pdb` team and play names are
  read in the code page and reach the workbook as they are; a byte it lacks
  is a reader error naming the record and field.
- Each sheet's filter covers the header and every row written; it is set when
  the workbook closes, once the row count is known.
- The Type column's QB run and defensive front come from each play file, not
  its folder.
- Settings (2026-10-17): the workbook options, the category order and the
  deleted plays are `[convert-pdb]` in `athc.toml`, and a league changes only
  the keys that differ in its own `league.toml` (PNFL and PCFL are clones, so
  neither does); `pdbtoexcel.toml` is gone. A missing list is empty. Every
  setting message names the file the value came from.
- The play pool and the category names come from the league folder
  (`league.toml`). The workbook names categories the league's way and sorts
  them in the configured order. The workbook always has the Total Stats team.
- The output is optional: `<name>.xlsm` beside the PDB by default, or inside a
  folder given.
- The Slot columns come from your team's four game plans (`--path FOLDER`,
  else `ppp_path`, else where the league file puts them; `--team NAME` for
  another team), or from `-o`, `-o2`, `-d`, `-d2` alone; a missing defaulted
  plan is a `WARN` that hides its column, and a plan on the wrong side is
  refused.
- `--percentages/--no-percentages` override `calculate_percentages` both ways
  for one run (it replaced `--skip-calcs`).
- The `.pdb` spec lives in `docs/formats/`; the master VBA workbooks
  in `src/athc/pdbtoexcel/excel-template/` (not shipped) rebuild the `.bin`
  blocks. A golden workbook test pins the real `.pdb` output cell by cell.

Note: a standalone port for testers lives outside this repo at
`E:\PNFL\__My Projects\PdbToExcel_2.0`; re-sync it by hand when this package
changes.

## playpool

Working. Backs `gameplan` and `convert-pdb`; `playpool check` checks the pool.
Docs: [playpool.md](docs/design/playpool.md)

- Path index (2026-12-22): `PlayPool.find_by_path` finds a play by its path
  inside the pool, and the pool remembers where an invalid or unreadable
  file is; `add` refuses a play file outside the pool.
- Rollout margin (2026-12-11): `[playpool] rollout_margin` in league.toml
  (a whole number from 0 to 2000, 100 when not set) decides how far outside the line a
  QB must get for a rollout; every command that reads the pool uses the
  league's, and `playpool check FOLDER` with no league uses 100.
- Windows ANSI code page (2026-10-27): a play whose path inside the pool the
  game cannot store is skipped with an issue line, like an invalid file;
  `play_dir()` and `playpool check` refuse a pool folder whose name the game
  cannot store.
- A `34`/`43` folder is a defense folder only when the rest of its name is a
  defense label.
- Only a pass play in a `Screens` folder is a screen.
- Unit tests reviewed: every folder rule and `to_dict` field is pinned; the
  path-order tests fail without the reader's sort.
- QB run, rollout, pass logic and the defensive front come from the play file
  (`fbpro98_play`), by the rules in playpool.md. `playpool.toml` and
  its filename filters are gone; only a `Screens` folder still adds an
  attribute.
- An unreadable play file is skipped with a warning; plays load in sorted path
  order, so a duplicate name resolves the same way every time.
- `PlayPool` is a plain container (`add`, `find_by_name`, `issues`); it no
  longer holds `rules`/`labels` or a `to_dict`.
- Modules renamed to match the other libraries: `model.py` holds the play
  records and `PlayPool`; `reader.py` walks the folder and fills the pool.
- `check-playpool` became `playpool check`, a command group like `gameplan`
  and `profile`.
- `check` reads the league's `play_path`, or a folder given on the command
  line (a league is then optional; one that resolves still names the category
  folders). A `play_path` that is not set, missing or not a folder gets the
  `athc config set play_path FOLDER` hint.
- `check` prints the warnings pool loading already logs, word for word, as
  findings: plays in a folder that contradicts the file, duplicate names,
  invalid files.
- The `PlayRecord` family renamed to `Play`.
- Plays are classified from the play file, with the user category
  authoritative; folder categories only warn.

Open: count plays by file name type (TODO).

## profile

Working. Validates and compares `.prf` coaching profiles. Docs:
[profile.md](docs/design/profile.md) · [rules](config/release/leagues/PNFL/profile.toml)

- Categories (2026-12-22): a category the side or a PAT cannot use is `Uses
  invalid categories`, with or without league rules, and counts for nothing
  else. The league's allowed lists are whitelists over every category, in
  every situation and every PAT. PAT situations are checked; one with no
  category is an error. The cross-check takes a defensive pass play as its
  one category.
- Names (2026-12-12): checks and `diff` name categories instead of hex
  codes (hex only where two defense pass directions share a name); `diff`
  headers read `Profile: N changed` and settings read as a coach knows them.
- `copy` reads each target before judging it: only a valid profile of the
  other side is skipped, and a broken file of any size is a `FAIL`.
- Tests reviewed 2026-10-23: rules that match together, every filter value,
  category name, league label and special slot, and each limit at the limit
  and one past it are tested; the goldens pin every violation the full rule
  set finds on the test profiles.
- `allowed_offensive_categories` / `allowed_defensive_categories` list every
  category a profile may use: run and pass categories by the league's
  labels, special categories by the game's names. The shipped lists ban what
  the old never-use lists did. A situation's banned set is what its side's
  list leaves out plus every matching rule's `disallowed`.
- A situation rule's `disallowed` forbids only the categories it lists.
- `copy --pat-logic` copies the whole 60-situation PAT table, either side.
- `check` defaults to the current directory when no path is given, like
  `grep -r` and `find`.
- `check` takes its rules from the league folder (`profile.toml`, or a
  `profile_rules` array in `league.toml`); there is no override.
- `check` validates profiles only; checking a profile with its gameplan is
  `check-ppp`'s job.
- Substitution bounds cover every position group: QB pinned at 75/80, every
  other group but K capped at 95 out and 96-100 in.
- Substitution rules take `min_`/`max_` bounds per side as well as exact
  values; a side with no key is unchecked and each unmet side reports on its
  own line.
- Brian reviewed the PNFL profile rules against the league thread; every one is
  covered.
- `diff` reports one line per differing situation and infers CSV from the
  `--output` extension.
- `copy` writes each target in place with no backup.
- The profile keys `off1`, `def1`, `off2`, `def2` name your team's profiles in
  `check`, `diff` and `copy`; `--team NAME` picks another team. `copy` takes
  `SOURCE TARGET...`, and `--substitutions` replaced `--sub-percent`.

Open: revisit `edit`/`copy` options (a copy across sides is still one `SKIP`
per target).

## scheduler — `generate-schedule`

Working. Docs: [scheduler.md](docs/design/scheduler.md) ·
[phase 1](docs/design/scheduler-phase-1-matchups.md) ·
[phase 2](docs/design/scheduler-phase-2-schedule.md)

- Standings library (2026-12-11): the previous season's division finishes
  and 1-to-N order come from the standings library, with the `.dat` beside
  the previous `.lge` for net touchdowns. Division place is no longer
  compared across divisions; the 2047 and 2048 orders and both goldens are
  unchanged.
- `scheduler.toml` (2026-10-15): every section and key is checked, with the
  shared lines; the league-needing checks (weeks, opening weeks, rivalries)
  report together; a bad rename is `Invalid 'old=new' in section
  'renames.<season>'.`; `[rivalries]` without `pairs` means no rivalries.
- Phase 1 aims each team at a sum of opponent conference ranks, not an
  average: the slope tilts the league's smallest non-conference count and
  each extra game adds a neutral rank 5, so a 4-team-division team's fifth
  game is no longer tilted. The top-half/bottom-half opponent rule is gone.
  `[phase1] random_nonconference` (the PCFL's, off) picks the non-conference
  games at random instead, through seeded pair weights in the same solve.
  `scheduler.toml` reads `[solver]` (`phase1_time_limit`,
  `phase2_time_limit`) then `[phase1]` (`difficulty_slope`, was
  `[difficulty] spread`); `--phase2-time-limit` replaces `--time-limit`.
  An unknown table or `[solver]` key is an error, like the other tables'
  unknown keys.
- Ctrl+C stops the run with `FAIL Interrupted.` (exit 130) and nothing
  written: CP-SAT's own handler is off and a console handler stops the
  search at the press; a press while the three files are written takes
  effect once all three are written.
- CLI fits the shared help style: `--previous FILE` (optional, default the
  upcoming file) and `--upcoming FILE` (default `<league>.lge` in `path`)
  take the `.lge` file itself; `--seed` is 0 to 2147483647 and
  `--phase2-time-limit` 1 or more, usage errors outside;
  `[solver] phase1_time_limit` and `phase2_time_limit` must be positive; with
  no `path` and no `--upcoming`, the "League files folder is not set" hint.
- `solver_workers = "auto"` is the default: the CPU's fast threads (P-cores
  on Intel hybrid CPUs) minus 2. A benchmark on an i5-14600KF found 8-12
  threads fastest and 18-24 slower. The report shows the CPU, thread count and
  seed, so a schedule can be reproduced on another machine.
- League data from the game's files: `--previous FILE` is the previous
  season's `.lge` (standings: records, opponents, playoff results) with its
  `.dat` beside it (net touchdowns), else the upcoming file gives them too
  and `[renames.<season>]` is ignored;
  `--upcoming FILE` is the upcoming season's (conferences, divisions, names;
  default `<league>.lge` in the league's `path`). An unfinished season is a
  `WARN`, and the run goes on with the games played. Teams match by name;
  `[renames.<season>]` in `scheduler.toml` lists the ones that changed (a
  realignment moves team numbers, so numbers never match). Overall order:
  the standings library's rankings (playoff finish, record, strength of
  schedule, division finish between teams of one division, point
  differential, then a coin toss drawn from the run's seed), which
  reproduces the PNFL's published 2048 order. Division finish: each
  upcoming division's members in the game's division standings of the
  previous season as it stood, with the coin toss last, so a team that
  moved keeps its record and the others shift around it (the 2002 NFL
  realignment ranked its new divisions the same way). No file's team order
  breaks a tie. The `standings\<season>.league.ini` files are gone.
- League-agnostic: `--league NAME` picks the league; its rules are
  `scheduler.toml` in the league folder. Conferences and divisions come from
  the league file by position, the same-place games from the divisions, and
  the writers take the league name. No league or division name is left in
  scheduler code or tests; one validator and one test suite run every league.
  The PCFL ships in `leagues\PCFL\` in `config/release/`.
- Two league formats: the PNFL (divisions, 16 weeks) and the PCFL (two
  conferences of nine, 12 weeks, rivalry week). One matchup builder and one
  schedule builder; PNFL-only rules are toggles.
- Rules overhauled from NFL data: hard rules, league-wide anti-pileup caps,
  and a soft objective with NFL-typical bands so seasons vary.
- Schedulers A, B and D removed; there is just the scheduler, no
  `--scheduler` flag.
- Both phases run multithreaded and stop on deterministic time, not
  wall-clock, through one shared solver setup. Verified against the OR-Tools
  source: interleave search is valid here and used correctly.
- Golden integration test compares three output files byte for byte; the
  divisional case is the real 2048 PNFL season from its league files, the
  conference case a built pair of league files.
- Past PNFL seasons were re-ranked from real results using SOS tiebreaks, which
  gave a real-schedule baseline to measure generated seasons against and the
  ranking rule the loader now applies.
- Every run writes three files named to the minute in `OUTPUT_FOLDER`, else the
  current folder; a rerun in the same minute replaces them.

Open: simplify the ruleset — 50 `[phase2]` keys, some redundant by
construction, never pruned · then the quirk budget in
[quirk-budget.md](docs/design/TODO/quirk-budget.md).

## Decisions

- **The play files are not cached.** The slow first run through the plays
  is most likely Windows Defender scanning them, not athc reading them, so a
  cache does not help; every run reads the play pool directly. Decided
  2026-12-10.
- **Game text is in the Windows ANSI code page, strict both ways.** The game
  stores names one byte per character in the machine's ANSI code page and
  shows É from a file; athc reads and writes those fields with Python's
  `mbcs` codec and never replaces or guesses a byte, so athc runs on Windows
  only. Decided 2026-10-26.
- **The file models are mutable.** A game file is an entity a coach edits
  and saves, so every `fbpro98_*` model is a plain dataclass edited by
  assignment, the way openpyxl, pydicom, mutagen and tomlkit do it; the
  checks live in one `validate()` per written file class, not in
  construction, so a half-edited model is allowed. Decided 2026-10-26 after
  the research session of 2026-10-25.
- **`gameplan check` and `profile check` are not dropped for check-ppp.**
  They check files of one kind by any name, many at once, with wildcards and
  trees; check-ppp pairs files only as the league file names them, plus one
  pair given by hand. The split is helm lint beside yamllint and cargo check
  beside rustc.
- **No athc command has a quiet flag.** `> nul` hides the `OK` lines and keeps
  every `FAIL` on standard error.
- **The team's game plans are the default scope of the gameplan batch
  commands; check keeps the current folder.** `find-play`, `replace-play` and
  `set-specials` work on your team's game plans; `gameplan check` stays the
  any-name checker of the current folder.
- **Wildcards stay, expanded by athc.** `gameplan check`, `profile check`,
  `profile copy` and `--path` on `find-play`, `replace-play` and
  `set-specials` take one; Click's own Windows expansion is off.
- **check-ppp checks pairs only; `profile check` and `gameplan check` stay.**
  check-ppp always takes a profile with its gameplan and replaced
  `profile check --gameplan`, now removed; the two check commands stay for
  checking many files of one kind.
- **check-ppp pairs a folder's files from the league's `.lg2`.** The game's own
  league file already lists every team's eight files, so no team list is kept
  in config. Pairs match by file name in one folder at a time, since weeks and
  seasons reuse the same names.
- **check-ppp follows the profile rules' compatibility setting.** A profile
  category the gameplan lacks is the profile's error, so that setting is in
  the profile rules (`[gameplan_compatibility]`). PNFL and PCFL require
  every profile category in the gameplan.
- **check-ppp tells its files apart by extension.** Positional files of mixed
  kinds, like gcc, so the order never matters.
- **One folder per league, fixed file names inside.** The OBS / Kodi / Hugo
  shape; nothing lists the inner files in config, so adding a league is
  copying a folder.
- **The league in use is a key in `athc.toml`, not a separate state file.**
  Calibre keeps its current library the same way; `athc config set` rewrites
  the file with tomlkit so the comments survive.
- **`--league` is on each league-aware command, after the command name.**
  `aws s3 ls --profile x` and `kubectl get --context x` take theirs there too;
  Click only takes a root option before the command name, which read oddly.
- **convert-pdb's settings are app-wide, overridable per league.** They live
  in `[convert-pdb]` in `athc.toml`; a league's `league.toml` holds only the
  keys that differ, so the PNFL and PCFL clones share one copy.
- **check-ppp's compatibility rules live in the rules file, not the code.**
  They are league rules like any other, so a league enables the check itself.
- **`solver_workers` defaults to `"auto"`.** A seed reproduces only at the same
  thread count, so the report shows the count and it stays config-only.
- **The config command is `reveal`, not `explorer`.** It opens the config dir
  in Explorer, but the name should not promise Windows.
- **A bundled `.exe` still needs a real config folder.** The bundle carries no
  editable config, so the setup.exe seeds it into `%LOCALAPPDATA%\athc`.
- **STATUS carries no test counts.** They change every run.
- **The tools stay PNFL-specific.** playpool, gameplan and profile all lean on
  PNFL conventions, and making them fully league-agnostic would cost more than
  it is worth.
- **The CLI is Click.** CLI tests run through its `CliRunner`.
- **`uv` runs the project.** It handles Python, dependencies and the lockfile,
  in place of pip.
- **Config is TOML: `tomllib` reads every settings file, tomlkit writes them.**
  Pydantic was considered and dropped.
