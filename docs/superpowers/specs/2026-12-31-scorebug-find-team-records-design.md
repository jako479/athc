# Scorebug knows the teams' records: design

Design of 2026-12-31.

## Intent

The networks show each team's record on the score bug. The scorebug gets it from the league file, and
from the stadium screen where the league file cannot tell. Showing it is separate work, which builds
on this.

## Goals

- Each team's wins, losses and ties are known, as they were before the game that is shown.
- The league file comes first, also where the stadium screen has a record too.
- An unknown record is never shown as 0-0, and 0-0 is a real record.
- The records are still there when the user goes to another video and comes back.

## Non-goals

- Showing the records on any score bug.
- Keeping them after the scorebug ends. Its memory of games ends with it, as today.
- Finding league files of earlier seasons. The settings name one folder, and its file holds one season.
  The user can name another file.

## The record

- `Record` in `display.py` has `wins`, `losses` and `ties`. As text it is `9-2`, or `7-6-1` with a
  tie, as the game writes it.
- Inside, a record that is not known is `None`, and never 0-0.
- `Display` takes each record as text, in `away_record` and `home_record`. These two fields belong
  to the work that draws the records, and are only filled in here. An empty text means that there
  is none, so `None` becomes `""` and `Record(0, 0)` becomes `"0-0"`. This is all that the drawing
  needs, and it does not tell where a record is from.
- Both are empty until a league file or a stadium screen tells them. So a video of another season
  that is started after its stadium screen has none.

## From the league file

It is the `.lge` of the league that `athc.toml` names, in the folder that its `league.toml` names, as
for `athc standings`. It has every game of its season, by week, and both teams of the games to come.

1. **Find the game** in the file:
   - **With a title such as `47W15 Broncos@Steelers`:** the season must be the file's, and the two
     teams must meet in that week. The playoffs are the weeks after the regular season, so 17 to 19.
   - **Without one,** as for the game itself or a stream: the two teams' next game that is not played
     yet, and if there is none, their last one. Two teams never meet twice at the same place in a
     regular season.
2. **The standings of the week before that game** come from the standings library. In the playoffs that is
   the whole regular season's, such as 9-6-1, where the stadium screen only says 0-0.
3. **No answer** in any of these cases, and then the stadium screen counts:
   - No league is set, or its file is missing or broken.
   - The title has another season.
   - The two teams do not meet in the file, as in an exhibition game or another league.
   - The file is behind: a game before that week is not played yet in it.

Both teams get a record from the file, or neither does. A team is known by its nickname, from the title
or the stadium screen; without one by its city, if only one team of the league has it.

### How the library is called

- **The standings library counts.** It gets one new function, and is the only one that knows what
  counts toward a record:

  ```python
  def weekly_standings(lge: LgeFile, week: int) -> dict[int, Record] | None:
      """Every team's regular-season record as the standings stood after `week`, by
      id(team); None while a game up to then is not played yet."""
  ```

  For a game of week 15 the scorebug asks for week 14, and for week 1 and the playoffs for week 0
  and week 16.

  The counting itself is in `fbpro98_lge` already, as a private helper of its reader. It becomes
  `Record.of`, which both use, so nothing is counted in two ways.
- **One module of the scorebug asks.** `league.py` has `LeagueRecords`, made once at the start from
  the settings. Its one method takes the two teams, the season and the week, and returns both records
  or `None`. Nothing else in the scorebug knows of league files or settings.
- **The file is read anew for each game,** as soon as the two teams are known. That takes 4 to 8 ms.
  So a new week's file counts at the next game, and nothing has to watch the file or keep a copy.
- **A game keeps what was found,** so its records do not change when the league file gets its result.
- **The score bug puts the two together** where it already puts the title's week and nicknames into
  the `Display`: the league's records if there are any, or else the stadium screen's.
- **The files are only read,** never written.

### What it says

| When | Line |
| :--- | :--- |
| At the start, with a league | `Team records: <path of the .lge>` |
| At the start, without one | `Team records: from the stadium screen, as no league is set.` |
| The settings or the file cannot be read | `WARN <path>: <reason>`, once for each problem; the stadium screen counts |

