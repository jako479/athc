# .lg2 - Front Page Sports Football Pro '98 League File Format

- **Owner:** FBPro98 Lg2 Library
- **Encoding:** Integers little-endian; strings in the Windows ANSI code page, one byte per character.
- **Sources:** the PNFL's, the PCFL's and the stock leagues' files; the field order, value names and defaults from Sierra's source and its `Fb98 File Formats.txt` ([research notes](../research/sierra-source.md)).

A `.lg2` lists the coaching profile and game plan files each team in a league uses. It is named after its league (`PNFL.lg2`) and sits in the game folder. It comes in three layouts, each specified in full below: custom league (section 2), modern stock league (section 3), old stock league (section 4).

---

## 1. Team Order

- Teams come in the league's `.lge` team-number order, 1 first ([lge.md](lge.md)).
- That is the `.lge` tree order: conference, then division, then the division's team list.
- Team n's record starts at (n − 1) × 0x1061.
- Verified by name for the custom league (`PNFL`) and the modern stock league (`NFLPI97R`); an old stock league's entries all carry the same filenames, so its order cannot be checked.
- Team n of the `.lg2` is team n in every other league file: rosters, schedule, draft order and stats.

---

## 2. Custom League

A league whose teams use the coaches' own files. Sample: `PNFL.lg2` (18 teams, 75,474 bytes).

### 2.1 File Layout

One team record per team, back to back, with no header or trailer. Total file length = teams × 0x1061 (4,193). The team count is not stored.

```
team 1
  file entries 1-8  folder + filename
  trailer
team 2
...
```

| Offset |   Size | Name   | Description                   | Section |
| -----: | -----: | :----- | :---------------------------- | :------ |
| 0x0000 | 0x1061 | Team 1 | First team record             | 2.2     |
| 0x1061 | 0x1061 | Team 2 | Second team record            | 2.2     |
|    ... |    ... | ...    | One record per remaining team | 2.2     |

Team order is the league's `.lge` team order: team 1 first (see section 1).

### 2.2 Team Record (0x1061 bytes)

Starts at team index × 0x1061.

| Offset |   Size | Name         | Description                   | Section |
| -----: | -----: | :----------- | :---------------------------- | :------ |
| 0x0000 |  0x20B | File entry 1 | 1st half offensive profile    | 2.3     |
| 0x020B |  0x20B | File entry 2 | 1st half offensive game plan  | 2.3     |
| 0x0416 |  0x20B | File entry 3 | 1st half defensive profile    | 2.3     |
| 0x0621 |  0x20B | File entry 4 | 1st half defensive game plan  | 2.3     |
| 0x082C |  0x20B | File entry 5 | 2nd half offensive profile    | 2.3     |
| 0x0A37 |  0x20B | File entry 6 | 2nd half offensive game plan  | 2.3     |
| 0x0C42 |  0x20B | File entry 7 | 2nd half defensive profile    | 2.3     |
| 0x0E4D |  0x20B | File entry 8 | 2nd half defensive game plan  | 2.3     |
| 0x1058 |      9 | Trailer      | Home jersey and number colors | 2.2.1   |

#### 2.2.1 Trailer (9 bytes)

Starts at 0x1058 of the team record.

| Offset | Size | Type | Name               | Description                                        |
| -----: | ---: | :--- | :----------------- | :------------------------------------------------- |
|   0x00 |    1 | u8   | Home jersey        | `0` light, `1` dark                                |
|   0x01 |    4 | u32  | Dark number color  | Numbers on the dark jersey; color code, see below  |
|   0x05 |    4 | u32  | Light number color | Numbers on the light jersey; color code, see below |

Sierra's source writes the dark color first; its `Fb98 File Formats.txt` lists light first.

A number color is the uniform color the jersey numbers use, one of the team's `.lge` colors ([lge.md](lge.md)). The game's Number Color picker shows five swatches, numbered 1-5 here; the file stores the helmet as `0`. Sierra's source names code `1` the jersey; the picker has no swatch for it, and no sampled file uses it:

| Code | Swatch | Color         |
| ---: | -----: | :------------ |
|    0 |      1 | Helmet        |
|    1 |      — | Jersey        |
|    2 |      2 | Jersey stripe |
|    3 |      3 | Pants         |
|    4 |      4 | Pants stripe  |
|    5 |      5 | Sock stripe   |

### 2.3 File Entry (0x20B bytes)

