# standings

Show a league's standings as played so far, from its current `.lge` and `.dat` files.

Usage, the views, the order, output and exit codes: [usage/standings.txt](../usage/standings.txt).

## How it works

- The command finds the league's folder from `path` in its `league.toml` and
  reads `<league>.lge` with `fbpro98_lge`, then `<league>.dat` with
  `fbpro98_stats`.
- `touchdowns.py` builds one touchdown record per team from the `.dat`'s two
  season blocks: scored from the team's own block, allowed from its
  opponents'; a team with no record in a block has 0 there.
- `fbpro98_standings` orders the teams by `--method` with the records: net
  touchdowns are the last step before the coin toss in the game's division
  and conference lists and in every NFL list; the scheduler's lists and the
  game's league list (`--view league`) have none. The command passes one
  fixed coin-toss seed, so the same files always show the same order.
- A `.dat` that does not fit the `.lge` (a record for a team the file does
  not have) is a `StandingsError` from the library; the command raises it
  again as a `FileFormatError` naming the `.dat`, so the user sees a `FAIL`
  line, never a traceback.
- `records.py` builds each team's row from the regular-season games only:
  overall, home, away, division and conference records, points for and
  against, and the streak. Playoff games never count.
- `views.py` lays the rows out as plain text: each column as wide as its
  widest entry, names left-aligned, numbers right-aligned. The game view puts
  each conference in its own column, side by side.
- The command prints each line through the console.

### Layout

```
src/athc/standings/        # tool logic (no Click)
├── __init__.py            # public API
├── records.py             # Split, Row, rows_of(): each team's row values
├── touchdowns.py          # touchdown_records(): one record per team from the .dat
└── views.py               # render(): the four views as lines of text

src/athc/cli/standings.py  # Click leaf command
```

### Boundaries

- Reads the `.lge` and the `.dat` only; never writes a file.
- The game writes one or two conferences; an unnamed one shows as AFC (first)
  or NFC (second).
- The tool package never prints and never touches Click; the command does
  both.

### Exit codes

| Exit | Meaning |
|---|---|
| `0` | **Done** — the view printed. |
| `2` | **Error** — a `FAIL` line: no league, no `path` in `league.toml`, a missing or broken `.lge` or `.dat`, a `.dat` that does not fit the `.lge`; or a bad option (Click). |

The shared scheme: [architecture.md](architecture.md#console-run-log-and-errors).

### Tests

- `tests/unit/standings/` — row values and the four views on small leagues
  built in code, the rows checked against real `.lge` files' own records, and
  the touchdown records from stats built in code and from real `.dat` files.
- `tests/integration/test_standings.py` — the command end to end on a real
  PNFL `.lge` and `.dat` pair from a regular season's end, each view against
  a golden in `expected/`; a missing, broken or ill-fitting `.dat` each gives
  its `FAIL` line.
