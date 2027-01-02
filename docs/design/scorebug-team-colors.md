# scorebug: team colors

Every team color is typed in at one place, `src/athc/scorebug/teams.py`. Four lists there
have a primary and an alternate color for each team, one list for each place the colors
come from. The networks' own colors, for the modern logos, have lists of their own.

| List | Where it comes from |
| --- | --- |
| `PNFL_COLORS` | our league's file |
| `FBPRO_COLORS` | the NFL league file that came with the game |
| `NFL_CLASSIC_COLORS` | the 1998 uniforms |
| `NFL_MODERN_COLORS` | the teams' official colors today |

The scorebug works out its three pairs from them:

- **Helmets:** the league's pair. A team outside the league has the game's.
- **1998 logos:** the NFL Classic pair.
- **Modern logos:** each network's own color, from [its list](#the-networks-colors). The NFL
  Modern pair is only for a team that a network has none for, and for CBS's backups.
- A team that is missing from a list takes the next one that has it.

There are two sheets:

- **Helmets and 1998 logos:** [team-colors.png](../images/scorebug/colors/team-colors.png), with the
  four lists at the left. It is drawn from the lists.
- **Modern logos:** [network-colors.png](../images/scorebug/colors/network-colors.png), with each
  network's own colors: see [The networks' colors](#the-networks-colors).

## When a color changes

1. Change it in the list it comes from.
2. Redraw the pictures: `uv run python tools/scorebug/redraw.py`
3. Run the tests:
   `uv run pytest --no-cov tests/unit/scorebug/test_teams.py tests/unit/scorebug/test_colors.py tests/unit/scorebug/test_bars.py`
4. Look at the sheet and at one network's `every-team.jpg`.

## A new league file

`uv run python tools/scorebug/league_colors.py "<file.lge>"` lists each team's uniform
colors, and the pair to type into `PNFL_COLORS`:

- **Primary:** the dark jersey.
- **Alternate:** the dark jersey's stripe. Where that is white or the jersey's own color,
  the next part down the uniform that is neither: pants, pants stripe, sock, then helmet.

## The networks' colors

[network-colors.png](../images/scorebug/colors/network-colors.png) has each team's color on each
network's bar with the modern logos: the network's own, from its real score bug of 2026.
Every list below is on it.

| List | What it has |
| --- | --- |
| `NETWORK_COLORS` | Each network's color for each team |
| `CBS_ALTERNATES` | CBS's second color for a team, for when the two teams are too alike |
| `CBS_DARK_AT_HOME` | The teams that have that second color at home: the Bengals and the Browns |
| `NBC_WHITES` | The four teams that NBC has in white, with the color of their texts |
| `NBC_GLOWS` | What a team's color turns into at the foot of NBC's bar, if not a brighter one |
| `PRIME_PANELS` | What Prime has behind a team's logo, if not the team's color |
| `PRIME_INKS` | What Prime writes a team's down and record in, if not the color itself, darkened |
| `ESPN_BOXES` | ESPN's box for the down, if not in the team's color |

What the scorebug does with them is in [its design](scorebug.md).

- **Throwbacks:** games in which a team wore one are left out.
- **Guess:** no normal game of the team was seen there. Its color is worked out from the official one
  and the other networks, by how this network differs from them for teams of a similar color.
- **CBS has an alternate as well,** as it often changes a team's color from game to game. Its
  color is the one it used most in its 90 games of weeks 1 to 16, and the alternate the next
  one. Of two used as often, the one more like the team's official color comes first. A team
  that had only one color has its official second color as a backup.
- **Dark at home on CBS:** the Bengals were black in all three of their home games, and the
  Browns brown in both of theirs. Away they were orange in ten of twelve. The Raiders and
  the Texans were mostly dark at home too, but that is their usual color already. Of the
  other teams whose second color is the darker one, none had it in all of its home games,
  and the Bears had no home game on CBS.
- **White on CBS** is one light gray for every team, with the down and distance in black.
  The same goes for a gold or silver backup.
- **White on NBC:** the Bengals, Cowboys, Patriots and Rams were white in every game seen.
  Their texts are in a dark color of their own, and the white ends in a dark one beside the
  score.
- **NBC's other teams** have two tones: the sheet has the one at the top of the bar.
- **Every CBS game** is in [cbs-every-game.png](../images/scorebug/colors/cbs-every-game.png), team by
  team, beside the two colors that ours has.
- **More than one elsewhere:** the other networks rarely change one. The sheet has the color
  that is most like the team's official one.
- **How they are measured:** on the cut-outs of real score bugs in `tools/scorebug/inputs`,
  as the color to type in for our bar to look like the real one. The world feed's is the
  color in the middle of its upper half. CBS's games are counted on YouTube's small preview
  pictures, and a color seen only there is corrected, as those are duller.

To add a game: put its cut-out into `tools/scorebug/inputs/nets/real`, name it in `MORE` in
`tools/scorebug/network_colors.py`, and in `THROWBACKS` in `network_documents.py` if a
team wore one. Then run
`uv run python tools/scorebug/redraw.py network_colors`. A game on CBS also goes into
`CBS_GAMES`, with both colors as a preview picture has them. The tool names every color that
the code has otherwise than measured: type in the new one, or leave it if it was meant so.
Some are: on NBC the Jaguars' and the Packers', and on the world feed the Broncos' and the
Raiders', which came closer to the real bar that way.

One color for each team is not enough to tell whether a bar is right. So lay ours next to the
real one, for several teams of each network, and compare it place by place and text by text.
