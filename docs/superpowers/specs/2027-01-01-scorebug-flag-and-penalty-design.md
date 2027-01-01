# Scorebug: each network's own flag and penalty

## Why

On a penalty every bar shows the same today: a yellow box with FLAG in the down's place, at
once. The real networks each have their own flag, all of them move, and they then name the
penalty, the player and the guilty team. Ours should look like theirs.

## What it does

1. **A flag is up:** FLAG comes in the way that network does it.
2. **The penalty is known:** its name comes in, and the guilty team is highlighted.
3. **The player is known:** the player is named too.
4. **It is over:** all of it goes away and the next down comes in.

All of it was measured picture by picture on real 2026 games.

### How a caller sets it

Like everything else on the score: the caller passes what it knows, and the bar shows the
difference. Nothing is asked for and nothing has to come in order.

`Display` keeps `flag` and gets one more field:

```python
@dataclass(frozen=True)
class Penalty:
    """What is known of a penalty. What is not known yet stays empty."""

    name: str = ""                    # "Holding"
    against_away: bool | None = None  # the guilty team
    first_name: str = ""
    last_name: str = ""
    position: str = ""                # "CB"
    number: int | None = None


flag: bool = False
penalty: Penalty | None = None
```

| The caller passes | The bar shows |
| --- | --- |
| `flag=True` | FLAG |
| and `penalty=Penalty("Holding", against_away=True)` | FLAG, HOLDING and the team's highlight |
| and the player, now or later | The player as well |
| `flag=False` | The next down |

- **A player is often not known.** Then the name of the penalty stands alone, as the networks
  have it on a delay of game.
- **Part of a player is enough:** whatever is missing is left out, such as the first name or the
  position. But he needs a name: a number alone is not shown.
- **The team is not known:** nothing is highlighted. CBS, FOX, NBC and ESPN still name the
  penalty. Prime, Netflix and the World feed have the name at the guilty team, so they wait.
- **A penalty without a flag** shows nothing.
- **How long it stays** is the caller's choice: it is there as long as it is passed.

### The flag

| Bar | Where | How it comes | How it goes |
| --- | --- | --- | --- |
| CBS | The down's box, yellow | The old text dims and a yellow seam opens from the middle outward, with a bright ring after it; 1 s | The seam closes toward the middle; 0.5 s |
| FOX | A yellow box of its own above the clock | The down's box closes behind a white edge, and the flag grows from a point; 0.5 s. Then light arrows run outward from the word every 2 s | It shrinks to a point; 0.3 s |
| NBC | The top of the clock's circle, yellow, with a yellow ring | The strip with the down closes; a flash, and yellow light around the circle; 0.5 s, the light 1 s | It fades back to NBC's mark; 0.3 s |
| Prime | The down's box, orange-yellow; its TNF turns gold | Slanted stripes wipe across, and the letters come one by one; 0.8 s | The word rolls out at the bottom, and the same wipe uncovers the next down; 0.5 s |
| ESPN | The down's box, yellow | Color and text fade over; 0.3 s | The same; 0.3 s |
| Netflix | The clock's box glows gold from its foot; FLAG is white between two gold arrows; a thin gold line around the bar | The glow rises, the old text rolls down and FLAG fades in; 0.3 s, the line 0.6 s | The glow fades and the word rolls down; 0.3 s |
| World | The down's box, yellow, with the letters far apart | Yellow slides in from the left and pushes the old text out, then FLAG fades in; 0.8 s | It slides out to the right, and the next down comes in from the left; 0.6 s |

### The penalty and the player

| Bar | The name of the penalty | The player | The guilty team |
| --- | --- | --- | --- |
| CBS | A yellow tab rises above FLAG; 0.3 s | A black tab above the team: first name over last name, position over number | Its half is wiped yellow behind an arrow's point, and its logo turns gray; 0.9 s |
| FOX | The flag's box gets wide: FLAG \| PERSONAL FOUL; 0.7 s | After 2.4 s in its place: 75 T \| O. BROWN JR.; 0.8 s | A yellow ground behind its score |
| NBC | A yellow arch opens above the bar from the middle: ILLEGAL CONTACT \| 21 MCCREARY; 0.35 s. Without a player it is shorter and above the team only, and without a team above the middle | In the same arch | A yellow edge around its end and its logo |
| Prime | A black tab with gold letters rises above the team: 21 \| WARD over ILLEGAL CONTACT; 0.65 s | In the same tab | Gold lines along the upper and lower edge on its side |
| ESPN | A black strip on top, out of a white flash: FALSE START › COMMANDERS › 75 CHRIS PAUL; 1 s | In the same strip | Its end turns yellow. The other team's end and logo turn gray |
| Netflix | Gold letters above the team: CB \| 21 R. MOSS - TRIPPING; 0.7 s | In the same line | Only the arrow to its side stays, and the glow moves there |
| World | A yellow tab rises above the team: OFFSIDE; 0.5 s. Two lines if it has more than one word | Not shown | The tab is above it |

- Over the other team everything is mirrored, but for the words.
- **Something new comes later,** such as the player: only that comes in, and the rest stays.
- All of it goes away together with FLAG and uncovers the next down, which is there below it at
  once. On FOX and NBC the box for the down closes while a flag is up and opens again after it, as
  around a kick.
- **The order is always the same:** FLAG, the penalty, the player. Each waits until the one before is
  there, so all of it can be passed at once.
- **What comes late to a line or tab that is already there** fades in, and the rest of that line
  goes over to its new place.
- **What is corrected** is just there, and what is not known any more is gone, both at once.
- **A team without the name of a penalty** is highlighted. A player without it is not shown.
- **A flag in the middle of a new down** starts at once, and the new down goes on below it. On FOX
  and NBC, whose flag is not on the down's box, that box closes right away.
