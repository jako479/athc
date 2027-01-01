# Scorebug shows penalties and the new down sooner: design

## Intent

The bars can draw FLAG, but nothing sets it since the scorebug stopped reading the game's memory.
And a new down only shows at the next scoreboard, though the results of the play tell it before.
Both are now read from the picture.

## Goals

- **FLAG** shows in place of the down while a penalty is up, in every style.
- **The new down and distance** show as soon as the results of the play are up, after every play.
- **The penalty's name, the guilty team and the player** show with FLAG, on the bars that can. Added
  when the networks' own flags came to the score bug.

## Non-goals

- The yards of a penalty.
- Player names and stats from the results of a play.
- A change in athc-experiments or in the log creator.
- FLAG while the score bug is hidden. With hiding at the snap on, a score bug on the picture stays
  hidden until the results, as today.

## What shows when

| On the screen | In the down's place |
| :--- | :--- |
| The referee with "please choose:" under him | FLAG |
| The results of the play, with a down | The new down and distance |
| The results of the play, without a down, such as a touchdown or a kick | What was there before: FLAG or the old down |
| The next scoreboard | What it says, always |

- **A foul before the snap,** such as a false start, has no results of a play. FLAG stays until the
  scoreboard.
- **FLAG also goes** at the next snap or kick, at halftime, at the end of the game and with another
  video.
- **The ball:** the results say "First down, Denver!" when a team has a new first down, also after
  a punt, a kickoff or an interception. The ball is then that team's. If both teams are of the same
  city, the scoreboard tells.
- **After a kickoff** the results bring back an ordinary down, before the scoreboard does.
- **The score and the clocks** still come from the scoreboard and the field, as today.

## How it reads a penalty

The scorebug already knows the referee. While he is up, it looks for the words "please choose:"
below him, as one image. Both must be there: the coin toss has the same words, but not his picture.

## How it reads the results of a play

1. **Line up.** The text only reads well at its exact place, and the scorebug knows the place to
   about a pixel. So the text is lined up first, to a fraction of a pixel, by the Instant Replay and
   Continue buttons below it. They always look the same, and the text always starts at the same
   place from them. They tell the width as well: some recordings are up to half a percent wider
   than they should be.
2. **Read all the text,** line by line, with the letters that were trained in athc-experiments.
3. **Join the lines** into one, as the log creator does.
4. **Find the down** in it. The game only writes it in these ways, with 1 to 99 yards:
   - `Second and 7 to go`
   - `Second and less than 7 to go`
   - `Second and just over 7 to go`
   - `Second and goal`

   The one that is most like the text counts, so a wrong letter does no harm. A new first down
   without its team is not told: after a kickoff the text may leave it out.
5. **Be sure.** It counts if it is alike enough and two reads agree. What the mouse pointer covers
   is unknown, and a text that is too blurry is not read. If not, nothing changes, and the
   scoreboard tells the down, as today.

All three wordings show as the plain number, here 7, which is also what the scoreboard shows. A text
that did not change is not read again.

## What comes to athc

| What | From athc-experiments | To |
| :--- | :--- | :--- |
| The trained letters, 1.6 MB | `tools/play_text/letters` | `src/athc/scorebug/data`, as `.npz` |
| The reader | `tools/play_text/reader.py` and `place.py` | `src/athc/scorebug/video/play_results.py` |
| The images of the two buttons and of the mouse pointer | `tools/play_text/letters` | `src/athc/scorebug/images` |

The check for a penalty goes into `video/screens.py`, beside the one for the referee. Its image of
"please choose:" is cut from a test frame that athc has already. No new package is needed.

## Measured

On the recordings 48W1 Broncos @ Vikings and 48W4 Giants @ Jaguars:

- **Penalties:** all 6 were up for 5.1 seconds. The words match at 0.78 and up, and at 0.48 at most
  with any other picture of the referee. A third game without a penalty, 48W15 Broncos @ Steelers,
  had no match.
- **Every foul has the choice,** also delay of game, false start and encroachment: seen on 167
  pictures of penalties.
- **The down agrees with the scoreboard** after 243 of 245 plays. After the other two no scoreboard
  came before the next play or the half.
- **Wrong letters:** in 48W4 about 15 downs had one, such as `First end 10 to go`. With the closest
  wording 138 of 140 were right in both games.
