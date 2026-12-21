# Bug — invalid defensive pass category

Status: background only; nothing implemented and no fix chosen.

## The symptom

The game sometimes calls GL Pass D (goal line pass defense) where the defensive profile never asks for it, which gives up big plays.

## Valid defensive pass categories

- Each pass depth has one category a defensive play can carry: Pass Long `0x07`, Pass Medium `0x0A`, Pass Short `0x0D` (plus Goal Line Pass `0x05` and Razzle Dazzle Pass `0x06`).
- The other pass categories (`0x08`, `0x09`, `0x0B`, `0x0C`, `0x0E`, `0x0F`) are the offense's middle and right passes; no defensive play ever carries them.

## Two ways a bad category reaches the game

- **Stored in the profile:** a defensive situation holds one of the offense-only pass categories.
- **Random pass category:** a defensive situation holds Pass Long, Pass Medium or Pass Short Random (`0x18`, `0x19`, `0x1A`); the game turns it into left, middle or right, 1/3 each, so 2 draws in 3 give an offense-only category even though the file holds nothing bad.

## What happens in a game

- An offense-only category never finds a matching play, and the game gives no error or warning.
- It then picks at random from every pass defense in the game plan, each plan slot equally likely, Goal Line Pass and Razzle Dazzle Pass included.
- So a GL Pass D or RD Pass D can be called in any such situation, where it gives up big plays.

## What the profile editor shows

- A stored bad category shows as plain Pass Long, Pass Medium or Pass Short, the same as the good category, even though the file holds a middle or right pass.
- This happens only in the label: on a defensive profile the editor leaves the direction out of every pass label; it does not change the category in memory.
- So moving through situations does not mark the profile as changed; it does not look like it has changes to save.
- The editor's changed mark is the only thing behind "Do you want to save your coaching profile?" and "Coaching Profile changes will be lost".
- Opening a profile sets that mark only when its included game plan has a play that will not load or is for the wrong side (those plays' entries are generalized); pass categories are left alone.
- Only clicking a pass button with that slot selected replaces the bad category with the good one.
- Any edit to a situation marks the profile as changed and writes its other two slots back as they are, so a bad category in another slot stays bad.
- Saving writes every category exactly as it is.
- A random pass category shows as Pass Long, Pass Med. or Pass Short Random, with no sign that on defense it mostly picks a category no play has.
- The defensive profile's category buttons offer only `0x00`–`0x07`, `0x0A`, `0x0D` and `0x10`–`0x15`: no offense-only pass categories, no Run Clock and no random categories; the offense buttons offer every category `0x00`–`0x1A`.
- So the buttons never put a bad or random pass category in a defensive profile; Generalize is the only other writer found (a bad category only when the plan play is typed as an offensive play; it also runs on the whole profile when a game plan of the same side is opened).
- How bad or random categories got into real defensive profiles is not known.

## Seen in the league

On 2026-11-07, `DEN-DEF1.prf` held `0x09` and `0x0C` in 35 situations, all 3rd down with 6 or more yards to go; the current file has not been re-checked.

## The athc gap

- `docs/formats/prf.md` lists three categories per defensive pass depth as valid (`0x07`–`0x09`, `0x0A`–`0x0C`, `0x0D`–`0x0F`).
- `check-ppp` follows that spec (`src/athc/profile/compat.py`, the `PASS_*_ANY` sets in `src/athc/profile/rules.py`), so it does not flag these situations.
- Whether `check-ppp` flags a random pass category (`0x18`–`0x1A`) in a defensive situation has not been checked.

## Related: the special re-pick (not a profile problem)

- When a computer defense's own call is a special play (such as a kick defense) and the offense runs a normal play instead, the defense throws its call away and picks again to match the offense's play.
- Defensive pass plays only carry the left-pass categories, so an offensive middle or right pass never matches.
- The defense then gets the same fallback as a bad profile category: a random pick from every pass defense in its game plan, GL Pass D included.
- This is in the game's code (AW.dll), so no profile fix or check-ppp check can stop it; it only happens when the defense calls a special play.
- The DEN-DEF1 finding only covers 3rd and long, so it does not explain the same symptom on other downs, such as 1st and 10.

## Sources

- FbPro98 Reverse Engineering project (`C:\Users\Brian\Projects\FbPro98 Reverse Engineering`):
  - `docs/gameplay-technical/profile-category-bugs.md`, the gameplay summary.
  - `docs/reference/play-selection.md`, "Drawing a play", "Profile editor codes" and "Defense re-pick against kicks".
  - AW.dll `Playcall_PickSlot` (0x1002d9c0, the random categories and the fallback) and `Playcall_GetCategoryCode` (0x1002d380, the plan play categories).
  - Profile editor playedw.dll: 0x10031680 and 0x100128c0 (labels), 0x10001560 (load), 0x1000c770 (included plan check), 0x100019e0 (situation write-back, changed flag), 0x10026f30 and 0x10045e60 (save prompts), 0x10031220 with tables 0x100540e8 and 0x10054158 (category buttons), 0x10034d10 and 0x10001880 (Generalize).
- Sessions: "Game play-calling bugs" (2026-11-07, Reverse Engineering project), "Does check PPP validate profile uses only valid ca..." (2026-11-15, athc) and "Trace editor handling of bad defensive pass codes" (2026-12-19, Reverse Engineering project).
