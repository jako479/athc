# Worklog

History of what changed and why: one entry per session or piece of work, at a
high level — what was worked on and the reasoning, not the resulting state.
Where things stand now: [STATUS.md](STATUS.md).

- 2027-01-02 — **scorebug**: before a field goal the bar had only the down. About
  300 real ones were looked at, the windiest games too: all seven networks
  show the distance, each its own way, and CBS, FOX and NBC also have the
  wind, but mostly between plays. Ours shows it at the kick on those three
  and never on the others. The tab can lie beside the bar or behind it, so it
  is painted around the bar, and not on it as a flag is.
- 2027-01-02 — **scorebug**: a new score was just there, while the down, the ball
  and a flag were already animated. All seven networks animate their points,
  each in another way, so they were measured picture by picture as the flags
  were. It is painted over the bar by itself, only where the points are, so a
  new down that comes at the same moment goes on beside it. It needs nothing
  from a caller, as more points say all of it. Only Netflix has words, and only
  on a field goal.
- 2027-01-02 — **scorebug**: on CBS the Bengals are now black at home and the
  Browns brown, and both orange away, as in all five of their home games. The
  Bengals had been orange everywhere, as CBS had them in each color three
  times. It is a list of two teams and not a rule for all, as CBS did not do
  it with the others. Every pairing of two teams was tried: none is too alike.
- 2027-01-01 — **scorebug**: the quarters had to add up to the total for a score to
  count. On 2979 pictures that never caught a mistake, and it threw away 51 good
  ones, five scoreboards among them. It is gone. The situation number of the
  team without the ball is red on green, and a small video keeps too little
  color for it: a 0 looked like an 8. Compared with numbers that are drawn with
  as little color, 2 of 316 were wrong instead of 30 of 240.
- 2027-01-01 — **scorebug**: the log told a lot, and nothing of what matters:
  where in a game something was missed. Two thirds of it were clocks that
  were hard to read and score bugs that hid. Now a game that is read well is
  one line, and a mistake has the time in the video, to look it up there. That
  time comes from Windows, which every browser tells it for the media keys.
- 2027-01-01 — **scorebug**: a league game watched at twice the speed had the
  wrong down and the wrong team after nearly every punt and turnover. The
  cause was new that day: reading the play results stopped everything else,
  and the scoreboard came and went meanwhile. It had been measured on
  pictures from the middle of each results screen, never in real time. So
  nothing waits for the reading any more, in three steps: copy, read, and read
  long texts. Two looks at the results were once the rule, to be sure, but
  after a punt there is only one. The same game showed a down that went blank
  after a time-out, a FLAG that stayed, and the 3rd quarter before halftime.
  The quarter had turned by itself at 0:00, as a backup for a scoreboard that
  does not show before a kickoff. Those kickoffs were all in two games, and on
  one the scoreboard was there, half drawn: it was left out as its score could
  not be read. Now the referee sets 0:00, and the coin toss or the scoreboard
  starts the quarter. Playing the game again then showed
  the old 3-0 at the kickoff, as a lower score had to be read twice. On three
  whole games no score was ever read wrong, so that rule is gone.
- 2027-01-01 — **scorebug**: on a touchdown only the score changed, where the
  networks take their bar away for a graphic. Now each of the seven has its
  own, measured on real 2026 games as the flags were. It takes the place of
  the bar and is not painted over it, so it can be as wide as the picture.
  What needs pictures of players or mascots was left out.
- 2027-01-01 — **scorebug, autocontinue**: both printed lines that are only for
  finding faults later, as nothing could reach the log without the console.
  Now a tool can write a line to the log alone, straight with Python's logger,
  as pip and certbot do; the console stays as it was. Both run for hours and
  kept the one log open, so no other athc could rotate it: each has a log
  file of its own now.
- 2027-01-01 — **scorebug**: every picture of the documents was checked against
  the scorebug of now. All were up to date, but some said too little or the
  wrong thing. The color sheet had NBC's texts in plain white and left out
  what Prime, ESPN and the foot of NBC's bar have; now it has every color of
  the code. On CBS the sheets of the teams and the logos showed a color that
  depended on the other team, so they are now in the usual color or in that
  of the real one beside it, and the second color has a column of its own.
  Games with a throwback say so, as ours never looks like one. The chart of
  the CBS games is drawn by a tool, so it cannot go stale again, and the flags
  got a sheet. With so many pictures, each network has a folder now.
- 2027-01-01 — **scorebug**: the chart of the networks' colors now has the ones
  to use, to agree on them before they are built: a backup where CBS had no
  alternate, one white for CBS, NBC's four white teams, and the color of the
  texts. The hand-picked CBS list is off the chart, as it is to go. The sheet
  of the team colors is now only for the helmets and the 1998 logos: with the
  modern ones a color belongs to a network, and one sheet with everything
  was too wide to read.
- 2027-01-01 — **scorebug**: every bar had the same official colors with the
  modern logos, and CBS a list chosen by hand, but each network has its own.
  Now each bar has them, and CBS changes one of two that are too alike. That
  took two tries on NBC: one flat color for a team looked dull, as NBC's get
  brighter toward the foot, and its white yellow, as the field that shows
  through had been measured twice. So both were measured row by row. Then all
  seven were compared with the real ones place by place, which also found
  Prime's silver behind some logos and its darker texts, and ESPN's gray box
  for the Steelers. NBC's texts got its sizes and a little of the team's color.
- 2027-01-01 — **scorebug**: the Rams' modern logo was the white one that ESPN
  has for dark backgrounds, but most networks show it in yellow. It is now the
  NFL's own yellow one, on every network, as each team is to have one logo.
- 2027-01-01 — **scorebug**: the networks' flags could name the penalty, the
  player and the guilty team, but only FLAG was read. Now the box below the
  referee is read too, with the same letters as the results of a play. In
  that font a B looks like a D and an H like two l, so a name only counts if
  it is close to one in the lists of players, the guilty team's first. The
  team is the one that is not asked to choose, which needs no guessing from
  the words offense and defense.
- 2027-01-01 — **scorebug**: FLAG was gone since the scorebug stopped reading
  the game's memory, and a new down only came with the scoreboard. Both are
  now read from the picture. A penalty is the referee with the words "please
  choose:" below him. The down comes from the results of the play, whose text
  is read with the letters that were trained in athc-experiments. That text
  only reads well at its exact place, so it is lined up by the two buttons
  below it first. Every size of video that the league has was checked. Three
  of them are half a percent too wide, and there a 5 was read as a 3, so the
  buttons tell the width as well now. A wrong down is worse than a late one,
  so nothing is told where the mouse pointer covers it or the picture is too
  blurry.
- 2027-01-01 — **scorebug**: all bars had the same flag, a yellow box that was
  just there. The real networks each have their own, every one of them moves,
  and then they name the penalty and the player. So they were measured picture
  by picture, as the new downs were, two or three flags of each. The flag is
  painted over the bar by itself, and the bar goes on below it: so a flag that
  goes away simply uncovers the next down, and no change had to be made for
  every pair of texts. Each network got a file of its own, as their flags have
  little in common. A caller passes what it knows, as a player is often not
  known. Reading a penalty from the picture is other work.
- 2027-01-01 — **scorebug**: the chart of the networks' colors had one color
  for each team on CBS, the one most like the official color, but CBS changes
  them from game to game. So all 90 CBS games were counted: its color is now
  the one it used most, which makes the Bears, Bengals and Browns orange, and
  an alternate column has the next one. The scorebug does not use them yet.
- 2027-01-01 — **scorebug**: three things stood out more than on the real
  score bugs: the dots of CBS and Prime, and the dark strip behind ESPN's
  record. All are softer now. Prime's dots are also smaller and uneven, as a
  perfectly even pattern looked drawn and not like leather.
- 2026-12-31 — **scorebug**: the networks show each team's record, and the
  scorebug knew none. The stadium screen has it, but not in the playoffs, and
  not for a video that is started later. The league file has every game by
  week, so it comes first, and the stadium screen only fills in. What matters
  is the record before the game that shows, not today's: the game is looked up
  by the title's season and week, and the standings library got a function for
  the standings after a week, so nothing is counted in two ways. On the
  stadium screen single digits were too unsure in small videos. Both teams
  have always played as many games, so the two records are read together, and
  the week of the title says how many. The score bug could show them already.
- 2026-12-31 — **scorebug**: one rule placed all modern logos of a network, and
  on Prime, NBC and CBS many were far from the real ones: the networks place
  them by hand. So each was measured by its edges on the real score bugs, and
  now has a size and a place of its own, hard-coded, for both sides. The old
  rules are gone, the one for the Jets' word too. The highest logos on FOX
  reach below its bar, so the bar got a few rows more at its foot.
  The backgrounds were compared week by week as well: CBS had changed its
  own in week 12, and ours still had the earlier one.
- 2026-12-31 — **scorebug**: the networks show each team's record on the score
  bug, and ours did not. All seven were measured on real 2026 broadcasts and
  drawn beside them first; each bar now has its network's own place, size and
  color for a record. Helmets and 1998 logos are left for later. A bar looks
  the same with or without a record, so nothing jumps when one comes. Finding
  out a team's record is work of its own: until then none shows.
- 2026-12-31 — **scorebug**: one timer ran every 15 ms and did everything: it
  read the window's title, moved the clocks, looked for windows in the way and
  drew the fades. Nearly all of that was needed far less often, and the fades
  were still too slow for a fast monitor. Now each thing runs when it has a
  reason to: at an event, at the moment it is due, or in one of two slow
  checks. The same code as before looks and draws; only what wakes it is new.
  Our clock counts a play on between two pictures, as its next second could
  not be planned otherwise. The steps of a fade have a thread of their own,
  as Windows' usual timers are too coarse for them.
