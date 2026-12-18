# .pyr - Front Page Sports Football Pro '98 Player File Format

- **Owner:** FBPro98 Pyr Library
- **Encoding:** Integers little-endian; strings in the Windows ANSI code page, one byte per character, NUL-terminated, with leftover bytes after the NUL. Every byte after the header is coded (section 3).
- **Sources:** the PNFL's, the PCFL's and the stock leagues' files; the field names and value ranges from Sierra's source and its `Fb98 File Formats.txt` ([research notes](../research/sierra-source.md)).

A `.pyr` holds every player a league knows, retired players included: names, ratings, position, years and injury. It is named after its league (`PNFL.pyr`) and sits in the game folder. One layout in every sampled file, stock (1992-1997) and custom. Sample: `PNFL.pyr` (9,192 players, 551,580 bytes).

---

## 1. File Layout

A 60-byte header, then one 60-byte record per player, back to back. Total file length = 60 + players × 60. The player count is not stored: it is (file length − 60) / 60, and the last id is 99 + that count.

```
header
player 1  id 100
player 2  id 101
...
```

| Offset |   Size | Name     | Description                     | Section |
| -----: | -----: | :------- | :------------------------------ | :------ |
| 0x0000 |     60 | Header   | Header                          | 2       |
| 0x003C |     60 | Player 1 | Player id 100                   | 4       |
| 0x0078 |     60 | Player 2 | Player id 101                   | 4       |
|    ... |    ... | ...      | Record i is player id 100 + i   | 4       |

---

## 2. Header (60 bytes)

Starts at 0x0000.

| Offset | Size | Type     | Name       | Description                                                                                                                                           |
| -----: | ---: | :------- | :--------- | :---------------------------------------------------------------------------------------------------------------------------------------------------- |
| 0x0000 |    2 | u16      | Key        | Random, picked when the file is made: low byte start `0`-`255`, high byte step `1`-`255`; builds the coding table (section 3); `0xCE5F` in `PNFL.pyr` |
| 0x0002 |   13 | u8[13]   | Zero       | All `0x00`                                                                                                                                            |
| 0x000F |   13 | char[13] | Name       | `"SYNERGISTIC1"` in stock files, with `O` in place of the NUL in some; zeros in `PNFL.pyr`                                                            |
| 0x001C |   26 | u8[26]   | Zero       | All `0x00`                                                                                                                                            |
| 0x0036 |    1 | u8       | Skin color | As in a player record (section 4)                                                                                                                     |
| 0x0037 |    1 | u8       | NFL team   | As in a player record (section 4)                                                                                                                     |
| 0x0038 |    1 | u8       | NFL jersey | As in a player record (section 4)                                                                                                                     |
| 0x0039 |    3 | u8[3]    | Unknown    |                                                                                                                                                       |

The header is laid out like a player record (section 4): the key at the id, the name at the last name, the same last six bytes. Sierra's notes call it a junk record whose first two bytes are the key, and Sierra's source counts it as the record of id 99. The header is not coded.

---

## 3. Coding

The record bytes are scrambled with a lookup table:

- One table of 256 entries: each plain byte value `0x00`-`0xFF` is written as a fixed other value. In `PNFL.pyr` a plain `0x00` is always written as `0xD3`.
- The same table is used for every byte of every record. The header is plain.
- The header key generates the table (below); the table itself is not stored in the file. Different keys give different tables: plain `0x00` is written as `0x0F` in `NFLPI97R.PYR` (key `0xEE0F`).
- `PNFL.pyr` keeps key `0xCE5F` and the same table in every weekly file from 2047 to 2049.