- **A flag that is over before it has come in** comes in first, and then goes.
- A name that is too long is written smaller.

### What stays as it is

- The plain text style: a yellow box with FLAG, at once.
- The PNFL versions of Prime and the World feed do the same as their network's.
- The scores and clocks go on. Nothing is animated when the bar was away, or got another size or
  style.
- What is above the bar goes there like the tab of a two-point play. The bar does not move for it.

### If it is hard

The thin yellow edges on NBC and Prime are nice to have. They are left out if they turn out to be
a lot of work: NBC's glow around a logo is the hard one. The others are easy, as our bars already
take a team's color at those places.

## The fonts

**No new font is needed.** Roboto Flex, which already comes with athc, has every weight and width
in one file, and matched all of the networks' letters but the World feed's better than any other
font here.

| Bar | Text | Font | Weight | Width | Height of a capital |
| --- | --- | --- | --- | --- | --- |
| CBS | Penalty | Roboto Flex | 815 | 76 | 21 |
| CBS | Player | Roboto Flex | 672 | 84 | 14 |
| CBS | FLAG | Roboto Flex | 794 | 84 | 28 |
| FOX | Penalty, FLAG | Roboto Flex | 960 | 55 | 27, FLAG alone 24 |
| FOX | Player | Roboto Flex | 994 | 151 | 23 |
| NBC | Penalty, player | Roboto Flex, slanted | 766 | 136 | 19 |
| NBC | FLAG | Roboto Flex | 748 | 86 | 16 |
| Prime | Penalty | Roboto Flex | 668 | 103 | 18 |
| Prime | Player | Roboto Flex | 814 | 127 | 20 |
| Prime | FLAG | Roboto Flex, slanted | 830 | 121 | 31 |
| ESPN | Penalty | Roboto Flex | 735 | 116 | 22 |
| ESPN | Team | Roboto Flex | 445 | 50 | 18 |
| ESPN | Player | Roboto Flex | 559 | 102 | 18 |
| ESPN | FLAG | Roboto Flex | 744 | 94 | 23 |
| Netflix | Player | Roboto Flex | 1000 | 151 | 18 |
| Netflix | Penalty, position, number | Roboto Flex | 715 | 110 | 18 |
| Netflix | FLAG | Roboto Flex | 850 | 120 | 17 |
| World | Penalty, FLAG | Segoe UI Bold | | | 20, FLAG 31 |

- The heights are in pixels of a 1080p picture.
- The World feed's own letters look like Noto Sans. Ours stay in Segoe UI Bold, as the rest of that
  bar is, and as it is almost as close.
- These are the best matches of one text each. The builder may use one setting for two texts that
  look the same.

## Goals

- Next to the real one, ours is hard to tell apart in place, motion, color and timing.
- A caller sets a penalty in one line, and can add to it later.

## Not part of it

- Reading a penalty from the video: that is other work, which fills in these fields.
- Whether a penalty was declined. A caller can pass any words as its name, such as "Penalty
  declined".
- The networks' wipes to a replay.

## What would make it a failure

- FLAG can be read later than on TV.
- It jerks, or slows the scorebug down.
- The wrong team is highlighted.

## Ways to build it

- **Drawn by the scorebug from measured numbers (chosen).** As the new downs are: sharp at every
  size, and right for every team, name and color.
- **Pictures taken from the broadcasts.** They are blurred, have the wrong teams, and are the
  networks' own footage.
- **One look for all bars,** in each network's colors. Much less work, but not like the real ones.

## How it is built

- **`display.py`:** `Penalty`, and the field on `Display`. `flag` stays, so nothing that sets it
  has to change.
- **A new folder, `penalty/`, with one file for each network:** `cbs.py`, `fox.py`, `nbc.py`,
  `prime.py`, `espn.py`, `netflix.py` and `world.py`. Each holds all of that network's: where its
  flag, penalty, player and highlight go, in what letters, and how they come and go, as tables of
  measured numbers like those in `changes.py`. Each has a test file of its own.
- **`penalty/parts.py`:** what they share, such as a tab that rises, a text that is fitted to its
  room, and a team's half in another color.
- **`bars.py` and `changes.py`:** only hand over to these files while a flag is up. What is above a
  bar uses the room that the tab of a two-point play has.
- **`bar_overlay.py`:** FLAG starts its change at once, also in the middle of another one, which is
  then finished. FOX's arrows keep it drawing while the flag is up.
- **In this order:** first the fields, the shared parts and CBS. Then the other six at the same
  time, one builder for each, as none touches another's files. Then one review of all of it.
- **Docs:** [scorebug.md](../../design/scorebug.md) says what each bar shows and how a caller sets
  a penalty, and [scorebug-new-season.md](../../design/scorebug-new-season.md) gets what to collect
  for a flag.

## How it is checked

- Every bar is laid picture by picture next to the real one, for the same teams where our colors
  are the same. It is right within 2 pixels, one picture and 5% of the light.
- One picture and one clip of each bar go to the owner.
- Tests: each step of what is known, with either team; each missing part of a player; a name that
  just fits and one that does not; the start and end of each change; FLAG in the middle of a
  change; the clocks going on meanwhile.

## The snippets

44 exact ones were saved, with every picture. They are the networks' footage and never go into the
repository. Two or three flags of each network
agree within 2 pixels. The name of a penalty and the player rest on one or two plays each.

Not seen on TV, so filled in from the same network's other changes:

- Netflix's line of the penalty going away: the broadcast cut to something else.
- From FLAG straight to a down: the networks show their own logo or nothing in between. Ours goes
  straight to the down, as it does already when the ball changes teams.
