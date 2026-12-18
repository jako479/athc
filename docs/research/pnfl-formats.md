# PNFL league files: research notes

- Source: `E:\SIERRA\FbPro98\PNFL.*` as of 2026-10-02 (season 2049, 6 weeks played), read-only.
- Specs written from these notes: [lge.md](../formats/lge.md), [pyr.md](../formats/pyr.md), [lg2.md](../formats/lg2.md), [cities.md](../formats/cities.md), [stats.md](../formats/stats.md). Overview: [formats/README.md](../formats/README.md).
- Decoder: [research/pnfl_decode.py](../../research/pnfl_decode.py) (stdlib, read-only): `python pnfl_decode.py <league folder> teams | roster 5 | player 6283 | freeagents | schedule | champions | draft | tmn | stats 6283`.

## 1. Team order in PNFL.lg2

- The `.lg2` lists teams in `PNFL.lge` team-number order, 1-18.
- `PNFL.lge` is a tree, league > conference > division > team, written depth-first; each team chunk starts with (conference, division, slot) and each division chunk lists its team numbers.
- Inside a division the order is the division's list, not alphabetical.
- Stock leagues do the same (checked by name on `NFLPI97R`).
- Every other file keyed by team uses the same number: rosters, schedule, draft order, `.tmn`, team stat records.

| # | Conf/Div | Team | .lg2 folder |
|---|----------|------|-------------|
| 1 | 0/0 East | Jacksonville Jaguars | Jacksonville (Matt) |
| 2 | 0/0 East | San Diego Chargers | San Diego (Steve) |
| 3 | 0/0 East | New England Patriots | New England (Moxs) |
| 4 | 0/0 East | Miami Dolphins | Miami (Mitch) |
| 5 | 0/1 West | Denver Broncos | Denver (Brian) |
| 6 | 0/1 West | Las Vegas Raiders | Las Vegas (Neil) |
| 7 | 0/1 West | Cincinnati Bengals | Cincinnati (Dan) |
| 8 | 0/1 West | Baltimore Ravens | Baltimore (Larry) |
| 9 | 0/1 West | Pittsburgh Steelers | Pittsburgh (Donovon) |
| 10 | 1/0 East | Atlanta Falcons | Atlanta (Dean) |
| 11 | 1/0 East | New York Giants | New York (Shawn) |
| 12 | 1/0 East | Philadelphia Eagles | Philadelphia (James) |
| 13 | 1/0 East | Washington Redskins | Washington (Jerry) |
| 14 | 1/1 West | Green Bay Packers | Green Bay (Shuggy) |
| 15 | 1/1 West | Chicago Cardinals | Chicago (Justin) |
| 16 | 1/1 West | Detroit Lions | Detroit (Mark) |
| 17 | 1/1 West | Minnesota Vikings | Minnesota (Barney) |
| 18 | 1/1 West | San Francisco 49ers | San Francisco (Charlie) |

## 2. Masks

Two files are scrambled. Everything else is plain; leftover text after a NUL and junk in unused stat fields is uninitialized memory, not a mask.

### 2.1 Running XOR key: `.lge` team and roster chunks, `pnfl.rst`

- Applies to the T03 (team) and R03 (roster) chunks. The team number at the front of the chunk is plain: 1 byte in T03, 2 bytes in R03. Everything after it is masked.
- Key byte for masked byte number `i` (counting from 0 at the first masked byte): `(0x69 * team + i) mod 256`.
- Plain byte = disk byte XOR key byte. Masking again is the same operation.
- Zero bytes therefore show on disk as a run of values stepping up by 1, which is how the key was spotted.
- Example, team 1's T03: the first masked byte on disk is `0x69`; key `0x69 * 1 + 0 = 0x69`; plain `0x00`. Masked byte 3 is `0x7F`; key `0x6C`; plain `0x13`.
- Example, team 1's R03: the first two masked bytes on disk are `7A 66`; keys `0x69`, `0x6A`; plain `13 0C`, player id `0x0C13` = 3091, the first roster slot.