- 2026-12-31 — **scorebug**: the team names, the stadium screen and the coin
  toss were read with Windows OCR, which does not know the game's letters and
  slipped when the picture was small or blurry. They are now read by template
  matching, as the score and the clocks are: each name is put together from
  the game's own letters, and the one most like the picture counts. Of 1,186
  real pictures of names, good and bad, 1,156 were read right and one wrong.
  The names come from one list for every league and season. With Windows OCR
  its seven packages left athc, and with them their part of the installer. A
  picture of a name now counts as changed much sooner than before: in the
  larger cut Dallas and Denver differ too little for the old limit.
- 2026-12-31 — **scorebug**: the scorebug was a program of its own, with its
  own installer, settings file, log and console lines. It is now the command
  `athc scorebug`, so coaches get it with athc and it behaves like the other
  tools. Everything was copied first, unchanged, and then converted a part at
  a time: the package name and the dependencies; its lines through athc's
  console and run log, which meant a small module that hands the lines of its
  threads to the command's callbacks; and its settings file, `scorebug.toml`,
  into athc's settings folder. The shortcuts were first made a section of
  `athc.toml`, with the look used last in a second file. That was undone the
  same day: the scorebug makes and rewrites its settings itself, which
  `athc.toml` never is, so all of them stay in its own file, as they were. The
  copied tests kept their expected values; only the tests of the replaced
  parts were written anew. The picture tools
  were run once each, and every picture came out as the same file. athc's
  installer now carries it. The specs and plans that came along name athc's
  paths, package and command, so that what they point to can be found here. The game's
  own window is read by its picture, as a video is, at the place that the
  window itself tells: what athc-experiments has for a running game beyond
  that stayed behind.
- 2026-12-22 — **convert-pdb**: coaches had no way to learn that the
  double-click sorts stack, so the Options sheet now has an example under its
  notes: team, then category, then yards, one numbered step per row. No older
  template held one. The Category Order heading now names the two files the
  order can come from, `athc.toml` and `league.toml`, and its three columns
  are wider so the heading fits. The templates got the same changes; Excel
  rewrites a template's macro file on every save, so the earlier macro file
  was put back after each edit and the shipped macro files are unchanged. The
  TODO entry for sort instructions on the Options sheet is done.
- 2026-12-22 — **convert-pdb**: the always-on row highlight of 2026-10-17
  had its macros change the workbook on every selection, which empties
  Excel's Undo and Redo. The earlier highlight is back: the Options sheet's
  Highlight Selected Row option, a recalculation on each selection, and Ctrl
  held to paste. The macros' sort code was the same in both versions, so the
  earlier macro files and templates were restored as they were.
- 2026-12-22 — **check-ppp fixes**: the checks let three kinds of problem
  through. A profile could call a category its side cannot use (a Middle or
  Right pass, Run Clock or a random category on defense; a punt on a PAT)
  and nothing was said, because each tool kept its own idea of the
  categories; there is now one list, in the profile library, that every tool
  reads. The league's allowed lists skipped the special categories and the
  PAT situations, so they became plain whitelists over everything a profile
  calls; the shipped lists now name the special categories, and since an
  older `profile.toml` would ban every punt and field goal, the installer
  replaces it. A game plan's plays were looked up by name anywhere in the
  play pool, so a play that was moved, or replaced by another kind of play,
  still passed; each play is now looked up at the path its game plan saved,
  its file's side, kind and category are checked, and the profile
  cross-check goes by the play files. A file missing from a folder was only
  a warning, which let half a set pass; it is an error, as it already was
  where the league file puts the files.
- 2026-12-21 — **Categories, not codes**: profile code, tests and docs called
  the same thing a "category" in some names and a "code" in others, so every
  name that just holds profile categories now says category, and the
  list-scope sets became the non-special categories. The play library keeps
  `code` for the number a category object carries.
- 2026-12-19 — **1.0.0**: 0.1.1 was never distributed, so its changes and
  the newer ones ship together as 1.0.0. The changelog keeps only the major
  changes since 0.1.0, grouped Added, Changed, Removed, Fixed as Keep a
  Changelog and most Python CLI tools do. The game plan rules overwrite now
  applies over any version before 1.0.0. The injuries help and the fpi and
  standings guides were brought in line with the other commands.
- 2026-12-18 — **A power index page**: the standings page already rated
  every team to get its playoff chances, so the same ratings can show who is
  strongest and how the season is likely to end, as ESPN's FPI pages do.
  `athc fpi` is built as `athc standings` is, on the same page frame and
  command steps, each now written once. One set of 10,000 drawn seasons
  feeds every projection column, so the columns always agree with each
  other; the price is a playoff chance that can differ by under a point from
  the standings page's, which tries every result when few games are left.
  Every column sorts on a click, with one small inline script; the tabs
  still switch without any. A long glossary entry split across two columns
  on the new page, so the shared frame now keeps each entry whole on both
  pages. ESPN's tables shrink with a narrow window while these stayed
  fixed and ran off the side, so each table's width became the most it
  takes, on both pages. The FPI tab's table was narrowed to 650 pixels:
  at 826 its short columns left the team column far wider than on any
  other tab. The fpi glossary was first written in our own short words;
  it now uses ESPN's wording and capitals wherever they hold, because it
  reads as the real thing, and each column's heading shows its glossary
  line on hover, on both pages, as ESPN's do. The standings page then
  got ESPN's sortable columns too, so the sorting moved from the fpi
  page into the shared frame, where a table's sections now sort
  together as ESPN's divisions do. Columns sized by their own text
  looked uneven (REM SOS far wider than its neighbors; T narrower than
  W and L), which is why ESPN fixes its number columns' widths: the FPI
  tab's number columns and each standings tab's number columns now have
  one width.
- 2026-12-18 — **Rankings tab**: the draft order needs the league's final
  1-to-N order. A separate `athc rankings` command was built for it, but the
  order belongs with the standings, so it became the page's last tab
  instead and the command was dropped before it shipped. The tab shows
  once the regular season is over: the teams out of the playoffs first,
  then each playoff round's losers, a loser as soon as its place among its
  round's losers is sure. The command's mid-season search for locked-in
  teams was built too, but the tab does not show mid-season, so it was
  removed.
- 2026-12-18 — **The page is the default**: the page is what the standings
  are for, so the file name is now the command's argument and the page is
  written with nothing typed; `-` prints to the console, as end-user tools
  like wget and pdftotext take it. A name without an extension gets
  `.html`, another extension is refused, and an existing page is replaced
  without asking, as most tools do. The rankings view went too: its places
  stayed blank most of the season.
- 2026-12-18 — **Repeated code in one place**: changing what a tie is worth
  took the same edit in five files, because the win percentage was written
  out five times. A scan found more of the kind, and five groups were
  fixed: the win percentage, the game plan slot name, the rules-file loading
  and value checks, the profile's weighted categories and the scheduler
  writers' games by week. Each now lives once, in the module whose subject it
  is, and the other places call it. Nothing a user sees changed.
- 2026-12-18 — **Tie-breakers stay the manual's**: the Sierra source notes
  left athc's tie-breakers open against the source's own list. athc keeps
  the manual's, which gives every real PNFL playoff field and host since
  2009, so the open item is gone from the notes.
- 2026-12-18 — **Tests run in parallel**: the suite of about 5,000 tests took
  about 5 minutes running one test at a time. pytest-xdist now runs it on
  every CPU core, in under a minute. The Windows Sandbox game tests share one
  worker, since only one sandbox runs at a time.
- 2026-12-18 — **A tie is a quarter of a win**: athc counted a tie as half
  a win, but the game counts a quarter ((4 × wins + ties) ÷ games), so a team
  with two ties could be placed differently than the game places it. Every
  W-L-T % athc works out now uses a quarter: the standings order and its
  tie-break steps, strength of schedule and victory, the playoff race and
  the PCT column.
- 2026-12-18 — **PCFL team art**: the college teams show no art of their
  own, and the logos, helmets and banners live in the game's `boa` image
  archives, which had no spec. `docs/formats/boa.md` and an ImHex pattern now
  describe them, the `.lge` and `FILE.DAT` specs say how a team's NFL id and
  the league's NFL flag are set, and a TODO proposal lists the steps to give
  each college team an NFL team's slot.
- 2026-12-18 — **0.1.1**: the changelog had only three of the changes since
  0.1.0, so it was rebuilt from every change made since and now ships.
  0.1.1 dropped a section from the game plan rules, and a 0.1.0
  `gameplan.toml` stops every game plan check, so the setup.exe replaces
  that one file in each league when installed over 0.1.0 and keeps the
  rest. The installer test had not run since 0.1.0: three of its checks
  still expected the old `(s)` wording and its `generate-schedule` runs
  lacked the previous season's `.dat`. It now also runs `injuries`,
  `standings` and `gameplan create` and the upgrade over 0.1.0.
- 2026-12-18 — **Sierra source into the other docs**: what was read from
  Sierra's source sat only in the research notes, so the game behavior doc
  still said "not seen yet" where the source had the answer. That doc now
  carries the parts that fit it (injuries, new players, camp, aging,
  retirement, awards, draft order, the order between seasons), each marked
  as from an earlier build and not checked in the game; the research decoder
  and the old format notes use the specs' names.
- 2026-12-18 — **Libraries match the specs**: the specs were filled in from
  Sierra's source, but the libraries still used the old names (`permutation`,
  `unknown`, `map_offset`, `reserved`) and a few old rules, so code and spec
  told two stories. Each library now uses the spec's names and checks the
  spec's rules: every play category code is named as the game names it, and
  a profile's specific-play count is judged with its plan flag. The `.pyr`
  got no new limits: the file is the game's, and athc only reads it. Six
  spec sentences the work proved wrong were fixed on the way.
- 2026-12-18 — **athc injuries**: a coach could not tell from the game's
  P-1 whether a player would still be hurt for the next game, so a new
  command lists one team's injured players with each one's status now and
  after the next weekly healing, worked out by Sierra's rules. The goldens
  were checked by hand against the league's week 14 files, the game's
  screen and the week 15 files.
