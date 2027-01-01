# The scorebug's picture tools

Little programs that draw the pictures of the scorebug's documents, in
[docs/images/scorebug](../../docs/images/scorebug/README.md). They are not part of athc: they are
not installed, not tested, and left out of ruff. Each draws ours with the scorebug's own
code, so a picture never shows a color or a bar that the scorebug does not have.

Run them from the repository's root. [redraw.py](redraw.py) is the one to run after a change
to a bar or a color: it runs the seven below it, several at once, saves their pictures the way the
committed ones were saved, and says how each differs from the committed one. A picture
that shows the same comes out as the same file.

```powershell
uv run python tools/scorebug/redraw.py
uv run python tools/scorebug/redraw.py score_teams
```

| Tool | What it draws | How to run it | What it needs |
| :--- | :--- | :--- | :--- |
| [redraw.py](redraw.py) | Every picture of the next seven, as the files in `docs/images/scorebug` | `uv run python tools/scorebug/redraw.py [TOOL...]` | What those seven need |
| [team_colors.py](team_colors.py) | `colors/team-colors.png`: every team's colors for the helmets and the 1998 logos, as the code has them | By `redraw.py` | Nothing |
| [network_colors.py](network_colors.py) | `colors/network-colors.png`: every color for the modern logos on each network's bar, as the code has them, checked against its real score bug of 2026; and `colors/cbs-every-game.png`: what CBS had in each game | By `redraw.py` | `inputs/nets`, `inputs/overtime`, `inputs/nodown` |
| [score_teams.py](score_teams.py) | `2026/<network>/every-team.jpg`: every team on one network's bar, with each kind of team picture | By `redraw.py` | `inputs/field.png` |
| [network_documents.py](network_documents.py) | `2026/<network>/real-vs-ours.jpg`: every real score bug of 2026 with ours below it; and `nfl-vs-ours.jpg` | By `redraw.py` | [plaintext.py](plaintext.py), and `inputs/nets`, `inputs/overtime`, `inputs/nodown`, `inputs/nbc` |
| [modern_logos.py](modern_logos.py) | `2026/<network>/modern-logos.jpg`: every modern logo on the left and on the right, the network's own beside ours | By `redraw.py` | `inputs/nets`, `inputs/overtime`, `inputs/nodown`, `inputs/extras` |
| [flags.py](flags.py) | `flags.jpg`: every network's flag, penalty and player, as ours shows them | By `redraw.py` | Nothing |
| [score_styles.py](score_styles.py) | `score-styles.png`: every style on a real game, and the three kinds of team pictures | By `redraw.py` | [plaintext.py](plaintext.py), and `inputs/score-styles`: a frame of a real game for each style |
| [plaintext.py](plaintext.py) | Nothing by itself: the plain text style, for `score_styles.py` and `network_documents.py` | | |
| [to_jpg.py](to_jpg.py) | Nothing new: saves the PNGs of the tools where each belongs, most as JPGs, and compares each with the committed one | By `redraw.py`, or as its first lines say | The PNGs of the other tools |
| [nfl_score_styles.py](nfl_score_styles.py) | `nfl-score-styles.png`, kept as a JPG: the real score bug of each network | `uv run python tools/scorebug/nfl_score_styles.py OUT`, then `to_jpg.py` | `inputs/nfl-score-styles` |
| [uniforms_1998.py](uniforms_1998.py) | `colors/uniforms-1998.png`: the uniform drawings of 1998 | `uv run python tools/scorebug/uniforms_1998.py OUT.png` | The internet: gridiron-uniforms.com |
| [fox_ground.py](fox_ground.py) | The grounds under FOX's bar, `fox_ground*.png` among the scorebug's own pictures | `uv run python tools/scorebug/fox_ground.py [left]` | `inputs/fox-ground-shot.png` |
| [league_colors.py](league_colors.py) | Nothing: it lists the colors in a league file | `uv run python tools/scorebug/league_colors.py "<file.lge>"` | A league file |

The pictures `2026/<network>/player-stats.jpg` have no tool: they are put together by hand
from real pictures.

Which picture to make anew for a new season, and for a new color:
[scorebug-new-season.md](../../docs/design/scorebug-new-season.md) and
[scorebug-team-colors.md](../../docs/design/scorebug-team-colors.md).
