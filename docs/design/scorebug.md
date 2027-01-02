# scorebug

`athc scorebug` shows a score bug over a window that has one of our games in it: the game
itself, or a video of it.

It tells the score from the picture of the window, in the same way for the game itself as
for a video of it. Only where the picture is in the window is found in another way for
each: the game's own window tells it by itself.

Usage, shortcuts, settings, lines and exit codes: [usage/scorebug.txt](../usage/scorebug.txt).
What to do for a new season and for a new color:
[scorebug-new-season.md](scorebug-new-season.md) and
[scorebug-team-colors.md](scorebug-team-colors.md).

![Every look](../images/scorebug/score-styles.png)

## Contents

1. [What is supported](#what-is-supported)
2. [Words](#words)
3. [Game detection and tracking](#game-detection-and-tracking)
4. [How a video is read and shown](#how-a-video-is-read-and-shown)
5. [Nothing waits for the reading](#nothing-waits-for-the-reading)
6. [What runs when](#what-runs-when)
7. [Following a window](#following-a-window)
8. [A video in Chrome](#a-video-in-chrome)
9. [How a new down comes in](#how-a-new-down-comes-in)
10. [A flag and the penalty](#a-flag-and-the-penalty)
11. [A touchdown](#a-touchdown)
12. [A new score](#a-new-score)
13. [A field goal and the wind](#a-field-goal-and-the-wind)
14. [What it says and what can go wrong](#what-it-says-and-what-can-go-wrong)
15. [Layout](#layout)
16. [Boundaries](#boundaries)
17. [Tests](#tests)
18. [What it costs](#what-it-costs)
19. [Limits](#limits)

## What is supported

| What | Where |
| :--- | :--- |
| The game itself | Its own window, on this PC |
| A video of one of our games | YouTube in Chrome |
| A video of one of our games | A stream in Discord |

All three are read from the picture of the window. Only the teams' records come from the
league file, where athc is set to a league.

Nothing else is supported:

- **YouTube in another browser,** such as Firefox or Edge, is taken all the same, by its
  title, and goes the way of Discord. It is not supported.
- **A video file in a media player** is not taken at all, and gets no score bug.
- **Another look of the game** may not be read. The reading was built from recordings of
  the league's games, 616 x 480.

## Words

| Word | Meaning |
| :--- | :--- |
| Watched window | A window that the scorebug has taken, as it can have a game in it |
| Picture | The game's picture as our videos show it: 616 x 480, with the title bar of the game's window at its top |
| Place | Where the picture's top left corner is in the watched window, and its scale: how much larger or smaller than 616 x 480 it is there |
| Our window | The see-through window `ATHC Scorebug`, which lies over the picture and the room above it and under it, and in which the score bug is drawn |

## Game detection and tracking

How the scorebug finds a window with a game, finds the game's picture in it, and stays on
that picture when the window or the picture moves or changes size. There are three kinds
of window, and each has its own way.

### What every way does

1. **Find the windows.** Every half second the scorebug goes through the windows on the desktop
   that are visible and not minimized, and takes those of the three kinds below. Each one
   gets a score bug of its own.
2. **Read the game** from pictures of the window.
3. **Find the place** of the picture in the window.
4. **Follow the window.** Windows reports when it is moved, resized, minimized, restored or
   closed, and our window moves along at once. Windows also reports a new title, and so
   another video. A look every half second catches what comes without a report.
5. **Follow the picture** inside the window, where it can move there.
6. **Draw the score bug** in our window, at its place against the picture.

Steps 1, 2, 4 and 6 are the same for every window. Steps 3 and 5 are what the ways differ
in.

Of the windows that have no game yet, at most four are looked at for one at a time, the
frontmost ones. The others wait. The game itself is never searched, so it does not count.

### The three kinds of window side by side

| | The game itself | YouTube in Chrome | A stream in Discord |
| :--- | :--- | :--- | :--- |
| Known by | Its title, exactly `Front Page Sports Football Pro '98`, and its program, `Hike.exe` | ` - YouTube` in its title, and its program, `chrome.exe` | Its program, whose name starts with `Discord` |
| Read from | Pictures of the window | Pictures of the window | Pictures of the window |
| Place found by | Worked out from the window and the area it draws in | Chrome tells where the video is, and the first scoreboard where the game is in the video | A search of the window's picture for the first scoreboard |
| Scale from | The height of the area the window draws in | The video's size and the game's share of it | The scoreboard that was found |
| The window moves or is resized | Windows reports it | Windows reports it | Windows reports it |
| The picture moves or is resized in the window | Only with the window; the scorebug asks again then, and every half second | Chrome reports it | Nobody reports it; the scorebug looks every half second |
| Right again after that | At once | Mostly within half a second | At the next scoreboard |

### The game itself

1. **The window** is known by its title and by its program, `Hike.exe`. A window with
   that title of another program goes the way of a stream in Discord.
2. **The place is worked out,** from where the window is and where the area that it draws
   in is. Nothing is searched for, so the place is there before the first scoreboard.
   - The picture is never smaller than its real size: a drawing area that is lower than
     480 pixels is one that the screen cuts off, not a small one.
   - The picture ends where the window's drawing area does.
3. **It is asked again** when the window is somewhere else or has another size, when a
   picture of the window has another size, and every half second: the game's change to full
   screen comes without a report.
4. **The score, the clocks and everything else** are read from the pictures of the
   window, as in a video.

Only for the game:

- **Its clocks stand still while its window is not in front,** as the game does then.
- **No speed is measured.** Beside the game a second of its clocks always takes the same.
- **In full screen, or on a screen of 640 x 480,** the score bug is on the picture only.
  Full screen means that the drawing area fills its screen. A second screen beside it
  could have room, but that is not where the game is.
- **Its message boxes count as the game.** They are windows of their own, of the same
  program. The shortcuts go to the game while one of them is in front, and the log does
  not name one as a window in front.
- **It does not count** toward the four windows that are searched at a time.

More: [How a video is read and shown](#how-a-video-is-read-and-shown).

### YouTube in Chrome

1. **The window** is known by its title and its program.
2. **Pictures.** Windows hands the scorebug every new picture of the window, and of that
   window only, so the score bug is never in them. A window is read all the time, also
   behind others. It rests while it is minimized, while another tab is in front, and while
   other windows cover it completely.
3. **The video in the window.** The scorebug asks Chrome through UI Automation, the
   interface of Windows for screen readers. It knows the video by YouTube's own names: the
   player is `movie_player`, and the video in it is `html5-main-video`.
4. **The game in the video.** The first scoreboard is known by its words QTR: and TOTAL,
   and the stadium screen before it by RECORD, which it shows twice. Either gives where
   the game is in the video, which is kept as a share of the video. A video that was seen
   before has its place already.
5. **The place** is the two together:

   ```text
   the game in the window = the video in the window  x  the game in the video
                            Chrome tells it             the first scoreboard tells it
   ```

6. **After that everything is arithmetic.** A move, a resize, theater mode and full screen
   change where the video is, and never where the game is in it.

How the scorebug learns that the video is somewhere else, and how soon the place is right
again:

| What changes | Told by | Right again in |
| :--- | :--- | :--- |
| The window is moved | Windows' report of the move | 1 to 20 ms |
| The page is scrolled | Windows' report that scrolling ended | 5 to 640 ms |
| The window is resized, theater mode, full screen | Windows' reports of a move and of a new order in the page | 90 to 440 ms |
| Anything that no report tells | Chrome is asked every half second | 0.3 to 1.2 s, measured when it was asked once a second |

Only for YouTube:

- **The score bug hides** on the miniplayer, beside picture-in-picture, when the picture
  is scrolled out of the page, on a video of another shape such as an advertisement, and
  on the picture while YouTube's precise seeking is open.
- **A pause is known.** YouTube marks its player as paused, buffering or ended, and our
  clocks then stand still.
- **Another tab or another video:** the score bug is gone at once. What Chrome told before
  does not count, and the score bug stays away until Chrome answers again.
- **Covered completely by other windows,** Chrome tells nothing. The video then counts as
  being where it was.
- **The first scoreboard** only counts if it is up when the search looks, about every one
  and a half seconds. One that is gone sooner can be missed.
- **Chrome tells up to about half a second late** what moves inside the page, by its own
  design.
- **YouTube does not document its names.** If it changes them, the score bug stays away,
  and a line says that Chrome does not tell where the video is.

More: [A video in Chrome](#a-video-in-chrome).

### A stream in Discord

1. **The window** is known by its program alone. Its title changes with every channel and
   says nothing of the stream. Whether the streamer shows a YouTube video or the game
   itself cannot be told and makes no difference.
2. **Pictures** of the window, as for Chrome.
3. **The place is searched for** in those pictures. Every picture gets a quick look for a
   mostly gray play-calling screen. One that has it is searched for the first scoreboard,
   which gives the place and the scale. The stadium screen before a game's first
   scoreboard gives them too.
4. **The place is checked** every half second: the scoreboard must be where it should be,
   and between two scoreboards the strips beside the picture must be the same as before.
   If not, the picture is searched again.
5. **A search that finds nothing changes nothing.** The score bug stays at the old place,
   as the player's own controls may only be covering what is looked for. After ten seconds
   out of sight the picture counts as gone, and the score bug hides.

Only for Discord:

- **Nobody tells that the picture has moved.** If the streamer changes the size of the
  video, the scorebug finds the game again only at the next scoreboard.
- **A resized window loses its place at once,** and has it again at the next scoreboard.
  A window that is only moved keeps it.
- **A pause is not known.** A paused video looks like a field where all stand still, so
  both clocks run on until the play clock is out.
- **A Discord that hides its window,** such as in the tray, gets no score bug.

More: [How a video is read and shown](#how-a-video-is-read-and-shown), steps 1 and 2.

### Following the window

This is the same for every window. Windows reports to the scorebug when a watched window
is moved, resized, minimized, restored, shown, hidden or closed, and when it has a new
title. At a report the scorebug asks Windows once where that window is, and moves our window
along at once. Nothing asks for a window's place again and again. A look every half second
catches what comes without a report.

More: [Following a window](#following-a-window).

### Our window

Every watched window has one window of ours over it, called `ATHC Scorebug`. It covers the
picture and the room above it and under it, stays on the screen, and is painted empty where
nothing shows. The score bug is drawn in it above the picture, on it or under it, and the
notices too. So its place against the picture is the same for every window, whatever the
style.

More: [How a video is read and shown](#how-a-video-is-read-and-shown), step 8.

## How a video is read and shown

These steps are for every window: a video, a stream and the game's own window.

Every window with a game has a score bug of its own, and all of them show at the same time.
The steps below are the same for each of them.

1. **Capture.** Windows hands the scorebug every new picture of a window with YouTube, known
   by its title, with Discord, known by its program, or with the game's own title. It is only
   copied then, and read in the background, as a scoreboard can be up for a single picture:
   see [Nothing waits for the reading](#nothing-waits-for-the-reading). Only
   that window is captured, so the score bug is never in it. Every window is read all the
   time, also behind others. Only one that is minimized or has another tab in front rests,
   and one of Chrome that others cover completely.
   Of the windows without a game, at most four are searched for one at a time, the
   frontmost ones; the rest wait. Every game with a score or a record is kept for when its
   video is back.
2. **Find the game.** In Chrome and in the game's own window this goes another way: see
   [A video in Chrome](#a-video-in-chrome) and [The game itself](#the-game-itself). In
   every other window the first
   scoreboard gives the place and size of the game picture, and the strips beside the
   picture tell whether it has moved since. The stadium screen, which comes before a
   game's first scoreboard, gives them too: by its word RECORD, which it shows twice, far
   apart. Until the picture is found, every frame gets a quick look for a mostly gray,
   play-calling screen to search. After that, such a screen elsewhere means that the
   picture has moved. It then needs the scoreboard's green too, as a field in snow is just
   as gray.
3. **Read the score.** The play-calling screen has a green strip with each team's total.
   The digits are compared with the game's own digits, shrunk exactly as the recordings
   shrink them. The points per quarter beside it are not read: nothing needs them.
4. **Be sure.** A score counts only if both totals are clear. On 2979 pictures of 658
   scoreboards of 48W1, 48W2, 48W4 and 48W18, also half-drawn ones, no total was wrong.
5. **Keep it.** The last good score stays. Every other one counts at once, from a single frame,
   also a lower one, as in a game that is played again. In 48W1, 48W4 and 48W18 none of 28,596
   frames of a scoreboard was read wrong.
6. **Quarter, time and timeouts.** They come from the same score screens. The quarter is
   the one with a box around its number. In overtime none of the four has it: the box is
   around the letters OT of the word TOTAL. With nothing read yet, a game is at 15:00,
   before the coin toss that starts its 1st quarter.
   Between two score screens the scorebug runs the game clock and the play clock by
   itself while the clocks on the field do not show, as during a play. Whatever the
   next score screen reads replaces both. While it is up, both follow its numbers; one
   that cannot be read leaves the last one standing.
   One second of the clocks takes 700 ms on the field and 833 ms on the score screen.
   While a computer coach waits to call its play, both clocks race on the score screen,
   seven times as fast: 119 ms, though that differs from PC to PC.
   In a faster or slower video a second on the field takes shorter or longer. Only the
   clocks on the field tell how long:
   - Two ticks are enough: the first one tells where a second begins, the next one where it
     ends. Until then a second is 700 ms.
   - As long as the seconds agree, the last five count together. One that is off by more than
     15% says that the speed is another one now, and the timing starts over with it.
   - When the number jumps, as after a skip, or ticks while it cannot be read, the timing
     starts over too, and that tells no speed.
   - Beside the game's own window none of that is measured.

   The score screen's game clock also tells whether the clock runs. A score screen
   that is gone at once, within a third of a second, had a stopped clock. Otherwise
   the clock runs if it was still ticking when the screen went away.
   When the score screen goes away, the play clock follows the game's own rules:
   - One above 40 is cut to 40. After a time-out the game starts it at 90, so 40 shows on
     the field then.
   - If it dropped by 5 or less since the offense picked its play, the rest of 6 seconds
     comes off, but never below 12. If it dropped by more, nothing does. The offense has
     picked when its READY - BREAK! button goes dark. If that was not seen, it counts as
     picked right before: 40 becomes 34 after a quick score screen.
   - A running game clock loses the same seconds. In the 2nd and the 4th quarter they never
     take it below 2:12: at 2:14 both clocks lose 2, and from 2:12 on neither loses any.

   A rundown goes on for a moment after the last picture of its score screen:
   - If the last number was up for more than 0.7 of a racing second, one more tick came:
     both clocks are one lower than what was read. The seconds that come off count from
     there. After more than two racing seconds the rundown was over, and none came.
   - It is a rundown if the last second took less than half of a normal one.

   After every score screen the first second on the field takes 0.5 seconds instead of
   0.7, for both clocks. A game clock that stands still starts at the snap, with 0.7.

   The referee stops the clocks, whatever he is up for. After a time-out a second score
   screen follows him, with 90 on the play clock, which is read like any other number.
   A score screen that gives way to the referee takes nothing off either clock. Black
   frames can come between a score screen and the referee or the field, and the game may
   also draw the same score screen again after one. So a score screen counts as up through
   black frames, and what comes off only shows with the field.
   A scoreboard that did not render is known by its colors: its strip is mostly green,
   and the lists of plays above and below it are mostly gray. Half of each is enough. On
   two recordings it was 0.85 and up on every scoreboard, and 0.14 at most elsewhere.
   Nothing is read on it, but it is a score screen: it counts for how long that is up.
   The browser can also skip a scoreboard. None is coming any more once the field has
   been up for longer than 0.35 seconds after a play.
   After either one the play clock starts at 34 on the field. The game clock and the score
   stay as they are, and so does the down, which the results of the play mostly told before.
   On the field, before the snap, a running game clock keeps counting, a stopped one
   waits, and the play clock counts down. Both go by the time that passes, also while
   nobody moves and the picture stands still. The game clock runs on no longer than
   the play clock lasts. From the snap on, the game clock counts
   while the picture moves, and there is no play clock. The pictures only tell whether
   the play goes on: between two of them the clock counts by itself, for half a second
   after the picture moved last. It never jumps back for that. The count stops at the
   referee, the report of the play or a break. The play clock is back then, and stands
   still at 40 until the scoreboard. An extra point and a two-point play take no time.
   At the snap the game clock loses 2 seconds at once, also one that stands still, but no
   more than the play clock then has above 3. No picture shows how many the game takes.
   A kickoff, an extra point and a two-point play lose none.
   The play clock also shows with less time than that left on the game clock, as in the
   game itself and on CBS, FOX, Prime and ESPN.
   During a play the bars do what their networks do, watched on real games. On CBS, NBC,
   Prime, ESPN and Netflix the play clock stops at the snap, goes to 40 a second later and
   stands still, and nothing leaves the bar. On FOX and the world feed the number is gone
   until the play ends.
   **The clock on the field tells the snap:** the snap is the first frame of the field on
   which the clock is gone. It has to be there right before, so none of these is a snap:
   - The clock goes with the field, for another page or a black frame.
   - A kickoff is expected. There the clock goes about two seconds before the kick.
   - The game or the video is paused, or the window was out of sight.
   - The clock is there but not clear, as behind YouTube's thin progress bar. Our clocks then
     count on by themselves until its numbers can be read again.

   If the clock comes back on the same field, it was no snap after all: something lay over
   it. Our clocks then go on as if nothing was. On all eight snaps of the clips in
   `tests/unit/scorebug/data/clips` the clock goes on the very frame of the snap. Until
   then it matches at 0.97 and up, and from there on at 0.30 at most.
   **The camera tells the kick.** The picture that comes back after another tab is not
   compared with the one that went away. In the middle, YouTube shows a big icon for a
   moment when a video is paused or played on, so what changes there does not count.
   Both clocks stand still while the game is paused, and only the ones that
   ran before go on, from where they stood. These things pause it:
   - The game's own window is not in front. The game itself stops then.
   - The game shows its message that it is paused, with the P key, or asks whether to
     quit, with the Esc key, or whether to view the statistics. They are known by the
     image of their words.
   - One of four screens takes the place of the field: the camera screen, Game Settings,
     Detail Settings or the statistics. The camera screen is known by its gray labels
     Mode and What, and it needs both: yard lines alone can look like one. They are part of
     the panel's picture, so they look the same whatever is clicked. The others are
     known by the labels SIDELINE REPORT and STATS at the top right. The game's own mouse
     pointer on top of them does not end a screen, and neither does a black frame. Nothing
     is read on these screens.
   - The video stands still on YouTube in Chrome, which says so itself: see
     [A video in Chrome](#a-video-in-chrome).

   In a video on YouTube the scorebug does not look for the messages and the four screens.
   There only the question whether to save counts, which ends the game.
   While the game is paused, nothing is the snap or the kick. The first picture after a pause
   may well be the kick. After one of the four screens it is not, as the camera may have been
   moved there.
   **A new quarter** starts when the game shows it, and never before. When our clock reaches
   0:00 it stays there, with the old quarter, through the end of the play, halftime and the
   end of the game.
   - **The referee** says "End of quarter", "End of half" or "End of regulation time", and our
     clock goes to 0:00 with his first picture. It can be a little behind: a score screen that
     runs down goes away at 0:01. The words are known by their picture. "End of game" sets
     nothing, as overtime can end with time left.
   - **The box that says who chose what** ends every coin toss, and also comes before the second
     half. It starts the 1st quarter, the 3rd and overtime, at 15:00: the ball is the kicker's,
     there is no down, and each team has three timeouts, or two in overtime. It is up for many
     pictures and does so once, as only quarters 0, 2 and 4 are before one.
   - **The score screen** says the quarter, the time and all the rest. Only that starts the 2nd
     quarter and the 4th.

   The clock on the field sets ours, but never the quarter. 50 games on YouTube were gone
   through in a browser, from 2015 to 2026 and ten of them with overtime: the referee's words
   and the box came every time. Of 208 quarters 6 started without a score screen. The box
   starts 4 of those: three opening kickoffs and one after halftime.
   If the score of a score screen cannot be read, what is clear on it counts all the same: the
   quarter, the time, the play clock, the timeouts, the down and the ball. The score and whatever
   is not clear stay.
   The clocks on the field set our two clocks whenever they show. Their ticks tell the speed,
   and the game clock among them tells the field and the snap. They never tell the kick.
   Four rules come with it:
   - While they are read, ours say what they say. Once they are gone, as at the snap, the
     second that had begun goes on: from its tick, or from when the field came up. Where
     neither was seen, it starts at the last read.
   - No tick of the field clocks is timed during a pause.
   - When they set the play clock, the game clock runs on no longer than that play
     clock lasts.
   - Before a score is known they are not used. Nothing shows then, and a game that was
     just quit shows its field once more, which must not reach the next game.
   On a kickoff the count starts at the kick. The camera stands still until then, so the
   kick is the first frame in which much of the picture changes. In
   the game's two-minute time, the last two minutes of a half or of overtime, the count
   starts five seconds after the kick, about when the ball is caught. Without a kick
   nothing is counted.
   A kick is a scoreboard with no down at all: the down's place is plain green. A down
   that is there but cannot be read, as in a bad stream, is an ordinary play.
   One flag says that a kick is expected. The coin toss sets it, and so does a score
   screen that shows a kickoff, an extra point or a two-point play, and the results of a kick
   that was good. Any other score screen clears it, and so does the kick. After a try the kick is looked for once the
   try is over, so the kickoff that follows needs no score screen of its own.
   The kick is looked for on the field only. A black frame, the stadium screen, the
   coin toss, the referee, a play report and the four screens that pause the game are
   skipped, and the comparing starts over after them. A frame that shows the clock on
   the field can be the kick like any other.
   The coin toss ends with a box that says who chose what, as "Philadelphia chooses to
   receive". When it is read, the team that kicks has the ball, both teams have 3
   timeouts, or 2 in overtime, and there is no down. The score stays, and the next quarter
   starts: see above. In a video
   where nothing was read yet, the game starts at 0 to 0. While the two teams are not
   known, the box still tells that a kick comes, but not who kicks. A picture of the box
   that is not clear, as with the mouse pointer on it, takes nothing back.
   Before an extra point the score screen lists kicks, and each team has a button for
   two-point plays. Once the team with the ball presses its own, that button is for the
   kicks again: then a two-point play comes.
   The down, the distance, the team with the ball and the play clock come from the
   score screen too. The play clock is in a small box there, which is still empty on
   the first frame of a score screen and stays empty before a kickoff. Until a number
   is read, it is 40. A kickoff and a try have no play clock.
   **The yard line, the wind and the situation numbers** are read with them and kept in
   `situation.details`. Nothing shows them yet:
   - **The yard line,** 1 to 50, and whose it is: the red one of the two arrows beside it points
     up to the visitors' name or down to the home team's. At midfield none is red.
   - **The wind:** its speed, and where it comes from, as in `SW`.
   - **The situation number** of each coach's profile, 1 to 2520, in parentheses by the team's
     name. The game's log has the same one after each play. The team with the ball has it in
     blue, and the other one in red. A video keeps one color for 2 x 2 pixels, so in the
     smallest ones a red number is compared with numbers that are drawn like that.
   - **How sure:** of 520 scoreboards that the games' logs have too, 6 yard lines were not the
     same there, and 7 of 998 situation numbers were wrong, all in 48W2. The wind was always clear.
   - Once a play is over only the wind still counts, until the next scoreboard.
   **A penalty** shows FLAG in place of the down. It is the referee with the words "please
   choose:" below him, known by their image. The coin toss has the same words, but not him.
   FLAG stays until the results of the play tell a new down, or until the next scoreboard, as
   a foul before the snap has no results. If that scoreboard is missed, it goes once the teams
   line up again, and the down is not known then. It also goes at the next snap or kick, at
   halftime, at the end of the game and at the coin toss.
   **The penalty's name, the guilty team and the player** are read from the box below the
   referee, as the text of the results is:
   - **Line up.** The words "please choose:" always look the same and tell the exact place. How
     wide the picture is comes from the last results of a play.
   - **The penalty:** the closest of the 17 that the game knows. It shows as the networks write
     it, such as Holding for `Defensive holding`, as the guilty team is highlighted anyway.
   - **The guilty team:** the other one than the team that is asked to choose.
   - **The player:** the closest name in the lists of players, which also have his position. The
     guilty team's players come first, unless somebody else's name is clearly closer. Without a
     clear one no player shows. Capitals that look alike in this font, such as B and D, count as the
     same. His number counts once
     two looks say the same.
   - **Several looks.** The first one mostly tells all. What is missing is looked for again, six
     times at most, each time with the next set of letters. What was not read stays empty, and
     the bar leaves it out.

   **The lists of players** are in `data/`, and nothing that is read is ever written to them:
   `players-league.csv` has our league's players by team and season, from 2043 on, and
   `players-reference.csv` those of a reference site, without full team names.
   **The results of a play** tell the new down and who has the ball, mostly 0.8 seconds before
   the scoreboard, and the points of a touchdown or a good kick:
   - **Line up.** The text only reads well at its exact place. The two buttons below it always
     look the same and tell that place, to a fraction of a pixel, and the width of the
     picture: some recordings are half a percent too wide.
   - **Read.** All of the text is read by template matching, with letters that were trained on
     the texts of whole games, in athc-experiments. There are three sets of them, for videos of
     720, 480 and 1080 lines. The first one reads nearly all; the next one is tried on the same
     picture if it told nothing. All of it is read in the background, also once the results are
     gone: after a punt they can be up for a single picture.
   - **Find the down.** The game writes it in only four ways, such as `Second and less than 7
     to go`. The closest one counts, so a wrong letter does no harm. Only the word for the
     down and the number must be clear by themselves.
   - **Rather nothing than a wrong down.** What the game's mouse pointer covers is unknown, so
     with the pointer on the number nothing is told. Neither is a text that is too blurry,
     where a 10 can look like an 18. And a first down has 10 yards or goal to go, or after a penalty 5
     more or fewer, and so on.
   - **Find the team.** "First down, Denver!" gives the ball to the team whose city is closest.
     A new first down without a team, or with two teams of one city, is left to the
     scoreboard. With any other down the ball stays where it is.
   - **Find the kick.** "The kick is good." gives three points for a field goal and one for an
     extra point, to the team that the text begins with, unless the play is called back. The
     scoreboard after it can be up for a single picture. A kickoff is next, so the down goes. While
     a kickoff is next no other kick counts, as a video can be wound back. An extra point only
     counts once its touchdown did, by its results or by the scoreboard of the try.
   - **Find the touchdown.** "Touchdown, Denver!" gives that team six points, whoever had the ball.
     An extra point is next, so the down goes. The referee says "Touchdown" a little earlier, but
     not whose it is, and a penalty only comes after him. The results know both: in 7221
     touchdowns of the league's game logs they always named the team that got the points, and
     they never say it of one that is called back. Of 22 touchdowns in five videos 20 had the right
     points, mostly 0.3 seconds after he came up and a second before the scoreboard, the one that
     was called back none, and for one no score was known yet.
   - **One look is enough.** A text that did not change is not read again, and for one play a text
     is read six times at most.

   The next scoreboard always has the last word: what the results say after it is too late. So it
   is after the snap. On its first frame the down is often not clear
   yet; then the one of the results stays. After a time-out the scoreboard comes a second time. If
   its down or its ball is not clear, the one from before stays, as no play was run since. Results
   that tell none of these, such as those of a field goal that is missed, change nothing. In videos of all sizes 707 of 720 plays were told, and none wrong.
   The others have no down or no team in their text, or a city that is not clear, or the mouse
   pointer lies on the down. In the live order of the pictures the down was there 0.07 seconds
   after the results came up.
7. **Team names.** They are read by template matching. The scorebug has a picture of each of
   the game's letters, its template. It puts every team name together from them, sharp and
   blurred, and takes the one that looks most like the picture. If none is alike enough,
   nothing is read, and the next picture is tried.
   - **The teams** are in `data/teams.txt`, one full name on each line: those of the NFL,
     the PNFL and the PCFL. One list is for every league and season. A new team is a new
     line.
   - **The scoreboard** shows only the city. The first one that is read counts at once, and
     another one after three reads in a row.
   - **The stadium screen,** before the coin toss, has the city in small letters and the
     nickname in big ones, the visitors at the top. The two are matched together with every
     team first, and each on its own if no team fits.
   - **The coin toss** always has the same sentence, so the whole sentence is matched: with
     the game's two teams in either order, and with each choice. Without two different
     teams only its word "chooses" is looked for.
   - **A picture that did not change** is not read again.

   Where a city can have two teams, the nicknames in the video's title decide, and those of
   the stadium screen where the title names none. `New York A` and `New York N`, as the PNFL
   wrote them until 2046, show as New York, and tell the Jets from the Giants.
   The stadium screen also has both teams' records: see
   [The teams' records](#the-teams-records).
8. **Show it.** Every watched window has one see-through window of ours on top of it,
   called `ATHC Scorebug`. The score bug, in any style, and the notices are drawn in it:
   - **Its area** is the game's picture with the room above it and the room under it, so
     it holds all three places and never moves or changes its size for one. Each room is
     as high as the tallest style is there at the largest size, and one pixel more for the
     rounding. That style is FOX's bar with its 2 pixels: 151 pixels beside the game at its
     real size, above and under. The room above starts where the picture does below its
     title bar, and also holds what a two-point play has above a bar. At each side the
     window is 5 pixels of the game wider than the picture, for the plain text with the two
     longest names at the largest size. Beside the game at its real size it is 656 x 784
     pixels: it starts 126 pixels above the game's window and ends 151 under it.
   - **It stays on the screen** from when the picture's place is first known until the
     watched window closes, also while that one is minimized. Where the score bug hides,
     the window is painted empty.
   - **It follows its window** by what Windows reports: see
     [Following a window](#following-a-window). When the watched window moves, ours is
     moved and not painted again.
   - **Each thing has its own see-through value,** so the score bug fades without the
     notice. The window itself is always solid.
   - **Windows gets only the part that changed:** for a clock that goes on by a second,
     a few pixels.
   - It has no border, is always on top, lets every click through and never takes the
     focus, which also keeps it off the taskbar. It is not marked as a tool window, as Tk
     would have it: a recorder such as OBS leaves those out of its list of windows.

   So a recorder can take the one window as a source, at one place, whatever the style and
   wherever the score bug is.
   The plain text style is text only, usually at the bottom of the picture between the game
   clock and the play clock. It and the notices are drawn as the bars' texts are, in
   Windows' own fonts.
   The other looks are the networks' score bars. Each starts from a real one with its
   team logos and texts taken out. The team colors, helmets or logos, and texts are drawn on
   it. The helmets and 1998 logos are from the game's `boa` files; the modern logos are
   the teams' own, from ESPN's pictures of them. The Rams' is the NFL's own, from NFL.com:
   yellow with a blue edge, as most networks have it. Each team has one logo for every
   network. The Rams have a second one, `logos/alternate/rams.png`, also from ESPN: blue,
   for when they are white.
   The backgrounds are those of the last weeks of 2026: CBS changed its own in week 12,
   from fine dots to large soft ones. The dots of CBS and Prime are drawn from their
   measured size and place, not copied, so they have no noise of the video. They are a
   little weaker than measured, and Prime's get stronger and weaker from place to place,
   like the leather of a football. In the lower half of a team's part the world feed takes
   the same amount from every color, which keeps it strong; a picture tells how much
   (`gets_darker`).
   Two bars come in two versions, one right after the other: Prime's and the world
   feed's as the NFL has them, and each in the PNFL's own version. The two of a pair
   are the same bar but for the league's marks. The world feed has the NFL's shield,
   drawn from the NFL's own picture of it with only its white, as on the feed; the
   PNFL version has the league's logo, the one at midfield in the videos. Prime has
   its mark TNF; the PNFL version has FNL, made from Prime's own letters.
   The timeouts are the network's own as well: the bar shows them used, and a second
   picture lights up the ones that are left.
   The modern logos are as big as on that network, in the same place, and cut off by the
   bar where theirs are. The networks place them by hand, so no rule gives all of them:
   `logos.py` has a size and a place for every team on every network, one size and one
   height for both sides, and a place across for each side. They were measured on the
   broadcasts of 2026. The numbers are part of the program, not a setting.
   - **Seen on one side only:** the other side has the place that the network's other
     teams suggest. On NBC and Prime, whose two sides differ, it is a guess, a little
     nearer to the middle where a face would be cut off.
   - **Never seen on a network,** or only with another logo: the size and place that are
     usual there. The comments in `logos.py` name these teams.
   - **The Jets' logo** is a word, and shows whole everywhere.
   - **FOX** shows all of every logo. Its bar has 17 empty rows at its foot, which only the
     highest ones reach. So it stands about 4 pixels of the game higher on the picture than
     it would without them, and beside the picture it needs about 7 more.

   [Every modern logo beside the network's own](../images/scorebug/README.md) has a
   picture for each network.
   Every network has each team's record, such as 11-2, or 5-6-1 with a tie. Each bar has a
   place for it where its network has it, in its network's size, font and color. The
   drawing is fed the records like the score and the week, as two texts of `Display`.
   Where they come from: [The teams' records](#the-teams-records). Without one its place
   stays empty: what lies behind it is not there either, and nothing moves. The names and
   the timeouts always leave the room for it. A logo can reach under it, as on the networks.
   - **CBS:** white, in the bottom outer corner.
   - **FOX:** in the row of the timeouts, between them and the logo, with a thin dark line
     around its letters.
   - **NBC:** under the name, in white with some of the team's color.
   - **Prime:** in the team's color, with the modern logos in a dark version of it, on a
     slanted, almost white tag that lies on the logo beside the score. The tag has two
     widths, and a long record has the wide one.
   - **ESPN:** white, in the bottom outer corner, on a see-through dark strip that fades
     out toward the middle. A line of light in the team's color runs along its top. Both
     are weaker than ESPN's own, so that they do not distract from a logo.
   - **Netflix:** between the logo and the score, a little lighter than the team's color.
     Where its contrast to the bar is below 2, by the rules for texts on the web, it gets
     lighter until that is 2.6, as on Netflix's own.
   - **World feed:** between the logo and the name, a little smaller than the feed's own
     and with a fifth of the team's color in its white, so that it does not outshine the
     name.

   On Netflix and the world feed a record too wide for its place gets narrower and keeps
   its height, and so does a name on the world feed.
   Helmets and 1998 logos stay as they are, so a record can lie on them.
   A team's color goes by the kind of logo. The lists are in `teams.py`, and a team takes
   the first one that has it:
   - **Helmets:** our league's file, with the dark jersey of each of its teams; then the
     NFL league file that came with the game, the 1998 uniforms, and today's colors.
   - **1998 logos:** the 1998 uniforms, with the dark jersey of that season as drawings of
     the uniforms show it; then today's colors.
   - **Modern logos:** each network's own color for the team, measured on its real score
     bug of 2026; then the teams' official colors of today and the 1998 uniforms.

   With the helmets and the 1998 logos a team has the same color on every bar. The
   Commanders have the Redskins' colors in the lists that are older than they are. With the
   modern logos the networks differ in more than the color, and `colors.py` does that:
   - **CBS changes one of two colors that are too alike,** such as red against red: close to
     each other and about as light. The visitors get CBS's second color for them, if it has
     one and it is different enough; else the home team does. Where neither works, a team
     that CBS only ever had in one color gets its official second color.
   - **CBS's Bengals and Browns** are in their dark color at home, black and brown, and in
     orange away. At home, orange is the color they change to.
   - **CBS's white** is one light gray for every team. The down is black on it, and on a gold
     or silver, and so is the player of a penalty. The score stays white.
   - **NBC has four teams in white:** the Bengals, Cowboys, Patriots and Rams. The name, the
     record and the down are in a dark color of theirs. The white is a cool one that gets
     bluer toward the foot, warm for the Bengals, and turns dark beside the score.
   - **NBC's other teams** get brighter toward the foot, and the light edge and the arrows
     have some of that color.
   - **NBC's texts** are a white with a little of the team's color: least in the name, more
     in the points and the down, most in the record.
   - **Prime** has silver or another color behind the logo of some teams, and writes the down
     and the record in a dark color of the team's.
   - **ESPN** has a gray box for the down for the Steelers.
   - **The Rams** have their blue logo whenever they are white, and the yellow one else.

   [Every color on every network's bar](../images/scorebug/colors/network-colors.png).
   Where the colors are, and what to do when one changes:
   [Team colors](scorebug-team-colors.md).
   Helmets have a thin white edge, to stand out on a color like their own, and logos a soft
   shadow.
   Each bar has its network's own white, measured on real broadcasts, and the plain text
   has their average: a pure white is too bright for the old game.
   Who has the ball is shown as each network does it, checked against real broadcasts:
   the down's box takes the team's color, moves to its side, or an arrow points at it.
   Prime writes the down in that team's color, the one for the kind of logo shown, and
   with the modern logos in a dark one.
   A new down comes in as on each network: see
   [How a new down comes in](#how-a-new-down-comes-in). A third down first stands there
   alone, as in "3RD DOWN". On every bar its distance can be read 1.5 seconds after the
   down changed. On the plain text a new down is there at once, and the distance of a
   third down a second later.
   In overtime every bar writes OT where the quarter is, as large as its network does,
   measured on a real overtime of each. FOX then has two timeout marks for each team,
   closer to the middle of the score, and no third one. The plain text says OT as well.
   A kickoff, an extra point and a two-point play have no down, and the score screen
   tells which of them comes. Each bar then shows what its network shows there.
   On a kickoff and an extra point CBS, ESPN and Netflix have their own name, FOX and
   NBC no box at all, and the world feed the week, in an off-white that is a little
   dimmer than its down, as on the feed; where no title tells the week, it says PNFL,
   and where one does, PNFL and the week take turns of four seconds.
   Prime has a blue banner with the name of its show, THURSDAY NIGHT FOOTBALL, in
   letters like Prime's; the PNFL version says FRIDAY NIGHT LIGHTS on it. Netflix then
   has no arrow for the ball, and FOX no play clock, which is in its box.
   On a two-point play CBS and NBC write 2-PT ATTEMPT where the down was, FOX 2PT
   ATTEMPT and Prime 2-PT TRY. ESPN keeps its name, and the world feed the week or PNFL.
   Both have a tab above the bar then, over the team with the ball, on its side:
   ESPN's own, reading 2-POINT ATTEMPT, with the team's color along its edge, and the
   world feed's, plain in the team's color, reading 2-PT CONVERSION. The bar itself
   stays where it is when the tab comes and goes.
   Words too wide for the down's place are written smaller: CBS's a little. FOX's fit,
   as high as its play clock beside them. NBC's are as large as its down, and the two
   arrows of its box stand further apart around them, as NBC's own do.
   No real picture of Netflix on a two-point play was found, so ours writes 2-POINT TRY
   until one is.
   While no play clock shows, as on a kickoff, three bars do what their networks do: CBS
   has no red square, NBC has its quarter in the middle of its circle, and Prime has its
   mark where the play clock would be.
   In the last minute FOX writes the time without the minutes, as :25.
   FOX's play clock leans to the right, as FOX's own does. From 5 seconds down its
   digits are red with a white edge.
   Keyboard shortcuts, which Windows passes on whatever window is in front, change only
   the scorebug of the active window. That is this very window, as another one of the same
   browser can have another game. Of the game itself any window counts, for its message
   boxes. Without a game in the active window they do nothing. A score bug hidden with
   Ctrl+Alt+S still counts, or it could not be brought back. They change the
   style, team pictures, size and place, when the score bug hides, and how well it
   shows over the scoreboard. All styles
   have one size and one place. The size goes from 0 to 200 in steps of 2 and starts at
   100. At 200 a bar is as wide as the game. At 0 it has a quarter of its usual width,
   the world feed's half of the game's. It is always in the middle of the game.
   There are three places from the top down: right above the picture, on it at the bottom,
   and right under it. Ctrl+Alt+V goes one further down, and from the last to the first.
   The picture is the field and the score screens, without the game's title bar, so a score
   bug above it lies over that bar. A place above that an earlier version saved is above
   again.
   Beside the picture, the straight edge of a bar lies on the picture's edge, and what is
   not straight hangs over the picture: the top of NBC's circle, the curved foot of Prime
   and Netflix, and the tab of a two-point play. Each bar knows the rows where its straight
   edges are, measured on its picture, so that no gap is left. Above the picture NBC's box
   for the down ends on that edge instead, as it would cover the results of a play.
   A video shows the lower frame of the game's window as well, and the picture ends with it.
   On the game itself it ends where the window's drawing area does.
   FOX's bar has no ground of its own, so there it lies on one that is as large as the bar
   and the same for every game: a plain color or a picture of a real field. No other style
   has one. Several are kept, and the bar's `ground` names the one in use. FOX's bar also
   stays 2 pixels of the screen away from the picture, above it and under it, so that a
   green ground does not run into the field.
   A place beside the picture needs room: the whole score bug, as it would be drawn there,
   is on the screens without their taskbars. All four sides count, and all screens
   together, so a game that lies across two screens keeps its place. The tab of a two-point
   play does not count, or the bar would jump. The plain text counts as wide as it was
   drawn last.
   Without room the score bug is on the picture, and everything is as it always is there.
   The choice stays, and counts again as soon as there is room. No place is skipped: a
   press that picks one without room says so.
   The game itself in full screen, or on a screen of 640 x 480, is on the picture only: see
   [The game itself](#the-game-itself). A video in full screen can have room beside the
   picture on its own screen, and keeps it.
   The settings file, `scorebug.toml` in athc's settings folder, has the shortcuts and
   the look changed last. It is the scorebug's own, no part of `athc.toml`: the scorebug
   makes it with the usual shortcuts if it is missing, and adds a shortcut that is missing
   from it. It rewrites the look at every change, and leaves the rest alone. A shortcut or
   a setting of an earlier version that is gone does no harm in it.
   Each window has a look of its own, also for another video in it. A new one starts with
   the look that was changed last, in any window, but never hidden. A key that changes
   nothing in its window, such as Ctrl+Alt+L on the plain text, leaves that look alone.
   Ctrl+Alt+T sets how transparent the score bug is over the scoreboard: from 0%, which is
   solid, to 100%, which is gone, in steps of 1%. It starts up and turns around only at
   the ends. It is one percent for all styles, and 0% until somebody changes it.
9. **Stay out of the way.** Above the picture and under it, the score bug covers nothing.
   So there it is solid: over the scoreboard, during plays, and with a menu, the camera
   screen or the statistics up. It comes and goes at once, and no injury message cuts it
   off. It is only gone while it has nothing right to say: without a picture or a score, and
   at halftime, on the results screen and during the coin toss.
   Only a window in front of the game's hides it there. What is behind, such as the desktop
   or a second game, may well lie there. What a two-point play has above the bar may lie on
   the taskbar or on another screen. On another virtual desktop than the game's it is gone.
   What follows about fading, hiding and being covered is for a score bug on the picture.
   Whenever it hides, shows, or turns transparent or solid, it fades over 0.25 seconds. It is
   gone at once, and its notice and any animation with it, when its window closes, and at
   another video or another tab: what it says has nothing to do with that page.
   Over the scoreboard it is as transparent as set with Ctrl+Alt+T, and on the field
   it is solid.
   It hides on the halftime and results screens, known by the same labels as
   in `athc autocontinue`. It also hides on the camera screen, Game Settings, Detail
   Settings and the statistics, which pause the game. In every other pause it stays.
   If asked, it also hides at the snap, or at the kick, until the results of the play come
   up, known by their buttons.
   The field is known by the game clock on it:
   - It becomes the field when that clock can be read. A page that the scorebug does not
     know is no field.
   - It stays the field until another page is known: the scoreboard, the referee, the results
     of a play, halftime, the end of the game, the stadium, the coin toss, the main menu, or
     one of the four that pause the game. Until then the scorebug does not need the clock,
     which leaves the field at the snap. A question or a message over the field ends nothing.
   - A black frame changes nothing. Neither does the part of the picture that is scrolled out
     of the window, which reads as black.
   - Between the scoreboard and the clock it is not the field yet. Once it is, our clocks
     count from when the scoreboard went away.
   - A kickoff shows the clock for a few seconds too, so it needs no rule of its own.

   On still pictures of 26 of the league's videos all 53 clocks on the field were read. Of the
   74 pictures that show no page the scorebug knows, 24 are the game's own menus and 50 are
   plays.

   The longer the results, the lower their buttons, so they are looked for from where
   one line of text has them to where 21 lines have them. The two buttons of a penalty
   to accept or decline look much like them, sit lower still, and are no results.
   It is cut off where the box of an injury message starts, in the bottom right corner, and
   is whole again as soon as the message is gone. The box always starts at the same column;
   only its height changes.
   The player's own controls can lie over the message, with a button on a corner of its
   box. Then the black edge of the box is enough, while the results of the play are up.
   At halftime and on the results screen it always hides, because a score on the last play
   is missing. It comes back with the field, or with the next scoreboard, which flashes
   up right before the kickoff. It also hides when
   the video is out of sight, and ten seconds after the game picture is gone. What it
   goes by in Chrome is under [A video in Chrome](#a-video-in-chrome).
   Out of sight is a window that is minimized, on another tab, or covered: another window
   lies on one of the four corners of the rectangle around the whole score bug, or on its
   middle. The rectangle takes in a tab above the bar too. On NBC it is the one of the main
   bar alone, above and under the picture as well: without the top and the bottom of the
   circle and without the piece with the down. A corner that reaches out of the video's
   window counts at the window's edge, and one off the screen is not covered.
   It goes by where the score bug is drawn, not by our window, which is much larger.
   A notice without a score bug goes by the middle alone. Another window that is active but
   covers nothing hides nothing.
   The game in full screen is always on top, as our window is, and a click puts it
   first. So at every update with something to show, and every 100 ms, our window goes back
   above the game's.
   When the game asks whether to save it, the game is over: that only comes after a Yes
   to quitting. The score bug hides and the game is forgotten, so the next one starts clean.
   Only an exhibition game asks that. A league game saves by itself and goes straight to
   the main menu.
   It stays away from the stadium screen on, and from the coin toss's first page on,
   the one with the buttons Heads and Tails. That page is known by its two buttons; the
   mouse pointer may lie on one of them. It is back with the field. A coin toss that
   was read ends the halftime break, so the score bug shows for the kickoff. A single
   black frame does not hide it.
   On the game's main menu, known by its label, it hides and the game that was left is
   forgotten: score, teams, records, quarter, clock and down. The next game starts clean, and a
   game that is resumed shows its score from its first score screen.
   Two shortcuts say what they changed, because that may not show by itself: the one for
   when the score bug hides, and the one for the transparency over the scoreboard. The one
   for the place only says something if there is no room at the new place: `No room above
   the picture` or `No room under the picture`.
   Each is a line of text in the top left corner of the field, below the game's title bar,
   for a second. It looks like the messages of the mpv player, only smaller: white Arial
   with a thin black edge. It is drawn in the same window as the score bug, on top of it and
   always solid, so it shows even while the score bug is away or fades. While the
   transparency's line is up, the score bug is as transparent on the field too,
   and above and under the picture, to see what it looks like. It takes each new number at
   once, without a fade, so it changes along while the key is held down.

### The teams' records

Each team's wins, losses and ties before the game that shows are filled into the `Display`, as
text such as `9-2` or `7-6-1`. One that is not known is empty there and `None` everywhere else,
never 0-0, as 0-0 is a record like any other.

**The league file comes first,** the `.lge` of the league that `athc.toml` names, in the folder
that its `league.toml` names, as for `athc standings`. It always wins over the stadium screen.
`--league NAME` takes another league from the settings, and `FILE` any `.lge`, such as an
earlier season's for its videos.
`league.py` finds the game in it, and the standings library counts: `weekly_standings` gives
every team's record as the standings stood after the week before.

- **With a title such as `47W15 Broncos@Steelers`** the season must be the file's, and the two
  teams must meet in that week, whoever is at home. The playoffs are the weeks after the
  regular season, 17 to 19, and there the records are the whole regular season's.
- **Without a week in the title,** as for the game itself or a stream, it is the two teams' next
  game that is not played yet, or else their last one. Only games with the same team at home
  count, as two teams can meet twice in a season, once at each place. If they never meet
  there, the other place counts.
- **A team is known by its nickname,** from the title or the stadium screen, and without one by
  its city, if only one team of the league has it.
- **Both teams get a record from it, or neither does.** It has none if the season is another
  one, if the two teams do not meet, or if a game of an earlier week is not played yet in it:
  what it has would be too low.
- **It is read anew for each game,** as soon as the teams are known, and once more if a name
  changes. The game keeps the answer, also while another video plays, so nothing changes when
  the file gets the game's result.

**The stadium screen** counts where the league file has no answer. Each record is cut from its
box, the visitors' at the top right and the home team's at the bottom left, and read by template
matching as the names are: every record with up to 15 games and two ties, 361 of them, is put
together from the game's own digits and compared.

- **The two are read together.** There are no weeks off, so both teams have played as many games,
  and only pairs of records with the same number count. Both must be alike enough and clearly
  ahead of the next one, or neither is read.
- **The week of the title,** from 1 to 16, tells that number: one less than the week. Each record
  then counts by itself. If the pair clearly has another number of games, the picture counts and
  not the title.
- **In the playoffs** the game shows 0-0 for every team, so with a title of week 17 to 19 nothing
  is read.
- **A record stays until another one is read.** A screen that is not clear takes nothing back.
  The stadium screen after halftime shows the records again.

Both belong to the game. They are still there when its video is back, also if it was left before
the coin toss, and the main menu forgets them with the rest of the game.

## Nothing waits for the reading

After a punt or a turnover the results of the play and the scoreboard can be up for one to five
pictures each. At 2.5 times the speed that is 9 to 42 ms. So nothing may keep the scorebug from
looking at the next picture. This is the way of a picture from the video to the score bug:

1. **The browser draws at the speed of the monitor.** At each refresh it shows the newest
   picture of the video, and leaves out those in between. The video is not slowed down. What
   the browser leaves out never gets to the scorebug. On a monitor of 60 Hz:

   | Video | At 1x | At 2x | At 2.5x |
   | :--- | :--- | :--- | :--- |
   | 30 a second | All | All | About 1 in 5 left out |
   | 48 a second | All | 3 in 8 left out | Half left out |

2. **The capture only copies.** Whatever comes while it is busy is lost. So it keeps a copy of
   each picture, with the moment at which it came, and is free again.
3. **The copies wait in a buffer** in memory, in order. It holds eight, which is 0.13 seconds at
   60 a second, for when the reading is behind for a moment. If it is full, the oldest one goes.
   Mostly none waits. A copy is gone once it is read, and no video is ever saved.
4. **Another thread reads them,** one after the other. The clocks go by when a picture came, and
   not by when it was read.

Two more rules go with it:

- **Long texts are read on a third thread:** the results of a play, a penalty and the stadium
  screen. They take longer than several pictures are up. The second thread only cuts the text
  out, goes on, and takes what was read when it is there. Of the pictures that come meanwhile it
  looks at the newest one then, as a window that stands still sends no other.
- **What comes late** only counts if it is still news: not after a scoreboard that was clear, a
  snap, a kick, a coin toss or the results of the next play.

Checked on 2027-01-01 on all of 48W18 Dolphins @ Bengals, in real time and with the real threads,
but with a stand-in for the capture that handed over what a monitor of 60 Hz shows. After each of
its 143 scoreboards the score, the down and the ball were right at 2 and at 2.5 times the speed.
Before, when the pictures waited for the results to be read, 12 and 21 were wrong. The first
picture of the results told the same as the fifth one on all 130 plays looked at in 48W1 and 48W4.

The buffer lost none of some 83,000 pictures at twice the speed. What is left is what the browser
leaves out: a scoreboard that is up for a single picture of 48 a second is then only shown 5 times
in 8, and nobody can read it otherwise. That is why the results of a kick tell its points too.

## What runs when

Nothing runs all the time. Each thing runs when it has a reason to:

| What | When it runs |
| :--- | :--- |
| Another video or tab | When Windows reports a new title |
| A new score, down, snap or scoreboard | When a picture of the window brings it |
| Both teams' records, from the league file | Once for each game, and again if a team's name changes |
| Pause, scrolling and the video's place in Chrome | When Chrome tells of a change |
| The watched window moves, changes its size or closes | When Windows reports it |
| A keyboard shortcut | When it is pressed |
| Our clocks, and text that changes on its own | When the next change is due |
| A fade, and the animation of a new down | At the speed of the monitor, only while one runs |
| Other windows over the score bug, our window on top, the game's own window in front | Every 100 ms, only while there is a game |
| The backup, for what came without an event | Every half second |

- **All of it ends in an update:** the score bug looks at what is known by now, and draws it
  or hides. Only the main thread does that, in `app.py`.
- **News from other threads** wakes the main thread. Whoever has some never waits for it, and
  what comes in the same moment is one update.
- **What counts as news from the pictures** is whatever would look different on the screen: the
  score and the clocks, the page that is up, the picture's place. It is also news when one of
  our clocks stops, goes on, or changes 10 ms sooner than was known. A picture with nothing
  new wakes nobody.
- **One timer for the next change.** After each update every score bug says when it changes
  next by itself, and the timer is set for the first of them:
  - the next second of one of our clocks, also during a play;
  - the end of a notice;
  - the turn of the league's name and the week, where they show;
  - the distance that follows a third down;
  - the end of the ten seconds after which a picture out of sight counts as gone.

  It is canceled when the video or the game is paused, the picture stops, the play ends or
  the video changes, and where no score bug and no notice shows there is none.
- **A clock that changes later than was known** is no news. The timer then goes off too soon,
  nothing looks different, and it is set anew. So it goes while the field shows its clocks:
  every picture sets ours anew.
- **Another video:** the title is read once, at the event. Another count of notifications in
  front of it is no new video. The score bug is gone at once, and the game starts over: teams,
  records, score, clocks and downs. The last game stays in memory until the scorebug closes, and goes
  on when its video is back.
- **Another tab:** the score bug is gone at once as well, and fades in again with the video.
- **A fade or an animation** is drawn in steps, as many each second as the monitor shows
  pictures that the middle of the score bug is on. Windows tells that at the start of each
  one; if not, it is 60. With more than one score bug that moves, the fastest monitor
  counts. A step only draws what was drawn last, as far as it is by now, and looks at nothing
  else. If that takes longer than a step, the next one follows at once. They go on to the end
  also if the video is paused.
- **The look every 100 ms** only asks again what the last update asked about other windows. Only
  another answer brings an update.
- **After an error** in one window the others go on. The backup tries again, and a step that
  failed comes again after the next update.

## Following a window

Where a watched window is and what its title says comes from Windows' events, for every
watched window. Nothing asks for it again and again:

| Events | When Windows sends them |
| :--- | :--- |
| `EVENT_OBJECT_DESTROY` to `EVENT_OBJECT_NAMECHANGE` | A window is closed, shown, hidden, moved or resized, or has a new title |
| `EVENT_SYSTEM_MINIMIZESTART`, `EVENT_SYSTEM_MINIMIZEEND` | A window is minimized or restored |

- **Only the watched window itself counts,** not its mouse pointer or anything in it. So the
  new name of a button is no new title.
- **At an event** the scorebug asks Windows once where that window is, and moves our window
  along at once. Our window keeps its place against the watched one, and nothing else moves
  it.
- **One thread asks for every move,** the one that gets the events. Windows makes a move at
  once for the thread that made the window and a moment later for any other, so two threads
  could leave our window at the older of two places.
- **A process that Windows reports nothing about** gets a `WARN` line, `Failed to
  listen for window changes of process <ID>.` Its windows are then followed by the look
  every half second alone.
- **A look every half second** catches what comes without an event. The game's change to
  full screen is one.
- **A minimized window has no place.** Our window stays where it was, painted empty, and goes
  to the right place when the watched one is back.
- **A window that closes** is noticed at the next update, which its event brings, and then
  loses its place and its score bug.

## A video in Chrome

YouTube in Chrome is read like every other video. Only two things come from Chrome itself:
where the video is, and what the user does with it. The scorebug only watches: it never
starts, pauses, stops or skips a video.

Chrome tells where the video is, and the first scoreboard tells where the game is in it:

```text
the game in the window = the video in the window  x  the game in the video
                         Chrome tells it             the first scoreboard tells it
```

**The video in the window.** The scorebug asks Chrome through UI Automation, the interface
of Windows for screen readers. It asks at four events of Windows, and every half second as well,
for what no event tells:

| Event | When Windows sends it |
| :--- | :--- |
| `EVENT_OBJECT_LOCATIONCHANGE` | The user moves or resizes the window, or goes to full screen |
| `EVENT_SYSTEM_SCROLLINGEND` | The user scrolls the page |
| `EVENT_OBJECT_REORDER` | YouTube puts the player into another part of the page, as for theater mode |
| `EVENT_OBJECT_NAMECHANGE` | Something has another name, such as the button between Play and Pause |

- Chrome sends one event for all that moved together, on whatever holds it. So any of them
  counts that comes from the window.
- Chrome does not say that something is a video. The scorebug knows it by YouTube's own
  names: the player is `movie_player`, and the video in it is `html5-main-video`. So a preview
  of another video does not count.
- The scorebug does not ask about a minimized window, or about one without YouTube in its
  title.
- A tab that is hidden still answers. So every half second, and at every new title, the scorebug
  looks for the video anew. Only at events does it ask the one it found.
- What Chrome told before a new title, or before the user came back from another tab, does not
  count. Until Chrome answers again the score bug hides, which takes a moment.
- Chrome tells nothing while other windows cover it completely. The video then counts as being
  where it was.

**The game in the video.** The scorebug knows the first scoreboard by the words QTR: and
TOTAL, and the stadium screen by RECORD, which it shows twice. Both words of a screen must be
there, and as big as the distance between them says. The scorebug keeps the place as a share of
the video. After that, a move, a resize, theater mode and full screen are only arithmetic, and
a video it saw before has its place already. Every later scoreboard sets the place right by a
pixel or so.

- **The shape of a video does not tell the place.** Videos of 610 x 480 have the game's picture
  up to 3 pixels apart, as their windows had different title bars, and those of 852 x 480 have
  it at different sides.
- **Two videos can have the same title.** If the second one has another shape, the scorebug
  takes its place from its own first scoreboard.
- **A scoreboard that the game does not draw** is all black, or only half there. It never tells
  a wrong place, and the score bug stays up through it.
- **A picture of the window can be ahead of what Chrome tells, or behind it.** So the scorebug
  only keeps a place if the video has not moved for a second, and if Chrome still tells the
  same when it is asked a second later.

On still pictures of 55 of the league's videos, from seasons 28 to 49, it found all 33
scoreboards and all 4 stadium screens, and nothing on the other 445. The words of every
scoreboard were at most 0.8 pixels from where they should be.

**What the user does with the video.** YouTube marks the player with it, in the same class as
the miniplayer:

| Mark | Our clocks |
| :--- | :--- |
| `paused-mode`, `buffering-mode`, `ended-mode`, `cued-mode` | Stand still |
| Any other, or none | Run |

- **The score bug stays where it is** while the video stands still, and the clocks go on from there.
  A fade or an animation that runs is finished.
- **However the video was paused,** Chrome tells it: by the mouse, a key, or the button of a
  headset. It stays paused through a move, a resize, full screen and another tab.
- **Nothing looks for skips.** The clock on the field sets ours right at once, and the next
  scoreboard the score and the down.
- **When the video moves,** no two pictures are compared for a second, as they can show the game
  at two places.
- No line says anything about a pause, as about gameplay.

**Where the score bug hides:**

- **On the miniplayer, always.** YouTube then calls the player `ytp-player-minimized`, and
  what is around it a miniplayer. The scorebug looks for both each time it asks. One of the
  two is enough, and the player's size does not count. Back in the normal view the score bug
  is there again at once, with the same game.
- **Beside picture-in-picture.** Chrome lays an image over the video in the page then, which
  that has at no other time.
- **Scrolled away.** On the picture the score bug hides when a part of it would leave the
  page, at any side. What reaches a bit over the edge of the video does not count. Above or
  under the picture it hides when that edge of the picture leaves the page.
- **On a video of another shape,** by more than 1%, as an advertisement can have.
- **While precise seeking is open.** YouTube then lays a strip of small pictures over the bottom of
  the video, and the score bug would cover it. YouTube marks the player with
  `ytp-fine-scrubbing-enable`. Above or under the picture the score bug stays.

Measured on 2026-12-28 with Chrome 159, on a widescreen video and on one as wide as the game,
when Chrome was still asked once a second instead of every half second:

| | |
| :--- | :--- |
| How far off the video's place was | 1 pixel at most, also with the page at 125% |
| The place is right after a move | 1 to 20 ms |
| After a scroll | 5 to 640 ms |
| After a resize, theater mode or full screen | 90 to 440 ms |
| Without any event | 0.3 to 1.2 s |
| Looking for the video, each time | 9 ms |

## How a new down comes in

Every bar changes what stands in the down's place as its own network does, with the same
motion, shading and timing:

| Bar | A new down | Before a kick |
| :--- | :--- | :--- |
| CBS | A seam opens from the middle over the old text, and a bright ring runs after it | The same, to its logo |
| FOX | The old text fades out to the left; after a moment the new one fades in from the right | The box closes |
| NBC | The arrows move in and fade with the old text, and come back from the middle | The strip is pushed in like a drawer |
| Prime | Two stripes in the team's color wipe over the box; a third down alone rolls in from the top | The words of its banner shrink into their place |
| ESPN | The box gets lighter and goes back, and the text changes meanwhile | Its logo comes in under the old text |
| Netflix | The old text rolls down behind a line, the new one fades in | Its logo is written stroke by stroke |
| World feed | The old text slides out to the right, the new one in from the left | The same, to the week |

- **The ball goes to the other team:** the new down has the new team's color from its
  first moment, and the old one keeps that of its own team. FOX's and NBC's box closes on
  one side and opens on the other, and an arrow fades over.
- **From a logo or banner back to a down** it is the change of a new down. Only ESPN has
  another one: its black box turns gray before it gets the team's color.
- **New points** have a way of their own as well: [A new score](#a-new-score).
- **A flag** has a way of its own, over all of this: [A flag and the
  penalty](#a-flag-and-the-penalty).
- **Another text in the middle of a change** still comes in the same one, as long as the
  old text is there and the network would bring in both alike. Otherwise it waits for the
  end.
- **It moves as smoothly as the monitor can:** a picture for each of the monitor's, whatever
  its speed. How long it takes is the same on every one.
- **The clocks and scores go on.** While a change runs, a new one is drawn in the
  background, so that nothing stops for it.
- Nothing is animated when the bar was away, or got another size or style.

Each change is a few tables in `changes.py`: seconds since the start, and where or how
solid something is then. They were read off real 2026 games, picture by picture.

To measure a new network, or one that changed its bar:

1. Save every picture around some changes of the down, uncut and at 1080p, where a pixel is
   one of the bar's plate.
2. Start with the last picture that is still as before. Note in each one after it where the
   edges and the texts are, and how light and how solid.
3. Put the numbers into a table, and lay ours under the real pictures for the same times. It
   is right within 2 pixels, one picture and 5% of the light.

The pictures saved for this are the network's own and stay out of this repository. The
cut-outs of real score bugs that the drawing tools read are in `tools/scorebug/inputs`, and
what they draw from them is listed in
[docs/images/scorebug](../images/scorebug/README.md).

## A flag and the penalty

Every bar shows a flag as its own network does, then names the penalty and the player, and
highlights the guilty team:

| Bar | FLAG | The penalty and the player | The guilty team |
| :--- | :--- | :--- | :--- |
| CBS | The down's box turns yellow from its middle outward | A yellow tab above FLAG, and a tab with the player above his team | Its half turns yellow, its logo gray |
| FOX | A yellow box grows above the clock; light arrows run outward every 2 seconds | The box gets wide: the penalty, then the player | A yellow ground behind its score |
| NBC | The top of the clock's circle turns yellow after a flash | A yellow arch above the bar | A yellow edge around its end |
| Prime | Stripes wipe the down's box to gold, and the mark beside it turns gold | A black tab above the team | Gold lines on its side |
| ESPN | The down's box fades to yellow | A black strip on top of the bar | Its end turns yellow, the other one gray |
| Netflix | The clock's box glows gold, FLAG stands between two arrows | Gold letters above the team | Only the arrow and the glow on its side stay |
| World feed | Yellow pushes the down out of its box | A yellow tab above the team, without the player | The tab is above it |

**How a caller sets it.** As everything else of a score: it passes what it knows in the
`Display`, and the bar shows what is new. Nothing has to come in order.

```python
Display(..., flag=True)                                          # FLAG
Display(..., flag=True, penalty=Penalty("Holding", against_away=True))
Display(..., flag=True, penalty=Penalty("Holding", True, "Dan", "Marino", "QB", 13))
Display(...)                                                     # the next down
```

- **Everything in a `Penalty` can be missing,** and often is, such as the player. What is missing
  is left out. A player is only shown with a name of his own, and with that of the penalty.
- **Prime, Netflix and the World feed** have the name beside the guilty team, so there it waits
  until the team is known.
- **The order on the screen is always the same:** FLAG, the penalty, the player, also if all of it
  is known at once. What comes later is added. What is corrected is just there, and what is not
  known any more is gone.
- **It is up as long as the caller passes it.** Then all of it goes away together and uncovers the
  next down.
- **The bar below goes on:** the clocks, the scores, and a new down that was under way. On FOX and
  NBC the box for the down closes while a flag is up, as before a kick.
- **A flag that is over before it has come in** comes in first, and then goes.
- **A bar that was away or gets another size** has its flag at once, without the animation.
- The plain text writes FLAG on a yellow box, at once, and names nothing.
- `reader.py` sets it while the penalty's box is up, and until the next down is known.

All of it was measured picture by picture on real 2026 games, as the new downs were. Netflix's
penalty was never seen going away, so it goes the way it came. The names are in Roboto Flex, which
comes with athc: with the right weight and width it is close to every network's letters. The World
feed's are in Segoe UI Bold, like the rest of its bar.

[All of them at rest, as ours shows them](../images/scorebug/flags.jpg).

Each network has a file of its own in `penalty/`, with its tables of numbers and how it paints them.
`show.py` keeps what is known of the penalty and since when, and `parts.py` has what they share.

## A touchdown

On a touchdown the bar goes away, the network's own TOUCHDOWN comes in its place, and the bar
comes back. Then its points change, as after any score: [A new score](#a-new-score). On ESPN they
change in the graphic already, where the bar stays beside it:

| Bar | The graphic | Seconds |
| :--- | :--- | ---: |
| CBS | The bar closes to its middle, the logo comes up large, and TOUCHDOWN stands in neon letters that light up in waves, with the scorer on a black plate | 6.0 |
| FOX | The large logo turns in from the left, and the letters follow one by one over panels in the team's color, with the scorer on a tag | 5.0 |
| NBC | The clock's circle lights up, and TOUCHDOWN comes out of it in thick letters, with the logo and the scorer above. Then the bar opens from the circle | 5.5 |
| Prime | The logo flashes on a dark shield, lines of light run outward, and a white TOUCHDOWN shoots up with the scorer above. Then strips cut it away | 4.8 |
| ESPN | The bar gets narrow and moves aside. A box beside it says TOUCHDOWN, and then the scorer's name | 7.4 |
| Netflix | A turning drum of letters settles on a sign, which then turns over to the scorer and the logo | 5.8 |
| World feed | A band across the picture: TOUCHDOWN, the large logo, then the nickname, while the two colors change places | 4.9 |

The plain text has none: there only the score changes.

**How a caller sets it.** With the new points, as anything else of a score:

```python
Display(..., touchdown=Touchdown(by_away=True))
Display(..., touchdown=Touchdown(True, "Jahmyr", "Gibbs"))
```

- **It runs once,** when a touchdown is first passed, and to its end, also if nobody passes it any
  more. The next one needs a score without a touchdown in between.
- **The scorer can come later,** or never. The World feed never names him.
- **The colors and the logo** are those that the team has on that bar.
- **Without a picture of a player, a mascot or a helmet:** the networks have those as well, and
  we do not.
- **The bar goes on below it:** it comes back with the newest clocks, and with a flag if there is
  one by then. With a flag the new points are there at once.
- **It is as wide as the game's picture,** and what it has above the bar hangs over the picture.
- **On a bar that was away,** or that gets another size meanwhile, there is none.
- **Nothing passes one yet:** telling a touchdown from the picture is still to come.

They were measured picture by picture, as the flags were. Each network has a file of its own in
`touchdown/`. `show.py` knows when one runs and where, and `parts.py` has what they share.

## A new score

When a team scores, every bar changes its points as its own network does. A touchdown, a field
goal, an extra point and two points all go the same way, each with its own number:

| Bar | A new score | Seconds |
| :--- | :--- | ---: |
| CBS | Light runs over the team's half, "+3" comes in place of the old points and the short name in place of the logo, and arrows fly out of the bar. Then the new points roll in from below, and the logo comes back | 2.3 |
| FOX | The old points fade, a small "+3" grows, glows in the team's color and fades, and the new points fade in while they grow | 1.2 |
| NBC | The old points blink, then roll up through every number between | 1.0 to 1.4 |
| Prime | Slanted stripes in the team's color cut the old points away and uncover the new ones | 1.5 |
| ESPN | The old points fade, a "+3" with a white glow grows and fades, and the new points fade in | 1.6 |
| Netflix | Everything rolls down: the old points, "+3", the new points. A field goal first says FIELD GOAL, and the logo and the record fade meanwhile | 2.1, a field goal 3.3 |
| World feed | The old points roll up and out, and after a moment the new ones roll in from below | 0.8 |

- **Nobody has to set anything.** A `Display` with one to eight more points for one team is a new
  score. Eight is a touchdown with two points that came at once. Any other difference is another
  place in the video, and is just there.
- **The next score starts over,** also in the middle of one. Points that are taken back are gone
  at once.
- **It is painted over the bar,** only where that team's points are. So the clocks, and a new down
  that comes at the same time, go on beside it.
- **A touchdown's graphic** comes first, if there is one, and the points change after it.
- **Without the animation** the points are just there on a bar that was away or gets another size,
  while a flag is up, and in the plain text style.

All of it was measured picture by picture on real 2026 games, as the new downs were. Only Netflix
has words, and only on a field goal: none of the extra points and two-point plays seen had PAT,
2-PT or the like. Not seen, and so done like the network's other scores:

- **Two points:** on NBC, ESPN and the World feed.
- **A safety:** everywhere but on CBS. CBS keeps the logo then and writes SAFETY in the down's box;
  ours does it like any other score.
- **Seven or eight points at once,** which no network shows.

What is not copied: the line under FOX's timeouts that turns white and then takes the team's color,
as our bar has no such line, and the panel about the scoring drive.

Each network has a file of its own in `new_score/`. `show.py` tells when a score is new, and
`parts.py` has what a network gets to paint it: the bar without the team's points, and any text in
their look.

## A field goal and the wind

Before a field goal every bar shows a tab with the distance, as its own network does. CBS, FOX
and NBC show the wind as well:

| Bar | The distance | The wind |
| :--- | :--- | :--- |
| CBS | `46-YD ATTEMPT` rises above the team that kicks, and its letters blink on | A strip on top of the bar, `WIND: SW 12 MPH` in its middle |
| FOX | `46 YD ATTEMPT` slides out of the down's box, over the clock | A dark tab in the down's place, `WINDS: SW 12 MPH` |
| NBC | The bar grows longer on that team's side, `46-YD ATT` | A dome above the clock, `WIND SPEED: 12 MPH` |
| Prime | `46-YARD FG ATT` slides out from behind the team's logo | None |
| ESPN | `46-YARD ATTEMPT` grows out of the bar in white and turns black | None |
| Netflix | `46 YD ATTEMPT` grows out of the bar beside the team, with the kicker if he is known | None |
| World feed | `46-YD FG ATT` rises from behind the bar, above the team | None |

**How a caller sets it.** It passes what it knows, as long as it is to be up:

```python
Display(..., field_goal=FieldGoal(by_away=True, yards=46))
Display(..., field_goal=FieldGoal(True, 46, "Jake", "Bates"), wind=Wind(12, "SW"))
```

- **Both come and go by themselves,** with their network's motion, as soon as they are passed or not
  passed any more. One that is over before it has come in comes in first.
- **The tab and the wind need the same place on CBS and FOX.** Passed together, the wind comes
  first, stays for 4 seconds, and the tab follows. The wind does not come back after it. On NBC
  both are up at once.
- **Without a distance there is no tab,** but for FOX's, which then says FIELD GOAL ATTEMPT.
- **The four others never show the wind,** whatever is passed: none of them did in about 300 field
  goals, their windiest games included.
- **On TV only NBC shows the wind on a kick,** CBS and FOX between plays. NBC's was seen in the
  Super Bowl of February 2026, on the same bar.
- **A flag takes the place of both,** and they come back once it is gone. Nobody writes that a kick was good or not: the tab goes,
  and [the points change](#a-new-score).
- **On a bar that was away** the tab is just there, without the animation, and so is the wind if
  nothing else needs its place.
- **Beside the bar there is less room than on TV,** as ours is larger in the picture. So the tabs of
  NBC, Prime and Netflix are a little narrower. Where a large bar leaves too little room, they stand
  above the bar instead, over the team that kicks. No network does that.
- **Nothing passes either of them yet:** telling from the picture that a field goal comes is still
  to come.

They were measured picture by picture, as the flags were. Each network has a file of its own in
`kick/`. `show.py` knows what is up and since when, and `parts.py` has what they share.

## What it says and what can go wrong

The scorebug has a log of its own, `athc-scorebug.log`, beside `athc.log`, as
[architecture.md](architecture.md#console-run-log-and-errors) has it. What the user needs
goes through athc's console, and so into that log too: how it started is a progress line, on
standard error, and what is wrong a `WARN` or `FAIL` line, `<path>: <Sentence.>`, without a
path if no file is to blame. What only helps to find a fault later is in the log alone.

The package itself never prints. `run` in `app.py` takes what it says as callbacks, as
`auto_continue` does, and hands them to `messages.py`, which every module and thread of the
package speaks through. Its `log` and `log_warning` are for a line that is only for the log:
no callback hears it. `show` is the opposite, for a line that is only for the screen. All of
them put the window's number on a line. Before `run` and after
it nobody listens, so what a thread still says at the end is not heard; only a line for the
log alone is still written.

| What is wrong | Line | Then |
| :--- | :--- | :--- |
| A shortcut or a name in `scorebug.toml` | One `FAIL` for each | It ends with exit code 2 |
| The scorebug is already running | `FAIL Failed to start: athc scorebug is already running.` | The second one ends with exit code 2 |
| A module is missing | `FAIL Missing <module>. Reinstall athc.` | It ends with exit code 2 |
| Ctrl+C before it runs | `FAIL Interrupted.` | It ends with exit code 130 |
| A mistake of its own, at the start | athc's `Unexpected error` line | It ends with exit code 2 |
| A shortcut is already in use | `WARN Failed to register shortcut <shortcut>: It is already in use.` | It goes on without that one |
| The league that the command names, by `FILE` or `--league`, cannot be read | athc's `FAIL` line for it | It ends with exit code 2, before anything else |
| The league's settings or its file cannot be read | `WARN <path>: <reason>`, once for each problem | The records come from the stadium screen |
| The look cannot be saved | `WARN Failed to save <what>: <path>: <reason>`, once for each problem | It goes on |
| Windows does not let a window be captured | `WARN Failed to retrieve screenshot: <reason>. Restart athc scorebug.` | That window gets no score bug |
| Windows does not tell of the changes in a program's windows | `Failed to listen for window changes of process <n>.`, a warning in the log only | It still looks at them every half second |
| A mistake of its own, later | `WARN`, once for each | It tries again |

- Ctrl+C while it runs is its usual end: it says `Ctrl+C pressed.`, the command says
  `Stopped.`, and the exit code is 0.
- `scorebug.toml` is made if it is missing, and a shortcut that is not in it is added with
  its usual keys. A file that has to be put right first is left as it is. `athc.toml` and
  the league's `league.toml` are only read, for the teams' records, and never written.
- Trouble with either of them, or with the league file, never ends the scorebug and changes no
  exit code, unless the command names the league: whoever does wants that one. The line is as athc words it for every command. It is about no window, so it has
  no number.
- A look in it that makes no sense is no reason to stop: it counts as the usual one. A look
  that cannot be saved, as while the user is in the middle of changing the file, is a
  `WARN`, and the next change saves again.
- That `WARN` names what the shortcut was changing: `style`, `logos`, `size`,
  `position`, `size and position` for the reset, `gameplay visibility` or
  `transparency`. Shortcuts pressed in the same moment are joined, each thing once:
  `style and size`, `style, size and position`.
- A mistake of its own that it goes on from reads `Unexpected <kind>: <text>. See <the run
  log> for details.`, then what it does next. Only the run log has its traceback.
- The reason of a window that cannot be captured is the error's own text. An error
  without one leaves it out: `Failed to retrieve screenshot. Restart athc scorebug.`
  The line does not name the run log, which has the traceback.
- Trouble in one window is told once for that window, and the others go on.
- A line that cannot be written, as when the console is gone, is lost: the scorebug goes on,
  and Ctrl+C still stops it.
- The look is saved in one try, with no waiting: that runs on the thread that draws the score.
- Two modules are only imported when a window is first captured or Chrome is first asked:
  `windows_capture`, `comtypes` and `winrt`. The command looks for them at the start without
  importing them, as `comtypes` sets up the thread that imports it.

On the console it says how it started and how it ends. The shortcuts are of no use in a log,
so they are only there:

| Line | In the log | When |
| :--- | :--- | :--- |
| `Shortcuts (change them in <scorebug.toml>):` | No | At the start, then a line for each shortcut and `Press Ctrl+C in this window to stop.` |
| `Using league file: <path of the .lge>` | Yes | At the start, after the shortcuts, with a league |
| `Running without league file.` | Yes | The same without one: the teams' records come from the stadium screen |
| `Ctrl+C pressed.` and `Stopped.` | Yes | At the end |

**The log tells what went wrong with a game,** so that one can look it up in the video. It is
always on, as it is short: a game that is read well is one line. The rest is only there if
something was missed, could not be read or was wrong:

```text
2027-01-01 20:14:02 INFO [1] New video: 48W18 Dolphins@Bengals https://youtu.be/DAGKVt3Gq0s
2027-01-01 20:26:35 WARNING [1] [12:33] Q2 10:28 Failed to find scoreboard
2027-01-01 20:27:22 WARNING [1] [13:20] Q2 9:41 Failed to read scoreboard: score, down
```

A line starts with the window's number, which counts up from 1 and is never used twice in one
run. Then comes the time in the video, and the quarter and the time left in it, each as far as it is
known. Everything that went wrong is a `WARNING`. Each fits in one line of a console with 120
columns, as Windows Terminal has them.

| Line | When |
| :--- | :--- |
| `New video: <title> <address>` | The first time that anything of a game is read in it. The address only in Chrome |
| `Back to video: ...` | One whose game was kept |
| `Game window: ...` | The game's own window |
| `Game quit` | At the main menu or the question whether to save. It starts over there |
| `Failed to find scoreboard` | None came before a play. Told once the play is over, as what looks like a snap can be none |
| `Failed to read scoreboard: ...` | What was never clear while it was up: `score`, `quarter`, `clock`, `down`, `possession` |
| `Failed to read play results: down` | And the next scoreboard has one. Not after a missed field goal, whose results tell none |
| `Failed to read penalty` | |
| `Wrong quarter: Q1, should be Q2` | Ours, and that of the scoreboard |
| `Clock out of sync on 3rd & 2: 5:22, should be 5:10` | By more than 4 seconds, on the scoreboard or on the field. Not after a touchdown, a field goal, good or not, or a touchback. On the field two pictures in a row have to say so |
| `Wrong score: 7-3, should be 10-3` | The visitors first. Not for a two-point play or a safety, which only the scoreboard tells, nor for a touchdown whose team was not clear in its results |
| `Wrong down: 2nd & 7, should be 3rd & 2` and `Wrong possession: Miami, should be Cincinnati` | If the play results had told them |
| `Lost game: ...` | `picture not found`, `window not captured` or `video not found in Chrome`. `Found game again` when it is back |
| `Dropped 6 frames` | The buffer was full, at most every 10 seconds |
| `Failed to listen for window changes of process ...` | Windows refused its events |
| `Its terminal was closed.` | That ends the scorebug |

- **What the user does is no line:** a shortcut, another tab, a window in front or minimized, a page
  that is scrolled, the miniplayer.
- **A rewind or a skip is no mistake,** and neither is what went by while the window was out of
  sight. What we show is not compared then until the next scoreboard.
- **The time in the video** is what the browser tells Windows for the media keys, so it works in
  other browsers too. It is told at each change: a start, a pause, a skip, another speed. From
  there it goes on by itself. Against YouTube's own player it was 0.05 seconds off at most, at 1x and
  2x, after skips and with the sound off. Of several videos it is the one with the same title.
- **The address** is that of the page, which Chrome tells like the place of the video.
- **How far our clock can be off:** at the snap the game takes up to 4 seconds off its own, and
  nothing shows how many. At a touchdown, a field goal and a touchback it also stops its clock
  before the referee comes, and nothing shows when. So ours is expected to be off after
  those. The results of the play tell which it was; an extra point takes no time.
- `mishaps.py` finds all of this out after every picture, by what the reader knows. It changes
  nothing.

## Layout

```
src/athc/scorebug/
├── __init__.py
├── app.py           # run(): the tool's entry; App finds the windows and runs the main loop
├── scorebug.py      # one window's scorebug
├── wake.py          # brings news and steps to the main thread
├── messages.py      # what it says: to run()'s callbacks, or to the log alone
├── settings.py      # scorebug.toml: the shortcuts, and the look used last
├── keys.py          # the shortcuts, as Windows hotkeys
├── look.py          # the look in use: style, size, place, logos
├── display.py       # what the reading tells the display
├── league.py        # the teams' records from the league file
├── bars.py  changes.py  teams.py            # the networks' bars, their changes, the teams
├── colors.py        # each team's color on each network's bar, and that of its texts
├── logos.py         # the size and place of every modern logo on every network's bar
├── sheet.py  bar_overlay.py  overlay.py  notice.py  letters.py  picture.py   # drawing
├── penalty/         # each network's flag and penalty, one file for each
├── touchdown/       # each network's touchdown, one file for each
├── kick/            # each network's field goal tab and wind, one file for each
├── sources.py  windows.py  window_events.py # the windows of the desktop
├── video/           # reading the picture of a window
│   ├── mishaps.py  video_time.py
│   └── watcher.py  own_window.py  reader.py  locate.py  chrome.py  game_in_video.py
│       background.py  scoreboard.py
│       digits.py  template_matching.py  names.py  records.py  situation.py  screens.py
│       board_details.py
│       toss.py  pause.py  clock.py  play_results.py  penalty_box.py
├── data/            # package data: the team names, the players, and the templates of the game's letters
├── images/          # package data: bars, helmets, logos, and what the game's screens are known by
└── fonts/           # package data: the bars' two fonts, each with its license

src/athc/cli/scorebug.py   # Click command; lazy-imports app so OpenCV and Tk load only on run

tests/unit/scorebug/       # the tests, with their frames, clips and recordings in data/
tests/integration/test_scorebug.py   # the command, with run() stubbed
tests/ai_driven/           # the test on real windows, run by hand
tools/scorebug/            # the tools that draw docs/images/scorebug
```

| File | What |
| :--- | :--- |
| `app.py` | `run`, which the command calls; `App` finds the windows, passes the shortcuts on to the active one, saves the look, runs the main loop, and sets the timers |
| `scorebug.py` | One window's scorebug: what tells the score, its look and its messages, and when it changes next |
| `wake.py` | Brings the news of the other threads to the main one, and paces the steps of what moves |
| `messages.py` | Hands every line to the callbacks of `run`, or to the log alone, with the window's tag |
| `settings.py` | The settings file, `scorebug.toml`: makes it, reads the shortcuts, adds the missing ones, and keeps the look used last |
| `keys.py`, `look.py` | The shortcuts and what they do; the look in use and how it changes |
| `display.py` | What the reading tells the display, and a team's record |
| `league.py` | Finds the game in the league file and asks the standings library for both teams' records. Nothing else here knows of league files |
| `bars.py` | Draws a network's bar, whole or in layers |
| `changes.py` | How each network brings in a new down |
| `logos.py` | How large each team's modern logo is on each network's bar, and where |
| `teams.py` | The teams: the names that can be read, their cities, short names, colors and pictures |
| `colors.py` | Which of its colors a team has on a network's bar, and what is written on it |
| `picture.py` | Where the game's picture is in a window, and how to cut from it |
| `sources.py` | Which windows can show a game, what plays in them, and the season and the week in a video's title |
| `sheet.py` | The one see-through window of a watched window: keeps its picture, lays the score bug and the notice into it, and hands Windows what changed |
| `bar_overlay.py` | Draws a bar at its place in that window, and runs its changes |
| `penalty/show.py` | What is known of a penalty and since when, and its network's flag |
| `penalty/parts.py` | The texts, shapes and layers that the networks' flags share |
| `penalty/cbs.py` and the others | How that network shows a flag, the penalty and the player |
| `touchdown/show.py` | Since when a touchdown's graphic runs, where it is, and which network has one |
| `touchdown/parts.py` | What the networks' touchdown graphics are painted with, and on |
| `touchdown/cbs.py` and the others | How that network shows a touchdown |
| `kick/show.py` | What of a field goal and the wind is up, and since when |
| `kick/parts.py` | What the networks' field goal tabs are painted with, and on |
| `kick/cbs.py` and the others | How that network shows the distance, and the wind if it does |
| `new_score/show.py` | When a score is new, and how far it is |
| `new_score/parts.py` | What the networks' new scores are painted with |
| `new_score/cbs.py` and the others | How that network changes the points |
| `overlay.py`, `notice.py` | Draw the plain text style and the notices in it |
| `letters.py` | The letters of both, with their black edge |
| `window_events.py` | Knows where the watched windows are and which have a new title, by Windows' events, and moves ours with them |
| `windows.py` | Everything else that is asked of Windows: the windows, the screens, and a window's kept picture |

What reads the picture of a window is in `video/`:

| File | What |
| :--- | :--- |
| `board_details.py` | The yard line, the wind and the situation numbers on the scoreboard |
| `mishaps.py` | What was missed, could not be read or was wrong, for the log |
| `video_time.py` | How far into the video it is, as the browser tells Windows |
| `watcher.py` | The driver: captures a window and reads the game in it, on threads of its own |
| `reader.py` | Turns the pictures of one game into the score and the clocks |
| `background.py` | Reads the long texts on a thread of its own |
| `own_window.py` | Knows the game's own window, and works out where its picture is from the window. Its `OwnWindowWatcher` is the same driver, only that it does not search |
| `locate.py` | Searches a window for the game, everywhere but in the game's own window and on YouTube in Chrome |
| `chrome.py` | Asks Chrome where the video is and what it does, and listens to the events. Its `ChromeWatcher` is the same driver, only that it does not search |
| `game_in_video.py` | Finds the game in a video at a scoreboard, and works out its place from then on |
| `scoreboard.py`, `digits.py`, `names.py`, `situation.py` | Read the scoreboard: the points, the teams, the quarter, the time and the down |
| `template_matching.py` | Puts words together from the game's letters, and says how alike one and a picture are. `names.py`, `records.py` and `toss.py` read with it |
| `records.py` | Reads both teams' records from the stadium screen |
| `screens.py`, `toss.py`, `pause.py` | Know the game's other screens, and a penalty |
| `play_results.py` | Reads the new down and the points of a touchdown or a kick off the results of a play, and has the letters that `penalty_box.py` reads with |
| `penalty_box.py` | Reads the penalty, the guilty team and the player, and knows the players by their lists |
| `clock.py` | Runs our two clocks, and knows when each shows its next number |

The threads, beside the main one, which alone looks at the score bugs and shows them:

- **Two for all Chrome windows together.** One only takes note of the events, as Windows asks
  for, and the other one asks Chrome.
- **One for the place and the title** of every watched window, and one for the shortcuts.
- **Two in `wake.py`.** One hands the news to the main thread, which can make it wait, so nobody
  else has to. The other one paces the steps, as Tk's own timers only go in steps of about
  15 ms on Windows. It sends no step before the last one is drawn.
- **Four for each watched window:** the one that its pictures come on, the one that reads them,
  the one that reads the long texts, and the one that
  searches for the game or checks its place. A network's bar has one more, which draws a
  new clock while an animation goes on. See
  [Nothing waits for the reading](#nothing-waits-for-the-reading).

It is one process, started once. While it runs it holds a name in Windows, a mutex, which
a second one finds taken. Windows frees the name when the process ends, even after a crash.

## Boundaries

- **Windows only,** 10 or newer: it captures windows, listens to Windows' events and asks
  Chrome through UI Automation.
- **One argument and one option,** `FILE` and `--league NAME`, for the league of the teams'
  records, and never both. Everything else has a shortcut, and the shortcuts are settings.
- **No `--config` flag.** All of its settings are in `config_dir()/scorebug.toml`
  (`ATHC_CONFIG_DIR`), a file of its own that it makes itself. Tests isolate it by setting
  that variable.
- **Not an athc config file.** Nothing of the scorebug is in `athc.toml`, `athc.config`
  knows none of its names, and `athc config` neither shows nor changes the file. From
  athc's own settings it only reads which league is set and where that league's files are.
- **The shortcuts and the league are read once,** at the start. A change counts from the
  next start. The league file itself is read anew for each game.
- **One at a time.** A second `athc scorebug` ends at once. The standalone scorebug that
  came before this command claims the same name, so the two never run together either.
- **Ctrl+C is its normal end,** with exit code 0, as for `athc autocontinue`.
- **The game is only looked at.** Nothing is read from its program. Of its files only the
  league's `.lge` is read, and nothing is ever written to any of them.
- **OpenCV, Pillow, numpy, comtypes, windows-capture and winrt are required dependencies,** but
  the command lazy-imports `app`, so discovery and `--help` work on a broken install;
  running without one of them prints `FAIL Missing <module>. Reinstall athc.` and exits 2.
- **Not a library.** Only `run` is meant to be called from outside the package.

## Tests

`uv run pytest tests/unit/scorebug` covers the package without a real game or video: the
reading on real frames and clips in `tests/unit/scorebug/data`, the bars and their changes drawn and compared, the windows of
the desktop through stand-ins, and a few on real windows that the tests open themselves.
Every case: [tests/unit/scorebug/README.md](../../tests/unit/scorebug/README.md).
`tests/integration/test_scorebug.py` covers the command with `run` stubbed: its help, its
lines and its exit codes.

The test on real windows, [tests/ai_driven](../../tests/ai_driven/README.md), is run by
hand and is not part of `uv run pytest`: two games and two YouTube videos at once. Run
it after a change to how the scorebug finds, follows or leaves windows.

Videos to test with, by size, weather and what shows: [game-videos.md](game-videos.md).

The tools in `tools/scorebug` have no tests: their pictures are compared with the committed
ones.

## What it costs

Reading one picture takes about 7 ms of processor time. It was measured on 2026-12-26 with
a clip of 48W7, on a PC with 20 logical processors, with each video at 30 pictures a second:

| Videos at once | Of one processor |
| ---: | ---: |
| 1 | 21% |
| 2 | 39% |
| 4 | 93% |

Nearly every picture was read before the next one came. But Python mostly uses one
processor at a time, so with more than four videos the reading would fall behind. The
capture itself and the drawing of the score bug are not in these numbers.

The results of a play take about 75 ms, about 8 for each line, and up to three times as long if
they tell nothing. The first time the letters are loaded, which takes 150 ms more. Mostly they are
read once for each play. To find their place takes 5 ms.

A name takes about 7 ms on the scoreboard and 3 ms at the coin toss, and on the stadium
screen a team 75 ms and a record 60 ms, each only when its picture changes. The results, a penalty
and the stadium screen are read in the background, so neither a picture nor an animation waits
for them. The league file
takes 4 to 8 ms, once for each game.

The table is from before the scorebug asked Chrome. In a video in Chrome, looking for the first
scoreboard takes 0.4 seconds of processor time every 1.4 seconds, until it is found.

Asking also gives Chrome itself some work. For one video it took, of one processor:

| Window | Before it was first asked | After |
| :--- | ---: | ---: |
| 1500 x 1000, asked at events only | 15% | 19% |
| 640 x 515, asked once a second too | 13% | 9% |

All of that was measured with three windows for each watched window, cut to what they
showed, and with Chrome asked once a second. What the one window costs is not measured yet,
but for a step: it is several times as large as a bar, but Windows gets only the part that
changed, and it is moved without being painted.

One step of a fade or of an animation, drawn and handed to Windows. Measured on 2026-12-31 on
the same PC, in all nine looks, at the usual size. At 144 Hz a step has 6.9 ms, at 60 Hz 16.7:

| | Median of each look | Slowest step |
| :--- | ---: | ---: |
| A fade, the game at its own size | 0.5 to 1.0 ms | 1.4 ms |
| A fade, in full screen at 1920 x 1080 | 2.5 to 5.2 ms | 6.5 ms |
| An animation, the game at its own size | 0.4 to 3.6 ms | 4.5 ms |
| An animation, in full screen at 1920 x 1080 | 1.6 to 5.7 ms | 11.5 ms |
| A flag, in full screen at 1920 x 1080 | 1 to 10 ms | 16 ms |
| A new score, in full screen at 1920 x 1080 | 0.1 to 2.2 ms | 7.2 ms |

- Of a new down, only CBS has steps above 6.9 ms, 44 of its 149 in full screen.
- A flag was measured on 2027-01-01, by its drawing alone. NBC's is the slowest, the World feed's
  the fastest. At rest it costs nothing, as it is the same picture again. The first picture with
  a new text takes up to 70 ms, once.
- A new score was measured on 2027-01-01, by its drawing alone. CBS's and FOX's are the slowest. On
  a 4K screen they take about 10 ms. Its first picture takes 12 to 45 ms, once.
- The plain text has no animation.
- The start of an animation takes 17 to 48 ms, as both bars are drawn then.

## Limits

- Built from two real recordings, 616 x 480, and checked on parts of two more on YouTube.
  Another size or look may not be read.
- Our window is on the screen also while nothing shows in it. It lets every click through,
  but it is in the list of windows of a recorder or of a screenshot tool.
- With several games on the screen each has a window of ours, all called `ATHC Scorebug`.
- What Windows reports no event for is seen within about half a second: the game's change to
  full screen is one.
- One of our clocks can show its next number up to about 15 ms late, as Windows' timers are
  that coarse.
- On a monitor of 144 Hz CBS's animation in full screen leaves out some steps, as drawing one
  can take longer than the monitor shows a picture.
- So do the flags at 144 Hz, and on a 4K screen at 60 Hz too, where a step takes about four times
  as long. They take as long as ever, in fewer steps.
- The flags were seen on recordings only as what is read, not yet drawn over a playing video.
- News and timers instead of the loop were tried on a real window that played a clip, not yet
  on a video in Chrome, a stream in Discord or the game itself.
- The letters of the plain text style and of the notices differ by a hair from those of
  earlier versions, which Windows itself drew.
- Reading the game's own window by its pictures, at the place that the window tells, has
  not been tried on a real game in athc.
- Not tried with the one window: full screen with cnc-ddraw, where it lies over the whole
  game; a second screen with another scaling; and a recording with OBS.
- The RESULTS screen after the game is not read, so a score on the last play is missed.
  Overtime ends with its first score, so that one is never shown.
- A player shorter than about 340 pixels is too small to read. The timeouts need about
  480.
- Below about 360 pixels the results of a play are not read, and the scoreboard tells the new
  down. In a bad stream that is mostly so too. Of 460 plays that were squeezed like one, 83 were
  told, and one wrong.
- The new down and the points from the results were checked on recordings, not yet on the game
  itself or on a stream in Discord.
- A blurred mouse pointer is not always known: 15 of 17 in the recordings were. One that is
  not, right on the number, can make it wrong until the scoreboard.
- A video that is wound back to a good field goal from after the next kickoff's results, with no
  scoreboard in between, gets its three points once more until the next scoreboard.
- After a skip from the results of one play right to those of another, the new ones are not
  read, and the scoreboard tells the down.
- FLAG was checked on penalties that the computer chose in recordings, not where a person
  chooses.
- The guilty player shows only if he is in one of the two lists. Of 167 saved penalties 166 told
  their name, and nearly all their player. One number was wrong, 23 for 25.
- A player in neither list, as in a season newer than the lists, mostly does not show, but about 1
  in 10 is taken for another one with nearly the same name, such as Cole for Cooper McDonald.
- After a skip from the box of one penalty right to that of another, the first one stays.
- With two teams of one city the guilty team is not known, so Prime, Netflix and the World feed
  show FLAG alone.
- The first penalty of a video takes up to 0.3 seconds to read, as the letters and the lists are
  loaded then.
- The scorebug finds a resized window again only at the next scoreboard. In Chrome it stays on
  the video.
- Chrome tells of what moves inside the page up to about half a second late, by its own
  design, and the scorebug sees what no event tells within about half a second. For that long it is
  still at the old place.
- YouTube does not document the names that the scorebug knows the video by. If YouTube changes
  them, the score bug stays away, and a line says that Chrome does not tell where the video is.
- In Chrome the first scoreboard only counts if it is up when the search looks, about
  every one and a half seconds. One that is gone sooner can be missed. In a bad stream one
  of overtime is not found.
- A game window that is closed in the middle of a game never shows the main menu, so
  that game's score is kept until the next score screen. The same goes for a window that
  is resized and then quit before the next scoreboard, as the menu is not seen then.
- Results of a play longer than 21 lines are not known. The longest in both recordings
  have 13.
- Where the field clocks do not show, the time and the play clock between
  two score screens are counted, not read. As the score screen goes away they are right on
  154 of the 155 rundowns of 48W1 Broncos @ Vikings and 48W7 Broncos @ Jaguars.
- A video that is wound back keeps the later quarter, score and down until the next score screen.
  That comes before the kickoff when a game is played again. Wound back from the 2nd or the 4th
  quarter, the coin toss before it takes the game for one quarter further, which no one sees
  unless that score screen is missed.
- The scorebug does not notice that a video is paused in Firefox, in Edge or on Discord. It
  looks just like a field where all stand still, so both clocks run on before the snap, until
  the play clock is out. The clocks on the field set them right.
- In Chrome a pause and a resume are each noticed up to about half a second late.
- In a video on YouTube the game's own pauses are not noticed either: its messages, the camera
  screen, both settings screens and the statistics. The score bug stays up over them. The clock
  that goes with one of the screens passes for the snap until it is back.
- The other player's pause in a network game is not known as a pause.
- The camera screen, both settings screens, the statistics and the question whether to
  view them were checked on one screenshot each of the game's own window, not in a video.
  That nothing else looks like them was checked on the test frames and three clips, not
  on a whole game.
- After a skip an old score can show until the next scoreboard, and an old down or FLAG until
  the next results of a play or scoreboard. The clock on the field
  sets itself right. A skip from before a snap into a play looks like the snap.
- YouTube's buttons over the clock can look like a snap until they are gone, but its thin progress
  bar does not. A page that is scrolled or a window that is resized can look like one too, until
  the clock is found again.
- That bar can make a clock on the field read wrongly, on about 3 of 100 pictures, mostly by its
  gray part. The next one that is read sets ours right.
- No picture shows how many seconds the game takes off the game clock at the snap. Ours
  takes 2, so until the next score screen it can be a second or two off the game's.
- A snap while the window is out of sight is not told, and that play's time is not counted.
- If something covers more than half of the scoreboard or of its plays for a moment, it
  counts as two score screens, and the second may be gone at once.
- No scoreboard that did not render was seen on a recording. Its colors were checked on
  half-drawn and garbled ones. One whose green strip is not drawn at all would be taken
  for the field, and the play clock would start as after a skipped one.
- A game that ends while a score screen runs down shows 0:01 to the end, as in 48W4 Giants @
  Jaguars.
- Whether the game clock ran on a score screen that was gone at once, or was skipped, is
  not known. So late in the 2nd and the 4th quarter our play clock can lose up to 6
  seconds there that the game's keeps.
- That the clock goes on the frame of the snap was checked on 51 plays and on the clips.
- The play clock on the score screen is drawn in tiny dots. While the clocks race, about
  1 of 4 frames with a 6 at the end was not read in 48W1, and 1 of 3 with a 5 in 48W7. In
  a bad stream none is. The last number that was read stays then. Where none was, it is
  40, which is too high after a score screen that stayed up while its clocks ran.
- After a time-out the second score screen can go away before its 90 shows, or not be seen
  at all. The play clock then starts at 34 on the field, where the game's says 40. If it
  is not seen before a try, the try counts as over.
- Of the play clocks from 46 to 89, only the 89 was seen on a recording. The others were
  checked on drawn numbers.
- Where no scoreboard comes at all, as before some punts, the play clock shows 40 for the
  first 0.35 seconds of the field, where the game's says 34 at once.
- Until two ticks of the field clocks are seen, the clocks count at the game's own speed.
- If the video stutters for a second, our clocks go by a wrong speed until the next tick. After
  the last second before a snap that lasts for the whole play.
- The speed was checked on recordings from 0.5 to 3 times the game's own.
- A video needs the clocks on the field. In one of a game that had them switched off, our clocks
  stand still from one scoreboard to the next, and there is no snap until that is solved. All
  the league's videos that were looked at have them.
- After a skip into the middle of a play the scorebug does not know the field, if another page
  was up before. It does again at the next clock on the field.
- A page that pauses the game right before a kick ends the field, and no clock comes back before
  the kick. So that kick is not told.
- With hiding at the snap on, a score screen that the browser skips or that does not
  render leaves the score bug away until the next one.
- Overtime was read on one game only, 49W7 Redskins @ Packers on YouTube. That it starts after its
  coin toss was checked on 48W2 Redskins @ Eagles, also without any scoreboard after it.
- That nothing waits for the reading was not tried yet with Chrome itself.
- Netflix had no overtime in 2026, so its OT is not taken from a real picture: it is as
  large as the digit of its quarter.
- In a playoff game a team has three timeouts in overtime. Ours has two until the first score
  screen says so. FOX's bar has two marks then, so the third does not show.
- Some videos show no score screen before a kickoff. After the coin toss and after a
  try the kickoff is expected anyway, and after a field goal if its results were read. If not,
  nothing sets the flag there. The time then counts as on an ordinary play, from when the clock leaves the
  field, about two seconds before the kick, and the old score and down show
  until the next scoreboard. That was 1 of 73 kickoffs in seven games, in 48W7 Broncos
  @ Jaguars. The play clock then runs too, though the game has none.
- A video that is started after its stadium screen, in a window where no game was
  found yet, is found at its first scoreboard, so its first kickoff has no score.
- If no score screen comes before the 2nd or the 4th quarter, the old quarter shows for a play,
  with 15:00 as soon as the field's clock is read. That was so twice in 50 games, both in 36W9
  Chargers @ Jets. Where it is up for one picture of 48 a second, a monitor of 60 Hz can skip it
  at twice the speed.
- A video opened right at a coin toss, with nothing read before, is taken for the start
  of a game. A game watched again in the same video keeps its old score until the score
  screen after the coin toss.
- The coin toss's box can also say "chooses to defend" a goal, which does not tell who
  kicks. None was seen. Two teams of one city cannot be told apart in the box, nor in the
  results of a play.
- A team that is not in `data/teams.txt` shows as `Visitor` or `Home`, or is taken for one
  that looks alike, such as Orlando for Arizona. A new team is a new line there.
- The league file has one season. A video of another one has records only from its stadium
  screen, and none if it is started after that, unless the command names that season's file.
- In the playoffs the stadium screen says 0-0 for both teams. Without a league file and without
  a week in the title nothing tells that from week 1, and 0-0 is taken for their record.
- In a video at 144p without a week in its title, the records on the stadium screen are often
  not read: on 4 of 8 real ones. With the week all 8 were. Made worse on purpose, 4 of 240
  records at 180p and 144p were read wrong without the week, and none with it.
- Without a season in the title, two teams that meet in the league file are taken for that game,
  whatever season the video is from.
- Without a week in the title, two teams that meet again at the same place in the playoffs are
  taken for the later game: 6 of the 151 games of 2047.
- Reading the records was checked on real videos on YouTube, and not on a stream in Discord or
  on the game's own window.
- In a window that is searched for the game, the stadium screen is not found at every size: that
  of 47W15 Broncos @ Steelers was missed at three of six. Its names and records are then read
  only if the picture was found before.
- In a very bad stream a name is only blocks at first, and is not read until it gets clearer.
- Reading the names was not tried on a real stream in Discord, only on recordings squeezed
  like one.
- The kick was found on all 69 kickoffs measured in seven games, with 9 squib kicks, 6
  onside kicks and one game in snow. Onside kicks change the picture least. On snow a
  kick with no end zone in view may be missed.
- In a bad stream the word GOAL is mostly too faint to see, so an extra point or a
  two-point play is taken for a kickoff there. This is open.
- A two-point play is known once the team with the ball has pressed its button, and was
  checked on the nine tries of two recordings. Until then it looks like an extra point.
- Without a record NBC's own names go back to the middle of the bar, and FOX's timeouts
  move under the score. Ours stay.
- On CBS a record lies on nearly every helmet and on many 1998 logos. On the world feed
  one with 10 wins or a tie touches the widest modern logos, as on the feed.
- Some teams were never seen with today's logo on a network: 30 on Netflix, ten on Prime,
  six each on NBC and ESPN, and one each on FOX and the world feed. Their places there are
  guesses.
- On FOX the Jets have their word, and not the green oval that FOX shows.
- On Prime a few light team colors are hard to read on the tag with helmets and 1998
  logos. With the modern logos they are dark.
- In the records of FOX and NBC our "1" is a little wider than the network's own.
- Netflix's two-point play is not from a real picture.
- NBC's arrows move apart for a two-point play only. On TV they also do around a long
  down, such as 3RD DOWN. A down too wide for the room between them, such as 4TH & GOAL,
  is written smaller to stay between them.
- ESPN's tab for a two-point play was seen above the visitors only, in one team's
  color. Above the home team ours is as far from the other end of the bar, and turned
  around but for its words.
- After a play the networks count down from 40 at once, and FOX and the world feed show
  the number from 39 on. Ours stands at 40 until the scoreboard, as in the game.
- During the second after the snap the networks' play clock still runs. Ours stands still.
- FOX's real play clock is never red. At 5 seconds its digits are outlined and let
  the box show through, on two of three pictures, and they are white again below 5.
  Ours are red from 5 seconds down, as the owner asked. FOX's also grow a little
  then; ours do not.
- The game has no play clock on a kickoff, an extra point or a two-point play, so the
  scorebug shows none then. The networks mostly show one.
- Not copied without a down: FOX's team color behind the timeouts on an extra point,
  and the world feed's Crucial Catch logo in October.
- How a new down comes in rests on one game for most networks. Three moments were not seen
  and follow the same network's other changes: a new down on the world feed, which was only
  seen going to the week; FOX's box opening for the other team; and Prime and the world feed
  when the ball goes to the other team.
- ESPN's real box is darker in its middle than ours. Ours only gets that shading while it
  changes.
- Prime runs its stripes even from one 1st & 10 to the next. Ours stands still, as nothing
  tells the scorebug that a new down began.
- If the browser skips a frame, as it does with sped-up video, a score shown for only
  that frame is missed until the next scoreboard, unless the results of a kick told it.
- An injury message under the player's controls was checked on YouTube in a window, not
  in full screen. A menu or tooltip of the player over the message may still hide it.
- A dark end zone whose letters end where the message's box would is taken for a
  message while the play results are up. No recording has that.
