# injuries

Show one team's injured players, each one's status now and after the next weekly healing.

Usage, the columns, the status labels and exit codes: [usage/injuries.txt](../usage/injuries.txt).

## How it works

- The command finds the team as every team command does: `--team NAME`, else `team` in `league.toml`. It checks `team`, then `path`, then reads `<league>.lge` with `fbpro98_lge`, resolves the team, reads `<league>.pyr` with `fbpro98_pyr`, and reads `injury.dat` from the same folder with `fbpro98_injury`, since the game keeps its leagues beside its own files.
- `table.py` turns the team's roster into rows: every player with injury points above 0, in any slot.
- `rules.py` works out each status from the points and the player's actual EN.
- The command prints the table, or `No injured players.` when nobody is hurt.

## Rules

From Sierra's source ([sierra-source.md](../research/sierra-source.md#4-injuries) section 4) and the manual's Injury Status table (page 135):

- Letter by points: 1-150 `P`, 151-300 `Q`, 301-450 `D`, 451 and up `O`; 0 is `OK`.
- 9999 points is a career-ending injury, `CEI`, with no weeks; points never go higher. It never heals.
- Weeks out = 1 + points ÷ (EN × 3 ÷ 2), each division dropping the fraction; EN 0 counts as a divisor of 1.
- Weekly healing by EN: up to 30 heals 30, 31-50 heals 60, 51-70 heals 90, 71-90 heals 120, 91 and up heals 150. Injured Reserve heals 15 more. Points never drop below 0.

From the game's screen: more than 20 weeks out shows as 20 (Denver's Greg Newsome, 2048 week 14: 9360 points, 73 weeks by the formula, shown as `O-20`).

athc's own guard: more than 9999 points, past the game's cap, counts as career-ending.

## The table

- Columns: `Name  Pos  Slot  Score  Injury  Current  After`, two spaces apart, a dash line under the headings, no trailing spaces.
- Name: first and last, trimmed. The column is as wide as the longest name in the whole `.pyr`, so it does not change from team to team.
- Pos: the position, plus the depth number for Assigned and Open Active players, counted per position in slot order through Assigned, then Open Active (`docs/formats/lge.md`, slot status). Healthy players count.
- Slot: `A`, `O`, `I`, `IF`, as the game's roster screen shows them.
- Injury: the name `injury.dat` gives for the player's injury number; `Unknown` past the list or for an empty name. The column fits the longest name in the file.
- Rows go in the league's position order (QB, HB, FB, WR, TE, C, G, T, DT, DE, LB, CB, S, K, P), then Assigned and Open Active by depth, then Open Inactive, then Injured Reserve, each in slot order. No title line.

### Layout

```
src/athc/injuries/        # tool logic (no Click)
├── __init__.py           # public API
├── rules.py              # status(), healed()
└── table.py              # Row, injured_rows(), name_width(), render()

src/athc/cli/injuries.py  # Click leaf command
```

### Boundaries

- Reads the `.lge`, the `.pyr` and `injury.dat`; never writes a file.
- No settings of its own; the position order lives in the code.
- The tool package never prints and never touches Click; the command does both.

### Exit codes

| Exit | Meaning |
|---|---|
| `0` | **Done**: the table printed, or `No injured players.` |
| `2` | **Error**: a `FAIL` line: no league, `team` or `path` not set, a team name that names no team, a missing or broken `.lge`, `.pyr` or `injury.dat`, or a roster player not in the `.pyr`; or a bad option (Click). |

The shared scheme: [architecture.md](architecture.md#console-run-log-and-errors).

### Tests

- `tests/unit/injuries/`: every status and healing limit and one past it; the rows, depth, order, slots and table lines on rosters built in code.
- `tests/integration/test_injuries.py`: the command end to end on the PNFL's 2048 week 14 files, three teams against goldens checked by hand against the league files, the game's screen and the week 15 files; the six statuses read off the game's screen; each error's `FAIL` line.
