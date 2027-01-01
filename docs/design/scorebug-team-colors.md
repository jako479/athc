# scorebug: team colors

Every team color is typed in at one place: four lists in `src/athc/scorebug/teams.py`, one
for each place the colors come from. Each has a primary and an alternate color for a
team.

| List | Where it comes from |
| --- | --- |
| `PNFL_COLORS` | our league's file |
| `FBPRO_COLORS` | the NFL league file that came with the game |
| `NFL_CLASSIC_COLORS` | the 1998 uniforms |
| `NFL_MODERN_COLORS` | the teams' official colors today |

The scorebug works out its three pairs from them:

- **Helmets:** the league's pair. A team outside the league has the game's.
- **1998 logos:** the NFL Classic pair.
- **Modern logos:** the NFL Modern pair.
- A team that is missing from a list takes the next one that has it.

The sheet [team-colors.png](../images/scorebug/team-colors.png) is drawn from the same
lists.

## When a color changes

1. Change it in the list it comes from.
2. Redraw the pictures: `uv run python tools/scorebug/redraw.py`
3. Run the tests:
   `uv run pytest --no-cov tests/unit/scorebug/test_teams.py tests/unit/scorebug/test_bars.py`
4. Look at the sheet and at one `score-teams` picture.

## A new league file

`uv run python tools/scorebug/league_colors.py "<file.lge>"` lists each team's uniform
colors, and the pair to type into `PNFL_COLORS`:

- **Primary:** the dark jersey.
- **Alternate:** the dark jersey's stripe. Where that is white or the jersey's own color,
  the next part down the uniform that is neither: pants, pants stripe, sock, then helmet.

CBS has its own list, `CBS_COLORS`, in the same file.

## The networks' colors

[network-colors.png](../images/scorebug/network-colors.png) has each team's color on each
network's real score bug of 2026. The scorebug does not use them yet.

- **Throwbacks:** games in which a team wore one are left out.
- **Guess:** no normal game of the team was seen there. Its color is worked out from the official one
  and the other networks, by how this network differs from them for teams of a similar color.
- **CBS has an alternate as well,** as it often changes a team's color from game to game. Its
  color is the one it used most in its 90 games of weeks 1 to 16, and the alternate the next
  one. Of two used as often, the one more like the team's official color comes first. A team
  that had only one color has no alternate.
- **More than one elsewhere:** the other networks rarely change one. The sheet has the color
  that is most like the team's official one.
- **How they are measured:** on the cut-outs of real score bugs in `tools/scorebug/inputs`,
  as the color to type in for our bar to look like the real one. The world feed's is the
  color in the middle of its upper half. CBS's games are counted on YouTube's small preview
  pictures, and a color seen only there is corrected, as those are duller.

To add a game: put its cut-out into `tools/scorebug/inputs/nets/real`, name it in `MORE` in
`tools/scorebug/network_colors.py`, and in `THROWBACKS` if a team wore one. Then run
`uv run python tools/scorebug/redraw.py network_colors`. A game on CBS also goes into
`CBS_GAMES`, with both colors as a preview picture has them.