- 2026-12-17 — **Standings page**: the standings showed who leads, not who
  is in, out or still racing. `athc standings` now prints the division
  standings with each team's playoff chance, and `--html` writes and opens a
  page laid out like ESPN's NFL standings: Standings, Playoff, Expanded and
  Vs. Division tabs, clinch marks, the tie-breaker behind each seed and,
  with two weeks left, a Playoff Picture tab with what each team needs. Chances come from FiveThirtyEight's Elo, so a
  stronger team's games count for more; a tie on points or the coin counts
  either way, so a mark is never wrong.
- 2026-12-17 — **FILE.DAT spec**: the end zone names and field logos are in
  the game's `FILE.DAT` archive, which had no spec, so `docs/formats/file.md`
  and an ImHex pattern now describe the archive, its name hash and its
  shapes, palettes, screens, fonts and scripts.
- 2026-12-17 — **Specs from Sierra's source**: the specs still called fields
  unknown that Sierra's source already names, so a session re-derived the
  `.lge` season byte by hand. Every spec and ImHex pattern now carries what
  the source says, each point checked in the source itself and against the
  league files; where the two disagree, the files win and the spec says so.
- 2026-12-17 — **fbpro98_injury**: the planned injury-status command needs
  the injury names the game shows, and a `.pyr` holds only an index, so a
  read-only library reads the names from the game's own `injury.dat`. The
  layout is shared with `msg.dat`.
- 2026-12-16 — **check-ppp**: the warning for game plan categories the
  profile never calls was noise, since no league requires a profile to call
  every category, so it and the gameplan rule that could make it an error
  are gone.
- 2026-12-13 — **Settings file keywords**: `athc config edit`, `path` and
  `reveal` took a file name and reached only `league.toml` among the
  league's files, so they now take a keyword, `athc` (the default),
  `league`, `gameplan`, `profile` or `scheduler`. `--league` alone no
  longer switches to `league.toml`; it only picks the league. File names
  are no longer accepted.
- 2026-12-13 — **gameplan create**: making a new game plan meant copying an
  existing `.pln`, then running `set-normals` and `set-specials` on it.
  `create` does it in one command from the two lists, starting from a blank
  game plan that holds the game's stock special plays, built into athc so no
  game file is needed. Any bad play stops it so a half-made game plan never
  lands, and an existing one needs `--force`.
- 2026-12-13 — **`--runslow` for slow tests**: slow tests were hidden by a
  `-m 'not slow'` in the pytest config, which is not how pytest's own docs
  do it. They are now skipped unless `pytest --runslow` is given, the
  pattern from those docs.
- 2026-12-13 — **Dev config is each developer's own**: `config/dev/` held one
  developer's settings, so they showed as changes on main. Git now ignores
  it, a developer makes it by copying `config/release/`, and the tests that
  checked it went, since tests shouldn't depend on one machine's settings.
- 2026-12-12 — **Check lines read like a checker**: the check lines mixed
  brackets, setting names written like code, hex codes and `(s)` plurals,
  and check-ppp's cross-check lines didn't say whether they counted. Every
  line under a file now reads subject, `error` or `warning`, message, like
  eslint or gcc; counts use real plurals; categories have names; caps show
  the plays allowed; `replace-play` and `profile diff` lost their brackets.
- 2026-12-11 — **Required specials need a custom play**: the forum lists six
  special plays each game plan must have, and every game plan already holds
  a stock play in each, so a required special category with only its stock
  play passed and the rule never fired. It now needs a custom play, and the
  clock categories, which have no custom slot, can't be required. With both
  special rules on, a required special with only its stock play is listed
  once.
- 2026-12-11 — **TODO cleanup**: finished items left TODO.md, with the
  ones no longer valid: a release README listing every command's messages
  (the guide rewrite chose what-to-do sections instead), PCFL schedules
  (done), and a second copy of the replace-play list item. Finished work
  with no entry of its own here: the October 1.0.0 command-line plans that
  gave every tool its current command line, and the review of every
  command's help text.
- 2026-12-11 — **Keywords**: the help and the usage guides now call off1,
  off2, def1 and def2 keywords, a word coaches who are not technical
  understand, and README.txt says where athc finds their files and why to
  use them.
- 2026-12-11 — **One usage style**: the help named the same kind of value
  three ways (`[PATH]...`, `GAME_PLAN`, `--path PATH`), so each placeholder
  is now named for the thing, repeated with `...` where it can repeat:
  `gameplan check [GAME_PLAN]...`, `profile check [PROFILE]...` and
  `--path GAME_PLAN`. check-ppp takes a folder or two files in either
  order, so it shows `[FOLDER | FILE FILE]` with a help row for each; the
  usage guides match the help.
- 2026-12-11 — **Profile rules match the forum**: a check of the PNFL and
  PCFL profile rules against the league's forum found 1st and 0-1 limited
  all over the field, where the forum limits it only inside the DEF 5, and
  three forum rules missing: no Pass Dazzle on offense on 4th and 1, and on
  defense Pass Long and Pass Dazzle only with more than 10 to go on 1st and
  2nd down, and no Pass Dazzle on 3rd and 1.
- 2026-12-11 — **Exact substitution limits tested**: an exact substitution
  percent was tested only at its value and 10 off; it is now also tested one
  below and one above, like every other limit.
