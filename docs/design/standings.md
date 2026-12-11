# standings

Show a league's standings as played so far, from its current `.lge` and `.dat` files.

Usage, the views, the order, output and exit codes: [usage/standings.txt](../usage/standings.txt).

## How it works

- The command finds the league's folder from `path` in its `league.toml` and
  reads `<league>.lge` with `fbpro98_lge`, then `<league>.dat` with
  `fbpro98_stats`.
- `fbpro98_standings` counts one touchdown record per team from the `.dat`
  and orders the teams: the game's division standings and the league's
  rankings. The command passes one fixed coin-toss seed,
  so the same files always show the same order.
- A `.dat` that does not fit the `.lge` (a record for a team the file does
  not have) is a `StandingsError` from the library; the command raises it
  again as a `FileFormatError` naming the `.dat`, so the user sees a `FAIL`
  line, never a traceback.
- `records.py` builds each team's row from the regular-season games only:
  overall, home, away, division and conference records, points for and
  against, and the streak. Playoff games never count.
- `views.py` lays the rows out as plain text: each column as wide as its
  widest entry, names left-aligned, numbers right-aligned. The standings view
  puts each conference in its own column, side by side. The rankings view
  shows a place not known yet by its number only.
- The command prints each line through the console.

### Layout

```
src/athc/standings/        # tool logic (no Click)
├── __init__.py            # public API
├── records.py             # Split, Row, rows_of(): each team's row values
└── views.py               # render(): the three views as lines of text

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

- `tests/unit/standings/` — row values and the three views on small leagues
  built in code, and the rows checked against real `.lge` files' own records.
- `tests/integration/test_standings.py` — the command end to end on a real
  PNFL `.lge` and `.dat` pair from a regular season's end, each view against
  a golden in `expected/`; a pair from before week 1 for rankings with no
  place known, and one from after the final with every place known; a
  missing, broken or ill-fitting `.dat` each gives its
  `FAIL` line.