### 2.2 Byte substitution table: `.pyr`

- One table of 256 entries: each plain byte value is written as a fixed other value. In `PNFL.pyr` plain `0x00` is always written as `0xD3`.
- The same table is used for every byte of every record; the 60-byte header is plain.
- Every file has its own table (`0x00` is written as `0x0F` in `NFLPI97R.PYR`). The header key builds the table (formula in [pyr.md](../formats/pyr.md), section 3); the table is not stored.
- Any file gives up its table: each record starts with the player's id, and the id is known without decoding (record 0 is player 100, record 1 is player 101, and so on). Compare the known plain id bytes with the bytes on disk and each record tells you one or two table entries. Over 256 consecutive records the low id byte runs through all 256 values, so byte 0 alone yields the whole table.
- Example, `PNFL.pyr` record 0: player 100 = `0x0064`, plain bytes `64 00`; on disk `3F D3`. So plain `0x64` is written as `0x3F`, plain `0x00` as `0xD3`.
- Decoding: look up each disk byte in the reversed table. `PNFL.pyr`'s full table is in the appendix of [pyr.md](../formats/pyr.md).

## 3. File by file

### PNFL.lge (10,495 B)

- Chunk stream: 4-char tag, u32 size, body; order L03, C03, D03, 4x(T03, R03), D03, 5x(T03, R03), C03, D03, 4x(T03, R03), D03, 5x(T03, R03), S03.
- L03 (91 B): next player id 9292 at byte 8, base year 1998 at byte 10 (1998 + 51 completed seasons = 2049), league name "PNFL" at 15, championship name "Super Bowl" at 40. Rest: league size, conference count, league type, stage, file type and NFL league flag at 0-5, an unused id at 6, seasons played at 12, quarter length at 13, ground rules at 14, an unused commissioner phone at 65, the conference ids at 82, then the automatic retirement, salary caps and trades disabled flags and a u32 of flags.
- C03 (31 B): id, index, division count, real-conference flag (0 = an internal unit only), 25-byte name (empty), division ids.
- D03 (33/34 B): id, conference index, division index, team count, 25-byte name ("East"/"West"), team numbers.
- T03 (171 B), masked after the team byte: conference, division, slot, `CITIES.DAT` city id, stadium type copied from the city's CITIES.DAT record (0/1/2), ownership (0 Computer, 1 Human), playcall mode and action mode (0 Basic, 1 Standard, 2 Advanced), management (0 Computer, 1 Human), 11 RGB triplets (0-63: helmet, then light/dark jersey, pants, jersey stripe, pants stripe, sock stripe), 12 Team Profile weights (offense then defense; pass aggressive/balanced/conservative, then rush; all 0 = Computer Profile), team name[17] @54, nickname[17] @71, abbreviation[5] @88, stadium[17] @93, head coach[25] @110, password[9] @135 (value never shown), NFL team id @144 (0 = a custom team), 16 unused bytes @145 (`FF`, then zeros), draft profile name[9] "DEFAULTn" @161.
- R03 (325 B), masked after the u16 team number: 63 u16 player ids, 63 jersey numbers in slot order, the 10 draft strategy ranks (a permutation of 0-9), the 64 training camp bytes (all zero), the 60 rating-weight bytes, identical in all teams.
- Roster status is the slot, checked against Denver's roster screen (Assigned 34, Open Active 12, Open Inactive 7): slots 0-33 Assigned `A`, the depth chart in position groups QB 2, RB 3, WR/TE 5, OL 6, DL 4, LB 5, DB 7, K 1, P 1 (same in all 18 teams; order in a group is depth: QB1, QB2); 34-45 Open Active `O` (depth numbers carry on: WR5, WR6); 46-52 Open Inactive `I`; 53-62 Injured Reserve, the game's ten IR slots, outside the roster screen's counts and shown as `IF` on the injury screen. Denver's 53-62 hold two injured players and eight healthy ones. No status byte exists.
- S03 (928 B): 16 regular weeks, 3 playoff rounds, 6 weeks played; per week a count then 6-byte games: team A, score A, team B, score B, overtime, status (0 done, 1 sim, 2 play, 3 paused, -1 sim paused, -2 play paused; a new game is 2). Teams, scores and status are signed bytes: unplayed scores -1 (`0xFF`); playoff teams not yet known -1 (`0xFF`). Team A is home, team B away (checked against a played game); each team is home 8 times and away 8 times.
- Every sampled `.lge` (1992 stock to PNFL) has the same chunk set and sizes; the 8-12 team stock leagues have a 90-byte L03.
- Check: team 5 unmasks to `Denver` / `Broncos` / `DEN` / `Empire Field` / `Brian Jacobs` / `DEFAULT8`; its roster starts `6283 6, 8428 2, 4552 31` (C. J. Stroud #6, Cam Ward #2, Isaiah Spiller #31) and matches the league's roster sheet slot for slot. Week 1 game 3 is `10 24 5 23 0 0`: Atlanta 24, Denver 23.

### pnfl.rst (5,994 B)

- The 18 R03 roster chunks, byte-identical to those in `PNFL.lge`.

### PNFL.pyr (551,580 B)

- 60-byte header (u16 key `0xCE5F`, then zeros) + 9,192 x 60-byte records; record `i` is player id `i + 100`.
- Record: id u16 @0, first name[13] @2, last name[13] @15, potential ratings[8] @28, injury[4] @36 (injury level, injury, week; 75 players non-zero), position group @40, position @41, actual ratings[8] @42, years @50, height @51 and weight u16 @52 (2049 rookies only), skin color @54, NFL team @55, NFL jersey @56, 3 unknown bytes.
- Ratings order AC AG DI EN HA IN SP ST. Positions 0 QB 1 FB 2 HB 3 TE 4 WR 5 C 6 G 7 T 8 DE 9 DT 10 LB 11 CB 12 S 13 K 14 P; groups QB 0, LB 10, K 13, P 14, RB 15, WR/TE 16, OL 17, DL 18, DB 19.
- 3,258 "No One" placeholders (ratings all 1), 191 "Delete Me", 114 "2043 Draft".
- Names, numbers, ratings and YRS match the league's roster sheets exactly. Not in the file: draft year/team/pick, depth, roster status, age.
- Actual ratings are what the game's Player Editor shows; potential is not shown. Potential is at or above actual in all but one record (Blake Watson, 7302: AG 81 potential, 83 actual).
- Injury: injury level u16 (0 = healthy), `injury.dat` name index, week injured − 1. Checked against the injury screen: Dalman `167 0 25 1` Q-2 Broken leg WK 2; Robinson `64 0 20 5` P-1 Sore knee WK 6; Warren `15 0 22 1` P-1 Knee-cartilage injury WK 2. The injury and week stay after the injury level reaches 0.
- Check: C. J. Stroud (6283) QB, years 5, actual AC 81 AG 81 DI 83 EN 86 HA 71 IN 91 SP 81 ST 95 (matches the Player Editor card); Dillon Gabriel (8430) QB, years 1, potential 81 81 84 85 71 90 80 95, actual 79 79 83 83 70 89 78 94.

### PNFL.dat (348,160 B) + PNFL.idx (225,280 B)

- `.dat`: 128-byte header (size-1, deleted-slot list, record count 0x426A = 17,002, record size 20), 12 bytes of `0xFF` fill, then 20-byte slots from offset 140: type u16, id u16, 8 x int16. 360 slots are deleted (first byte `0xFF`, then the next deleted slot's offset). Values past a category's last hold leftover memory.
- type = block + category. Blocks: 0 player last game, 32 player season, 64 player career, 96 team last game, 130 team season, 164 opponents' last game, 198 opponents' season (team records carry the team number as id).
- Categories: 0 extra points (att, made); 1 field goals (long, then 5 distance ranges of made/att byte pairs); 2 rushing (att, yds, long, TD); 3 passing (att, yds, long, TD, comp, INT, sacked, sack yds); 4 receiving (rec, yds, long, TD); 5 interceptions (n, yds, long, TD); 6 punting (punts, yds, long, TD always 0, blocked, returns, return yds, touchbacks); 7 punt returns (n, yds, long, TD, fair catches); 8 kick returns (n, yds, long, TD); 9 fumbles; 10 fumble recoveries (n, yds, long, TD); 11 sacks; 12 safeties; 13 tackles; 14 players: Hall of Fame points (count, conference, points), teams: first downs (total, rushing, passing, penalty); 15 players: Player of the Game (last game), All-Pro team (season), awards (career), each with its own id, not a player id, teams: first downs, third downs (att, made), fourth downs (att, made); 16 players: penalties (last game), Hall of Fame nominee (career), teams: latest opponent, penalties, penalty yds, time of possession (s), score (own x 256 + opponent's), fumbles lost; 17 two-point conversions (att, made).
- Cross-checks: every team's points, season and last game, equal 6 x TD + extra points + 3 x FG + 2 x two-point conversions + 2 x safeties; Stroud's last-game passing equals Denver's team last-game line; Denver's season passing equals the sum of its three QBs' lines.
- `.idx`: 512-byte blocks, a B-tree (433 nodes, 6 unused blocks filled with `0xFF`); 18-byte node header (leaf flag at byte 17) + 8-byte entries: `.dat` offset u32, then the key, type u16 and id u16, big-endian. Every leaf entry points at its own record.
- Layout in [stats.md](../formats/stats.md).

### PNFL.PYF (1,968 B), PNFL.PYC (10 B)

- `PPD:` tag, u32 size, u16 player ids. `.PYF`: 980 ids, none on a roster: the free-agent pool. `.PYC`: one zero entry.

### PNFL.dft (47 B)

- `DOD:` tag, size, u8 team count 18, u8 current pick, u8 round, then 18 (team number, still drafting) pairs, every flag 1: 12 PHI, 16 DET, 11 NYG, 8 BAL, 5 DEN, 18 SF, 1 JAX, 10 ATL, 14 GB, 6 LV, 3 NE, 17 MIN, 9 PIT, 2 SD, 7 CIN, 13 WAS, 15 CHI, 4 MIA. Denver 5th matches its rookies' "x-5" picks.

### PNFL.tmn (270 B)

- Team news: career-ending injuries, a `-1, -1` marker, then retirements, each (team u8, player id u16). Here: `FF FF FF` (the marker), then 89 x (team u8, player id u16). About 10 are stale (player since moved or released).

### pnfl.lgc (2,244 B)

- 51 `LGC:` records: winner name[17], score u8, loser name[17], score u8. Latest: Miami 34, Chicago 33.

### CITIES.DAT (14,328 B)

- The game's city table, one copy in the game folder, 128 cities: weather odds and home stadium per city. Layout in [cities.md](../formats/cities.md).
- Check: `PNFL.lge` team chunks name their city by this id: Atlanta `2`, Chicago `8`, Cincinnati `9`, Denver `12`, Detroit `13`, Jacksonville `19`, Miami `24`, Minnesota `26` (Minneapolis), New York `29`, Philadelphia `31`, Pittsburgh `33`, San Diego `36`, San Francisco `37`, Washington `43`, Green Bay `49`, Baltimore `50`, New England `52` (Foxboro); Las Vegas stores `40`, which is Toronto's record, and the game's Team Settings screen indeed shows its City as Toronto.

## 4. Ease of reverse engineering

- Trivial, done: `.PYF`, `.PYC`, `.dft`, `.tmn`, `.lgc`, `.lg2`.
- Easy, done: `.lge` and `.rst` (one XOR formula), `.pyr` (table from the file).
- Medium, done: `.dat` + `.idx` (fixed records and a B-tree).

## 5. Still open

- Not in these files: draft year/team/pick, age.
- Unknown: how the T03 password is stored; what the L03 flags hold; `.pyr` bytes 57-59 and the skin color values.