- 2026-12-11 — **Standings: one rule set**: athc ranked a league three
  ways (the game's, the NFL's, generate-schedule's) and generate-schedule
  ranked again with its own copy, which compared division place across
  divisions. A check of every PNFL season found the game does not follow
  its manual exactly, but the manual matches every playoff field since
  2009, so the manual's rules are the one set. The league's 1-to-N order
  became the rankings; a place shows only once nothing left to play can
  change it, which needs the playoff games not played yet, so the `.lge`
  reader keeps them with their teams. The rankings count a team in such a
  game as having reached its round, or a team out of the playoffs would
  move once the field played. The
  scheduler now asks the standings library, with the previous season's
  `.dat` for net touchdowns, and the `.lge` library's own ranking went.
  Both seasons the league published still come out the same, and so do the
  schedule goldens.
- 2026-12-11 — **Rollout margin setting**: the distance that makes a pass a
  rollout was fixed at 100 in code; leagues need their own, so it is now
  `rollout_margin` in `[playpool]` of league.toml (a setting, not a game plan
  rule; a whole number from 0 to 2000), passed to the pool by every command
  that reads it.
- 2026-12-11 — **`[playpool]` section**: `play_path` moved from `[league]`
  to a new `[playpool]` section of league.toml, so the play pool's settings
  sit together; `athc config get/set play_path` read and write it there,
  and `play_path` left under `[league]` is an unknown key.
- 2026-12-11 — **README shortcuts**: the Start menu got an "Assistant to the
  Head Coach" folder with a shortcut to every README, since coaches who are
  not technical would never find the command guides in the install folder.
- 2026-12-11 — **0.1.0, the first release**: the command guides were
  rewritten first. They listed every line a command prints, in long
  paragraphs, which no coach needs; each now follows the usual command-page
  order (usage, description, arguments, options, examples, settings, exit
  codes, what to do when something goes wrong, see also), checked against
  man pages, git, gh and winget. README.txt gained a list of every command,
  one line each, for coaches who are not technical. The two changelogs had
  come to say the same thing, so CHANGELOG.md went, and 0.1.0 ships no
  changelog at all: Poetry, ripgrep, just and uv had none at their first
  release either, since there is nothing yet to compare against.
  `docs/usage/CHANGELOG.txt` starts with 0.2.0, plain text like the other
  shipped docs, since a coach's copy of a Markdown file would show its
  marks.
- 2026-12-10 — **Play file cache removed**: the slow first run of the day
  came from Windows Defender scanning the play files, not from reading them,
  so the cache (2026-10-15) went: every run reads the play pool directly
  again.
- 2026-12-10 — **Review of the nine merges**: the stats file's database
  layer kept frozen tuples from before the mutable-model rule, so it is a
  mutable model with lists now and the slots test covers it; an
  autocontinue reload with several problems said the old settings were
  kept on its last line only; `LeagueConfig.table()` lost its last caller
  and went; test matrices, the CHANGELOG, STATUS and a few links still
  described the code before the merges; the finished code page spec and
  plan went; tests that still took expected values from athc's own code
  write them out by hand.
- 2026-12-10 — **Format specs**: the test-sources audit (2026-10-18) found
  specs that disagreed with the real files. Checked against the game:
  its Play Editor names special 0x01 "Field Goal/PAT", so the specs do
  too; every repo `.pln` shows the J95 counts are custom plays in normal
  slots, stock plays in normal slots and custom plays in special slots;
  the play-call screen shows a situation's number plus 1; and Sierra's
  source sizes a play's buffer with a signed 16-bit count.
- 2026-12-10 — **Config messages**: the branch from 2026-10-15 that gives
  every settings and rules problem one plain form (`Unknown section`,
  `Unknown key`, `Invalid 'key=value'`, `Invalid TOML`) merged after main
  moved the settings to `athc.toml` and dropped `pdbtoexcel.toml`. The
  forms now cover `athc.toml`, `league.toml`, the rules files and
  `[convert-pdb]`; main's later behavior stands where the two differ: a
  missing category order is empty, and the profile rules take the league's
  labels.
- 2026-12-10 — **Test sources**: an audit of every test file (2026-10-18)
  found tests whose input or expected values came from athc's own code
  (constants, layouts, writers, readers, the ranking it tests), so a bug
  there could pass for correct. Those now come from real game files or
  hand-written values: the Windows error texts and TOML messages, the
  `.lg2`, `.lge`, `.ply` and `.pdb` byte builders (layouts from the format
  specs), the writer and command results (checked byte by byte at the
  documented offsets), and the scheduler's pairs, counts, standings and
  report rows. Merged after the later test reviews, so their tests and API
  changes stay; the convert-pdb golden is kept beside the hand-worked
  checks, and copy sources that must differ from their target are test-set
  profiles with bytes set by hand, never a coach's real files.
- 2026-12-10 — **profile tests**: an earlier review of the profile tests
  (2026-10-18) merged after the 2026-10-23 one had covered most of it,
  including the non-table rules check. The later review's tests stay; only
  the cases it lacked came over: the other side's label in a rules section,
  `allowed` and `audibles_allowed` of the wrong type, a missing rules file
  among several, a bad section beside a good one, each situation filter on
  its own, rules staying on their side, a defense `mandatory` met by any
  direction, a defense extra category, every copy option at once and a
  malformed copy source. The writer's side-mismatch message said "a
  offense"; it now says "an offense".
- 2026-12-10 — **athc**: release docs (written 2026-10-18) reviewed against
  the pdf-converter release (README, CHANGELOG.txt, the installer), Keep a
  Changelog, makeareadme and clig.dev, and every command's help. The README
  was long and detailed; it is now short, with setup through `athc config
  set`, a getting-started list, the four status words, the exit codes and a
  getting-help section. The shipped CHANGELOG was the repo's dev changelog
  renamed; a user-facing CHANGELOG.txt in `docs/usage/` replaces it, as in
  pdf-converter. A per-message reference like pdf-converter's was left out
  because athc's messages name the file and the problem. USAGE_ORIGINAL.txt,
  the help of a never-released version, went. Merged after the docs regroup,
  so the per-command files in `docs/usage/` replace the short COMMANDS.txt
  and SCHEDULER-COMMANDS.txt this work had written.
- 2026-12-10 — **Sandbox test: newer than what is installed.** The
  newer-version check faked one patch above athc's own version. A setup.exe
  passed with `-SetupExe` can carry a higher version, so the fake came out
  older and the check failed though the setup.exe was right. It now fakes one
  patch above the installed version.
- 2026-11-05 — **autocontinue hot corner dropped**: the hot corner, its
  `hot_corner` setting and `--hot-corner/--no-hot-corner` are gone, so
  Ctrl+C is the only way to stop the watcher by hand. pyautogui's fail-safe
  is turned off when the watcher starts, so no screen corner stops a click.
- 2026-10-27 — **Windows ANSI code page**: the readers, writers and
  `validate()` of every file library with text fields, and convert-pdb's
  `.pdb` reader, moved from ASCII to the Windows ANSI code page through one
  helper (`athc/gametext.py`), strict both ways, because the game stores
  names that way and a play named É works in it. The play pool skips a play
  whose path the game cannot store, and `play_dir()` and `playpool check`
  refuse a pool folder whose name it cannot store. The format specs say so.
  athc is Windows only from here.
- 2026-10-26 — **fbpro98_lge rosters**: the reader now decodes the R03
  chunk it used to skip, so every `Team` carries its roster: a coming tool
  needs each team's players and depth, and `.lge` parsing belongs in this
  library, not in the tool. The model follows the spec's
  section 6 (the training camp in the screen's group order and the `.pyr`
  rating order, the permutation and 60-byte table kept as read for a
  writer), with one `LgeFile.validate()` on the pyr library's pattern,
  which the reader does not call: nothing but the camp bytes can break a
  rule, and a tool that never looks at rosters should not be refused its
  league over them; whether the game would refuse such a file is untested,
  since no sampled file has one. A scan of every `.lge` under `tests/`
  showed the spec's camp rules hold in every real file; only the two
  conference league files the integration tests build broke them, because
  the test builder wrote its roster zeros unmasked, so the builder now
  masks and the files were regenerated (the schedule goldens do not depend
  on roster bytes). The ImHex pattern had the roster tail wrong (a 9-byte
  permutation and 65 zero bytes); it now matches the spec, checked headless
  against `PNFL.lge`. `resolve_team`, `team_not_set` and `TEAM_KEY` are
  exported from `athc.cli`, so another package uses the team layer without
  the private module. A test review then tightened the tests: the
  later-team `validate()` case now gives that roster a number unlike its
  position, the reader's camp case no longer repeats the model's messages,
  and the test matrices say what the real files cannot pin. A design review
  then reshaped the roster: a slot's index and status are the roster's, not
  the player's, as with a profile's situations, so the 63 `RosterSlot`s with
  their `SlotStatus` became four lists, `assigned`, `open_active`,
  `open_inactive` and `injured_reserve`, at the screen's sizes, each
  holding a `RosterPlayer` (id and jersey) or `None` for an empty slot;
  `players` joins them in slot order. Slots are counted from 1 wherever
  they are numbered in words (the spec, the docs, the messages), since a
  list index is not a slot number; `validate()` names a place as the
  game's screens do ("Assigned slot 4", "training camp: QB: AC") rather
  than as a Python index.
- 2026-10-26 — **fbpro98_pyr**: a read-only library for the `.pyr` player
  file, on the mutable-model shape (plain dataclasses, dicts by id,
  one `validate()` the reader calls last). The coding table is learned from
  the record ids as the spec describes and the body decoded in one
  `translate`, so the 9,000-player file reads in milliseconds. A scan of the
  22 `.pyr` files in the game folder decided what `validate()` checks: ratings
  0-99, positions 0-14 and the spec's groups hold everywhere; the
  position-group pairing and potential-above-actual do not (the PNFL itself
  breaks both), so they are read, not enforced. The spec's header marker and
  zero bytes at 0x36-0x3B became one unknown field like the record's, kept
  and never checked, so the four old stock files that hold `FF FF` there one
  byte earlier than the rest read too. Fixtures: the spec's own sample
  snapshot (2049 after week 6, where its injury examples hold), the smallest
  stock league, the one the spec names and one of the old layout.
- 2026-10-26 — **Mutable file models**: the six `fbpro98_*` libraries moved
  from frozen models edited by copying (`dataclasses.replace`, `with_*`
  methods) to mutable models edited by assignment, the shape the mainstream
  file libraries use and the one the coming `.pyr` library will copy. Tuple
  and `Mapping` fields became lists and dicts; the `__post_init__` checks
  moved into one `validate()` on `GamePlan` and `Profile`, which `parse_x`
  runs (a bad file is still the library error) and `build_x` runs before
  packing, and which now covers every field width the format imposes, so a
  stock play name over 8 characters or a plan too big for its offsets table
  is refused instead of cut or crashing. `build_gameplan_bytes` and
  `build_profile_bytes` became `build_gameplan` and `build_profile`. Every
  `write_x` and both config writers go through a new `atomic_write`: a temp
  file beside the target, swapped in, so a failed write leaves the old file
  whole; it opens the temp file itself, since `tempfile` on Windows spins in
  a folder that refuses new files. The gameplan commands edit the plan in
  place, `replace-play` trying each replacement on a copy; `profile copy`
  edits the target in place. A plan review found the shared default
  substitution pair (now one object per group), the message wording rules
  and the `tempfile` trap.
- 2026-10-23 — **CLI tests**: a review of the integration tier and the CLI
  unit tests. The `data/ppp` plans and profiles were a coach's real week 6
  files; they are now the test set the game test already uses, and find-play's
  slot constants follow it. The schedule report golden was only checked by
  rebuilding the report in memory; the written report is now checked row by
  row. profile check, profile copy and check-ppp gained the bug-in-one-file
  test the gameplan commands had; convert-pdb a missing or folder game plan
  option and a locked plan; config edit and reveal a first run; the root help
  the hidden generate-schedule. Shared path handling moved to one unit file,
  the team-resolver limits stay with check-ppp alone, partial help checks of
  pinned screens, pinned counts and repeated usage errors went, validator mocks
  became empty rule files, the layering tests now see the overlay, and the
  packaging checks run the installed `athc` script. Copied helpers moved to
  conftest, the convert-pdb runs use a one-week PDB (half the run time), and
  eight stray list files left the game fixture. The list goldens match a decode
  made from the specs alone. Golden files are standard practice, so the
  regenerate flag took the usual name, `--snapshot-update`, and the testing doc
  now says only to update an expected file for an intended change, after
  checking it. A blank or path-like league name no longer names the leagues
  folder as missing. check-ppp and standings were the only commands whose help
  screen was not checked in full; now it is.
- 2026-10-23 — **gameplan tests**: a review of the rules, validator and
  writer tests found gaps: no cap of 0 or of 100%, no optional category short
  of its minimum, no offense special name, no listed special replacing an old
  one, and layering never shown to keep an earlier file's other rules. The
  shipped rules loaded with the PNFL labels instead of each league's own,
  game plan slots and pool plays carried category bytes no real file has, and
  several tests repeated another or checked only part of a result. The tests
  now cover each gap, build game plans from the pool's own plays and compare
  whole results; the repeats and the named-tuple tests went. `config/dev`'s
  GLP rule gained the timed-pass cap `config/release` has. A ratio such as
  `"1"` or `"0.5"` was accepted, though every rules file and the design write
  a ratio as n/m; it is now a rules-file error. The `parse_play_list` tests
  moved to `tests/unit/test_cli_gameplan_common.py`, beside the other CLI
  unit tests, since the code is the CLI's. Found but left
  alone: a bad key ends the rest of its section, though the design says
  loading reports every problem at once.
- 2026-10-23 — **playpool tests**: a review of the play-pool library's tests
  found folder rules no test could fail (`Screens` and `R&SDefs` on their own,
  the deeper category folder, the `43` prefix, the side and `Screens` folders
  without labels), `to_dict` checked a few keys at a time, and the two
  path-order tests passing without the reader's sort, since NTFS already lists
  a folder sorted. Each rule got a test, `to_dict` is compared whole, and the
  path-order tests list the folder in reverse. Seven tests that repeated
  others went, as did the playpool copy of the empty `PS7Xmids.ply`, which
  the fbpro98_play tests already pin. A run play in `Screens` got `screen`,
  though playpool.md says only a pass play does; now only a pass play does.
  Any folder starting `34` or `43` marked the defense side even when the rest
  was no label, so an offensive play there warned; now the rest must be a
  defense label, as playpool.md's "unrecognized folders never warn" says.
- 2026-10-23 — **profile tests**: a review of the tool logic's tests found
  rules that match together never tested together (`allowed` intersecting, a
  shared `mandatory`, the strictest minimum), same-named sections across
  files, most filter values, category names, league labels and special slots
  only spot-checked, the User Specific skip in the extras check and the
  weight-1 edge untested, and bounds probed away from the limit; all filled.
  The rules fixture now has the shipped rules' shape (allowed lists, the
  compatibility flag, ranged substitutions), so the goldens pin TST-DEF1's
  three substitution breaks; both goldens list every violation. Tests that
  restated constants or Python behavior went, OFF1-relative counts became
  exact results, and the writer's source now differs in every slot. Three
  loader inputs crashed instead of giving a rules-file error (`offense`,
  `defense` or a section not a table, a non-string `fields` entry); the
  loader now checks them the way the gameplan loader does. The `load_rules`
  and `display.py` docstrings and the design doc's layout now match the code.