- **Lining up matters:** one pixel too low, only 73 of the 140 were right.
- **Lining up by the buttons:** from up to a pixel off, 138 of the 140 were right, and 118 without
  it. The two others were poor matches, which do not count.
- **Size:** made three quarters to two and a quarter times as large, 129 of 130 plays of both games
  were right, and the other one names no team. At 0.6 times 4 of the 130 were wrong, so below three
  quarters nothing is read and the scoreboard tells the down.
- **The mouse pointer:** drawn at 5,920 places around the down on nine frames, it never made the
  down wrong. At 83 % of them it was told.
- **Bad streams:** of 460 plays squeezed in four ways 83 were told and one wrong, 18 for 10.
- **Every size that the league's videos have,** as built, in the first 15 minutes of a game:

  | Size | Game | Plays | Told | Right |
  | :--- | :--- | ---: | ---: | ---: |
  | 516 x 360 | 43W18 Redskins @ Cardinals | 33 | 32 | 32 |
  | 604 x 480 | 47W18 Vikings @ Cardinals | 51 | 49 | 49 |
  | 606 x 480 | 35W14 Raiders @ Seahawks | 48 | 46 | 46 |
  | 608 x 480 | 48W2 Redskins @ Eagles | 47 | 46 | 46 |
  | 610 x 480 | 48W7 Broncos @ Jaguars | 50 | 50 | 50 |
  | 612 x 480 | 34W2 Rams @ Panthers | 48 | 48 | 48 |
  | 614 x 480 | 45W4 Broncos @ Patriots | 45 | 44 | 44 |
  | 616 x 480 | 48W1 Broncos @ Vikings | 53 | 53 | 53 |
  | 616 x 480 | 48W4 Giants @ Jaguars | 54 | 53 | 53 |
  | 852 x 480 | 43W19 Chiefs @ Cardinals | 38 | 38 | 38 |
  | 1280 x 720 | 48W12 Cardinals @ 49ers | 38 | 38 | 38 |
  | 1920 x 1080 | 48W15 Broncos @ Steelers | 63 | 60 | 60 |

  Each is one picture from the middle of the results. Of the 11 that were not told, 5 have no down
  or no team in their text, 2 have the mouse pointer on the down, and in 4 the city is not clear. In
  these videos and the rest of 48W1 and 48W4, 281 of 285 new first downs told the team, all of them
  the right one.
- **What needed a fix:** three of the recordings are half a percent wider than they should be, and
  there a 5 was read as a 3. Since the buttons tell the width too, no down was wrong.
- **Penalties at every size:** the words match at 0.74 and up with all 20 in these videos, and at 0.45
  at most with any other picture of the referee. 34W2 and 48W15 have no penalty,
  so 36W1 Chiefs @ Raiders, 612 x 480, and 49W12 Ravens @ Chargers, 1920 x 1080, were checked too:
  all 9 penalties showed FLAG, then the new down with the results, as the scoreboard had it after.
- **How much sooner:** the results come up 0.3 seconds or more before the scoreboard, mostly 0.8.
  After a penalty it was 0.4 to 3.2 seconds.
- **Time:** about 2 ms to line up and 50 ms to read, 0.1 seconds at most. The results are up for 0.27
  seconds or more.
- **Not measured:** the real game, a Discord stream, and a penalty where a person chooses.

## Approaches

- **Read all the text, then find the down in it: chosen.** It is trained and measured, and the player
  stat pop-ups on the TODO list need the same text.
- **Line up by the text itself:** it is different after every play, so it would have to be read before
  it is lined up.
- **Match only the wording of the down,** with the letters that athc has already. Smaller, but it
  reads nothing else, and it is not measured.
- **FLAG alone, with the down from the scoreboard.** The smallest, but the old down would come back
  between FLAG and the scoreboard.

## Tests

- **Penalty:** real penalty frames at four sizes, and none on every other frame, the coin toss and
  the referee's other pictures included.
- **Results:** real frames of each wording, goal to go, a touchdown, a kick, a punt and an
  interception; good, small and squeezed like a bad stream.
- **What shows when:** each row and each point of that section.
- Each new limit has a test at the limit and one past it. The yards are tested at 1, 0, 99 and 100.

## Documents

`docs/design/scorebug.md`, `docs/usage/scorebug.txt`, `CHANGELOG.txt`, `STATUS.md`, `WORKLOG.md`, the
test matrices, and the two TODO entries that this finishes.
