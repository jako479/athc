# Game text in the Windows ANSI code page

Date: 2026-10-26

## Why

FbPro98 stores every name it keeps in a file (team, player, play, file name)
as one byte per character in the Windows ANSI code page, and a play named É
works in the game. athc reads and writes those fields as ASCII, so a file
holding É is rejected as invalid on read, and a play whose path holds É
cannot be written into a game plan.

## Goals

- Every text field in a game file is read and written with Python's `mbcs`
  codec (the machine's Windows ANSI code page), strict both ways.
- A play whose folder or file name cannot be stored in the code page is
  left out of the play pool with a `WARN` line, like an unreadable play.
- The format specs and design docs say Windows ANSI code page instead of
  ASCII.

## Non-goals

- athc's own files stay Unicode: TOML config, Excel workbooks, reports, the
  profile diff output.
- Running anywhere but Windows. `mbcs` exists only there; elsewhere reading
  or writing game text fails with Python's own unknown-encoding error. The
  README says athc is Windows only.
- Block IDs and chunk tags (`G95`, `J95`, `S98`, `F95`, `I95`, the `.lge`
  tags) are ASCII constants and stay as they are.
- Changing what any command prints, apart from the new `WARN` line and the
  validation messages that said ASCII.
- Output that survives redirecting stdout to a file when a path has a
  character the console's code page lacks: `playpool check` already fails
  that way for an invalid `.ply` with such a name, and stays as it is.

## Decisions

The user's:

- Code page: `mbcs`, strict both ways. A byte the code page lacks makes the
  file invalid on read; a character the code page lacks makes `validate()`
  raise on write.
- A play in the pool whose folder or file name cannot be stored: `WARN` and
  leave it out.
- Windows only; no stand-in code page elsewhere.
- A test that needs a byte the code page lacks points the helper's codec at
  ASCII (a monkeypatch): on cp1252 every byte 0x80-0xFF decodes, so a search
  for one would always skip there and the readers' error path would go
  untested.

Mine:

- One shared helper encodes and decodes game text; every library and
  pdbtoexcel go through it, so the codec name lives in one place.
- Each reader decodes the same bytes it decodes today (up to the NUL where
  it already stops, all eight of a stock play name); only the codec changes,
  so the rule that a stock play name has no NUL inside stays.
- Validation messages: `Must be ASCII` becomes
  `Must be in the Windows ANSI code page`; a length check counts encoded
  bytes and says `bytes` where it said `characters`.
- The play pool folder itself (`play_path`) is checked once, by the same
  check that already rejects a `play_path` that is not a folder: a folder
  name the code page cannot store is a config error naming the folder, not
  one `WARN` per play. `playpool check` makes the same check, in the same
  words, on a folder it is given.

## Design

### The helper

One module holds the codec name and two functions: bytes to text and text
to bytes, both strict. A decode failure raises `ValueError`; each reader
turns it into its own invalid-file error naming the field, as it does for
any other bad field. An encode failure is a `ValueError` from `validate()`;
the writers encode only after `validate()` has passed, so their encode
cannot fail.

### Readers

| Library    | Fields                                       |
| ---------- | -------------------------------------------- |
| gameplan   | custom play `filename`, stock `play_name`    |
| lge        | team name and nickname, conference, division |
| lg2        | profile and game plan file names             |
| pyr        | player first and last names, header name     |
| pdbtoexcel | `.pdb` team and play names                   |

`play`, `profile` and `stats` decode block IDs only and do not change.

Every `.decode("ASCII", errors="replace")` on a text field becomes the
helper, strict. The stock files in `tests/integration/data` must still read.

### Writers and validate()

- gameplan: the ASCII check becomes an encodable check (no NUL inside); the
  stock play name must fit 8 encoded bytes; the writer encodes with the
  helper.
- pyr: the name length check counts encoded bytes.
- pdbtoexcel: the renamed play name it keeps in memory is encoded with the
  helper.

### Play pool

For each play, the text the game plan writer stores (the pool folder's name,
a backslash, the play's path inside the pool) must encode. When it does
not, the pool reader warns `<path>: Name has a character the game cannot
store. Skipped.` and leaves the play out, on the same path as an invalid
or unreadable file.

### Docs

- `docs/formats`: the Encoding line of `cities`, `lg2`, `lge`, `pdb`,
  `pln`, `prf` and `pyr`, plus `pln`'s field rows and validation rule, say
  Windows ANSI code page, one byte per character. `ply` keeps "block IDs
  ASCII".
- `docs/design/architecture.md`: the `validate()` paragraph's example of a
  play pool path outside ASCII reaching `build_custom_play` is replaced:
  the pool now skips such a play.
- `docs/design/fbpro98_gameplan.md` and any other design doc that says
  ASCII for a text field.
- README: a line that athc runs on Windows only.
- CHANGELOG, STATUS, WORKLOG.

### Tests

- Each text field round-trips É.
- A byte the code page lacks is rejected on read; a character it lacks is
  rejected by `validate()`.
- The pool skips a play whose name cannot be stored, with the `WARN` line.
- Limits: the stock play name at 8 and 9 encoded bytes; the `.pyr` name at
  its limit and one past.
- Tests build their bytes through `mbcs` too, so they hold on any Windows
  code page. A test that needs a byte the code page lacks points the
  helper's codec at ASCII and feeds 0xE9; a test that needs a character it
  lacks uses one no ANSI code page has (an emoji).
- Tests that assert `Must be ASCII` are updated to the new message.

## Left to the builder

- The helper's module name and location, and the two function names.
- Exact wording of each reader's invalid-file message for a bad byte,
  parallel to that reader's existing messages.
- Which existing tests to extend and which to add.
