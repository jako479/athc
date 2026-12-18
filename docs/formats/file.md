# FILE.DAT - Front Page Sports Football Pro '98 Resource Archive Format

- **Owner:** none yet
- **Encoding:** Integers little-endian; text in the Windows ANSI code page, one byte per character, NUL-terminated. Not masked. Shapes and screens are packed (section 6).

`FILE.DAT` is the game's archive of on-field art: the end zone names and field logos, screens, palettes, fonts, button layouts and scripts. It sits in the game folder (one copy, not per league). Sample: `E:\SIERRA\FbPro98\FILE.DAT` (319 members, 3,690,072 bytes, dated 1997-09-29).

---

## 1. File Layout

A 6-byte header, an index of 8-byte entries, then the members back to back.

| Offset            |     Size | Type       | Name    | Description                                     | Section |
| :---------------- | -------: | :--------- | :------ | :---------------------------------------------- | :------ |
| 0x0000            |        4 | u8[4]      | Key     | The four name positions the name hash uses      | 2       |
| 0x0004            |        2 | u16        | Count   | Number of members n; `319`                      | 2       |
| 0x0006            | 8(n + 1) | Entry[n+1] | Index   | One entry per member, then an end entry         | 3       |
| 0x0006 + 8(n + 1) |          | u8[]       | Members | The members, in index order, no gaps or padding | 4       |

In the sample the index ends at 0x0A06, where the first member starts; the last member ends at the file's last byte.

---

## 2. Header (6 bytes)

Starts at 0x0000.

| Offset | Size | Type  | Name  | Description                                                                  |
| -----: | ---: | :---- | :---- | :--------------------------------------------------------------------------- |
| 0x0000 |    4 | u8[4] | Key   | `00 01 05 07`: the name characters the hash packs, by position (section 3.1) |
| 0x0004 |    2 | u16   | Count | Number of members; `319`                                                     |

---

## 3. Index (8 bytes per entry)

Starts at 0x0006: Count + 1 entries.

| Offset | Size | Type | Name   | Description                                                   |
| -----: | ---: | :--- | :----- | :------------------------------------------------------------ |
|   0x00 |    4 | u32  | Hash   | The member's name, hashed (section 3.1); `0` in the end entry |
|   0x04 |    4 | u32  | Offset | Where the member starts, from the start of the file           |

- A member's name is not stored, only its hash.
- A member has no size field: it ends where the next entry's member starts.
- The end entry has hash `0` and the file size as its offset (`0x00384E58`), so it gives the last member its end.
- The entries are in ascending hash order, and the offsets ascend with them, so the members lie in hash order too.

### 3.1 Name Hash

The hash of a name of up to 12 characters, such as `GFTEXT1.SHP`:

1. AND each character with `0x5F`. This folds lowercase onto uppercase; it also changes digits and the dot (`1` becomes `0x11`, `.` becomes `0x0E`).
2. Sum: the characters added up. Xor: the characters XORed together.
3. Product: Sum × Xor, kept to 16 bits and read as signed.
4. Packed: the characters at the four Key positions, first Key byte highest: with the Key `00 01 05 07`, character 0 × 0x1000000 + character 1 × 0x10000 + character 5 × 0x100 + character 7. A position past the end of the name counts as `0`.
5. Hash = Packed + Product, kept to 32 bits.

`GFTEXT1.SHP`: Sum is `0x02DC`, Xor is `0x48`, Product is `0xCDE0` (−12,832), Packed is `0x4746540E` (`G`, `F`, `T`, `.`), so the hash is `0x474621EE`, entry 57 of the sample.

- The top two bytes of a hash are the name's first two letters, give or take a carry from the low half (`GF` reads `0x4746`, `FL` reads `0x464B` or `0x464C`).
- The hash is weak: names with the same letters in another order often share it (`NFLPA.SCX` and `NFPAL.SCX`).

---

## 4. Members

The 319 members by kind. A member's kind shows in its first bytes.

