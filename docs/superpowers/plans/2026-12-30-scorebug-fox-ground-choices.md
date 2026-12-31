# Other Grounds for FOX's Bar Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Four plain green ground pictures are kept beside FOX's field picture, so that a
change of ground is one file name.

**Architecture:** The small tool that makes the field picture also makes four plain green
pictures at the size of FOX's plate. Nothing in `src` changes but those four new files;
the ground in use stays `bars/fox_ground.png`.

**Tech Stack:** Python 3.13, Pillow. No new dependency.

**Spec:** `docs/superpowers/specs/2026-12-30-scorebug-fox-ground-choices-design.md`. Read
it first.

## Global Constraints

- Work in `<worktree docs-pictures>`,
  on the branch `worktree-docs-pictures`. Never merge, never touch `main`.
- No code in `src` and no test changes. `ground="bars/fox_ground.png"` stays as it is.
- No new test: the programs in `tools` get none, and no test checks a shade or a color.
- The four greens, exactly: a (83, 91, 50), e (96, 102, 64), k (84, 108, 41),
  strip (101, 118, 74).
- Every text file, `.py` and `.md` included, is UTF-8 with CRLF line endings and a final
  newline, without a BOM. Check each file before you leave it.
- Commit messages are one short line of about 60 characters, no body, no trailer, and name
  no AI tool.
- Never run all tests, and run no test here: no code that a test covers changes. Ruff, the
  formatter and pyright run once, in Task 3. Run nothing as a baseline.
- Do not edit `AGENTS.md`. Play no sound.

## Review Focus

- **The field picture in use:** running the tool again leaves `fox_ground.png` byte for
  byte as it is.
- **Each plain picture:** exactly as large as `fox.png`, 871 by 183, and one color only.
- **The switch:** a FOX bar whose `ground` names one of the four lies on that green.
- **The installed program:** the four files are among the pictures it takes along.
- **Line endings:** the tool stays CRLF.

Task 1, Step 3 checks the first three by hand, once; they get no test. The fourth holds
by `pyproject.toml`, which takes along `images/**/*.png`.

## Files

| File | What it is |
| --- | --- |
| `tools/scorebug/fox_ground.py` | Makes the field picture, and now the four plain ones |
| `src/athc/scorebug/images/bars/fox_ground_a.png`, `_e.png`, `_k.png`, `_strip.png` | The four plain greens |
| `docs/design/scorebug.md`, `docs/design/scorebug-new-season.md`, `TODO.md` | The documents |

---

### Task 1: The four plain pictures

**Files:**
- Modify: `tools/scorebug/fox_ground.py`
- Create: `src/athc/scorebug/images/bars/fox_ground_a.png`, `fox_ground_e.png`,
  `fox_ground_k.png`, `fox_ground_strip.png`

- [ ] **Step 1: Extend `tools/scorebug/fox_ground.py`**

After it has saved the field picture, it saves one RGB picture of a single color, as large
as the plate, for each entry of a table of names and greens, as
`fox_ground_<name>.png` in the same folder:

```python
# Plain greens that are kept beside the field picture, to change the ground with one name.
PLAIN = {
    "a": (83, 91, 50),
    "e": (96, 102, 64),
    "k": (84, 108, 41),
    "strip": (101, 118, 74),
}
```

Its docstring says so too.

- [ ] **Step 2: Run it**

Run: `uv run python tools/scorebug/fox_ground.py`, then `git status --short`
Expected: the tool and the four new pictures are listed, and `fox_ground.png` is not.

- [ ] **Step 3: Check the pictures and the switch by hand**

Run once, and do not keep it as a test:

```powershell
uv run python -c "import dataclasses, numpy as np; from athc.scorebug.bars import BARS, _open, bar_rows, lay_on_ground; plate = _open('bars/fox.png').size; [print(n, _open(f'bars/fox_ground_{n}.png').size == plate, _open(f'bars/fox_ground_{n}.png').convert('RGB').getcolors(), lay_on_ground(dataclasses.replace(BARS['fox'], ground=f'bars/fox_ground_{n}.png'), np.zeros((bar_rows(BARS['fox'], 871), 871, 4), np.uint8))[0, 0]) for n in ('a', 'e', 'k', 'strip')]"
```

Expected, for each of the four: `True`, one color with the count 159393, which is the
green of the Global Constraints, and that same green with 255 after it.

- [ ] **Step 4: Commit**

```powershell
git add tools/scorebug/fox_ground.py src/athc/scorebug/images/bars
git commit -m "scorebug: four plain greens kept beside FOX's field"
```

---

### Task 2: The documents

**Files:**
- Modify: `docs/design/scorebug.md`, `docs/design/scorebug-new-season.md`, `TODO.md`

- [ ] **Step 1: Update the documents**

- `docs/design/scorebug.md`: after "No other style has one.", one sentence: four plain
  greens are kept beside that picture, unused, and the bar's `ground` names the one in use.
- `docs/design/scorebug-new-season.md`, step 2, item 7: the tool makes the field picture and the four plain
  greens; a table of the five files, as in the spec; and that the line
  `ground="bars/fox_ground.png"` of FOX's bar in `src/athc/scorebug/bars.py` picks one.
- `TODO.md`: one ticked line at the top, that four plain greens are kept beside FOX's
  field picture, to change its ground with one name.
- `README.md`: read it end to end; change it only if it names what changed here.

- [ ] **Step 2: Check the line endings and commit**

Every file touched has CRLF, no bare LF, and a final newline.

```powershell
git add docs TODO.md README.md
git commit -m "Docs: the grounds kept for FOX's bar, and how to switch"
```

---

### Task 3: Review and check

- [ ] **Step 1: Have the change reviewed**

One fresh reviewer, on Opus at high effort, reads what this plan changed against the spec.
The reviewer runs no test, lint or type check. Fix every finding you agree with, major and
minor.

- [ ] **Step 2: Run the checks, each once, after the last edit**

```powershell
uv run ruff check .
```
```powershell
uv run ruff format .
```
```powershell
uv run pyright
```

Expected: all pass. If one fails, fix the cause and run only that one again.

- [ ] **Step 3: Commit and report**

Commit what the review and the checks changed. Say what was built, the output of Task 1's
check and of each check here, and what the reviewer found. Do not merge.