Starts at entry index × 0x20B of the team record.

| Offset |  Size | Type        | Name     | Description                                                                                |
| -----: | ----: | :---------- | :------- | :----------------------------------------------------------------------------------------- |
|  0x000 | 0x105 | char[0x105] | Folder   | NUL-terminated folder, relative to the game folder (e.g. `PNFL\2049\Plans\Denver (Brian)`) |
|  0x105 | 0x106 | char[0x106] | Filename | NUL-terminated filename (e.g. `DEN-OFF1.prf`)                                              |

The file is folder\filename under the game folder. Bytes after each NUL are leftovers from an earlier, longer value and are ignored:

```
0x0000  PNFL\2049\Plans\Jacksonville (Matt) 00 Tim) 00 00 ...   folder   = PNFL\2049\Plans\Jacksonville (Matt)
0x0105  JAGS-O1.prf 00 f 00 f 00 00 ...                         filename = JAGS-O1.prf
```

---

## 3. Modern Stock League

A league whose teams use the game's stock files. Samples: `NFLPI96.LG2`, `NFLPI97.LG2`, `NFLPI97R.LG2` (30 teams, 125,790 bytes each).

### 3.1 File Layout

One team record per team, back to back, with no header or trailer. Total file length = teams × 0x1061 (4,193). The team count is not stored.

```
team 1
  file entries 1-8  folder + filename
  trailer
team 2
...
```

| Offset |   Size | Name   | Description                   | Section |
| -----: | -----: | :----- | :---------------------------- | :------ |
| 0x0000 | 0x1061 | Team 1 | First team record             | 3.2     |
| 0x1061 | 0x1061 | Team 2 | Second team record            | 3.2     |
|    ... |    ... | ...    | One record per remaining team | 3.2     |

Team order is the league's `.lge` team order: team 1 first (see section 1).

### 3.2 Team Record (0x1061 bytes)

Starts at team index × 0x1061.

| Offset |   Size | Name         | Description                   | Section |
| -----: | -----: | :----------- | :---------------------------- | :------ |
| 0x0000 |  0x20B | File entry 1 | 1st half offensive profile    | 3.3     |
| 0x020B |  0x20B | File entry 2 | 1st half offensive game plan  | 3.3     |
| 0x0416 |  0x20B | File entry 3 | 1st half defensive profile    | 3.3     |
| 0x0621 |  0x20B | File entry 4 | 1st half defensive game plan  | 3.3     |
| 0x082C |  0x20B | File entry 5 | 2nd half offensive profile    | 3.3     |
| 0x0A37 |  0x20B | File entry 6 | 2nd half offensive game plan  | 3.3     |
| 0x0C42 |  0x20B | File entry 7 | 2nd half defensive profile    | 3.3     |
| 0x0E4D |  0x20B | File entry 8 | 2nd half defensive game plan  | 3.3     |
| 0x1058 |      9 | Trailer      | Home jersey and number colors | 3.2.1   |

#### 3.2.1 Trailer (9 bytes)

Starts at 0x1058 of the team record.

| Offset | Size | Type | Name               | Description                                                   |
| -----: | ---: | :--- | :----------------- | :------------------------------------------------------------ |
|   0x00 |    1 | u8   | Home jersey        | `0` light, `1` dark                                           |
|   0x01 |    4 | u32  | Dark number color  | Numbers on the dark jersey; color code, as in section 2.2.1   |
|   0x05 |    4 | u32  | Light number color | Numbers on the light jersey; color code, as in section 2.2.1  |

### 3.3 File Entry (0x20B bytes)

Starts at entry index × 0x20B of the team record.

| Offset |  Size | Type        | Name     | Description                                                       |
| -----: | ----: | :---------- | :------- | :---------------------------------------------------------------- |
|  0x000 | 0x105 | char[0x105] | Folder   | `"STOCK"`, NUL, `"A\FBPRO97\STOCK"`, NUL; the same in every entry |
|  0x105 | 0x106 | char[0x106] | Filename | NUL-terminated filename (e.g. `BILLSO1.PRF`)                      |

The file is STOCK\filename under the game folder. `A\FBPRO97\STOCK` after the first NUL is leftover text, not a real folder:

```
0x0000  STOCK 00 A\FBPRO97\STOCK 00 00 ...   folder   = STOCK
0x0105  BILLSO1.PRF 00 00 ...                filename = BILLSO1.PRF
```

---

