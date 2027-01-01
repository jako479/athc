# Scorebug Template Matching Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The scorebug reads the scoreboard's team names, the stadium screen and the coin toss by template matching, and Windows OCR leaves athc.

**Architecture:** One new module puts words together from the game's own letters and says how alike a picture is. `names.py` and `toss.py` use it with the teams of `teams.txt`. The pictures are cut in the game's own pixels, which `Picture` learns to give.

**Tech Stack:** Python 3.13, NumPy, OpenCV, pytest, uv, PyInstaller.

**Spec:** [docs/superpowers/specs/2026-12-31-scorebug-template-matching-design.md](../specs/2026-12-31-scorebug-template-matching-design.md)

**Already written:** `src/athc/scorebug/data/teams.txt`, the pictures in `tests/unit/scorebug/data/names/`, `docs/design/game-videos.md`.

## Global Constraints

- The words are: template matching, template, Windows OCR. Never "font reader" or "font reading".
- athc-experiments is only read, never changed.
- No expected team, city or choice in a test changes to make it pass. A test that fails for another reason than this plan names is reported with its output, not edited.
- Every text file is UTF-8 with CRLF and a final newline. Check it by counting bytes in Python.
- Dependencies change through `uv` only, never by hand.
- athc is public: nothing in it says where knowledge of the game's inner workings comes from.
- Every limit has a comment with what was measured, as the ones in `toss.py` have, and a test at the limit and one past it.
- Commits: one short line of about 60 characters starting with `scorebug:`, nothing about AI tools. Never commit to `main`, never merge, never push.
- Tests: only the files a task names, with `--no-cov`. Never `uv run pytest` alone. The checks run once, in Task 7.

## Review Focus

1. A video opened right at the coin toss, with no team known: the game still starts at 0 to 0, and who kicks stays open. Test in Task 5.
2. Two teams of one city, such as Giants @ Jets: both show as `New York`, and the coin toss does not guess who kicks. Test in Task 5.
3. `teams.txt` with an empty line, spaces at the ends, no final newline, a line of one word, or a letter that has no template: that line is left out or cleaned, and nothing raises. Tests in Tasks 1 and 3.
4. The first pictures of a scoreboard in a bad stream are only blocks: no name is read, and the right one settles as soon as it can be seen. Test in Task 3.
5. A team that is not in `teams.txt`: no crash, and `Visitor` or `Home` if nothing is alike enough. Test in Task 3.

---

### Task 1: The templates and the teams

**Files:**
- Create: `src/athc/scorebug/data/templates.npz`
- Modify: `src/athc/scorebug/teams.py`, `pyproject.toml` (package data)
- Test: `tests/unit/scorebug/test_teams.py`

**Interfaces, in `athc.scorebug.teams`:**

```python
def load_teams() -> tuple[str, ...]: ...              # cached; the lines of data/teams.txt
def split_teams() -> frozenset[tuple[str, str]]: ...  # cached; (city, nickname) as written
# How the PNFL told its two New Yorks apart until 2046: the city and the nickname to show.
LETTERED_CITIES = {"New York A": ("New York", "jets"), "New York N": ("New York", "giants")}
```

- [ ] **Step 1: `templates.npz`,** with a script in the scratchpad, from `tools/play_text/letters/fonts.pkl` of athc-experiments: a dict of font, letter, and `(picture, width)`. The fonts get new names: `small` is `box`, `medium` is `scoreboard`, `city` and `nickname` stay. For each font, `<font> <code point>` is a letter's picture as `uint8`, and `<font> widths` is a `float32` array of 128 widths by code point, NaN where there is no letter. It must load with `allow_pickle=False`.
- [ ] **Step 2: Write the failing tests:**
  - `split_teams()` has `("Chicago", "Bears")`, `("Notre Dame", "Fighting Irish")` and `("Notre Dame Fighting", "Irish")`.
  - Every city of `CITIES` with each of its nicknames is a line of `teams.txt`, whatever its capitals.
  - `teams.txt` has no line twice and is sorted.
  - Lines `["Chicago Bears ", "", "Toronto"]`: `load_teams` gives `("Chicago Bears", "Toronto")`, and `split_teams` only `("Chicago", "Bears")`.
- [ ] **Step 3: Run them.** `uv run pytest --no-cov tests/unit/scorebug/test_teams.py`. Expected: the new ones fail.
- [ ] **Step 4: Write both functions,** and add `"data/*"` to the package data of `athc.scorebug`.
- [ ] **Step 5: Run again.** Expected: pass.
- [ ] **Step 6: Commit:** `scorebug: templates and team names as data`.

### Task 2: The template matching

**Files:**
- Create: `src/athc/scorebug/video/template_matching.py`
- Test: `tests/unit/scorebug/test_template_matching.py`

**Interfaces:**