- 2026-10-22 — **tie-break docs**: no doc held the NFL's procedures or the
  manual's lists in full, and the standings design doc mixed the rules with
  how the code applies them. The third-party rules now have a folder of
  their own, `docs/specs/`, with the NFL's page restated step by step in its
  own order and terms and the manual's rules as the project recorded them;
  the side-by-side comparison moved there from research; the design doc
  keeps each step's exact arithmetic, how level groups are ordered and the
  readings athc chose where a source is silent. `docs/README.md` listed
  every doc and went stale with each one; it is now a map of the folders
  and their entry points, and the architecture doc keeps only what each
  kind of doc contains.
- 2026-10-22 — **standings tests**: a review of the feature's tests found
  that most tie-break steps had a test of their arithmetic and a test that
  read the list, but none that showed the step deciding a league where the
  next step would have said otherwise, and that the real files' ties never
  reach past conference record. Every step of every list now has such a
  built league, its order worked by hand; the one-direction tests of a
  list's last step got a seed and the mirrored case; the integration test
  that checked the command against the library it wraps checks goldens; the
  matrices say which tests use made-up steps.
- 2026-10-22 — **standings**: a review against the NFL's draft procedure
  found the `nfl` league order breaking a tie between teams of both
  conferences from the top, where the NFL finds each division's, then each
  conference's, then the league's lowest club, which picks first. The two
  differ when results run in a circle. The ranking now resolves such a group
  from the bottom, the lowest club last; same-division and same-conference
  groups are unchanged.
- 2026-10-22 — **standings**: the game's and the NFL's tie-breakers end with
  net touchdowns, which the `.lge` lacks and the `.dat` holds, so
  `athc standings` now reads the `.dat` beside the `.lge` and passes one
  touchdown record per team to `fbpro98_standings`, which runs the step last
  before the coin toss; the scheduler's order stays as generate-schedule
  ranks it, with no such step. On the way `fbpro98_stats` was split into a
  c-tree database layer and a football layer, so the coming stat corrections
  only add to it. Verified against the game's own season-end standings of
  2044, 2045, 2046 and 2048 and the `.lge`'s points of 2044-2048; no PNFL
  tie of those seasons reached the step, so built leagues exercise it.
- 2026-10-22 — **fbpro98_profile situations**: a situation stored its number
  and five game-state buckets, all fixed by its place in the profile, and its
  constructor cross-checked them. It now holds only its rules, as a game
  plan's slots do; the profile decodes the place into the game state and walks
  the situations with both, and profile check, diff and copy read them from
  that walk. Files, checks and command output are unchanged.
- 2026-10-22 — **fbpro98_play follow-ups**: the review's open points, settled.
  A record offset below 25 (inside the header or category bytes) parsed as
  garbage, so the reader rejects it and ply.md lists the rule. The game's
  source (`PLAY.CPP`) names the Dazzle categories "Razzle Dazzle Run/Pass" on
  both sides, so the defensive enum, the profile category table and the docs
  drop "Run Dazzle / Pass Dazzle"; the league labels are untouched. The
  fixture-naming convention now says a real game file keeps its real name.
- 2026-10-22 — **fbpro98_play tests**: the first of the per-subpackage test
  reviews. It found the rollout margin only ever tested at 100, one real
  fixture pinned by nothing, `parse_play` keeping an unknown category
  untested, no case for a lineman without a snap spot or an unrecognized
  defense, and size limits probed far from the edge; all filled. The
  unknown-category and bad-header messages are now pinned in full, the front
  tests are one parametrized test per rule, category resolution is tested at
  `resolve_category`, and the tests that restated the enums, repeated what
  the parser already enforces or pinned incidental behavior (offset 0) went.
  The zero-byte `PS7Xmids.ply` is named as such. The matrix was rewritten.
- 2026-10-22 — **fbpro98_gameplan tests**: a review of the library's tests
  found the reader's truncated-record and S98-overrun errors untested, size
  limits tested far past the boundary, a stock play never written into a
  normal slot, tests that skipped when a committed fixture did not fit, and
  goldens that only sorted another golden. The tests now cut and shift the
  fixture bytes at each limit, write a stock play and a custom special play
  through the writer, pad both sides, and fail instead of skipping; the
  name-sorted goldens went and the special-play names moved inline.
  `docs/formats/pln.md` said only defense files carry the parity pad, yet
  the game-saved offense plans carry it too; it now says either file, when
  the size needs it.
- 2026-10-22 — **fbpro98_lge, fbpro98_lg2 tests**: a review of the two
  league-file test suites found the fixtures and goldens sound (every file
  real and used, every tie recomputed from the games) but a few gaps: the
  strength-of-schedule test could not tell each-opponent-once from
  every-game counting, a tree with more divisions or teams than its counts
  say was untested, as were an empty week, the playoff rounds' week
  numbering, the `<buffer>` path, the `.lg2` error offsets and its
  size-before-fields order. Each got a test; the `.lg2` team order is now
  checked against the `.lge`; a dataclass-access test, a redundant `ranked`
  test and a duplicate team walk went.
- 2026-10-22 — **fbpro98_profile tests**: a review of the profile library's
  tests found the situation layout pinned only at situations 1 and 2520 (a
  consistent swap of two buckets would have passed), the PAT weight rule and
  three I95 checks untested, the field goal range tested past one limit only,
  and a third of the writer cases and a quarter of the reader cases restating
  what the byte-identical round trip or the model already proved. The gaps got
  tests from the spec's layout and offsets; the redundant cases went; the
  pinned values became one table per fixture; missing fixtures now fail
  instead of skipping; two stock profiles no test opened went. A situation's
  range message had the wrong closing bracket.
- 2026-10-21 — **gameplan**: set-normals checked a list for special plays
  first and stopped there, so a missing or wrong-side play on another line
  showed only after the special one was fixed. It now reports every bad line
  in one run, the special ones still pointing to set-specials. A check in the
  play-list reader that could never be false went.
- 2026-10-20 — **stats files**: compared the 2047 season's weekly `.dat` and
  `.idx` pairs to see how the game maintains them (updated in place,
  last-game records deleted and re-added, deleted slots reused, playoffs
  touching only last-game records) and matched the header to FairCom's
  c-tree Plus V6 file header. The weekly behavior went into
  `docs/fbpro98-game-behavior.md`; the header mapping, the delete-stack and
  reuse rules, the index's free-node stack and the node capacities went into
  `docs/formats/stats.md` and its pattern.
- 2026-10-20 — **athc tests**: an audit of the file libraries' tests found
  that every `test_schema.py` only restated its module's constants and that
  the frozen-dataclass tests only checked Python. Those went, with the `.lg2`
  model tests, whose model has no logic; `docs/testing-unit.md` now says so.
  The audit's other findings are not acted on yet.
- 2026-10-20 — **fbpro98_stats**: the standings' net-touchdowns tie-breaker
  needs touchdowns the `.lge` does not have, and stat corrections will need a
  writer, so the `.dat` got a read-only library in the shape of the other
  readers. Tests run on four of the 2047 PNFL season's files; season points
  rebuilt from the stats match the `.lge` at week 1 (from week 3 the `.dat`
  gives Pittsburgh a touchdown the `.lge` score lacks). The real files also
  showed that game details keep the team's own opponent and score in its
  opponents' blocks too, and the latest regular-season game in season
  blocks; and that a Hall of Fame points record can hold a zero count,
  conference and points. The stats
  spec and the stat-corrections proposal were updated to match.
- 2026-10-18 — **gameplan**: a review of the tests found rule limits tested
  on one side only, validator messages checked only through the two golden
  reports, the duplicate-play rule with no test of its own, untested rules-file
  keys (`custom_special_play_required`, the shapes of
  `required_special_categories`, a bad fraction), and tests that only checked
  the exit code. Each limit is now tested at the limit and one past it on both
  sides, every violation message is pinned, the clean `check` runs on real
  rules instead of a mock, and duplicate usage-error tests went. New command
  tests cover a wrong `--league`, a bug in one file of a batch and a play list
  that does not fit; the test matrices follow.
- 2026-10-17 — **athc**: the setup.exe now reads the installed version and
  refuses to install over a newer one; the same version or an older one is
  replaced as before. The sandbox test fakes a newer install to prove it.
- 2026-10-17 — **convert-pdb**: the Options sheet's Highlight Selected Row
  option went; an `.xlsm` now always outlines the selected row, and the
  category lists moved to the left of the sheet. The golden workbook test ran
  three seasons of stats against the small test pool, so it warned about
  every missing play and checked only the ones the pool had; it now uses a
  real week's PDB with its own pool holding every play in it, so it runs with
  no warnings. A first try copied those plays into the shared test pool and
  broke the release sandbox check that pins that pool at 128 plays, so they
  moved to a folder of their own. AGENTS.md's project meta list now names
  WORKLOG.md.