## 4. Old Stock League

A stock league from an older version of the game. Samples: `08_TEAMS.LG2` (8 teams, 33,544 bytes), `10_TEAMS.LG2`, `12_TEAMS.LG2`, `18_TEAMS.LG2`, `NFLPA92.LG2`, `NFLPA93.LG2`, `NFLPA93E.LG2`, `NFLPA94.LG2`, `NFLPA94E.LG2`, `NFLPI95.LG2`, `NFLPI95E.LG2`, `NFLPI96E.LG2`.

### 4.1 File Layout

One team record per team, back to back, with no header or trailer. Total file length = teams × 0x1061 (4,193). The team count is not stored.

```
team 1
  file entries 1-8  folder + filename
  trailer
team 2
...
```

| Offset |   Size | Name   | Description                   | Section |
| -----: | -----: | :----- | :---------------------------- | :------ |
| 0x0000 | 0x1061 | Team 1 | First team record             | 4.2     |
| 0x1061 | 0x1061 | Team 2 | Second team record            | 4.2     |
|    ... |    ... | ...    | One record per remaining team | 4.2     |

Team order is the league's `.lge` team order: team 1 first (see section 1).

### 4.2 Team Record (0x1061 bytes)

Starts at team index × 0x1061.

| Offset |   Size | Name         | Description                   | Section |
| -----: | -----: | :----------- | :---------------------------- | :------ |
| 0x0000 |  0x20B | File entry 1 | 1st half offensive profile    | 4.3     |
| 0x020B |  0x20B | File entry 2 | 1st half offensive game plan  | 4.3     |
| 0x0416 |  0x20B | File entry 3 | 1st half defensive profile    | 4.3     |
| 0x0621 |  0x20B | File entry 4 | 1st half defensive game plan  | 4.3     |
| 0x082C |  0x20B | File entry 5 | 2nd half offensive profile    | 4.3     |
| 0x0A37 |  0x20B | File entry 6 | 2nd half offensive game plan  | 4.3     |
| 0x0C42 |  0x20B | File entry 7 | 2nd half defensive profile    | 4.3     |
| 0x0E4D |  0x20B | File entry 8 | 2nd half defensive game plan  | 4.3     |
| 0x1058 |      9 | Trailer      | Home jersey and number colors | 4.2.1   |

#### 4.2.1 Trailer (9 bytes)

Starts at 0x1058 of the team record.

| Offset | Size | Type | Name               | Description                                                   |
| -----: | ---: | :--- | :----------------- | :------------------------------------------------------------ |
|   0x00 |    1 | u8   | Home jersey        | `0` light, `1` dark                                           |
|   0x01 |    4 | u32  | Dark number color  | Numbers on the dark jersey; color code, as in section 2.2.1   |
|   0x05 |    4 | u32  | Light number color | Numbers on the light jersey; color code, as in section 2.2.1  |

### 4.3 File Entry (0x20B bytes)

Starts at entry index × 0x20B of the team record.

| Offset |  Size | Type        | Name     | Description                                           |
| -----: | ----: | :---------- | :------- | :---------------------------------------------------- |
|  0x000 | 0x105 | char[0x105] | Folder   | NUL, `"SIERRA\FBPRO97"`, NUL; the same in every entry |
|  0x105 | 0x106 | char[0x106] | Filename | NUL-terminated filename (e.g. `OFF1.PRF`)             |

The folder is empty: byte 0x000 is NUL. `SIERRA\FBPRO97` after it is leftover text:

```
0x0000  00 SIERRA\FBPRO97 00 00 ...   folder   = (empty)
0x0105  OFF1.PRF 00 00 ...            filename = OFF1.PRF
```

Every team in every sampled old stock league holds the default filenames (section 5).

---

## 5. Defaults

The game's default entries and uniform. Every team of the sampled old stock leagues holds these entries:

| Entry | Filename   |
| ----: | :--------- |
|     1 | `OFF1.PRF` |
|     2 | `OFF.PLN`  |
|     3 | `DEF1.PRF` |
|     4 | `DEF.PLN`  |
|     5 | `OFF2.PRF` |
|     6 | `OFF.PLN`  |
|     7 | `DEF2.PRF` |
|     8 | `DEF.PLN`  |

Home jersey `1` dark; both number colors `3` pants.

---

## 6. Open Questions

- Whether a custom league can mix in stock entries
- Where the game looks for an old stock league's files