| Kind       | Count | Starts with       | Holds                            | Section |
| :--------- | ----: | :---------------- | :------------------------------- | :------ |
| Shape file |   144 | `SHP:`            | One or more images               | 5       |
| Palette    |   113 | `PAL:`            | 256 colours                      | 7       |
| Script     |    23 | bytes 4-5 `11 11` | An animation script              | 11      |
| Screen     |    15 | `SCR:`            | One full-screen image            | 9       |
| Box layout |    14 | no tag            | Rectangles of a screen's buttons | 12      |
| Font       |     4 | `FNT:`            | Glyphs                           | 10      |
| Other      |     6 | no tag, or `DAT:` | Raw images and tables            | 13      |

The members by use:

| Members                                                                 | Kind                 | Holds                                                         |
| :---------------------------------------------------------------------- | :------------------- | :------------------------------------------------------------ |
| `GFTEXT0.SHP`-`GFTEXT30.SHP`, `MFTEXT…`, `SFTEXT…`                      | 93 shape files       | Field art: end zone names and logos (section 8)               |
| `GFTEXT0.PAL`-`GFTEXT30.PAL`, `MFTEXT…`, `SFTEXT…`                      | 93 palettes          | The field art's colours                                       |
| `A7-26.SHP`                                                             | Shape file           | Two unpacked shapes, 256 × 64 and 256 × 128                   |
| `GRASS.64K`, `BACKPAGE.64K`, `SKY.64K`                                  | Other                | Raw images (section 13)                                       |
| `CROWD.DAT`, `ARCADE.TBL`, `CAMS.CFG`                                   | Other                | Tables (section 13)                                           |
| `ARCADE.PAL`                                                            | Palette              |                                                               |
| `CHAT`, `DETAIL`, `GAMESET`, `SIMULATE`, `NFL`, `NFLPA`: `.SCX`, `.PAL` | 6 screens, 6 palettes | Screens; `NFL` is the NFL shield, `NFLPA` the Players Inc logo |
| `GRASHEAD.SCX`, `GRASTAIL.SCX`, `MUD…`, `SNOW…`, `TURF…`                | 8 screens            | Coin toss, heads and tails, per field surface                 |
| `CTGRASS.PAL`, `CTMUD.PAL`, `CTSNOW.PAL`, `CTTURF.PAL`                  | 4 palettes           | Coin toss colours                                             |
| `CAMS.BOX`, `CAMSASS.BOX`, `CHAT.BOX`, `CTDB2.BOX`, `KICK.BOX`, `PLAYSEL.BOX`, `PLIST.BOX`, `SUB.BOX`, `VCR.BOX`, `VCRDISK.BOX`, `ADVSUB1.DAT`, `ADVSUB2.DAT`, `DETAIL.DAT`, `GAMESET.DAT` | 14 box layouts | Button rectangles of the screens |
| `CAMS.SHP`, `CURSOR.SHP`, `GADGETS.SHP`, `GAMESET.SHP`, `KGADGETS.SHP`, `MSG.SHP`, `PLAYSEL.SHP`, `VCR.SHP`, `VCRDISK.SHP` | 9 shape files | Buttons, cursors and panels |
| `FBHUGE.FON`, `FBMEDIUM.FON`, `FBSMALL.FON`                             | 3 fonts              |                                                               |
| `FLDGOAL.TTX`, `PLAYSEL.TTX`                                            | 2 scripts            | They name the flag shapes below                               |
| `FLAG0.SHP`-`FLAG315.SHP`, `FLAGS0.SHP`-`FLAGS315.SHP`                  | 16 shape files       | A flag at eight angles, 45 apart, in two sizes; 5 shapes each |
| `FLAGSLO.SHP`, `FGFLGSLO.SHP`                                           | 2 shape files        | 5 shapes each                                                 |
| `FLDGOAL.PAL`                                                           | Palette              |                                                               |
| `RFDELAY.SHP`, `RFFSTRT`, `RFGRND`, `RFHOLD`, `RFILHA`, `RFILPAS`, `RFINCPS`, `RFINLBL`, `RFMOSHN`, `RFOFFSD`, `RFPFOUL`, `RFPSINT`, `RFRSTL`, `RFRSTR`, `RFSFTY`, `RFTDWN`, `RFTMOUT` | 17 shape files | Referee signals, 8 to 33 shapes each |
| `RFGRASS.SHP`, `RFMUD.SHP`, `RFSNOW.SHP`, `RFTURF.SHP`                  | 4 shape files        | One 136 × 107 shape each; every referee script names all four |
| `RFDELAY.TTX`, `RFFRSTL`, `RFFRSTR`, `RFFSTRT`, `RFGOOD`, `RFGRND`, `RFHOLD`, `RFILHA`, `RFILPAS`, `RFINLBL`, `RFMOSHN`, `RFNOGOOD`, `RFOFFSD`, `RFPFOUL`, `RFPSINT`, `RFSFTY`, `RFTDWN`, `RFTMOUT` | 18 scripts | Referee signal animations |
| `REF.PAL`, `REFGRASS.PAL`, `REFMUD.PAL`, `REFSNOW.PAL`, `REFATURF.PAL`  | 5 palettes           | Referee colours per field surface                             |
| 10 unnamed members                                                      |                      | Below                                                         |