- 2026-10-17 — **athc**: PNFL and PCFL are clones, so each league carried the
  same convert-pdb settings twice in its own `pdbtoexcel.toml`, while the rest
  of convert-pdb's settings sat in `athc.ini`. Settings now have one home and
  one format: `athc.toml` replaces `athc.ini` (TOML like every other settings
  file, tomlkit for `config set`), and a league overrides a tool's table key by
  key in its `league.toml`, through one shared merge that remembers which file
  set each key so every message names it. convert-pdb is the first tool on it;
  `pdbtoexcel.toml` went. The branch review found `config set league` could
  pull a key written above the first table into a new `[athc]`, and a
  non-UTF-8 `league.toml` crashed; both fixed with tests.

- 2026-10-14 — **scheduler**: phase 1's difficulty line aimed each team's
  average opponent conference rank, so a 4-team-division team had all five
  non-conference games tilted where a 5-team-division team had four. The
  target is now a sum, tilted over the league's smallest count with each
  extra game a neutral rank 5. The hard-coded top-half/bottom-half opponent
  rule went. The PCFL gets `random_nonconference`: seeded random pair weights
  in the same solve, so a seed repeats its games on any machine. The rules
  file now reads `[solver]` then `[phase1]` beside `[phase2]`, with the time
  limits named by phase and `--phase2-time-limit` to match.
  Unknown tables and `[solver]` keys are now errors, as in most mainstream
  tools, so a misspelled name no longer falls back to a default silently;
  like those tools, the error names only the unknown key, not every valid one.
- 2026-10-14 — **athc**: review of every console and run-log line. The
  2026-10-09 concerns were checked against the code and mainstream tools; the
  pool lines stay as the nag to fix the pool, find-play's misses go, plus
  wording and line-form drift from the 1.0.0 CLI work and a doubled level word
  in the run log. Fixed per the plan.
- 2026-10-14 — **docs**: `docs/` had 120 files in 36 folders: a folder per
  module with same-named READMEs and ARCHITECTUREs that overlapped, specs two
  levels down, and 27 superpowers specs and plans for merged work. Now one
  folder per kind of doc, flat inside: one doc per module at the top (README
  and ARCHITECTURE merged), `formats/` for every file spec with its patterns,
  `research/`, and `proposals/` for pending designs and plans. The
  superpowers files and the 1.0.0 CLI designs and plans went, and AGENTS.md
  holds the rule that a finished design and plan fold into the docs and go,
  so proposals is for pending work.
- 2026-10-14 — **docs**: the tie-breaking docs were scattered: the methods'
  steps lived only in a spec, three specs and three plans for merged work
  sat under `docs/superpowers/`, the tie-breakers research note was untracked,
  and the lge-standings spec described a point-differential order the code
  had dropped. The standings library's ARCHITECTURE is now the design doc
  (engine, steps, each method); the research note (the manual, the NFL,
  pnfl.biz and the scheduler side by side) is tracked under
  `docs/design/research/`; the six specs and plans went.
- 2026-10-13 — **standings**: a new `athc standings` command, the first user
  of the standings library. It shows the league's standings as played so far,
  as the game's standings screen or ESPN's League, Conference and Division
  tabs, so a commissioner can check them without opening the game. A fixed
  coin toss keeps the order the same on every run of the same file. The
  review caught PCT rounding a half down (13-3 read `.812`); it now rounds up
  as ESPN prints it.
