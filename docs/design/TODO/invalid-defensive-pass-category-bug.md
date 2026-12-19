# Bug — invalid defensive pass category

Status: background only; nothing implemented and no fix chosen.

## The symptom

The game sometimes calls GL Pass D (goal line pass defense) where the defensive profile never asks for it, which gives up big plays.

## Why it happens

- In a defensive profile, each pass depth has one code the game can use: Pass Long `0x07`, Pass Medium `0x0A`, Pass Short `0x0D`.
- The game gives every defensive pass play in a game plan only one of those codes (or Goal Line Pass `0x05`, Razzle Dazzle Pass `0x06`).
- A defensive profile situation holding any other pass code (`0x08`, `0x09`, `0x0B`, `0x0C`, `0x0E`, `0x0F`) never finds a matching play.
- When nothing matches, the game gives no error or warning; it picks at random from every pass defense in the game plan, each plan slot equally likely, Goal Line Pass and Razzle Dazzle Pass included.
- So a GL Pass D or RD Pass D can be called in any situation that holds a bad code, where it gives up big plays.
- The profile editor shows those codes as plain Pass Long, Pass Medium or Pass Short, so the profile looks normal.
- The editor's defensive pass buttons only write the three good codes; its Generalize command is the only other writer found, and how bad codes got into real files is not known.

## Seen in the league

On 2026-11-07, `DEN-DEF1.prf` held `0x09` and `0x0C` in 35 situations, all 3rd down with 6 or more yards to go; the current file has not been re-checked.

## The athc gap

- `docs/formats/prf.md` lists three codes per defensive pass depth as valid (`0x07`–`0x09`, `0x0A`–`0x0C`, `0x0D`–`0x0F`).
- `check-ppp` follows that spec (`src/athc/profile/compat.py`, the `PASS_*_ANY` sets in `src/athc/profile/rules.py`), so it does not flag these situations.

## Related: the special-teams re-pick (not a profile problem)

- When a computer defense's own call is a special-teams play (such as a kick defense) and the offense runs a normal play instead, the defense throws its call away and picks again to match the offense's play.
- Defensive pass plays only carry the left-pass codes, so an offensive middle or right pass never matches.
- The defense then gets the same fallback as a bad profile code: a random pick from every pass defense in its game plan, GL Pass D included.
- This is in the game's code (AW.dll), so no profile fix or check-ppp check can stop it; it only happens when the defense calls a special-teams play.
- The DEN-DEF1 finding only covers 3rd and long, so it does not explain the same symptom on other downs, such as 1st and 10.

## Sources

- FbPro98 Reverse Engineering project (`C:\Users\Brian\Projects\FbPro98 Reverse Engineering`):
  - `docs/reference/play-selection.md`, "Defense re-pick against kicks".
  - AW.dll `Playcall_PickSlot` (0x1002d9c0, the random fallback) and `Playcall_GetCategoryCode` (0x1002d380, the plan play codes).
  - Profile editor playedw.dll 0x10031220 (pass buttons) and 0x10034d10 (Generalize).
- Sessions: "Game play-calling bugs" (2026-11-07, Reverse Engineering project) and "Does check PPP validate profile uses only valid ca..." (2026-11-15, athc).