Only the grass field art, `NFL.SCX`, `NFLPA.SCX` and the unnamed screen were viewed; what the other members hold is read from their names.

Names: the archive stores none, so each name above was found elsewhere and confirmed by its hash being in the index.

- 242 names are in the text of the game's program files, as written (`cursor.shp`) or built from a pattern there (`%cFTEXT%d.SHP`, the coin toss screens, `advsubx.dat`, a `.ttm` name stored as `.TTX`).
- 53 are bitmap names inside the archive's own scripts (`FLAG0.BMP`), stored as `.SHP`, and the scripts of the same names.
- 14 are guesses that fit the hash: `CTDB2.BOX`, `FLDGOAL.PAL`, `NFL.PAL`, `NFL.SCX`, `NFLPA.PAL`, `NFLPA.SCX`, `REF.PAL`, `RFFRSTL.TTX`, `RFFRSTR.TTX`, `RFGOOD.TTX`, `RFNOGOOD.TTX`, `SIMULATE.PAL`, `SKY.64K`, `VCRDISK.SHP`.

The 10 unnamed members:

| Hash         | Offset   |    Size | Kind       | Holds                                                    |
| :----------- | :------- | ------: | :--------- | :------------------------------------------------------- |
| `0x42413D02` | 0x0165BB |   7,711 | Shape file | One 136 × 107 shape, the size of `RFGRASS.SHP`           |
| `0x4C4F38AB` | 0x14C6F1 |   3,794 | Font       | 96 glyphs, 8 rows high                                   |
| `0x4C4F5D9C` | 0x14D5C3 |     184 | Shape file | 2 shapes, up to 104 × 10                                 |
| `0x4F4FC7DC` | 0x24B33F |     784 | Palette    |                                                          |
| `0x52463CDC` | 0x26B704 |     616 | Script     | Names `RFFSTRT.BMP`, 40 frames                           |
| `0x52467CB3` | 0x28ADE0 |     316 | Script     | Names `RFOFFSD.BMP`, 16 frames                           |
| `0x5246B3AD` | 0x2A38DB |     416 | Script     | Names `RFTMOUT.BMP`, 25 frames                           |
| `0x53508400` | 0x349FD0 |     784 | Palette    |                                                          |
| `0x54524C2F` | 0x34A460 | 108,638 | Screen     | The NFL shield on black                                  |
| `0x5452864E` | 0x364CBE |     784 | Palette    | That screen's colours                                    |

---

## 5. Shape File (`SHP:`)

One or more images. 144 members, 790 shapes.