- 2026-10-13 — **fbpro98_standings**: tie-breaking moved toward its own library,
  since it is a game rule and not part of the file format. One engine ranks
  for three methods (the game's, generate-schedule's, the NFL's), from one
  season or from last season's results for this season's divisions, with
  team moves for renamed teams and a seeded coin toss. Nothing uses it yet.
- 2026-10-13 — **playpool**: play attributes from the play's own bytes. The
  filename filters in `playpool.toml` guessed at what a play does and needed
  a per-league exception list, so `fbpro98_play` now reads each player's
  logic boxes and tells a timed pass, QB run, rollout and defensive front
  from them; only `Screens` still comes from a folder. The review follow-ups
  renamed `qb_draw` to `qb_run` (a QB sneak is a QB run, not a draw) and made
  every offense attribute read from the snap on.
- 2026-10-13 — **scheduler**: how a division whose members changed gets its
  finish order. The lge library's method that ranked an arbitrary team list
  was rejected as a kluge. The previous season stays as it stood, ranked by a
  plain library function the loader calls once per division; a loader sort
  was the simpler alternative but would have been a second standings rule.
  The moved-team cases are documented with the 2047 AFC East; the dead
  point-differential research files went.
- 2026-10-12 — **scheduler**: the standings come from the game's own league
  files instead of a hand-written INI per season. The lge library grew the
  played games, playoff results and the unplayed count; a new loader matches
  the previous season's teams to the upcoming season's by name (with a
  `[renames.<season>]` table, since a realignment moves team numbers around)
  and ranks them. Point differential, the library's own tiebreak, got two tie
  groups of the real 2048 order wrong; the league's strength-of-schedule rule
  reproduces it exactly, so the scheduler uses that for the overall order.
  Conferences and divisions now go by file position: the PNFL's conference
  names are empty. The divisional golden moved to the real 2047 -> 2048 files;
  the conference league gets a built pair so its goldens stayed.
- 2026-10-09 — **athc**: review of the error-wording branch. Choices made
  while building it were checked against mainstream tools: a file in use
  keeps Windows' own words, a game-file reader writes its own sentences
  instead of having them rewritten, a key never starts a sentence (style
  guides say to reword), and the screen-grab warning says the likely cause,
  as yt-dlp and urllib3 say what they were trying. A missing button image is
  a broken install, so it stops the run instead of retrying forever. The
  deferred items followed: config files that cannot be opened fail, play
  lists with a BOM read, unknown keys list the valid ones, and the scheduler
  names its table and key first.
- 2026-10-09 — **athc**: error wording, from the console review's open items.
  Research into Windows' own tools and end-user Python tools set the style:
  Windows' phrases for file problems, whatever call hit them, and every
  `FAIL` / `WARN` line a sentence that names its file once. A file error
  reads the same whether athc finds it first or Windows reports it, a rules
  file with several problems is several labeled lines, play-list errors point
  at the real line, and Python's lists and bytes no longer show through.
- 2026-10-09 — **gameplan**: `replace-play` takes a list of replacements and
  uses, per gameplan, the first one not already in it with which the
  gameplan passes `check`, so a swap never leaves a gameplan failing, say
  with a duplicate or one rollout too many. It loads the rules and the full
  play pool the way `check` does, since the attribute caps need the
  playpool rules. The path became optional, the last name counting as the
  path when it looks like one.
- 2026-10-09 — **fbpro98_lg2**: stock leagues are read, not rejected. All
  three layouts are fully specified and differ only in the folder field, so
  one parser serves them; the old stock check became `league_type`, so a
  caller can still tell them apart. `check-ppp` still fails on a stock
  league, now by checking `league_type` itself.
- 2026-10-08 — **athc**: the eight console follow-ups decided after the
  review landed, in order: an error carries its file's path as data and
  composes `<path>: <reason>` itself, the way `OSError` does, so the readers
  and loaders pass the path and no line names a file twice; a missing named
  file is `FAIL <path>: not found` through one shared helper, never
  Python's errno text; an unwritable log folder is one `FAIL` line, not a
  traceback; bare `athc` logs one line instead of its help; `playpool
  check` says `not found` for a missing folder; a play list from the
  console carries no `- ` prefix and `find-play` prints no tally for a
  failed single path; the check commands catch per item in the loop; and
  every single-line CLI stream is pinned whole, the shared lines coming from
  conftest helpers.
- 2026-10-08 — **athc**: the console, run log, errors and exit codes landed
  the pdf-converter way. One Rich console prints every line and writes the
  matching log line, one rotating run log holds every run, one error family
  replaces the per-tool copies, and `main` on the Click command classes is the
  one place errors become a line and a code, so `CliRunner` tests see exactly
  what the process does. Libraries stopped logging: warnings come back as
  values and progress through a callback. The two TODO designs retired into
  architecture.md and the per-tool READMEs.
- 2026-10-08 — **athc**: the logging rework got a design in place of a
  decision table. Research into what mainstream tools do (git, ruff, grep,
  pip, Black, clig.dev, Rich) confirmed pdf-converter's console, run log and
  error pattern as the mainstream one and settled the exit codes: one scheme
  in every command, 0 / 1 findings / 2 error, the worst outcome winning across
  a batch. That ends today's split, where the same league error exits 1 in
  some commands and 2 in others. Two TODO designs hold it, the framework and
  the per-command detail; LOGGING-IS-FUCKED.md and command-messages.md were
  folded into them.
- 2026-10-08 — **athc**: the output-files rule became code. `convert-pdb`,
  `list-normals`, `list-specials` and `profile diff -o` had each stopped with
  an error on a missing output folder; each now creates the whole folder chain
  before it writes, where the write happens, so the rule holds for every
  caller. The in-place editors are unchanged: a missing target is still an
  error and nothing is created. The TODO design note went with it.
- 2026-10-08 — **athc**: the CLI, config and logging design docs were half
  rules and half mechanics that duplicated the code, so the rules moved into
  `docs/design/architecture.md` (the renamed overview) as one Cross-cutting
  conventions section and the three files went. A new output-files rule came
  with it: another session had convert-pdb stop on a missing output folder,
  one level had been created before, and nothing wrote the rule down; the
  modern end-user tools checked (pandoc, 7-Zip, yt-dlp) create the whole
  chain, so that is the rule, with the code change still to do.
- 2026-10-08 — **convert-pdb**: the June port had dropped PdbToExcel's
  category order (the ini lists of RL / PSL / RunLeft codes that set the row
  order and the Options sheet) and its `DELETED_PLAYS` list, sorting by the
  game's own category list under the game's long names instead; neither drop
  was the user's decision. Both come back as league data in a new
  `pdbtoexcel.toml` beside the other league files, over the category names
  `league.toml` already holds; a category left out of the order stays out of
  the workbook. The playpool rules' include / exclude names are now checked
  against the pool the way PdbToExcel checked its overrides file (not in the
  pool, wrong side), plus a name under both lists. The release settings count
  sacks as pass attempts; the Total Stats filter stays out.
- 2026-10-08 — **gameplan**: the rules' disallowed-category lists became
  allowed-category lists (`allowed_offensive_categories` /
  `allowed_defensive_categories`), so a league says what a gameplan may
  contain by its own labels, the way the `[offense.X]` sections already
  do. The shipped PNFL and PCFL rules list the categories their old
  lists left out, so what they enforce is unchanged.
- 2026-10-08 — **gameplan**: `list-normals` gained `--sort category`, which
  groups the plays under `::` headers in the league's reading order so a coach
  can read a plan the way the game's grid presents it. The headers carry the
  league's category labels, so the command now resolves the league like every
  other league-reading command; a first cut had given Pass Long Left/Middle
  and Razzle Dazzle Run short labels in the category enum, dropped once the
  labels moved to `league.toml`. `find-play`, `replace-play` and `list-normals`
  now share one helper for a gameplan play's category. A review of the
  gameplan package then fixed the rules loader crashing on a non-table
  `offense` / `defense` value and folded its own `ConfigFileError` into the
  config package's; `check` now names a special category in its messages the
  way it names normal ones, the validator groups a plan's plays once, and the
  three integration test files that built gameplans by hand share one set of
  helpers in the integration conftest.
- 2026-10-08 — **playpool**: `check-playpool` became `playpool check`, so the
  play pool is a command group like `gameplan` and `profile`, the
  resource-then-verb shape of `git remote add` and `docker container ls`;
  `check-ppp` stays flat because it spans all three file types.
- 2026-10-07 — **config, fbpro98_play, gameplan, playpool**: the league's
  category labels were baked into the category enum, so every league got
  PNFL's names. They now come from the league's settings file, which became
  `league.toml` (TOML nests the two category tables and quotes keys with
  spaces); rule sections, play-pool folders and `replace-play` output resolve
  through `CategoryLabels`. `playpool check` on a given folder still reads a
  configured league for its category names. `athc.ini` and the standings
  files stay INI.
- 2026-10-07 — **file specs, library READMEs**: the Reader and Writer
  Contract, Validation & Test Vectors and Status lines left every file spec,
  as the `.lg2` spec had done the day before; a spec now holds only the
  layout, the validity rules and real open questions, and the `.lg2` spec got
  back the three it had lost. Each library README gained an API section after
  Usage, the way an API reference sits apart from a quickstart in Sphinx-built
  docs; the decoded-sample checks moved to the research notes; playpool got
  the README it was missing; the overview indexes the five README pages.
- 2026-10-07 — **gameplan, profile**: `gameplan check`, `profile check` and
  `find-play` default to the current directory when no path is given, as
  `grep -r`, `find` and other tools that search every file in a folder do,
  so a BAT file run from a team folder needs no path. `find-play` keeps its
  trailing positional path, so only the one-argument form defaults; with two
  or more arguments the last is always the path.
- 2026-10-07 — **file specs**: every file-format spec under docs\ now names
  fields in prose (Play category, Stock flag) and keeps code font for bytes
  stored in the file, the way the NumPy .npy, safetensors and Zarr specs do;
  ALL_CAPS enumeration labels became the game's own names. The reader and
  writer contract sections are untouched, pending their move to an API doc.
- 2026-10-07 — **play and gameplan specs**: a byte scan of the PNFL pool
  (5,155 plays, 28 plans, 28 profiles) showed bits 7–6 of the two category
  bytes are one per-file pair, identical in both bytes and of unknown
  meaning, and that a plan's category bytes are a verbatim copy of the play
  file's. The `.ply` spec now gives the bit layout, the observed pairs and
  sample plays; the `.pln` spec defers category values to the `.ply` spec
  instead of defining its own, the way PNG defers deflate to RFC 1951.
- 2026-10-07 — **config**: a league's rule files moved up beside its
  `league.ini`. The `rules\` subfolder held only four fixed-name files, so the
  extra level bought nothing for a user editing them in Notepad; `standings\`
  stays a folder because it grows by one file a season. Code, installer,
  shipped files, docs and tests follow the new path.
- 2026-10-06 — **gameplan**: every play category is now supported, so only a
  league's rules decide what a plan may hold. The two clock categories (Run
  Clock, Stop Clock) joined the play-category enum, and the `.pln` model keeps
  one typed custom/stock slot per special category 1-12 instead of an
  interleaved 20-tuple plus separate clock plays, so no consumer does index
  arithmetic. Rules sections name the five categories without a league
  abbreviation by their game name, and a `.pln` with an unrecognized play
  category is rejected as corrupt.
- 2026-10-06 — **convert-pdb**: compared against the last pnfl version and
  brought over what never made the port: the `.pdb` spec
  (`docs/pdbtoexcel/specs/`) and the master VBA workbooks (`excel-template/`,
  verified to extract to the shipped `.bin` files). The config loaders for
  gameplan, profile and convert-pdb lost the override arguments only the
  removed `--play-path`, `--playpool-rules` and `--rules` options ever fed,
  with their tests. A golden workbook test now pins the real `.pdb` converted
  against the curated pool, since pnfl's real-file cell checks were replaced
  by constructed-data tests at the port and nothing checked real numbers end
  to end.
- 2026-10-06 — **convert-pdb**: removed the `skip_totals` parameter and test
  case left behind when `--skip-totals` was dropped.
- 2026-10-06 — **check-ppp**: `require_all_gameplan_categories_in_profile`
  moved from the profile rules' `[gameplan_compatibility]` to a new
  `[profile_compatibility]` section in the gameplan rules, so each side's
  rules hold its own cross-check setting; check-ppp reads the flag from the
  gameplan rules, and the profile rules reject the old key. `profile check`
  and `gameplan check` are untouched.
- 2026-10-06 — **check-ppp**: now always takes a profile with its gameplan,
  and checks a whole folder or tree too. A team-to-file list in config was
  dropped for the league's own `.lg2`, which already names each team's eight
  files; a new `path` league setting names the folder that holds
  it (`<league>.lg2`). Pairs match by file
  name within one folder, since weeks and seasons reuse names. `profile check`
  and `gameplan check` stay for checking many files of one kind; check-ppp
  takes over `profile check --gameplan`.
- 2026-10-06 — **athc**: `dev\` and `release\` moved under `config\` so the two
  config trees sit together. Tests, VS Code settings and docs follow; the
  release scripts were left alone.
- 2026-10-06 — **league files**: reverse engineered the PNFL's other game
  files to learn what sets the `.lg2` team order (the `.lge` tree order) and
  what each file holds. Team and roster chunks use a running XOR key and the
  player file a per-file byte table, so both got specs (`.lge`, `.pyr`), the
  lg2 spec its team order, and a design doc lists every file type with its
  masks and layout variants. Notes live in `docs/design/research/`, a
  read-only decoder in `research/`.
- 2026-10-06 — **check-ppp**: now follows the profile rules'
  `[gameplan_compatibility]` settings instead of ignoring them, so a league
  decides what fails. A profile category the gameplan lacks is the profile's
  error, so both settings stay in the profile rules; they were renamed to read
  as yes/no (`require_all_...`). PNFL and PCFL require every profile category
  in the gameplan and leave unused gameplan categories as info, which
  `profile check` now follows too.
- 2026-10-05 — **athc**: hooked the PCFL up to gameplan, playpool and profile
  by copying the PNFL's rules into its league folder. `set-normals`,
  `set-specials` and `replace-play` wrote every play path as `PNFL\...`; they
  now use the play pool's folder name. Tests no longer name a league: test
  leagues get neutral names, rules come from the tests' own files, shipped-file
  tests run once per league folder, and an empty list of shipped files fails
  the run instead of skipping.
- 2026-10-05 — **check-playpool**: new command that checks the play pool on
  its own, with the same checks and messages pool loading already gives
  convert-pdb and the gameplan tools. The pool now also keeps those warnings
  in a list, so the command can print and count them as findings like the
  other check commands do with their results.
- 2026-10-05 — **check-ppp**: a missing or bad rules file on one side no
  longer lets the other file be checked. Like `gameplan check` and
  `profile check`, any setup error now stops every rule check; errors that
  need no rules (bad files, a side mismatch) are still reported in the same
  run. check-ppp also stopped reusing code from `gameplan check` and
  `profile check`, which it will replace; their split for sharing was undone.
  A side mismatch now stops the checks like a setup error, instead of
  checking each file on its own.
- 2026-10-04 — **check-ppp**: new command that checks one profile and/or one
  gameplan in a single run, ahead of replacing `gameplan check` and
  `profile check`. Files are positional and told apart by extension (the gcc
  pattern), since either one may be left out. Each check's file reading and
  report code was split out, so check-ppp prints exactly what the two commands
  print and reads each file once. The cross-check follows the corrected
  league rule: a profile category the gameplan lacks fails, while a gameplan
  category the profile never uses is only info, both regardless of the
  `[gameplan_compatibility]` flags (`profile check` keeps them and still fails
  on unused categories). Every input, config and file error is reported in one run, and the
  error hints name no options check-ppp lacks. Directories wait until
  pairing files by team (names differ, 1st and 2nd halves) is worked out.
- 2026-10-04 — **scheduler**: phase 1 now solves the way phase 2 does —
  multithreaded across `solver_workers`, stopping on deterministic time
  (`phase1_time_limit`, now 120) — through one shared solver setup in
  `schedulers/utils.py`. Phase 1 ran three times in fresh processes for every
  test league, spread and seed, and both golden leagues ran end to end twice:
  identical every time. The goldens and model checksums did not change. The
  flat-line phase-1 test dropped from about 30 s to about 3 s, so it is no
  longer `slow`.
- 2026-10-04 — **config**: rebased the multi-league layout onto the
  league-agnostic scheduler. The scheduler keeps its new code but reads its
  files from the league folder (`standings\<season>.league.ini`,
  `rules\scheduler.toml`). The PCFL standings, rules and settings moved into
  `leagues\PCFL\`, laid out like the PNFL's. The gameplan fix that keeps the
  league's playpool rules under `--play-path` carried over.
- 2026-09-27 — **config**: a second league (PCFL) needs its own rules,
  standings and play pool, but everything was PNFL-shaped: one `rules\` folder,
  season files at the config root, and `[league.PNFL]` plus per-tool
  `rule_files` keys in `athc.ini`, with `profile check` and `generate-schedule`
  unable to pick a league at all. Surveyed how end-user apps do it (OBS, Kodi,
  Calibre, Firefox, Hugo; pip/gcloud for `config set`) and went with one
  folder per league under `leagues\` with fixed file names, the league in use
  as `[athc] league` written by a new `athc config set` command (ConfigUpdater,
  so comments survive), and `--league` as a single root option. convert-pdb
  keeps its workbook options in `athc.ini` and gets default playpool rules
  next to it, overridable per league. The installer ships the new tree and
  preserves each league's `league.ini` and standings. Compatibility code for
  the old layout was written and then dropped: nothing has been released.
- 2026-10-04 — **scheduler**: the scheduler still named the PNFL everywhere:
  a fixed same-place table, PNFL division constants, `PNFL.scheduler.toml`,
  `<season>.league.ini`, PNFL titles, and two test folders with league-specific
  names. Now `--league` picks the league, its files are `<league>.<season>.ini`
  and `rules\<league>.scheduler.toml`, conferences and divisions come from the
  standings keys, the same-place rule is computed from the divisions, the writers
  take the league name, a solver failure exits 1, and one validator and one test
  suite run every league. The PCFL files moved from `dev/leagues/` to `dev/` and
  `release/`. The PNFL models and schedule are unchanged (checksums and the
  `.txt` golden); only the report's Scheduler line and the HTML titles changed.
- 2026-10-04 — **scheduler**: reviewed phase-2 multithreading against the
  OR-Tools 9.15 source and maintainer guidance. Interleave search is CP-SAT's
  documented deterministic parallel mode: The threads take turns in lockstep
  instead of racing, so the same seed always gives the same schedule; the
  solve ends as soon as it finds a schedule that breaks no rule. The worker
  pin is needed because the strategy mix depends on the count. Caveats:
  results can differ across OS/CPU families (floats), and `randomize_search`
  does nothing without a decision strategy.
- 2026-09-27 — **scheduler**: the scheduler was hard-wired to the PNFL (four
  divisions, 16 weeks). A second league, the PCFL, has two conferences of nine,
  no divisions and 12 weeks with rivalry week last. The league file now takes
  `[ConferenceStandings]` instead of `[DivisionStandings]`, the rules file gains
  `[league] weeks`, three toggles for the NFL-pattern home/away rules, two PCFL
  rules and `[rivalries]`; every divisional rule applies only with divisions. A
  fingerprint test pins the PNFL CP-SAT models so the golden schedule is unchanged.
- 2026-09-23 — **fbpro98_play**: `read_play` logged an error for an unrecognized
  play category and returned the play anyway, so the play pool loaded it as
  neither a run nor a pass. A library raises instead of logging errors, so it now
  raises `InvalidPlayFileError`; the pool skips that file with a warning and keeps
  reading the rest.
- 2026-09-21 — **config**: league sections used mixed-case keys (`PlayPath`,
  `PlayPoolRules`) while every other key in `athc.ini` was lowercase, and a
  parser subclass existed only to keep that case. The keys are `play_path` and
  `playpool_rules` now, matching `[convert-pdb]`, and the subclass is gone.
- 2026-09-21 — **gameplan**: attribute caps were one fixed form per attribute
  (a count for QB draws and rollouts, a fraction for timed and 2-DL), so a
  league could not say what its own rule said. Each attribute now takes one of
  `max_<attr>_count`, `max_<attr>_ratio` or `max_<attr>_percent`, and naming two
  forms for one attribute is a rules-file error. Ratio and percent compare the
  exact play ratio, so nothing rounds. The PNFL 2-DL caps moved to the new
  percent form at their current league values: 50% Pass Short and Medium, 75%
  Pass Long, 100% Pass Dazzle.
- 2026-09-21 — **profile**: the league rule that a gameplan's play categories
  must all appear in the profile was only an informational warning, so a profile
  breaking it still passed. It is a violation now, like every other rule, and
  `CompatWarning` is gone — both directions are `CompatIssue`. The two
  compatibility checks also moved out of the code and into the rules file, under
  `[gameplan_compatibility]`, so a league enables each one itself. Substitution
  rules gained the league's non-QB bounds: every group but QB and K is capped at
  95 out and 96-100 in.
- 2026-09-21 — **docs**: `RULES_PNFL.md` was deleted for both gameplan and
  profile. Each restated every league value in prose tables, so it went stale
  the moment a number changed; the rules TOML and its comments are the reference
  now. Both rules files lost their `schema_version` and their explanatory
  preamble. Exit codes and the error-vs-finding distinction moved from
  ARCHITECTURE into each tool's README, where a coach will actually look.
- 2026-09-20 — **profile**: substitution thresholds only matched an exact
  percentage, so a league rule stated as a range could not be written down.
  Each side now takes `min_`/`max_` bounds as well as an exact value, a side
  with no key is unchecked, and each unmet side is reported on its own line.
  The rule that an exact out percentage cannot exceed the exact in percentage
  stayed — the game engine requires it, so it is not a league choice.
- 2026-09-18 — the shipped `release/athc.ini` is checked by one test per
  section loader in `test_config.py`, with `ATHC_CONFIG_DIR` pointed at
  `release/` so the bundled rule files must exist. The old autocontinue-only
  check is gone; it proved only that its own section parsed.
- 2026-09-18 — **AGENTS.md** gained two rules: new STATUS, WORKLOG, CHANGELOG
  and TODO entries go at the top of their section, and a finished branch is
  handed off as separate code blocks — the squash-merge first, the worktree and
  branch removal second — so a failed merge is never followed by the cleanup.
- 2026-09-18 — **config**: `dev/athc.ini` pointed at the integration test play
  pool, which nothing required; the tests build their own config. It points at
  the real play pool and game log database now.
- 2026-09-18 — **specs**: the `.ply` and `.pln` format docs each gained a
  whole-file map, and the `.ply` categories were split into sections. The
  `.pln` slot layout became its own section: 86 offsets in both offensive and
  defensive plans, with 0–63 always the normal slots `1-1` through `16-4` and
  64–85 always the special slots. Defensive plans have no clock plays, so their
  last two offsets are always zero. "Special teams" became "special"
  throughout, since the categories include run clock and stop clock.
- 2026-09-17 — **docs**: added CHANGELOG, grouped by component and alphabetized
  rather than ordered by date, with umbrella topics like `config:` and `cli:`
  under athc. Added the logging design — one `basicConfig` in the `cli()` group
  callback with a global `-v/--verbose`, replacing the 13 per-command calls —
  and a per-tool audit checklist for reviewing each tool once it is wired.
- 2026-09-17 — project tooling reworked to match how a modern Python project is
  normally set up. No tool behaves differently; 1153 tests pass at 93.5%
  coverage, ruff and pyright are clean.
  - **Setup is `uv sync`, commands run through `uv run`.** Dev tools moved out
    of `[project.optional-dependencies]` into a `dev` dependency group, which
    is the current standard — extras ship to anyone who installs athc, groups
    stay local. `uv.lock` is committed now, so every machine installs the exact
    same versions.
  - **Coverage runs with every test run and fails below 92%.** It was measured
    nowhere before. The floor sits two points under the real number so a genuine
    drop fails and normal churn does not. There is no CI, so the check has to
    live in the test command.
  - **Ruff gained the pathlib, simplify, comprehension and pycodestyle-warning
    rule groups.** It flagged eight things. Two were real and fixed — a file
    opened without pathlib in `pdbtoexcel` and in a test helper. Three were a
    false "Yoda condition" reading of `assert CONSTANT == frozenset(...)`, now
    ignored in tests. Two are the glob calls behind `--glob` arguments, kept
    with a comment: the user types a whole pattern like `plays\**\*.ply`, and
    only `glob.glob` accepts one — `Path.glob` matches within a folder you
    already have.
  - **Pytest turns warnings into errors**, so a deprecation notice cannot sit
    in the output unread.
  - **Agent instructions live in [AGENTS.md](AGENTS.md)** at the repo root, the
    format ~60k projects use, with `.claude/CLAUDE.md` reduced to a pointer at
    it. The old file named a skill that does not exist and carried another
    project's test commands.
  - **`.vscode/` is no longer tracked.** Of 15 major Python projects checked,
    14 ignore it outright: the project pins the tool in pyproject.toml, and
    each developer wires up their own editor.
  - **Binary game files are marked binary in `.gitattributes`.** `.ply`, `.pln`,
    `.prf`, `.pdb` and `.bin` were left to git's guesswork, which risks line-ending
    damage to a file it misreads as text.
  - **The `.pdb` test data is in the repo.** The stock Python `.gitignore` line
    for MSVC debug symbols was silently excluding both convert-pdb fixtures, so
    a fresh clone had no test data.
