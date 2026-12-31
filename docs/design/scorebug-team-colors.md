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