| Offset    | Size | Type    | Name    | Description                                          | Section |
| :-------- | ---: | :------ | :------ | :--------------------------------------------------- | :------ |
| 0x00      |    4 | char[4] | Tag     | `SHP:`                                               |         |
| 0x04      |    4 | u32     | Size    | Bytes after this field: the member size − 8          |         |
| 0x08      |   4k | u32[k]  | Offsets | Where each of the k shapes starts, counted from 0x08 |         |
| 0x08 + 4k |    4 | u32     | End     | `0`: ends the offset list                            |         |
| 0x0C + 4k |      | Shape[] | Shapes  | The shapes, back to back in offset order             | 5.1     |

The shape count k is not stored; the offsets run to the `0`. The first offset is 4 × (k + 1), the list's own size.

### 5.1 Shape

| Offset | Size | Type | Name   | Description                                              |
| -----: | ---: | :--- | :----- | :------------------------------------------------------- |
|   0x00 |    1 | u8   | Flags  | Bit 0 set: the pixels are packed (section 6); `0` or `1` |
|   0x01 |    1 | u8   | Unused | `0`                                                      |
|   0x02 |    2 | u16  | Width  | Pixels per row                                           |
|   0x04 |    2 | u16  | Height | Rows                                                     |
|   0x06 |    2 | u16  | Size   | Width × Height: the pixel bytes once unpacked            |
|   0x08 |      | u8[] | Pixels | Packed data, or Size bytes when Flags is `0`             |

Pixels: one byte per pixel, a palette index, rows top to bottom, left to right. A packed shape has no stored length; it ends where the next shape starts.

778 shapes are packed. The 12 unpacked ones are both of `A7-26.SHP`, the 7 of `MSG.SHP`, 2 of `CAMS.SHP` and 1 of `PLAYSEL.SHP`.

---

## 6. Packed Data

The packing of shape pixels and screen strips, an LZSS scheme: bytes are stored as they are or copied from the output already written.

| Offset | Size | Type | Name   | Description                                   |
| -----: | ---: | :--- | :----- | :-------------------------------------------- |
|   0x00 |    2 | u16  | Groups | Number of full groups, 8 items each           |
|   0x02 |    1 | u8   | Rest   | Items in one last, short group; `0`-`7`       |
|   0x03 |      | u8[] | Groups | The groups, back to back                      |

Group: one flag byte, then its items. The flag bits are read from bit 7 down, one per item.

- Bit `0`: the item is one byte, copied to the output.
- Bit `1`: the item is a u16. Its low 4 bits + 3 are a length, `3`-`18`; its high 12 bits + 1 are a distance, `1`-`4096`. Copy length bytes from distance bytes back in the output, one at a time, so a copy may run into the bytes it has just written.

The short last group is there only when Rest is not `0`; it has a flag byte too, and uses its top Rest bits.

---

## 7. Palette (`PAL:`, 784 bytes)

256 colours. All 113 members are 784 bytes with the same 16-byte head.

| Offset | Size | Type       | Name    | Description                                                         |
| -----: | ---: | :--------- | :------ | :------------------------------------------------------------------ |
|   0x00 |    4 | char[4]    | Tag     | `PAL:`                                                              |
|   0x04 |    4 | u32        | Size    | `0x80000308`: 776 bytes follow; the top bit marks a chunk of chunks |
|   0x08 |    4 | char[4]    | Tag     | `VGA:`                                                              |
|   0x0C |    4 | u32        | Size    | `768`                                                               |
|   0x10 |  768 | u8[256][3] | Colours | Red, green, blue per colour, each `0`-`63`                          |

A colour is 6 bits per part, the VGA range: `63 63 63` is white.

---

## 8. Field Art

The art drawn on the field: a shape file and a palette per team and field surface, named `<surface>FTEXT<id>.SHP` and `.PAL`.

- Surface: `G` grass, `M` mud, `S` snow. There is no set for artificial turf.
- Id: `0`-`30`. `1`-`30` are the NFL teams in the numbering a `.pyr` uses for a player's NFL team (pyr.md section 4) and a `.lge` team's NFL team id uses (lge.md section 5); `0` is a field with no team.
- Every shape is 256 pixels wide and packed.
- Pixels are `0` or `144`-`191`, apart from a few of `192` and `208`. `0` fills the area around the art; the rest are colours of the member's palette.

