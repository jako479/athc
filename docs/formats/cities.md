# CITIES.DAT - Front Page Sports Football Pro '98 City Table Format

- **Owner:** none yet
- **Encoding:** Integers little-endian; strings in the Windows ANSI code page, one byte per character, NUL-terminated, with leftover text after the NUL. Not masked.

`CITIES.DAT` is the game's table of cities with their weather odds and home stadium. It sits in the game folder (one copy, not per league). A league's team chunk (`.lge` T03 byte 3) holds a city id from this table. Sample: `E:\SIERRA\FbPro98\CITIES.DAT` (128 cities, 14,328 bytes), a replacement for the file the game ships. The shipped file, on the game CD, has 56 cities (6,408 bytes) and the same four tables.

---

## 1. File Layout

A stream of chunks, each ID (4 bytes) + size (u32) + size bytes of data, like `.lge`: four tables shared by every city, then one chunk per city.

```
CTL  temperature odds
CTR  temperature ranges
CHI  heat index (unused)
CWC  wind chill (unused)
CTY  city 1
CTY  city 2
...
CTY  city 128
```

| Offset                 | Size | Name   | Description                                                | Section |
| :--------------------- | ---: | :----- | :--------------------------------------------------------- | :------ |
| 0x0000                 |   70 | `CTL:` | Temperature odds: 7 levels of 5 (low, high) percent ranges | 2       |
| 0x004E                 |   10 | `CTR:` | Temperature ranges: 5 (low, high) pairs of degrees         | 3       |
| 0x0060                 |   66 | `CHI:` | Heat index: 11 rows of 6 signed values; unused             | 4       |
| 0x00AA                 |   70 | `CWC:` | Wind chill: 7 rows of 10 values; unused                    | 5       |
| 0x00F8 + 110 × (k − 1) |  102 | `CTY:` | City with id k, ids 1-128 in order                         | 6       |

Each offset is the chunk's tag; its data begins 8 bytes later. Sizes are the data sizes. The game finds city k by counting `CTY:` chunks, not by the id byte, and lists cities until no chunk is left, so the number of cities is not fixed.

---

## 2. Chunk: CTL — Temperature Odds (70 bytes)

Starts at 0x0000; the data below begins 8 bytes in. Seven temperature levels, `A` (hottest) to `G` (coldest); each gives the odds of five temperature bands. A city's weather table names one level (section 6.1).

| Offset        | Size | Type     | Name  | Description                                                                    |
| :------------ | ---: | :------- | :---- | :----------------------------------------------------------------------------- |
| 0x00 + 10 × n |   10 | u8[5][2] | Level | Level n (`A` is 0, `G` is 6): five (low, high) percentage ranges, one per band |

The bands are very cold, cold, ideal, hot and very hot, in that order; section 3 gives their degrees. The game rolls 1-100 and takes the band whose range holds the roll; `0 0` is a band that never happens. The values:

| Level | Very cold | Cold      | Ideal     | Hot       | Very hot |
| :---- | :-------- | :-------- | :-------- | :-------- | :------- |
| `A`   | `0 0`     | `0 0`     | `0 0`     | `1 24`    | `25 100` |
| `B`   | `0 0`     | `0 0`     | `1 13`    | `14 64`   | `65 100` |
| `C`   | `0 0`     | `0 0`     | `1 66`    | `67 100`  | `0 0`    |
| `D`   | `0 0`     | `1 8`     | `9 99`    | `100 100` | `0 0`    |
| `E`   | `1 2`     | `3 62`    | `63 100`  | `0 0`     | `0 0`    |
| `F`   | `1 44`    | `45 99`   | `100 100` | `0 0`     | `0 0`    |
| `G`   | `1 99`    | `100 100` | `0 0`     | `0 0`     | `0 0`    |

So a level `A` game is hot 24% of the time and very hot 76%; a level `G` game is very cold 99% of the time.

---

## 3. Chunk: CTR — Temperature Ranges (10 bytes)

Starts at 0x004E; the data below begins 8 bytes in. The degrees Fahrenheit of each temperature band.

| Offset | Size | Type     | Name  | Description                                                        |
| -----: | ---: | :------- | :---- | :----------------------------------------------------------------- |
|   0x00 |   10 | u8[5][2] | Bands | Very cold, cold, ideal, hot, very hot: a (low, high) pair for each |

The game picks a whole degree at random from low to high − 1, so the high value itself never comes up. The values:

| Band      | Low | High | Game temperature |
| :-------- | --: | ---: | :--------------- |
| Very cold |  11 |   36 | 11-35°F          |
| Cold      |  37 |   49 | 37-48°F          |
| Ideal     |  50 |   71 | 50-70°F          |
| Hot       |  72 |   84 | 72-83°F          |
| Very hot  |  85 |  105 | 85-104°F         |

---

## 4. Chunk: CHI — Heat Index (66 bytes)

