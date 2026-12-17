# .pln - Front Page Sports Football Pro '98 Game Plan File Format

- **Owner:** FBPro98 Gameplan Library
- **Encoding:** Integers are little-endian; strings are in the Windows ANSI code page, one byte per character, unless noted.
- **Sources:** the PNFL's plans and the game's stock play files; field meanings from Sierra's source ([research notes](../research/sierra-source.md)).

---

## 1. File Layout

A `.pln` is three blocks in order: **G95** (offsets and play records), **J95** (summary counts), **S98** (stock map filename). Each block begins with a header: ID (4 bytes) + size (4 bytes). Size is the data length excluding the 8 bytes of ID + size.

```
G95  index + play records
  header  ID + size
  audible
  offsets  one per play slot (86)
  play records  one per filled slot, custom or stock
J95  summary counts
S98  stock map filename
pad  when needed
```

| Offset        |     Size | Name | Description                       | Section |
| :------------ | -------: | :--- | :-------------------------------- | :------ |
| 0x0000        |        8 | G95  | Header: ID + size                 | 2.1     |
| 0x0008        |        4 | G95  | Audible                           | 2.1     |
| 0x000C        |      172 | G95  | Play record offsets (u16 × 86)    | 2.2     |
| 0x00B8        | variable | G95  | Play records, packed back-to-back | 2.3, 3  |
| 8 + G95 size  |       15 | J95  | Header + 7 bytes of counts        | 4       |
| 23 + G95 size |       20 | S98  | Header + `"STOCK98.MAP\0"`        | 5       |
| 43 + G95 size |   0 or 1 | —    | Trailing parity pad, when needed  | 6       |

Sierra's source can also read an older layout with 32 normal slots, whose records are bare play paths. No sampled plan uses it.

---

## 2. Block: G95 — Index + Play Records

Starts at 0x0000.

### 2.1 Header (12 bytes)

Starts at 0x0000.

| Offset | Size | Type    | Name    | Description                                                          |
| -----: | ---: | :------ | :------ | :------------------------------------------------------------------- |
| 0x0000 |    4 | char[4] | ID      | `"G95:"`                                                             |
| 0x0004 |    4 | u32     | Size    | Data size in bytes (everything after this field)                     |
| 0x0008 |    4 | u8[4]   | Audible | Audible play indices for Up, Down, Left, Right; always `00 01 02 03` |

Total G95 block length = 8 + size. Any audible other than `00 01 02 03` is invalid. `00 01 02 03` is a new plan's default; audibles were dropped from the game, so it never changes.

### 2.2 Offsets Table (172 bytes)

Starts at 0x000C.

| Offset | Size | Type    | Name    | Description                             |
| -----: | ---: | :------ | :------ | :-------------------------------------- |
| 0x000C |  172 | u16[86] | Offsets | Play record offsets; `0x0000` = no play |

Always 86 entries, in both offensive and defensive game plans. Offsets are relative to byte 0x0C (end of G95 header). The first play record begins at byte 0xB8 (12 header + 172 offsets). Which play each offset points to is in section 3.

### 2.3 Play Record (variable size)

Records are packed from 0x00B8; each one is reached through the offsets table (section 2.2).

| Offset | Size | Type | Name             | Description                                                                               |
| -----: | ---: | :--- | :--------------- | :---------------------------------------------------------------------------------------- |
|   0x00 |    1 | u8   | Stock flag       | `0` = custom play, `1` = stock play                                                       |
|   0x01 |    1 | u8   | Play category    | Copy of the play file's byte 0x001E; values in ply.md section 3                           |
|   0x02 |    1 | u8   | Special category | Copy of the play file's byte 0x001F; `0x00` = normal, `0x01`–`0x0C` = special (section 3) |
|   0x03 |    1 | u8   | User category    | Copy of the play file's byte 0x0020; values in ply.md section 3                           |

