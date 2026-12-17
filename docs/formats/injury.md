# injury.dat - Front Page Sports Football Pro '98 Injury Names Format

- **Owner:** FBPro98 Injury Library
- **Encoding:** Integers little-endian; strings in the Windows ANSI code page, one byte per character, NUL-terminated. Not masked.

`injury.dat` is the game's list of injury names. It sits in the game folder (one copy, not per league). A player's injury in a `.pyr` holds an index into this list (pyr.md section 6). Sample: `E:\SIERRA\FbPro98\injury.dat` (34 strings, 560 bytes). `msg.dat`, the game's messages, has the same layout (49 strings, 2,440 bytes).

---

## 1. File Layout

A 4-byte header, a table of string offsets, then the strings back to back.

| Offset      | Size | Type   | Name        | Description                                   | Section |
| :---------- | ---: | :----- | :---------- | :-------------------------------------------- | :------ |
| 0x0000      |    2 | u16    | Size        | Bytes after this field: the file size − 2     | 2       |
| 0x0002      |    2 | u16    | Group count | `1`                                           | 2       |
| 0x0004      |   2n | u16[n] | Offsets     | Each string's start, counted from 0x0002      | 3       |
| 0x0004 + 2n |      | char[] | Strings     | NUL-terminated, back to back, in offset order | 4       |

The string count n is not stored; the first offset gives it (section 3).

---

## 2. Header (4 bytes)

Starts at 0x0000.

| Offset | Size | Type | Name        | Description                                                    |
| -----: | ---: | :--- | :---------- | :------------------------------------------------------------- |
| 0x0000 |    2 | u16  | Size        | Bytes after this field: the file size − 2; `558` in the sample |
| 0x0002 |    2 | u16  | Group count | `1`: the file's strings form one group                         |

---

## 3. Offset Table (2n bytes)

Starts at 0x0004: n u16 offsets, one per string, in string order. Each is the string's start counted from 0x0002, so string k starts at 0x0002 + offset k.

- The first offset is 2 + 2n, the table's end, so it gives n: (first offset − 2) / 2.
- Offset k + 1 is offset k + the length of string k + 1 (its NUL).

In the sample the first offset is `0x0046` (70), so n = 34 and string 0 starts at 0x0048.

---

## 4. Strings

Right after the offset table, back to back in offset order. Each ends in one NUL; the last NUL is the file's last byte. No gaps, no padding, no leftover text.

---

## 5. The Injury Names

The sample's 34 strings. Offset is the table's value; File offset is where the string starts. Index 33 is empty, the file's last byte.

| Index | Offset | File offset | String                  |
| ----: | -----: | ----------: | :---------------------- |
|     0 | 0x0046 |      0x0048 | `Mild concussion`       |
|     1 | 0x0056 |      0x0058 | `Sprained ankle`        |
|     2 | 0x0065 |      0x0067 | `Broken ankle`          |
|     3 | 0x0072 |      0x0074 | `Ruptured tendon`       |
|     4 | 0x0082 |      0x0084 | `Sprained wrist`        |
|     5 | 0x0091 |      0x0093 | `Broken thumb`          |
|     6 | 0x009E |      0x00A0 | `Broken collarbone`     |
|     7 | 0x00B0 |      0x00B2 | `Broken hand`           |
|     8 | 0x00BC |      0x00BE | `Sore back`             |
|     9 | 0x00C6 |      0x00C8 | `Strained back`         |
|    10 | 0x00D4 |      0x00D6 | `Ruptured disk`         |
|    11 | 0x00E2 |      0x00E4 | `Strained chest muscle` |
|    12 | 0x00F8 |      0x00FA | `Fractured rib`         |
|    13 | 0x0106 |      0x0108 | `Torn ligaments`        |
|    14 | 0x0115 |      0x0117 | `Sore ankle`            |
|    15 | 0x0120 |      0x0122 | `Strained hamstring`    |
|    16 | 0x0133 |      0x0135 | `Fractured femur`       |
|    17 | 0x0143 |      0x0145 | `Hip pointer`           |
|    18 | 0x014F |      0x0151 | `Hip fracture`          |
|    19 | 0x015C |      0x015E | `Dislocated hip`        |
|    20 | 0x016B |      0x016D | `Sore knee`             |
|    21 | 0x0175 |      0x0177 | `Hyper-extended knee`   |
|    22 | 0x0189 |      0x018B | `Knee-cartilage injury` |
|    23 | 0x019F |      0x01A1 | `Turf toe`              |
|    24 | 0x01A8 |      0x01AA | `Strained calf`         |
|    25 | 0x01B6 |      0x01B8 | `Broken leg`            |
|    26 | 0x01C1 |      0x01C3 | `Sore neck`             |
|    27 | 0x01CB |      0x01CD | `Neck strain`           |
|    28 | 0x01D7 |      0x01D9 | `Neck sprain`           |
|    29 | 0x01E3 |      0x01E5 | `Ruptured neck disk`    |
|    30 | 0x01F6 |      0x01F8 | `Bruised shoulder`      |
|    31 | 0x0207 |      0x0209 | `Dislocated shoulder`   |
|    32 | 0x021B |      0x021D | `Torn rotator cuff`     |
|    33 | 0x022D |      0x022F | (empty)                 |

A `.pyr` injury byte n names string n (pyr.md section 6). Checked against Denver's injury screen: 20 `Sore knee`, 22 `Knee-cartilage injury`, 25 `Broken leg`. The longest names are 21 characters (`Strained chest muscle`, `Knee-cartilage injury`); all are ASCII.

---

## 6. Open Questions

- The layout with more than one group: every sampled file has one
- String 0 (`Mild concussion`) and the other indexes not yet seen on the injury screen