The grass set. Each shape is listed as its height and what it shows; the first shape is the end zone name except for the Patriots:

| Id | Team       | Shapes                                                            |
| -: | :--------- | :---------------------------------------------------------------- |
|  0 | none       | 31 `FRONT PAGE SPORTS`; 83 NFL shield                             |
|  1 | Bills      | 67 name; 59 AFC logo; 83 NFL shield                               |
|  2 | Colts      | 81 name; 64 NFL shield on an oval; 83 NFL shield; 59 AFC logo     |
|  3 | Dolphins   | 129 logo with name                                                |
|  4 | Patriots   | 27 AFC logo; 83 NFL shield; 131 logo with name                    |
|  5 | Jets       | 82 name; 83 NFL shield                                            |
|  6 | Bengals    | 34 name; 83 NFL shield                                            |
|  7 | Ravens     | 106 logo with name; 83 NFL shield                                 |
|  8 | Oilers     | 69 name; 27 AFC logo; 83 NFL shield                               |
|  9 | Jaguars    | 132 logo with name; 83 NFL shield                                 |
| 10 | Steelers   | 72 name; 83 NFL shield; 132 helmet                                |
| 11 | Broncos    | 39 name                                                           |
| 12 | Chiefs     | 59 name; 82 arrowhead logo; 82 the same, mirrored; 83 NFL shield  |
| 13 | Raiders    | 50 name; 83 NFL shield                                            |
| 14 | Chargers   | 54 name; 83 NFL shield                                            |
| 15 | Seahawks   | 51 name; 83 NFL shield                                            |
| 16 | Cowboys    | 46 name; 131 helmet; 131 the same, mirrored; 83 NFL shield        |
| 17 | Giants     | 88 name; 83 NFL shield                                            |
| 18 | Eagles     | 112 logo with name; 56 NFC logo; 83 NFL shield                    |
| 19 | Cardinals  | 36 name; 83 NFL shield                                            |
| 20 | Redskins   | 43 name; 132 helmet; 132 the same, mirrored; 83 NFL shield        |
| 21 | Bears      | 38 name; 131 helmet; 83 NFL shield; 56 NFC logo                   |
| 22 | Lions      | 130 name; 64 NFL shield on an oval; 83 NFL shield; 95 lion logo   |
| 23 | Packers    | 77 name; 83 NFL shield                                            |
| 24 | Vikings    | 52 name; 86 horn logo; 86 the same, mirrored; 83 NFL shield       |
| 25 | Buccaneers | 71 name                                                           |
| 26 | Rams       | 46 name; 83 NFL shield                                            |
| 27 | Falcons    | 60 name; 86 falcon logo; 86 the same, mirrored; 83 NFL shield     |
| 28 | Panthers   | 67 name; 83 NFL shield                                            |
| 29 | Saints     | 61 name; 131 helmet; 131 the same, mirrored; 83 NFL shield        |
| 30 | 49ers      | 87 name; 41 `SF` oval logo; 83 NFL shield; 56 NFC logo            |

The mud and snow sets hold the same number of shapes per id, in the same sizes give or take 3 rows (the snow NFL shield is 82 rows), with palettes of their own; they were not viewed.

---

## 9. Screen (`SCR:`)

One image, packed in strips. All 15 members are 640 × 480, in 48 strips.

| Offset | Size | Type    | Name   | Description                                           |
| -----: | ---: | :------ | :----- | :---------------------------------------------------- |
|   0x00 |    4 | char[4] | Tag    | `SCR:`                                                |
|   0x04 |    4 | u32     | Size   | Bytes after this field: the member size − 8           |
|   0x08 |    4 | u32     | Width  | Pixels per row; `640`                                 |
|   0x0C |    4 | u32     | Height | Rows; `480`                                           |
|   0x10 |      | Strip[] | Strips | 10 rows each, top to bottom; the last holds the rest  |

Strip:

| Offset | Size | Type | Name   | Description                                                   |
| -----: | ---: | :--- | :----- | :------------------------------------------------------------ |
|   0x00 |    4 | u32  | Packed | Bytes of packed data that follow                              |
|   0x04 |      | u8[] | Data   | Packed data (section 6); unpacks to Width × 10 pixel bytes    |

Pixels are palette indexes, as in a shape. The palette is a member of its own (`CHAT.SCX` with `CHAT.PAL`).

---

## 10. Font (`FNT:`)

Glyph images for a run of character codes. Offsets below count from 0x08, after the tag and size.

| Offset | Size | Type    | Name          | Description                                                          |
| :----- | ---: | :------ | :------------ | :------------------------------------------------------------------- |
| 0x00   |    4 | char[4] | Tag           | `FNT:`                                                               |
| 0x04   |    4 | u32     | Size          | Bytes after this field: the member size − 8                          |
| 0x08   |    4 | u32     | Offsets start | Where the glyph offsets start; `18`                                  |
| 0x0C   |    4 | u32     | Widths start  | Where the glyph widths start: 18 + 2 × Count                         |
| 0x10   |    4 | u32     | Glyphs start  | Where the glyph data starts: 18 + 3 × Count                          |
| 0x14   |    1 | u8      | Type          | `1`: one bit per pixel; `3`: one byte per pixel                      |
| 0x15   |    1 | u8      | Unknown       | `12`, `7`, `0`, `7` in the four fonts                                |
| 0x16   |    1 | u8      | First         | Character code of the first glyph; `32`, or `0` in `FBMEDIUM.FON`    |
| 0x17   |    1 | u8      | Count         | Number of glyphs                                                     |
| 0x18   |    1 | u8      | Max width     | The widest glyph, in pixels; one more than that in `FBMEDIUM.FON`    |
| 0x19   |    1 | u8      | Height        | Rows per glyph                                                       |
| 0x1A   |   2n | u16[n]  | Offsets       | Where each glyph starts, counted from Glyphs start                   |
|        |    n | u8[n]   | Widths        | Each glyph's width in pixels                                         |
|        |      | u8[]    | Glyphs        | The glyphs, back to back                                             |

A glyph is Height rows. Type `1`: each row is the width rounded up to whole bytes. Type `3`: each row is width bytes.

| Font           | Type | First | Count | Max width | Height |
| :------------- | ---: | ----: | ----: | --------: | -----: |
| `FBHUGE.FON`   |    3 |    32 |    57 |        49 |     33 |
| `FBMEDIUM.FON` |    1 |     0 |   127 |        13 |     15 |
| `FBSMALL.FON`  |    1 |    32 |    96 |        12 |     11 |
| `0x4C4F38AB`   |    3 |    32 |    96 |         6 |      8 |

---

## 11. Script (`.TTX`)

An animation script: a 4-byte head, then commands to the member's end. 23 members.

| Offset | Size | Type      | Name     | Description                                      |
| -----: | ---: | :-------- | :------- | :----------------------------------------------- |
|   0x00 |    2 | u16       | Frames   | Number of `0x0FF0` commands in the script        |
|   0x02 |    2 | u16       | Size     | Bytes after this field: the member size − 4      |
|   0x04 |      | Command[] | Commands | Back to back                                     |

Command: a u16 code, then its arguments. The code's low 4 bits give the argument count.

- `0`-`4`: that many s16 arguments.
- `15`: one text argument, NUL-terminated, then one more byte when its length, NUL included, is odd.

The codes in the sample:

| Code     | Arguments | Uses | Seen                                                        |
| :------- | :-------- | ---: | :---------------------------------------------------------- |
| `0x0020` | none      |    3 |                                                             |
| `0x0080` | none      |    3 |                                                             |
| `0x0110` | none      |   48 |                                                             |
| `0x0FF0` | none      |  783 | Ends a frame: Frames counts these                           |
| `0x1021` | 1         |   59 |                                                             |
| `0x1051` | 1         |  129 | `0`-`4`; seen before a `0xF02F`                             |
| `0x1111` | 1         |  217 | Every script starts with one                                |
| `0x1201` | 1         |   88 |                                                             |
| `0x2002` | 2         |    9 | `0 0`                                                       |
| `0x2022` | 2         |    2 |                                                             |
| `0x4204` | 4         |   21 |                                                             |
| `0xA104` | 4         |   55 |                                                             |
| `0xA504` | 4         |  928 | The most used                                               |
| `0xC02F` | text      |   19 | `FB.SX`                                                     |
| `0xC031` | 1         |   25 |                                                             |
| `0xC041` | 1         |    2 |                                                             |
| `0xC051` | 1         |   32 |                                                             |
| `0xC061` | 1         |    2 |                                                             |
| `0xF02F` | text      |  127 | A bitmap name, `FLAG0.BMP`: the shape file `FLAG0.SHP`      |

`FLDGOAL.TTX` also names `FDGOAL1.BMP`, `FDGOAL2.BMP`, `FGADGETS.BMP` and `FGBALL.BMP`; the archive has no member of those names with `.SHP`.

---

## 12. Box Layout

The rectangles of a screen's buttons and panels. No tag and no count: n boxes, then in most members one 4-byte entry per box.

| Offset | Size | Type     | Name    | Description                                             |
| :----- | ---: | :------- | :------ | :------------------------------------------------------ |
| 0x00   |   8n | Box[n]   | Boxes   | x, y, width, height: four s16 each                      |
| 8n     |   4n | u8[n][4] | Entries | One per box; not decoded. Absent in the 8-byte members  |

The count comes from the member size:

| Members                                                                         | Bytes per box | Boxes                              |
| :------------------------------------------------------------------------------ | ------------: | :--------------------------------- |
| `CAMS.BOX`, `CAMSASS.BOX`, `CHAT.BOX`, `PLIST.BOX`, `SUB.BOX`, `VCR.BOX`, `VCRDISK.BOX` |      12 | 16, 12, 18, 23, 32, 13, 24         |
| `ADVSUB1.DAT`, `ADVSUB2.DAT`, `DETAIL.DAT`, `GAMESET.DAT`                       |            12 | 18, 18, 25, 35                     |
| `CTDB2.BOX`, `KICK.BOX`                                                         |             8 | 8, 8                               |
| `PLAYSEL.BOX`                                                                   |               | 2,704 bytes: fits neither          |

The first box is often the whole screen, `0 0 640 480`. Values are signed: `SUB.BOX` holds `-3` and `-34`.

---

## 13. Other Members

Not decoded past what is listed.

| Member         |   Size | Holds                                                                     |
| :------------- | -----: | :------------------------------------------------------------------------ |
| `GRASS.64K`    | 65,536 | Raw bytes, no head; 256 × 256                                             |
| `BACKPAGE.64K` | 64,000 | Raw bytes, no head                                                        |
| `SKY.64K`      | 51,200 | Raw bytes, no head; starts with a run of `0xE0`                           |
| `ARCADE.TBL`   | 38,609 | `DAT:`, a u32 size (the member size − 8), then a list of ascending u32s   |
| `CAMS.CFG`     |  1,286 | A table; the game folder has a `CAMS.CFG` file of its own too             |
| `CROWD.DAT`    |     20 | Ten u16s: `8`, `0`, `16`, `32`, `48`, `0x230`, `0x430`, `0x630`, `0x830`, `0xA30` |

---

## 14. Open Questions

- Where the game draws each field art shape (end zone, midfield, elsewhere), and which team's id picks the member
- The mud and snow field art: not viewed
- Byte 0x15 of a font, and the bit order of a one-bit glyph row
- What each script code does, past `0x0FF0` and `0xF02F`
- The 4-byte entries of a box layout, and the layout of `PLAYSEL.BOX`
- The layouts of the `.64K` images, `ARCADE.TBL`, `CAMS.CFG` and `CROWD.DAT`
- The names of the 10 unnamed members, and whether the 14 guessed names are right