The game builds the table from the key (Sierra's source): the low byte is a start value, the high byte a step.

- Fill all 256 slots with start − 1.
- For n = 0 to 255, write (start + n) mod 256 at slot p. p begins at 0; after each write it moves forward by step (mod 256), then on, one slot at a time and wrapping, to the next slot still holding the fill value.
- A plain byte is written to disk as the table applied three times, `table[table[table[plain]]]`; decoding is the reverse lookup, three times.

Key `0xCE5F` is start `0x5F`, step `0xCE`, and gives the appendix table, which lists the three-fold result. The key rebuilds the table of all 21 sampled files.

A file also reveals its own table, because every record starts with a value that is known before decoding:

- Record i holds player id 100 + i in its first two bytes (section 4), so the plain id bytes of every record are known.
- Compare them with the two bytes on disk: each record shows what one or two plain values are written as.
- Over 256 consecutive records the low id byte takes every value `0x00`-`0xFF`, so a file with 256 or more players gives the whole table from byte 0 alone.
- Decoding is the reverse lookup: find each disk byte in the table and take the plain value it stands for.

Example, `PNFL.pyr` record 0: player 100 = `0x0064`, plain bytes `64 00`; on disk `3F D3`. So plain `0x64` is written as `0x3F` and plain `0x00` as `0xD3`.

`PNFL.pyr`'s full table is in the appendix.

---

## 4. Player Record (60 bytes, decoded)

Starts at 0x003C + 60 × (id − 100).

| Offset | Size | Type     | Name       | Description                                                                                                                                                                                                                                                                              |
| -----: | ---: | :------- | :--------- | :--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
|   0x00 |    2 | u16      | Id         | Player id; 100 + record index                                                                                                                                                                                                                                                            |
|   0x02 |   13 | char[13] | First name | At most 12 characters; longer names are cut                                                                                                                                                                                                                                              |
|   0x0F |   13 | char[13] | Last name  | At most 12 characters; longer names are cut                                                                                                                                                                                                                                              |
|   0x1C |    8 | u8[8]    | Potential  | Potential ratings (section 5); not shown in the game                                                                                                                                                                                                                                     |
|   0x24 |    4 | u8[4]    | Injury     | Injury level, injury and week (section 6)                                                                                                                                                                                                                                                |
|   0x28 |    1 | u8       | Group      | Position group (section 5); the position determines it, so the byte is redundant                                                                                                                                                                                                         |
|   0x29 |    1 | u8       | Position   | Position `0`-`14` (section 5)                                                                                                                                                                                                                                                            |
|   0x2A |    8 | u8[8]    | Actual     | Actual ratings, same order; the ratings the game shows                                                                                                                                                                                                                                   |
|   0x32 |    1 | u8       | Years      | Years in the league                                                                                                                                                                                                                                                                      |
|   0x33 |    1 | u8       | Height     | Inches; `0` = not set                                                                                                                                                                                                                                                                    |
|   0x34 |    2 | u16      | Weight     | Pounds; `0` = not set                                                                                                                                                                                                                                                                    |
|   0x36 |    1 | u8       | Skin color | Named only in Sierra's `Fb98 File Formats.txt` (below); values open (section 7)                                                                                                                                                                                                          |
|   0x37 |    1 | u8       | NFL team   | The real NFL team of a 1997 stock player, `1`-`30`, or `31`-`37` on its rookies (below); `0xFF` = none, `0` reads as none                                                                                                                                                                |
|   0x38 |    1 | u8       | NFL jersey | The real NFL jersey number of a 1997 stock player; `0xFF` = none                                                                                                                                                                                                                         |
|   0x39 |    3 | u8[3]    | Unknown    | Sierra's `Fb98 File Formats.txt` lists four flags here: B&W picture, color picture, player card, audio play-by-play (below)                                                                                                                                                              |

Potential is at or above actual in every rating, in all but one `PNFL.pyr` record (Blake Watson, 7302: agility 81 potential, 83 actual).

Bytes 0x33-0x3B are new in the '98 format: Sierra's source has a 51-byte record without them, and only Sierra's `Fb98 File Formats.txt` names them, as nine one-byte fields: height, weight, skin color, original NFL team, original jersey, then the four flags. The files hold a two-byte weight (up to 324 pounds in `PNFL.pyr`), so only three flag bytes remain; which flag is missing is open (section 7).

NFL team and jersey name the audio files the announcer uses for the player's name in play-by-play. The teams are numbered `1`-`30`, in this order: Bills, Colts, Dolphins, Patriots, Jets, Bengals, Ravens, Oilers, Jaguars, Steelers, Broncos, Chiefs, Raiders, Chargers, Seahawks, Cowboys, Giants, Eagles, Cardinals, Redskins, Bears, Lions, Packers, Vikings, Buccaneers, Rams, Falcons, Panthers, Saints, 49ers. Only `NFLPI97.PYR` and `NFLPI97R.PYR` hold real values, and only they set the flags. Their 98 rookies (years `0`) hold team `31`-`37` instead; these appear to be 30 + the 1997 draft round, with the jersey byte the pick in that round (Orlando Pace, the first pick: `31`, `1`).

Bytes 0x36-0x3B hold `00 FF FF 00 00 00` on the `PNFL.pyr` players with a height, on every `PCFL.pyr` player and on the generated players of the stock files. `FF FF 00 00 00 00` in `1994.PYR`, `1995.PYR`, `1996.PYR` and `NFLPI96E.PYR` matches the one-byte weight of Sierra's notes (team at 0x36, jersey at 0x37) and reads as "none". The other `PNFL.pyr` records hold all zeros, which read as "none" too; the 2048 draft class held zeros from the start (2048 snapshots).

Not in the record: draft year, team and pick, age, league jersey number, league team, depth, roster status. Jersey numbers, teams, depth and status (Assigned, Open, Inactive) come from the league's rosters: a player's slot in the `.lge` roster sets them ([lge.md](lge.md), section 6).

Placeholder records: 3,258 `No One` (all ratings `1`), 191 `Delete Me`, 114 `2043 Draft` in `PNFL.pyr`.

Example, `PNFL.pyr` player 6283, decoded:

```
0x00  8b 18                     id         = 6283
0x02  43 2e 20 4a 2e 00 ...     first name = C. J.
0x0F  53 74 72 6f 75 64 00 ...  last name  = Stroud
0x1C  51 51 53 56 47 5b 51 5f   potential  = 81 81 83 86 71 91 81 95
0x24  00 00 00 00               injury     = healthy
0x28  00                        group      = 0
0x29  00                        position   = 0 (QB)
0x2A  51 51 53 56 47 5b 51 5f   actual     = 81 81 83 86 71 91 81 95
0x32  05                        years      = 5
0x33  00                        height     = 0
0x34  00 00                     weight     = 0
0x36  00                        skin color = 0
0x37  00                        NFL team   = none
0x38  00                        NFL jersey = 0
0x39  00 00 00                  unknown
```

The game's Player Editor shows the actual ratings (Speed 81, Acceleration 81, Agility 81, Strength 95, Hands 71, Endurance 86, Intelligence 91, Discipline 83), Yrs 5, Ht 0 and Wt 0. Jersey number 6 and status "A" come from Denver's roster.

---

## 5. Codes

Ratings, in file order: AC acceleration, AG agility, DI discipline, EN endurance, HA hands, IN intelligence, SP speed, ST strength; `0`-`99`.

A player's group is how the game groups positions together: QB, running backs (FB, HB), receivers (TE, WR), offensive line (C, G, T), defensive line (DE, DT), LB, defensive backs (CB, S), K and P. Sierra's source calls the group the general position and the position the specific position, and names the groups (table). The position determines the group; the stored byte is redundant and can be stale (below).

| Position | Name | Group      |
| :------- | :--- | :--------- |
| `0`      | QB   | `0` (QB)   |
| `1`      | FB   | `15` (RB)  |
| `2`      | HB   | `15` (RB)  |
| `3`      | TE   | `16` (REC) |
| `4`      | WR   | `16` (REC) |
| `5`      | C    | `17` (OL)  |
| `6`      | G    | `17` (OL)  |
| `7`      | T    | `17` (OL)  |
| `8`      | DE   | `18` (DL)  |
| `9`      | DT   | `18` (DL)  |
| `10`     | LB   | `10` (LB)  |
| `11`     | CB   | `19` (DB)  |
| `12`     | S    | `19` (DB)  |
| `13`     | K    | `13` (K)   |
| `14`     | P    | `14` (P)   |

A group byte that does not match the position is bad data from outside tools, seen only on players no roster or free-agent pool holds: one in `PNFL.pyr` (4603), six in `PCFL.pyr`.

Position is `0`-`14` and group `0`-`19`.

---

## 6. Injury (4 bytes)

Starts at 0x24 of the player record. An injury level of `0` is healthy; the injury and week stay after the player heals.

| Offset | Size | Type | Name   | Description                                                                   |
| -----: | ---: | :--- | :----- | :---------------------------------------------------------------------------- |
|   0x00 |    2 | u16  | Level  | Injury level (below); `0` = healthy, `9999` at most                           |
|   0x02 |    1 | u8   | Injury | Injury type: index into `injury.dat`'s names ([injury.md](injury.md))         |
|   0x03 |    1 | u8   | Week   | Week injured − 1; the injury screen's WK − 1                                  |

The injury and week are the first injury's: a second injury before the player heals only adds to the level. All four bytes are zero after the final, except a career-ending injury in a continuing league.

Checked against Denver's injury screen:

| Player                 | Bytes        | Injy | Condition             |  WK |
| :--------------------- | :----------- | :--- | :-------------------- | --: |
| Drew Dalman (3422)     | `167 0 25 1` | Q-2  | Broken leg            |   2 |
| Darius Robinson (6672) | `64 0 20 5`  | P-1  | Sore knee             |   6 |
| Tyler Warren (8484)    | `15 0 22 1`  | P-1  | Knee-cartilage injury |   2 |

Other values seen: `25 0 11 5`, `0 0 1 3`, `202 1 32 3`.

The level sets how the game plays the player (the bands and their names from Sierra's source, the cuts from the manual and the substitution screen):

| Level        | In the game                                                |
| -----------: | :--------------------------------------------------------- |
| `0`          | Healthy                                                    |
| `1`-`150`    | Probable: plays with AC, AG, EN, HA, SP and ST at 90%      |
| `151`-`300`  | Questionable: at 60%                                       |
| `301`-`450`  | Doubtful: at 30%                                           |
| `451`-`9998` | Out                                                        |
| `9999`       | Career-ending: out for good                                |

DI and IN are never reduced. The screen's P-1 (15, 64) and Q-2 (167) are consistent with these bands.

---

## 7. Open Questions

- Which three of the four flags in Sierra's notes sit at 0x39-0x3B: `NFLPI97.PYR` sets 0x39 on 1,101 players and 0x3B on 1,454, never 0x3A
- What the skin color values mean
- Why most `PNFL.pyr` records hold zeros in bytes 0x33-0x3B from the start, while `PCFL.pyr` keeps a height and weight on veterans too

---

## Appendix: PNFL Coding Table

`PNFL.pyr`, key `0xCE5F`; the same in every PNFL file checked, 2044 to 2049. Row = high digit, column = low digit of the plain byte; each cell is the byte written to disk, the key's table applied three times (section 3).

```
     0  1  2  3  4  5  6  7  8  9  a  b  c  d  e  f
00: d3 73 89 a9 2b 4b 41 e1 da ba 70 90 12 f2 48 28
10: 81 a1 d7 b7 59 f9 2f 0f 68 88 9e be 40 20 56 f6
20: 6f cf 85 65 27 07 5d 3d 96 b6 6c cc ee 4e 04 24
30: 7d 9d b3 93 55 35 eb 0b 64 c4 9a 7a fc 1c 52 32
40: ab cb c1 61 e3 03 19 39 92 72 a8 c8 2a 4a 00 e0
50: 79 d9 af 8f 11 31 e7 47 c0 a0 d6 76 f8 18 2e 0e
60: a7 87 bd dd 3f df 15 f5 ce 6e a4 84 26 46 3c 5c
70: b5 d5 6b 8b 0d ed 23 43 7c 9c d2 b2 f4 54 ea 0a
80: 63 83 b9 99 3b 1b 51 f1 ca aa 80 60 22 02 38 58
90: 91 b1 67 c7 49 e9 ff 1f 78 d8 8e ae 30 50 e6 06
a0: 5f bf 75 95 f7 17 4d 2d c6 a6 bc dc 5e fe 34 14
b0: 8d 6d a3 c3 45 25 fb 5b 74 d4 8a 6a 0c 2c e2 42
c0: 9b bb d1 71 f3 53 09 29 a2 82 b8 98 5a 3a f0 10
d0: c9 69 9f 7f 01 21 37 57 b0 d0 86 66 08 e8 1e 3e
e0: 97 77 cd ad ef 4f 05 e5 de 7e b4 94 16 36 4c ec
f0: c5 a5 db 7b 1d fd 33 13 ac 8c 62 c2 44 e4 1a fa
```
