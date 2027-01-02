# scorebug: a new season

The networks change their score bugs almost every year. These steps bring ours up to date.
The pictures in [images/scorebug](../images/scorebug/README.md) show what each step should end up
with.

## 1. Collect the real ones

1. List which network showed which game, and pick the fewest games that show every team on
   every network.
2. Take the pictures from the highlights on the NFL's YouTube channel, and from NFL Brasil
   for the world feed. Use 1080p, never a small or enlarged picture. Take a game from
   week 2 on where there is one: in week 1 no team has a record to show yet.
3. For each network, also find one example of each, and nothing more:
   - the left team with the ball
   - the right team with the ball
   - one used timeout
   - the red play clock, if the network has one
   - a goal to go
   - overtime
   - no down and distance: a kickoff, an extra point and a two-point play
   - the play clock from the snap to the end of a play: whether it goes to 40 or away
   - a flag on each team: FLAG coming in, the name of the penalty with and without a
     player, and all of it going away
   - a field goal of each team: the tab with the distance coming and going, and the wind,
     which comes mostly between plays and in a few games only
   - a touchdown of each team: the bar going away, the graphic, and the bar coming back
4. Put one of each network together in `nfl-score-styles.jpg`.
5. For each network, find one example of each kind of player stat it shows, and put them in
   `<season>/<network>/player-stats.jpg`: the stats of the game on top, season and drive
   stats below. A full game shows far more of them than its highlights.

## 2. Copy the score bugs

1. Take out the logos and texts, and make the teams' areas plain gray, so they can take any
   team's color. A network can change its background during the season, as CBS did in
   week 12 of 2026, so compare the weeks and take the last ones.
2. Keep the network's own timeouts, arrows and red play clock.
3. Measure the rest on the real ones: whites and fonts. One rule counts for all teams of a
   network, never one for a single team. Only the modern logos are placed one by one: lay
   ours over the real one by its edges, and put its size and its place on both sides into
   `src/athc/scorebug/logos.py`. A team that was not seen keeps the place usual there.
4. Measure the teams' records: their place, size, font and color, what lies behind them,
   how a long one such as 10-3-1 looks, and whether the logos, names or timeouts change
   with them. Take pictures from week 2 on.
5. Measure overtime as well: how high the letters OT are and where they stand, against the
   network's own quarter text, and whether its timeout marks change.
6. Copy what the network shows where the down is while there is none: its own name as a
   picture, no box at all, or its words for a two-point play. Prime's banner keeps its
   blue, and gets the name of its show; the PNFL version gets our own words.
7. Copy what the network shows above its bar on a two-point play, what it shows where the
   play clock is while there is none, and whether the play clock stays during a play.
8. Measure the rows where the bar's straight upper and lower edges are. They lie on the edge
   of the game's picture when the score bug is above or under it, so nothing may show through
   along them. A bar without a ground of its own, such as FOX's, needs one: a plain color or
   a picture of a field. `uv run python tools/scorebug/fox_ground.py` makes them: the
   picture from a shot of an empty field, `tools/scorebug/inputs/fox-ground-shot.png`,
   trimmed to the bar's shape whatever its own, and the plain colors of its list `PLAIN`.
   For another field, put its shot there and run the tool again; for another color, add it
   to that list. All are in `src/athc/scorebug/images/bars` as `fox_ground*.png`, and the
   `ground` line of FOX's bar in `src/athc/scorebug/bars.py` names the one in use.
   Above the picture a bar must not reach down to the results of a play, as NBC's would.
9. Measure a flag as a new down: how FLAG comes in and goes, how the penalty and the player
   come, and how the guilty team looks. Each network's numbers are in a file of its own in
   `src/athc/scorebug/penalty/`.
10. Measure a touchdown in the same way. Each network's numbers are in a file of its own in
    `src/athc/scorebug/touchdown/`. Leave out pictures of players and mascots.
    The tab before a field goal and the wind are in `src/athc/scorebug/kick/`.
11. Use a free font that looks the most like the network's. It comes with the program.
12. Make the PNFL version's marks again if the network changed its own:
    - Prime's mark FNL is a picture, `bars/prime_league_mark.png`, laid on Prime's bar.
      It is made from Prime's own TNF: its F at the front, its N, and its F's stem with
      the F's top arm as foot for the L. Move the letters by whole pixels only, so they
      keep Prime's edges and slant, and give the L one shading all through, so that its
      foot and its stem are one piece.
    - The world feed's shield is `nfl_logo.png`, at its full size of 697 by 959 and made
      smaller when it is drawn. It is drawn from the NFL's own picture of its shield,
      `https://static.www.nfl.com/image/upload/v1554321393/league/nvfr7ogywskqrfaiu38m.svg`,
      with only its white: where that is blue or red, the bar shows through, as on the
      feed. Lay it over the shield in the real pictures before using it.
    - The PNFL's own logo is `pnfl_logo.png`. It is a picture of `pnfl_logo_established.svg`,
      which is beside it, cut to the logo's own edges. Make the picture again if the SVG
      changes.