None of it stops the scorebug or changes its exit codes.

### Naming the league

- `athc scorebug FILE` takes that `.lge`, whatever the settings are, such as an earlier season's for
  its videos. `athc scorebug --league NAME` takes another league from the settings, as in athc's other
  commands. Both together are a usage error.
- A league that is named this way has to be there: if its file cannot be read at the start, the
  command says so in a `FAIL` line and ends with exit code 2.

## From the stadium screen

Only where the league file gives no answer.

1. **Cut.** The place of each record is cut from its box, the visitors' at the top right and the
   home team's at the bottom left. Anything darker than a gray of 50 counts as 50, to leave out the
   photo behind it. The team names use 100, which cuts parts of these digits away in a small video.
2. **Match.** Every possible record is put together from the game's own digits and dash, as the
   team names are from its letters, and compared with the picture in the same way. There are 361
   of them: all with up to 15 games, as a season has 16, and up to two ties. In the game logs of
   the seasons 2041 to 2049 no team has more than one tie.
3. **Same number of games.** There are no bye weeks, so both teams have played as many games. The
   two records are read together, and only pairs with the same number of games count. The best pair
   counts if both records are alike enough, at 0.8 or more, and each is ahead of the next one by
   0.02. Otherwise neither is read.
4. **The week, where the title has one.** In week 1 to 16 it is one game less than the week, so 14
   in `48W15`, and far fewer records are left. Each team's then counts by itself, at 0.8 or more and
   ahead of the next one by 0.01. Any other week but those of the playoffs is ignored.
   - **A wrong title:** if the pair of step 3 has another number of games, and both are ahead by
     0.03 or more, the picture counts and not the title.
5. **Nothing read** changes nothing. The next picture that differs is tried.
6. **Keep.** A record that was read stays until another one is read. The stadium screen after
   halftime shows the records again and is read the same way.

The playoffs: the game shows 0-0 for both teams in every round, whatever their season was. That is no
record, so with a title of week 17 to 19 both stay `None`. Without a week in the title nothing tells
the playoffs from week 1, and 0-0 is read. An exhibition game has no record there, and both stay
`None` too.

## How it is kept

The records are part of the game that the scorebug keeps for each video title. Today a game is only
kept once it has a score. A game with a record is now kept too, so that leaving between the stadium
screen and the coin toss loses nothing. The main menu forgets the records with the rest of the game.

## Measured

**League files.** Every record of the seasons 2047 to 2049 in the files is as in the game logs: 830
compared, none different. The lookup was right for all 295 games of 2047 and 2049 by their titles, and
for the 18 games of two weeks as they were still to be played. A title of 2048 with the file of 2049, a
file that is two weeks behind, and two teams that do not meet all gave no answer.

**Real videos.** The stadium screens of 8 games of the seasons 2047 to 2049 on YouTube, at each
quality that YouTube has, checked against the game logs. Of the 16 records 6 have a tie, such as
8-5-1, and 7 a number of two digits, such as 12-2:

| Quality | Records | Right, with the week | Right, without it | Wrong |
| :--- | ---: | ---: | ---: | ---: |
| 1080p | 4 | 4 | 4 | 0 |
| 720p | 8 | 8 | 8 | 0 |
| 480p | 8 | 8 | 8 | 0 |
| 360p | 16 | 16 | 16 | 0 |
| 144p | 16 | 16 | 8 | 0 |

**Made worse on purpose.** The stadium screens of 5 recordings, made smaller and squeezed in 12 ways
at each size, so 120 records each. What is missing to 120 gave no record:

| Pictures | Right, with the week | Right, without it | Wrong, with the week | Wrong, without it |
| :--- | ---: | ---: | ---: | ---: |
| 480p, 360p, 300p and 240p, each | 120 | 120 | 0 | 0 |
| 210p | 120 | 92 | 0 | 0 |
| 180p | 117 | 54 | 0 | 2 |
| 144p | 97 | 28 | 0 | 2 |