```python
class Font(StrEnum):
    BOX = "box"                # the coin toss
    SCOREBOARD = "scoreboard"
    CITY = "city"              # the stadium screen's small words
    NICKNAME = "nickname"      # and its big ones

BLURS = (0.5, 1.2, 2.0)

def has_templates(font: Font, text: str) -> bool: ...
def measure(font: Font, text: str) -> float: ...                       # width in the game's pixels
def assemble(font: Font, text: str, spacing: int = 0) -> Image: ...    # float32, 0 to 1
def lay_out(word: Image, width: int, left: int | None = None) -> tuple[Image, ...]: ...
def likeness(area: Image, templates: Sequence[Image]) -> float: ...    # the best of them, -1 to 1
```

- `assemble`: each letter starts at the rounded sum of the widths before it plus `spacing` for each; letters never darken each other; empty columns at both ends are cut off.
- `lay_out`: the word on an empty picture of this width, with 2 empty rows above and under it, starting at `left` or centered; what does not fit on the right is cut off. One picture for each of `BLURS`, a Gaussian blur. The empty room is what tells `Tampa` from `Tampa Bay`.
- `likeness`: `cv2.matchTemplate` with `TM_CCOEFF_NORMED`. First the area gets noise of one shade of gray, always the same, as an even area matches anything by chance. A template that is larger than the area gives -1.

- [ ] **Step 1: Write the failing tests:**
  - A name laid out and drawn into a gray area is at 0.95 or more with its own templates.
  - `Tampa Bay` in the area is more like `Tampa Bay` than `Tampa`, and the other way around.
  - An even area of 0, 100 and 255 stays under 0.3 with every font.
  - `has_templates` is False for `Montréal`.
  - A template one pixel larger than the area gives -1, and one as large does not.
- [ ] **Step 2: Run them.** `uv run pytest --no-cov tests/unit/scorebug/test_template_matching.py`. Expected: fail, no such module.
- [ ] **Step 3: Write the module.**
- [ ] **Step 4: Run again.** Expected: pass.
- [ ] **Step 5: Commit:** `scorebug: template matching with the game's letters`.

### Task 3: The scoreboard's names

**Files:**
- Modify: `src/athc/scorebug/picture.py`, `src/athc/scorebug/video/own_window.py`, `video/scoreboard.py`, `video/names.py`, `video/reader.py`
- Create: `tests/unit/scorebug/data/names/README.md`
- Test: `tests/unit/scorebug/test_names.py`, `test_reader.py`, `test_own_window.py`, `test_scoreboard.py`

**Interfaces:**

```python
# picture.py: LEFT, TOP and SCALE move here from own_window.py, as CLIENT_LEFT, CLIENT_TOP, CLIENT_SCALE
class Picture:
    def in_game_pixels(self) -> Picture: ...   # the same place, where one unit is one of the game's 640 x 480 pixels

# scoreboard.py
def cut_names(frame: Image, aligned: Picture) -> tuple[Image, Image]: ...   # each 112 x 24, at (2, 206) and (2, 247)

# names.py
SURE = 0.7
def read_city(name: Image) -> str: ...         # the city as teams.txt writes it; empty if nothing is alike enough
class TextReader[T]:                           # as today, but for one picture or several, and any answer
    def __init__(self, read: Callable[..., T]) -> None: ...
    def __call__(self, *images: Image) -> T: ...
```

- `in_game_pixels`: scale `s = scale / CLIENT_SCALE`, left `left + CLIENT_LEFT * s`, top `top + CLIENT_TOP * s`.
- `read_city` matches every city of `split_teams()` that has templates: laid out in 103 columns from column 3, in the area from its column 4 on.
- `NameTracker.update` no longer corrects a name: a first name settles at once, and another one after `READS_TO_BE_SURE` reads in a row. `settle` stays.
- `GameReader.display` shows `LETTERED_CITIES`' city, and its nickname where the stadium screen gave none.

- [ ] **Step 1: Write the failing tests:**
  - Every picture of `data/names/` reads as the city in its file name; `unread__...` reads as `""`.
  - The names of `final_18_21`, `final_28_14` and `overtime_1st_down` read right as they are, `in_window` at 0.5, 0.7, 1.5 and 2.25, and `in_bad_stream`.
  - Every city of the lines of `teams.txt`, laid out on an empty scoreboard, reads as itself.
  - `SURE` at the limit counts, and 0.01 less does not.
  - A team that has a letter without a template is skipped, and the others are still read.
  - `New York A` shows as `New York` with the nickname `jets`; a nickname from the stadium screen stays.
  - After `unread`, the next readable picture settles the name.