## 3. Update the teams

1. Replace the modern logos of teams that have a new one. The helmets and the 1998 logos
   stay as they are. The NFL has each team's at
   `https://static.www.nfl.com/league/api/clubs/logos/<CODE>.svg`, such as `LA` for the
   Rams.
2. Measure the networks' colors again for the modern logos, and change the others only if a
   team changed its own: see [Team colors](scorebug-team-colors.md). A network can change a
   team's color from game to game, CBS above all, so look at more than one game.

## 4. Compare and adjust

1. Make one document for each network, `<season>/<network>/real-vs-ours.jpg`, with the real score bug on
   top and ours right below, at the same size. It has every team that network showed, and
   the examples from step 1.
2. Adjust ours until they match.
3. Only then choose how big each one is on the screen. That is its 100%, and it only gets
   smaller from there.

## 5. Redraw the pictures

`uv run python tools/scorebug/redraw.py` draws every picture that shows our colors, and puts
it into `docs/images/scorebug`. With a tool's name, as in the table, it draws that tool's
alone. A picture that shows the same comes out as the same file, so git lists only the ones
that changed. What each tool is: [tools/scorebug/README.md](../../tools/scorebug/README.md).

- **What the tools read:** the pictures in `tools/scorebug/inputs`. Only `uniforms_1998.py`
  needs more: the internet.
- **The season:** the tools draw 2026. For a new season, first change the games and their
  records in `network_documents.py`, its throwbacks as well, and the season there and in
  `to_jpg.py`. The new season gets a folder of its own beside the old one.
  The games in `modern_logos.py` change as well: for each network, team and side it names
  the picture that shows the logo best.
- **Where they go:** `to_jpg.py` says it: what is about one network into
  `<season>/<network>`, the colors into `colors`, and the rest beside them.

| Picture | What it shows | Drawn by |
| --- | --- | --- |
| `<season>/<network>/real-vs-ours.jpg` | The real one and ours, for every team on that network | `uv run python tools/scorebug/redraw.py network_documents` |
| `<season>/<network>/player-stats.jpg` | The real player stats of that network, one example of each kind | No tool yet: put together from 1080p frames of the games, each cut to its graphic |
| `nfl-score-styles.jpg` | The real ones, one game for each network | `uv run python tools/scorebug/nfl_score_styles.py <folder>`, which writes `nfl-score-styles.png`: save that as a JPG with `tools/scorebug/to_jpg.py` |
| `nfl-vs-ours.jpg` | The real one and ours for each network: a play with a down, a kickoff and a two-point play | `uv run python tools/scorebug/redraw.py network_documents` |
| `<season>/<network>/every-team.jpg` | Every team with its helmet, 1998 logo and modern logo, and on CBS with its second color | `uv run python tools/scorebug/redraw.py score_teams` |
| `<season>/<network>/modern-logos.jpg` | Every modern logo on the left and on the right, the network's own beside ours | `uv run python tools/scorebug/redraw.py modern_logos` |
| `colors/team-colors.png` | Each team's primary and alternate color in the four places the colors come from, and the pairs for the helmets and the 1998 logos, as the code works them out | `uv run python tools/scorebug/redraw.py team_colors` |
| `colors/network-colors.png` | Each team's color with the modern logos on each network, its second one on CBS, and every other color that a network has for it: the foot of NBC's bar, what is behind Prime's logos, ESPN's box for the down, and the texts | `uv run python tools/scorebug/redraw.py network_colors` |
| `colors/cbs-every-game.png` | Each team's color in every game on CBS, beside the two that ours has | `uv run python tools/scorebug/redraw.py network_colors` |
| `colors/uniforms-1998.png` | The 1998 uniforms, white and dark, front and back, from the Gridiron Uniform Database: our classic colors are those of the dark jerseys | `uv run python tools/scorebug/uniforms_1998.py docs/images/scorebug/colors/uniforms-1998.png` |
| `flags.jpg` | Ours with a flag, a penalty and its player, on each network | `uv run python tools/scorebug/redraw.py flags` |
| `score-styles.png` | Every look in the game, for [the design](scorebug.md) | `uv run python tools/scorebug/redraw.py score_styles` |

The three that `redraw.py` leaves out have only real pictures in them, and none of our
colors.

## 6. Finish

1. Update [the design](scorebug.md), [the user's document](../usage/scorebug.txt) and the
   tests, and run the scorebug's: `uv run pytest --no-cov tests/unit/scorebug`.
2. Watch a game with every style before you call it done.