- **A wrong title** is noticed on every screen at 360p and up, and on nearly every one at 240p. A
  right one was never overruled.
- **Playoffs:** 0-0 for both teams in all five games looked at, from week 17 to 19. In the logs
  those teams are at 9-6-1, 11-5 and 13-3, for example.
- **Places without a record** gave none.
- **Time:** about 60 ms for a record, and only when its picture changes.
- **Not seen:** a stream in Discord, and the game's own window.

## Approaches

- **The league file first, then the stadium screen; picked by the owner.** The file is exact, also in
  the playoffs, and needs no picture.
- **The stadium screen alone:** no settings needed, but no records in the playoffs, and none when a
  video is started after that screen.
- **The records as they stand in the file now,** without looking for the game: simpler, but wrong for
  every video of an earlier week.
- On the stadium screen: **whole records** are compared, as the team names are. Number by number would
  be new code, and weaker where digits run together. Each record by itself, without the other team's,
  reads only 57 to 112 of 120 at 240p.
- **A flag for valid records:** not picked, as it could disagree with the numbers. `None` cannot.

## Where it goes

| File | What |
| :--- | :--- |
| `src/athc/fbpro98_lge/model.py`, `reader.py` | `Record.of`, which counts a record from scores |
| `src/athc/fbpro98_standings/weeks.py`, new | `weekly_standings` |
| `src/athc/scorebug/league.py`, new | `LeagueRecords`: finds the game in the league file and asks the library |
| `src/athc/scorebug/app.py` | Makes it at the start, and hands it to every scorebug |
| `src/athc/scorebug/scorebug.py` | Asks it once for each game, puts the league's records before the screen's into the `Display`, and also keeps a game that has a record and no score |
| `src/athc/scorebug/sources.py` | The season and the week of a title; `find_week` moves here from `scorebug.py` |
| `src/athc/scorebug/display.py` | `Record` |
| `src/athc/scorebug/video/records.py`, new | Reads both records from their pictures |
| `src/athc/scorebug/video/toss.py` | Cuts the two places from the stadium screen |
| `src/athc/scorebug/video/reader.py`, `watcher.py` | Keep both records with the game, and know the week of the title |

## Tests

The library:

- `weekly_standings`: week 0, 1, one in the middle, the last one and one after it; a tie; a week that
  has a game left, and the one before it.

The league file in the scorebug, on real league files:

- A title of the file's season, of another one, without a week, and without a season.
- The week before the regular season's first, the first, the last, and one past the last playoff round.
- A game to come, a played one, a playoff game between two teams that met before, two teams that do
  not meet, a team that is not in the league, two teams of one city.
- A file that is behind, missing, broken or being written; no league set; broken settings.
- The league's records win over the stadium screen's; without an answer the screen's count.
- The file gets the result while the game is still shown: the records stay.

The stadium screen:

- Real records from YouTube, from 144p to 1080p, with ties and two-digit numbers, with the week and
  without it.
- The stadium screens of the test frames, at every size and in a bad stream.
- Drawn records with every digit, one with 15 games, and one with 16 that is not read as itself; one
  with two ties, and one with three that is not read as itself.
- Each limit, at the limit and one past it.
- Two records with a different number of games are never read as a pair.
- The week: 1, 16, 17, 19, and 0 and 20, which are ignored; a title without one; a wrong one.
- `None` at the start, without a stadium screen, and where no record shows; 0-0 is a record.
- In the `Display`: an empty text for a record that is not known, also for one team alone, and
  `0-0` for 0-0.
- Going to another video and back, with a score and without one.

## Documents

`docs/design/scorebug.md` with its boundaries, `docs/usage/scorebug.txt`, `docs/design/fbpro98_lge.md`,
`docs/design/fbpro98_standings.md`, `docs/design/game-videos.md`, `STATUS.md`, `WORKLOG.md` and the
tests' READMEs. In `TODO.md` the entry for the standings from the stadium screen goes, and the one for
the league files keeps only the playoff seed. The changelog stays, as no released version has the
scorebug.