- [ ] **Step 2: Change the tests that no longer apply.** `test_windows_reads_real_names` keeps its teams under a new name. These go, as only Windows OCR needed them: `test_slightly_misread_city_is_corrected`, `test_unlisted_name_needs_the_same_read_several_times`, `test_reads_nothing_if_windows_has_no_reader`, `test_tells_windows_once_to_keep_its_reader_loaded`. In `test_settled_name_survives_misreads` the garbled reads become empty ones.
- [ ] **Step 3: Run the four test files.** Expected: the new ones fail.
- [ ] **Step 4: Write the code.** `read_text`, `keep_reader_loaded`, `combase`, `ENLARGE` and `MARGIN` stay until Task 5 is done, as `toss.py` still needs them.
- [ ] **Step 5: Run again.** Expected: pass.
- [ ] **Step 6: Commit:** `scorebug: scoreboard names by template matching`.

### Task 4: The stadium screen

**Files:**
- Modify: `src/athc/scorebug/video/toss.py`, `video/names.py`, `video/reader.py`, `teams.py`
- Test: `tests/unit/scorebug/test_toss.py`, `test_names.py`, `test_teams.py`

**Interfaces:**

```python
# toss.py: in the game's own pixels; x, y, width and height
TEAM_WORDS = ((190, 76, 300, 30), (190, 98, 300, 46), (150, 398, 300, 30), (150, 420, 300, 46))
def cut_teams(frame: Image, picture: Picture) -> tuple[Image, Image, Image, Image]: ...

# names.py
def read_team(city: Image, nickname: Image) -> tuple[str, str]: ...   # nickname in small letters; each empty if unread
```

- The photo behind the words is raised to a gray of 100 at least, in place of `WORD_FLOOR`.
- The words are in capitals and centered: laid out in 260 columns. The city's letters are 4 or 2 pixels further apart than their widths, the nickname's 2 or 1, by the recording: both are tried.
- First the pair of `split_teams()` whose two likenesses add up to the most: it counts if each is at `SURE` or more. If not, each word counts on its own if it is at `SURE`. A nickname alone that only one city has gives that city, as today.

- [ ] **Step 1: Write the failing tests:**
  - The three stadium frames give the teams in `TEAMS`, as they are, at 0.5, 0.7, 1.5 and 2.25, and `in_bad_stream`.
  - Every line of `teams.txt`, drawn into the stadium frame's areas, gives its city and nickname, `Tampa Bay`, `Boston College` and `Nittany Lions` among them.
  - A city and a nickname of two different lines are both read.
  - A nickname alone: `Raiders` gives no city, `Steelers` gives `Pittsburgh`.
- [ ] **Step 2: Change the tests that no longer apply.** The two `test_windows_reads_the_teams...` keep their teams under new names. `test_names_a_team_from_the_stadium_screen` and `test_no_city_passes_for_another` go with `name_team`, `_closest` and `CITY_LIKENESS`. `test_the_words_are_cut_without_the_photo_behind_them` checks the gray of 100.
- [ ] **Step 3: Run the three test files.** Expected: the new ones fail.
- [ ] **Step 4: Write the code.** `GameReader` has one `TextReader` for each team.
- [ ] **Step 5: Run again,** with `test_watcher.py` and `test_app.py`. Expected: pass.
- [ ] **Step 6: Commit:** `scorebug: stadium screen by template matching`.

### Task 5: The coin toss

**Files:**
- Modify: `src/athc/scorebug/video/toss.py`, `video/names.py`, `video/reader.py`
- Test: `tests/unit/scorebug/test_toss.py`, `test_names.py`, `test_reader.py`

**Interfaces, in `toss.py`:**

```python
BOX_TEXT = (242, 342, 150, 78)      # in the game's own pixels
BOX_LINE, LINE_HEIGHT = 130, 12     # the widest line, and from one line to the next
CHOOSES_SURE, SENTENCE_SURE, MIN_LEAD = 0.76, 0.8, 0.02

@dataclass(frozen=True)
class Toss:
    city: str | None        # None if the box does not tell it for sure
    choice: Choice | None

def read_toss(box: Image, away: str | None, home: str | None) -> Toss | None: ...   # None if it is no sentence
def away_kicks(toss: Toss, away: str | None, home: str | None) -> bool | None: ...
```

- **Is it a sentence?** The word `chooses` anywhere in the box, at `CHOOSES_SURE` or more. Measured: 0.83 and up on 164 boxes, 0.67 at most on every other screen.
- **Which one?** Only if both teams are known and differ. The sentence is `<TEAM>: <City> chooses to receive. Choose goal to defend.`, or `kick.` in place of `receive.`, or `defend North goal. Choose to receive or kick?`, or the same with `South`. `<TEAM>` is the other team in capitals. Words go on a line while it is no wider than `BOX_LINE`. Only the lines up to the one with the choice are matched.
- The best sentence counts at `SENTENCE_SURE` or more, if it is `MIN_LEAD` ahead of the best one with another city or choice. Measured: 0.86 and up, and 0.05 ahead and up; with two other teams 0.74 at most.