The game plan defines no category values of its own. For a custom play the three bytes are a verbatim copy of bytes 0x001E–0x0020 of the referenced `.ply`, bits 7–6 included; every custom record in the PNFL 2049 plans matched its play file (1,835 of 1,835 on 2026-10-07). The values are defined once, in [ply.md section 3](ply.md#3-play-categories).

In a normal slot the three bytes are a copy of the `.ply`'s, refreshed every time the game loads the plan. In a special slot they are the plan's own, and the `.ply` must have the same special category.

A stock play has no `.ply`; its record copies the three category bytes stored with its play data in `STOCK98.DAT` (every sampled stock record matches). The stock specials and the clock plays hold play category = user category = `0x01` (offense) or `0x00` (defense) and their special category. `0x0B` (Run Clock) and `0x0C` (Stop Clock) appear only on the two offensive clock records and their stock data; no play file carries them.

Trailing fields after the 4-byte header depend on the stock flag:

If the stock flag is `0` (custom play):

| Offset |   Size | Type | Name     | Description                                                                                 |
| -----: | -----: | :--- | :------- | :------------------------------------------------------------------------------------------ |
|   0x04 | varies | cstr | Filename | NUL-terminated play file path in the Windows ANSI code page (cstr = bytes ending in `0x00`) |

A path is at most 260 characters. A path with no drive (second character not `:`) is relative to the game folder, as every sampled plan's paths are, e.g. `PNFL\Offense\RL\OR45RL01.ply`.

If the stock flag is `1` (stock play):

| Offset | Size | Type    | Name        | Description                                                                        |
| -----: | ---: | :------ | :---------- | :--------------------------------------------------------------------------------- |
|   0x04 |    8 | char[8] | Play name   | Fixed 8-byte name in the Windows ANSI code page (NUL-padded; 8 characters: no NUL) |
|   0x0C |    4 | u32     | Data offset | Offset of the stock play's data in `STOCK98.DAT`                                   |
|   0x10 |    2 | u16     | Data size   | Size of that data in bytes                                                         |

The name, offset and size are the play's entry in `STOCK98.MAP`, the stock play index named in S98 (section 5): every sampled stock record matches its entry. The index's entries tile `STOCK98.DAT` end to end, each one a play's data laid out as in a `.ply` after its 8-byte header.

---

## 3. Play Slots

Coaches assign plays to slots. The Game Plan Editor shows the normal slots as a 16 × 4 grid, 1-1 through 16-4, and the special slots on its Special Plays screen.

The offsets are fixed: offsets 0–63 always correspond to game plan slots 1-1 through 16-4, row-major, and offsets 64–85 always correspond to the special slots, keyed by special category (`0x01`–`0x0C`). Defensive game plans have no clock plays, so their offsets 84 and 85 are always `0x0000`.

An empty slot has its offset zeroed and contributes no play record. The play records are packed back-to-back in slot order, regardless of any empty slots. Normal and non-stock special slots are optional; the stock specials are always present (10 on defense, 12 on offense with the two clock plays).

The stock specials and the clock plays are always the fixed stock plays named below: the game rebuilds them by name, so the file's copies never matter. A custom play's `.ply` must exist, be for the plan's side of the ball, and have the slot's special category (`0x00` in a normal slot).

Profiles call a specific play by slot number ([prf.md](prf.md)), which is not the offsets index: `0`–`63` are the normal slots and `64`–`73` the non-stock special slots of special categories `0x01`–`0x0A`.

### 3.1 Offensive Game Plans (86 slots)

| Offsets | Count | Purpose                                         |
| :------ | ----: | :---------------------------------------------- |
| 0–63    |    64 | Normal slots 1-1–16-4 (special category `0x00`) |
| 64–85   |    22 | Special slots (special category `0x01`–`0x0C`)  |

Categories `0x01`–`0x0A` get two slots each, non-stock then stock; categories `0x0B` and `0x0C` get one stock slot each.

| Offsets | Special category | Category Name  | Version          | Stock play |
| :------ | :--------------- | :------------- | :--------------- | :--------- |
| 64–65   | `0x01`           | Field Goal/PAT | non-stock, stock | `FGPAT`    |
| 66–67   | `0x02`           | Kickoff        | non-stock, stock | `KICKOFF`  |
| 68–69   | `0x03`           | Punt           | non-stock, stock | `PUNT`     |
| 70–71   | `0x04`           | Onside Kick    | non-stock, stock | `ONSDKICK` |
| 72–73   | `0x05`           | Fake FG Run    | non-stock, stock | `FKFGRUN`  |
| 74–75   | `0x06`           | Fake FG Pass   | non-stock, stock | `FKFGPASS` |
| 76–77   | `0x07`           | Fake Punt Run  | non-stock, stock | `FKPNTRUN` |
| 78–79   | `0x08`           | Fake Punt Pass | non-stock, stock | `FKPNTPAS` |
| 80–81   | `0x09`           | Free Kick      | non-stock, stock | `FREEKICK` |
| 82–83   | `0x0A`           | Squib Kick     | non-stock, stock | `SQUIB`    |
| 84      | `0x0B`           | Run Clock      | stock            | `RUNCLOCK` |
| 85      | `0x0C`           | Stop Clock     | stock            | `STOPCLOK` |

### 3.2 Defensive Game Plans (84 slots)

| Offsets | Count | Purpose                                         |
| :------ | ----: | :---------------------------------------------- |
| 0–63    |    64 | Normal slots 1-1–16-4 (special category `0x00`) |
| 64–83   |    20 | Special slots (special category `0x01`–`0x0A`)  |

There are no defensive clock plays, so offsets 84 and 85 are always `0x0000`. Categories `0x01`–`0x0A` get two slots each, non-stock then stock.

| Offsets | Special category | Category Name          | Version          | Stock play |
| :------ | :--------------- | :--------------------- | :--------------- | :--------- |
| 64–65   | `0x01`           | Field Goal/PAT Defense | non-stock, stock | `FGPATD`   |
| 66–67   | `0x02`           | Kick Return            | non-stock, stock | `KICKRET`  |
| 68–69   | `0x03`           | Punt Return            | non-stock, stock | `PUNTRET`  |
| 70–71   | `0x04`           | Onside Return          | non-stock, stock | `ONSIDRET` |
| 72–73   | `0x05`           | Fake FG Run            | non-stock, stock | `FKFGRUND` |
| 74–75   | `0x06`           | Fake FG Pass           | non-stock, stock | `FKFGPASD` |
| 76–77   | `0x07`           | Fake Punt Run          | non-stock, stock | `FKPNTRND` |
| 78–79   | `0x08`           | Fake Punt Pass         | non-stock, stock | `FKPNTPSD` |
| 80–81   | `0x09`           | Free Kick Return       | non-stock, stock | `FREERET`  |
| 82–83   | `0x0A`           | Squib Return           | non-stock, stock | `SQUIBRET` |

---

## 4. Block: J95 — Summary Counts

Starts at 8 + G95 size.

### 4.1 Header (8 bytes)

Starts at 8 + G95 size.

| Offset | Size | Type    | Name | Description            |
| -----: | ---: | :------ | :--- | :--------------------- |
| 0x0000 |    4 | char[4] | ID   | `"J95:"`               |
| 0x0004 |    4 | u32     | Size | Data size (always `7`) |

### 4.2 Data (7 bytes)

Starts at 16 + G95 size.

| Offset | Size | Type | Name          | Description                            |
| -----: | ---: | :--- | :------------ | :------------------------------------- |
|     +0 |    1 | u8   | Profile type  | `0` = defense, `1` = offense           |
|     +1 |    2 | u16  | Custom plays  | Count of custom plays in normal slots  |
|     +3 |    2 | u16  | Stock plays   | Count of stock plays in normal slots   |
|     +5 |    2 | u16  | Special plays | Count of custom plays in special slots |

These counts must be recomputed from the G95 play records when writing.

---

## 5. Block: S98 — Stock Map Filename

Starts at 23 + G95 size.

### 5.1 Header (8 bytes)

Starts at 23 + G95 size.

| Offset | Size | Type    | Name | Description                                      |
| -----: | ---: | :------ | :--- | :----------------------------------------------- |
| 0x0000 |    4 | char[4] | ID   | `"S98:"`                                         |
| 0x0004 |    4 | u32     | Size | Data size in bytes (everything after this field) |

### 5.2 Data

Starts at 31 + G95 size.

ASCII `"STOCK98.MAP"` followed by a single NUL (`0x00`). Total data size: 12 bytes.

`STOCK98.MAP` is the index of the stock plays whose data the stock records point to (section 2.3).

---

## 6. File Size Parity

The pad, when present, starts at 43 + G95 size.

Total file size: **even** for offense, **odd** for defense. FbPro98's file-open dialog filters by parity. Either file is padded with a trailing `0x00` when its size would otherwise have the wrong parity.

---

## 7. Validity

A file is invalid when any of these holds:

- A bad block ID, size or offset
- A truncated play record
- No NUL on a custom play filename
- A byte outside the Windows ANSI code page in a custom play filename or a stock play name, or a NUL inside a stock play name
- A stock flag other than `0` or `1`
- Play category bytes that no category table recognizes (see ply.md section 3)
- A profile type other than `0` or `1`
- Audible bytes other than `00 01 02 03`
- J95 counts that don't match the play records
- S98 data other than `"STOCK98.MAP\x00"`
- File-size parity wrong for the profile type

---

## 8. Open Questions

- Whether the game reads the S98 name to pick its stock play files: Sierra's source never mentions the block
