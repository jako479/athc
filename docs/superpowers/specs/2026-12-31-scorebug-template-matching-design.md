# Scorebug reads names by template matching: design

## Intent

The scorebug reads three texts with Windows OCR: the team names on the scoreboard, the
teams on the stadium screen, and who chose what at the coin toss. Windows does not know the
game's letters, so it slips when the picture is small or blurry.

Template matching takes its place, as researched in the athc-experiments project
(`docs/template-matching.md` there). It has a picture of each of the game's letters, its template,
puts every team name together from them, and takes the one that looks most like the picture. The scorebug already reads the score and the clocks
that way.

## Goals

- All three texts are read by template matching. Nothing in athc uses Windows OCR any
  more, and its seven `winrt` packages are gone.
- Every team of the NFL, the PNFL and the PCFL is read, whatever the season, also in a bad
  stream or a video at YouTube's lowest quality.

## Non-goals

- Play results and penalties, and with them player names. The scorebug does not read their text
  today.
- Colors and logos for the PCFL. Its teams stay plain, and Washington, Miami and Tennessee look
  like the NFL's, as today.
- A change in athc-experiments. The research stays there.

## What comes to athc

| What | From | To |
| :--- | :--- | :--- |
| The templates, 63 KB | `tools/play_text/letters/fonts.pkl` in athc-experiments | `src/athc/scorebug/data/templates.npz` |
| The template matching, as a start | `tools/play_text/screens.py` in athc-experiments | `src/athc/scorebug/video/template_matching.py` |
| The team names | athc's NFL teams and the league files | `src/athc/scorebug/data/teams.txt`, already written |

## The team names

`teams.txt` has one full team name on each line, such as `Chicago Bears`. It has 67 teams: the
NFL's, the PNFL's since 2043 and the PCFL's 21. It is one list for every league and season. A new
team is a new line.

The code takes the last word of a line as the nickname, and also the last two words, for names
such as `Notre Dame Fighting Irish`. Whichever fits the picture wins.

## How it reads

1. **Cut.** The text is cut from the frame in the game's own pixels, 640 x 480, as the templates
   are that size. The numbers for that are those of the game's own window (`own_window.py`).
2. **Match.** Each name is put together whole, sharp and in two degrees of blur, and matched with
   the picture. The best one counts if it is alike enough. If none is, nothing is read, and the
   next picture is tried.
3. **Settle.** A name still settles at once, and another one only after three reads in a row. A
   picture that did not change is still not read again.

- **Scoreboard:** it shows only the city.
- **Stadium screen:** the city and the nickname together are matched with each line of
  `teams.txt` first. If no line fits, each is read on its own.
- **Coin toss:** the box always has the same sentence, such as `WASHINGTON: Philadelphia chooses to
  receive.` So the whole sentence is matched, with the game's two teams in either order and each
  choice. If the teams are not known yet, only the word `chooses` is looked for: it tells that a
  team has chosen, and not which.
- `New York A` and `New York N`, as the PNFL wrote them until 2046, are shown as `New York`, as
  today. They tell the Jets from the Giants.

## Measured

Scoreboard names that were read right, on real pictures of 16 cities:

| Pictures | Windows OCR | Template matching |
| :--- | ---: | ---: |
| 300 from good recordings | 251, and 46 wrong | 300 |
| 20 from YouTube at 144p, 240p and 360p | 3, and 5 wrong | 20 |
| 866 from recordings squeezed like a bad stream | 330, and 271 wrong | 836, and 1 wrong |

- **The other 29 squeezed ones** were not read. All are from one game at the lowest rates, where the
  name is only blocks at first.
- **Single words instead of whole names** were tried too: 804 right and 21 wrong on the squeezed
  ones, such as `Dame` for Denver. So whole names are compared.
- **All 55 cities** drawn sharp on a real scoreboard were read right.
- **A team that is not in `teams.txt`** can be taken for one that looks alike, such as Orlando
  for Arizona: 45% of 88 made-up ones at the limit used here, 6% at a stricter one that reads
  fewer blurry names.
- **Stadium screen:** all 384 names in 12 games were read right, 96 of them from the good
  recordings and 288 from squeezed ones.
- **Coin toss:** all 164 boxes in 11 games were read right, 41 good and 123 squeezed.
- **Small players:** all three texts are read down to half the size of the recording. Windows OCR
  stopped at three quarters for the coin toss.
- **Time:** about 6 ms for a scoreboard name and 75 ms for a team on the stadium screen, and only
  when its picture changes.
- **Not measured:** a real Discord stream.

## Rejected: we are not doing these

- **Matching single words** instead of whole names: more mistakes, as measured.
- **Windows OCR for teams that are not in the list:** it would keep the seven packages.
- **A list for each season:** the scorebug would have to know a video's season, for no gain.

## What else changes

- **Packages and the installer:** the `winrt` packages go, and with them their part of the
  command's look for missing modules, of `release-build.ps1`, of `sandbox-steps.ps1` and of
  `docs/installer.md`.
- **Package data:** `pyproject.toml` ships the `data` folder with athc.
- **Documents:** `docs/design/scorebug.md`, `STATUS.md`, `WORKLOG.md` and the test matrices. The
  changelog stays, as no released version has the scorebug. The videos to test with are listed in
  `docs/design/game-videos.md`, already written.

## Tests

- The tests with real frames keep their teams and now go through template matching.
- New: real low-quality YouTube pictures, squeezed ones, every team in `teams.txt`, and a check
  that `teams.txt` has every team that `teams.py` has.
- Each new limit has a test at the limit and one past it.
- The tests of Windows OCR go with it: those that need it, and those that feed text with its slips
  to the code that corrected them.