- [ ] **Step 1: Write the failing tests:**
  - The four boxes in `BOXES` give their city and `RECEIVE`, as they are, at 0.5, 0.65, 0.8, 1.5 and 2.25, and `in_bad_stream`.
  - `toss_menu`, `toss_coin`, `toss_heads_tails`, `blank`, `referee_on_black`, `halftime` and `stadium` give None.
  - Each sentence drawn for `Pittsburgh` and `Denver`, both ways around, gives its city and choice. `PITTSBURGH: Denver` is 132 wide and breaks; `Atlanta chooses to` is 130 and does not.
  - With `away` or `home` None, and with both `New York`: `Toss(None, None)`.
  - Each of the three limits, at it and 0.01 past it.
  - Shown to a new `GameReader`, `toss_box_opening` starts the game at 0 to 0 with `away_has_ball` None.
- [ ] **Step 2: Change the tests that no longer apply.** The two `test_windows_reads_...` of the box keep their cities under new names. `test_reads_the_sentence` goes with `parse_toss`, as it fed text with Windows OCR's slips. In `test_tells_who_kicks` the `Phi1adelphia` case goes, and a `Toss(None, None)` case comes.
- [ ] **Step 3: Run the three test files.** Expected: the new ones fail.
- [ ] **Step 4: Write the code,** and take out all that only Windows OCR needed: `read_text`, `keep_reader_loaded`, `combase`, `ENLARGE`, `MARGIN`, `SENTENCE`, `parse_toss`, `_is_in_capitals`, `_is_city`.
- [ ] **Step 5: Run again.** Expected: pass.
- [ ] **Step 6: Commit:** `scorebug: coin toss by template matching`.

### Task 6: Windows OCR leaves athc

**Files:**
- Modify: `pyproject.toml`, `uv.lock`, `src/athc/cli/scorebug.py`, `packaging/release-build.ps1`, `packaging/sandbox-steps.ps1`
- Test: `tests/integration/test_scorebug.py`

- [ ] **Step 1: The command's tests.** `TEXT_READER` and its cases go. `test_a_package_that_is_gone_as_a_whole_is_missed_too` keeps its point with `comtypes`.
- [ ] **Step 2: `uv remove`** the seven `winrt` packages. Expected: no `winrt` in `pyproject.toml` or `uv.lock`.
- [ ] **Step 3: `_IMPORTED_LATER`** keeps `comtypes` and `windows_capture`; its comment no longer speaks of names.
- [ ] **Step 4: Packaging.** `--collect-submodules winrt` and its comment go. The sandbox checks `athc\scorebug\data\teams.txt` and `athc\scorebug\data\templates.npz` in place of `winrt`.
- [ ] **Step 5: Run** `uv run pytest --no-cov tests/integration/test_scorebug.py`. Expected: pass.
- [ ] **Step 6: Search** `src`, `tests`, `packaging` and `docs/design` for `winrt`, `Windows' text reader` and `text reader`. Expected: only documents, for Task 7.
- [ ] **Step 7: Commit:** `scorebug: Windows OCR and its seven packages removed`.

### Task 7: Documents, checks and review

**Files:** `docs/design/scorebug.md`, `docs/installer.md`, `STATUS.md`, `WORKLOG.md`, `tests/unit/scorebug/README.md`, `tests/unit/scorebug/data/names/README.md`, `tests/integration/README.md`

- [ ] **Step 1: `docs/design/scorebug.md`,** read end to end: step 7 "Team names", the list of modules, the late imports, the dependencies, and the limits. The limit on the coin toss's small letters goes; new ones are that a team missing in `teams.txt` can be taken for one that looks alike, and that a new team is a new line there.
- [ ] **Step 2: The others:** the installer's `winrt` row; STATUS; a WORKLOG entry at the top; the test matrices with their numbers. The names' README says where the pictures are from: YouTube at the quality in the name, or a recording squeezed to that many kilobits a second. The CHANGELOG stays, as no released version has the scorebug.
- [ ] **Step 3: Run once** every test file the change touches: `tests/unit/scorebug` and `tests/integration/test_scorebug.py`. Expected: pass.
- [ ] **Step 4: Commit:** `scorebug: documents for template matching`.
- [ ] **Step 5: Code review** of the whole branch by a fresh reviewer, on Opus at high effort. Fix every finding you agree with, large and small, and run the tests those fixes touch.
- [ ] **Step 6: The checks, once:** `uv run ruff check .`, `uv run ruff format .`, `uv run pyright`. Fix the cause of a failure and run only that one again.
- [ ] **Step 7: Commit** what the review and the checks changed. Do not merge. Report the test count, the review's findings and what was done with each, and anything left open.
