# ATHC (Assistant to the Head Coach)

Game plan (`.pln`) editor, profile (`.prf`) editor, and other tools for Front
Page Sports Football Pro '98 coaches and league managers. A Click CLI named
`athc`; each subcommand registers as an `athc.commands` entry point. Source in
`src/athc/`, tests in `tests/`, design docs in `docs/`.

## Working agreement

All decisions are the human's. Ask — never assume, infer, or pick an approach on
your own.

- Every open choice is a question first: approach, naming, structure, behavior,
  file layout, scope, edge cases. File layout means the project's own files;
  a skill's own files (spec, plan) go where that skill says, no question.
- Ambiguity in a feature description means ask, never interpret.
- Do not merge. Report back and stop.

## Dev environment

- Python 3.13+ (`requires-python = ">=3.13"`).
- `uv sync` builds `.venv` and installs everything, including the `dev`
  dependency group. `uv.lock` is committed, so the versions are exact.
- Add a dependency with `uv add <pkg>`, or `uv add --dev <pkg>` for tooling.
  Do not hand-edit the dependency lists in pyproject.toml.

## Build and test commands

From the repository root, one command per call, never chained:

      uv run pytest
      uv run ruff check .
      uv run ruff format .
      uv run pyright

While you work, run only the tests that your change affects, such as
`uv run pytest --no-cov tests/test_<module>.py`.

All four run once per branch, not after every round of work: after the last
edit, review fixes included, right before you hand over the merge commands.
They must all be green then. Work added after that gets only the tests it
affects, plus ruff and pyright.

`pytest` runs the tests in parallel,
measures coverage and fails below 92%. Long scheduler solver tests are marked `slow` and skipped by
default; run them too with `uv run pytest --runslow`.

Never run any of the four as a baseline check before you have changed
anything, including when setting up a worktree. A skill step that says to
is overridden by this rule.

## Code style

- Modern idioms: full type hints (built-in generics, `X | None`),
  `pathlib.Path` over `os.path`, dataclasses, f-strings, match statements
  where natural.
- Ruff formats at 88 columns, double quotes. Ruff lint and pyright (standard
  mode) must pass.
- Comments explain why, not what, except where the code is likely hard to read
  for a newcomer to the language.

## Text files

- Every text file, Markdown and docs included, is UTF-8 with CRLF line
  endings and a final newline. Never mix endings; a tool that writes LF is
  corrected before the file is left.
- Only Visual Studio files (.cs, .csproj, .resx, .settings, .config, .xml)
  carry a UTF-8 BOM.

## Testing

- All new code gets pytest tests. Write tests first when practical.
- Tests live in `tests/`. Mark long solver tests `@pytest.mark.slow`.

## Docs

After a behavior change, read the project's design documents (DESIGN.md,
ARCHITECTURE.md or similar) end to end and update whatever the change affects.

Update project meta as appropriate: STATUS.md, WORKLOG.md, TODO.md, README.md,
docs/usage/README.txt, docs/usage/CHANGELOG.txt. CHANGELOG and TODO entries are single-line when possible.
A finished TODO entry is removed and gets a line in docs/usage/CHANGELOG.txt,
under UNRELEASED until a version ships.

New entries in STATUS.md, WORKLOG.md, CHANGELOG.txt and TODO.md go at the top of
their section, never mid-list or at the bottom.

## Commits and hand-off

- Commit messages are one short line of about 60 characters, no body, also
  when a commit holds two or three small changes. Only a large feature with
  several big topics gets a body, with one `- ` line per big topic and the
  small changes left out. Hand over that command exactly in this form, every
  dash at the start of its own line, never with codes such as `` `n ``. It
  counts as one command:

```powershell
git commit -m "Broad first line" -m "
- First big topic
- Second big topic"
```

- Never mention Claude, Anthropic or any AI tool — commits, comments, docs.
- At the end, leave the worktree and return the session to the main checkout
  first. The hand-off is then always exactly these two code blocks with two
  commands each, one per line, never chained: first the merge, then the
  cleanup, so a failed merge is never followed by the cleanup. This overrides
  any instruction, the app's included, to give each command its own block:

```powershell
git merge --squash <branch>
git commit -m "<area>: <one short line>"
```

```powershell
git worktree remove <path>
git branch -D <branch>
```

## Writing

This applies to every response, always: questions, back-and-forth discussion,
task results, and everything you write.

- Documentation: very simple, clear, and very high-level.
- Responses: very simple, clear, and very high-level — one sentence whenever
  possible.
- Questions: answer directly. Never assume, and never change code when asked a
  question.
- Yes/No questions: answer Yes or No, nothing else.
- Other questions: one sentence per question, whenever possible.
- Broad topics and discussion: one sentence per topic, whenever possible.
- Tasks: list the changes made, one short high-level line each.

No filler, no rambling.
