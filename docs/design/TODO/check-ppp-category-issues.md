# check-ppp category issues

Status: issues only; nothing implemented and no fixes chosen.

There are three issues. All were confirmed on 2026-12-21 by running the check on test profiles with the PNFL rules.

## 1. Middle and Right passes on defense

A defensive pass has no direction: each depth is its Left category, so Middle and Right passes should never be in a defensive profile.

| Depth | Valid on defense | Not valid on defense |
| :--- | :--- | :--- |
| Pass Long | Left `0x07` | Middle `0x08`, Right `0x09` |
| Pass Medium | Left `0x0A` | Middle `0x0B`, Right `0x0C` |
| Pass Short | Left `0x0D` | Middle `0x0E`, Right `0x0F` |

- **In check-ppp:** nothing is printed. The check treats all three directions as plain Pass Long, Medium or Short, which the league allows. It also counts them as separate categories, so Pass Long Left, Middle and Right together pass the league's minimum of 2 or 3 categories.

## 2. Random categories and Run Clock on defense

These are not defensive categories at all: the game's profile editor has no button for them on defense.

- Run Clock (`0x16`)
- Run Random (`0x17`)
- Pass Long, Medium and Short Random (`0x18`, `0x19`, `0x1A`)

- **In check-ppp:** nothing is printed, and they count toward the league's minimum categories.
- **Why they get through:** `check-ppp` never checks that a category is valid for the profile's side. The league's allowed list looks only at the run and pass categories, and skips everything else instead of flagging it. The game plan check skips them too.
- On offense these are valid categories; the league's allowed list flags the random ones there and never limits Run Clock.

## 3. PAT situations, offense and defense

- **In check-ppp:** the league's category rules are never applied to PAT situations, so issues 1 and 2 are missed there too. A category is reported only when the game plan has no play for it.
- Punt, fake punts and Run Clock are not valid for a PAT, and nothing checks for that.

## What the profile editor shows

- A Middle or Right pass on defense shows as plain Pass Long, Pass Medium or Pass Short, the same as the good category.
- The defensive category buttons offer only `0x00`–`0x07`, `0x0A`, `0x0D` and `0x10`–`0x15`; the offense buttons offer every category `0x00`–`0x1A`.

## Seen in the league

On 2026-11-07, `DEN-DEF1.prf` held `0x09` and `0x0C` in 35 situations, all 3rd down with 6 or more yards to go; the current file has not been re-checked.

## Where it is in athc

- The allowed list on defense covers only `0x00`–`0x0F` (`DEFENSE_NON_SPECIAL_CATEGORIES` in `src/athc/profile/rules.py`), so `0x16`–`0x1A` are skipped.
- The `PASS_*_ANY` sets in `src/athc/profile/rules.py` count all three directions as one defensive pass category.
- `src/athc/profile/validators.py` checks only the regular situations, never the PAT ones, and counts the minimum by stored category.
- `src/athc/profile/compat.py` looks for plays in the game plan; it accepts any direction on defense and skips Run Clock and the random categories.
- `docs/formats/prf.md` wrongly lists three categories per defensive pass depth as valid (`0x07`–`0x09`, `0x0A`–`0x0C`, `0x0D`–`0x0F`).