Starts at 0x0060; the data below begins 8 bytes in. Degrees to add to a temperature of 70°F or more, by humidity. Unused: the game loads the table but leaves the temperature alone (Sierra's source switched it off in 1993 as too drastic).

| Offset       | Size | Type  | Name | Description                                                                     |
| :----------- | ---: | :---- | :--- | :------------------------------------------------------------------------------ |
| 0x00 + 6 × n |    6 | s8[6] | Row  | Humidity from 10 × n percent (row 10 is 100%): one value per temperature column |

The values:

| Humidity | 70-74°F | 75-79°F | 80-84°F | 85-89°F | 90-94°F | 95°F and up |
| :------- | ------: | ------: | ------: | ------: | ------: | ----------: |
| 0-9%     |      -5 |      -5 |      -5 |      -5 |      -5 |         -10 |
| 10-19%   |      -5 |      -5 |      -5 |      -5 |      -5 |          -5 |
| 20-29%   |      -5 |      -5 |      -5 |      -5 |      -5 |           0 |
| 30-39%   |      -5 |       0 |       0 |       0 |       0 |           0 |
| 40-49%   |       0 |       0 |       0 |       0 |       5 |           5 |
| 50-59%   |       0 |       0 |       0 |       5 |       5 |          10 |
| 60-69%   |       0 |       0 |       0 |       5 |      10 |          10 |
| 70-79%   |       0 |       0 |       5 |      10 |      15 |          10 |
| 80-89%   |       0 |       5 |       5 |      10 |      15 |          10 |
| 90-99%   |       0 |       5 |      10 |      15 |      15 |          10 |
| 100%     |       0 |       5 |      10 |      20 |      15 |          10 |

---

## 5. Chunk: CWC — Wind Chill (70 bytes)

Starts at 0x00AA; the data below begins 8 bytes in. Degrees to subtract from a temperature of 55°F or less, by wind speed. Unused, like the heat index.

| Offset        | Size | Type   | Name | Description                                           |
| :------------ | ---: | :----- | :--- | :---------------------------------------------------- |
| 0x00 + 10 × n |   10 | u8[10] | Row  | One wind speed step: one value per temperature column |

The values:

| Row | Wind          | 51-55°F | 46-50°F | 41-45°F | 36-40°F | 31-35°F | 26-30°F | 21-25°F | 16-20°F | 11-15°F | 10°F and down |
| --: | :------------ | ------: | ------: | ------: | ------: | ------: | ------: | ------: | ------: | ------: | ------------: |
|   0 | Under 10 mph  |       0 |       0 |       0 |       0 |       0 |       5 |       5 |       5 |       5 |             5 |
|   1 | 10-14 mph     |      10 |      10 |      10 |      10 |      15 |      15 |      15 |      15 |      20 |            20 |
|   2 | 15-19 mph     |      15 |      15 |      15 |      20 |      20 |      20 |      25 |      25 |      25 |            30 |
|   3 | 20-24 mph     |      20 |      20 |      20 |      25 |      25 |      25 |      30 |      30 |      30 |            35 |
|   4 | 25-29 mph     |      20 |      20 |      25 |      25 |      25 |      30 |      30 |      35 |      35 |            40 |
|   5 | 30-34 mph     |      25 |      25 |      25 |      30 |      30 |      30 |      35 |      40 |      40 |            45 |
|   6 | 35 mph and up |      25 |      25 |      30 |      30 |      30 |      35 |      35 |      40 |      40 |            45 |

Row 0's wind speed is read from its values: Sierra's switched-off code sends a wind under 10 mph to row 6 as well and never reaches row 0.

---

## 6. Chunk: CTY — City (102 bytes)

Starts at 0x00F8 + 110 × (k − 1) for the city with id k; the data below begins 8 bytes in.

| Offset | Size | Type     | Name         | Description                                                              | Section |
| -----: | ---: | :------- | :----------- | :----------------------------------------------------------------------- | :------ |
|   0x00 |    1 | u8       | Id           | `1`-`128`, in file order; the value a `.lge` team chunk stores           |         |
|   0x01 |   16 | char[16] | Name         | City; longest is 15 characters (`"East Rutherford"`)                     |         |
|   0x11 |    1 | u8       | Wind         | Base wind speed in mph, `0`-`18` (below)                                 |         |
|   0x12 |   50 | u8[50]   | Weather      | 5 tables of 10 bytes                                                     | 6.1     |
|   0x44 |    1 | u8       | Stadium id   | The stadium art the game draws, `0`-`33` (below)                         |         |
|   0x45 |    1 | u8       | Stadium type | `0` outdoor/grass, `1` outdoor/turf, `2` dome (below)                    |         |
|   0x46 |   32 | char[32] | Stadium      | Stadium name; `"Dodd Stadium"`; longest is 28 characters; never empty    |         |

For a game, the weather is rolled from the home team's city, and that city's name, stadium id, stadium type and stadium name are copied into `game.in`; the stadium name the game shows is that copy. So the name follows whichever file is in the game folder: a Denver home game logs `Mile High Stadium` under the shipped file and `Falcon Stadium` under the sample, never the team chunk's own `Empire Field`.

Wind: a game's wind speed is the base plus a random −8 to +8 mph, never below 0. `4` in Los Angeles and Phoenix, `18` in London.

Stadium id: an index into the game's built-in list of stadium art. In the shipped file the art matches the stadium (Denver is `Mile High Stadium` with `milehigh`); the sample's renamed stadiums reuse the art freely (Denver is `Falcon Stadium` with `memorl`).

| Id | Art        | Id | Art        | Id | Art        | Id | Art        |
| -: | :--------- | -: | :--------- | -: | :--------- | -: | :--------- |
|  0 | `arrowhd`  |  9 | `jkmrph`   | 18 | `proplay`  | 27 | `3rivers`  |
|  1 | `vetrans`  | 10 | `jksnvl`   | 19 | `rca`      | 28 | `trnswrld` |
|  2 | `astrdme`  | 11 | `kingdome` | 20 | `jckntck`  | 29 | `3com`     |
|  3 | `cinergy`  | 12 | `lambeau`  | 21 | `rich`     | 30 | `generico` |
|  4 | `ericsson` | 13 | `memorl`   | 22 | `soldier`  | 31 | `liberty`  |
|  5 | `foxboro`  | 14 | `metrodme` | 23 | `sundev`   | 32 | `aloha`    |
|  6 | `genericc` | 15 | `milehigh` | 24 | `superdme` | 33 | `jets`     |
|  7 | `georgia`  | 16 | `oakland`  | 25 | `tampa`    |    |            |
|  8 | `giants`   | 17 | `pontiac`  | 26 | `texas`    |    |            |

No record stores `33`: the game itself swaps `8` for `33`, by a home-team value from the league file that is not mapped here.

Stadium type: `0` is outdoor grass; the game's weather screen shows it for Denver. `1` is outdoor artificial turf: the game plays it on turf, with snow still possible below 33°F in precipitation. `2` is a dome: turf, with the temperature fixed at 70°F whatever the weather settings say; the 16 dome records (`The Metrodome`, `The Louisiana Superdome`, `Carrier Dome`, `Kibbie Activity Center`, twelve `Synergistic Stadium`) hold it.

City 1 is `CETI ALPHA VI`, a fictional city whose weather is always the first outcome; the game's city list starts at id 2, so it cannot be picked. Cities 2-44 are NFL, CFL and World League cities in alphabetical order; 45-56 are later additions, mostly NFL homes, in no order, and the shipped file ends there. The sample adds 57-128, college towns, and renames many stadiums of the first 56.

### 6.1 Weather Table (10 bytes)

Five tables per city, at 0x12, 0x1C, 0x26, 0x30 and 0x3A: Aug/Sept, October, November, December and January, the periods the game's weather screen offers.

| Offset | Size | Type     | Name              | Description                                                                 |
| -----: | ---: | :------- | :---------------- | :-------------------------------------------------------------------------- |
|   0x00 |    8 | u8[4][2] | Outcomes          | Four (low, high) percentage ranges: Clear, Partly Cloudy, Cloudy, Rain/Snow |
|   0x08 |    1 | char     | Temperature level | `A`-`G`: the row of the temperature odds to roll on (section 2)             |
|   0x09 |    1 | u8       | Humidity          | Base humidity percent; `15`-`85`, multiples of 5                            |

Range encoding: the four ranges tile 1-100, each low-high inclusive (`1 30`, `31 60`, `61 70`, `71 100` in Atlanta's first table); `0 0` is an outcome that never happens. The slot order is the order of the game's weather screen (Clear, Partly Cloudy, Cloudy, Rain/Snow), and the data agrees: dry-season cities (Los Angeles, San Diego, San Francisco, Barcelona) zero Rain/Snow in Aug/Sept, Miami, Tampa and Honolulu zero Cloudy, and Eugene and Corvallis zero Clear from November on. `Boise, ID` has a broken first table (`91 110`, `111 100`), so it never rains there in that period.

Outcomes: the game rolls 1-100 and takes Clear, Partly Cloudy or Cloudy when the roll is inside that range, and Rain/Snow otherwise, so the Rain/Snow range itself is never read. Rain/Snow is rain, or snow when the temperature is below 33°F.

Temperature: the level picks a row of the temperature odds (section 2), a roll on that row picks a band, and the band gives the degrees (section 3).

Humidity: 100 in Rain/Snow. Otherwise the base, lowered by 20 (8% of games) or by 10 (20%), raised by 10 (19%) or by 20 (8%), or left alone (45%).

Month: the game uses the table for the month the game is played in, counting the five tables as September, October, November, December and January. A game in any other month borrows one: February uses November's, March December's, April January's, May September's, June October's, July November's and August December's. With no month to go by, the game picks one of the twelve at random.

Dome: the roll is skipped when the home team's own stadium type (`.lge` team chunk) is `2`; the game is then clear, 70°F, humidity 20, wind 1.

---

## 7. Open Questions

- The weather screen calls the first table Aug/Sept, but the game's code gives an August game December's table; not checked in the game itself
