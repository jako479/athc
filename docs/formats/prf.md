# .prf - Front Page Sports Football Pro '98 Coaching Profile File Format

- **Owner:** FBPro98 Profile Library
- **Encoding:** Integers little-endian; strings in the Windows ANSI code page, one byte per character, unless noted.
- **Sources:** the PNFL's profiles; the field names and meanings from Sierra's source ([research notes](../research/sierra-source.md)) and the game's manual.

---

## 1. Container Overview

```
F95  coaching profile data
  substitution settings
  category weights
  field goal range
  PAT category weights
  use audibles
I95  profile metadata
trailer
```

| Offset |   Size | Name    | Description                                          | Section |
| -----: | -----: | :------ | :--------------------------------------------------- | :------ |
| 0x0000 | 0x3CA5 | F95     | Coaching profile data: 8-byte header + 0x3C9D bytes  | 2       |
| 0x3CA5 |   0x12 | I95     | Profile metadata: 8-byte header + 10 bytes           | 3       |
| 0x3CB7 | 1 or 2 | Trailer | 1 byte for offense, 2 bytes for defense              | 5       |

Each block: ID (4 bytes) + size (4 bytes) + data, where size excludes the 8-byte header.

A profile can also be saved with an embedded game plan (a G95 + S98 pair before I95); see section 4.

---

## 2. Block: F95 — Coaching Profile Data

Starts at 0x0000; the data offsets in 2.2-2.6 count from the first data byte at 0x0008.

### 2.1 Header (8 bytes)

| Offset | Size | Type    | Name | Description                                       |
| -----: | ---: | :------ | :--- | :------------------------------------------------ |
| 0x0000 |    4 | char[4] | ID   | `"F95:"`                                          |
| 0x0004 |    4 | u32     | Size | Data size in bytes (always `0x3C9D` = 15517 dec.) |

Data layout: substitutions → category weights → FG range → PAT category weights → use audibles.

### 2.2 Substitution Settings (32 bytes, data offset 0x00)

8 position groups × paired out percent / in percent. All 32 bytes physically present in both offense and defense profiles. Within a group: 0 ≤ out ≤ in ≤ 100.

| Offset | Size | Type | Name                    | Description        | Editable in |
| -----: | ---: | :--- | :---------------------- | :----------------- | :---------- |
|   0x00 |    2 | u16  | Offensive linemen out % | Fatigue threshold  | Offense     |
|   0x02 |    2 | u16  | Offensive linemen in %  | Recovery threshold | Offense     |
|   0x04 |    2 | u16  | Quarterbacks out %      | Fatigue threshold  | Offense     |
|   0x06 |    2 | u16  | Quarterbacks in %       | Recovery threshold | Offense     |
|   0x08 |    2 | u16  | Running backs out %     | Fatigue threshold  | Offense     |
|   0x0A |    2 | u16  | Running backs in %      | Recovery threshold | Offense     |
|   0x0C |    2 | u16  | Receivers out %         | Fatigue threshold  | Offense     |
|   0x0E |    2 | u16  | Receivers in %          | Recovery threshold | Offense     |
|   0x10 |    2 | u16  | Defensive linemen out % | Fatigue threshold  | Defense     |
|   0x12 |    2 | u16  | Defensive linemen in %  | Recovery threshold | Defense     |
|   0x14 |    2 | u16  | Linebackers out %       | Fatigue threshold  | Defense     |
|   0x16 |    2 | u16  | Linebackers in %        | Recovery threshold | Defense     |
|   0x18 |    2 | u16  | Defensive backs out %   | Fatigue threshold  | Defense     |
|   0x1A |    2 | u16  | Defensive backs in %    | Recovery threshold | Defense     |
|   0x1C |    2 | u16  | Kickers out %           | Fatigue threshold  | Offense     |
|   0x1E |    2 | u16  | Kickers in %            | Recovery threshold | Offense     |

An offense profile uses only the offense groups (OL, QB, RB, WR, K) and a defense profile only the defense groups (DL, LB, DB); the other side's groups are unused.

### 2.3 Category Weights (15120 bytes, data offset 0x20)

2520 records × 6 bytes. Indexed by the game's internal situation number; each record holds the play-calling rule for that situation. The game's play-call screen shows that number plus 1, so situations are numbered 1–2520, as in athc's messages.

#### 2.3.1 Category Weights Record (6 bytes)

| Offset | Size | Type | Name            | Description                                          |
| -----: | ---: | :--- | :-------------- | :--------------------------------------------------- |
|   0x00 |    1 | u8   | Play category 1 | First play category — see section 2.3.2              |
|   0x01 |    1 | u8   | Weight 1        | Weight `0`–`10` plus Stop Clock bit — see section 2.3.3 |
|   0x02 |    1 | u8   | Play category 2 | Second play category                                 |
|   0x03 |    1 | u8   | Weight 2        | Weight `0`–`10`                                      |
|   0x04 |    1 | u8   | Play category 3 | Third play category                                  |
|   0x05 |    1 | u8   | Weight 3        | Weight `0`–`10`                                      |

Three weighted play-category picks for the situation at this position. The AI selects one category (weighted by its weight) then chooses a play of that category from the game plan. The categories here are the profile's own table (section 2.3.2), not the category bytes of a play file or game plan ([ply.md section 3](ply.md#3-play-categories)): one side uses both odd and even values.

#### 2.3.2 Play Categories

Offense uses all 27 categories (`0x00`–`0x1A`). Defense uses 16: `0x00`–`0x07`, `0x0A`, `0x0D` and `0x10`–`0x15`. A defensive pass has no direction, so each depth is one category: Pass Long is `0x07`, Pass Medium `0x0A` and Pass Short `0x0D`. The Middle and Right pass categories (`0x08`, `0x09`, `0x0B`, `0x0C`, `0x0E`, `0x0F`), Run Clock (`0x16`) and the random categories (`0x17`–`0x1A`) are not defensive categories.

A PAT situation (section 2.5) uses its side's categories except Punt, Fake Punt Run, Fake Punt Pass and Run Clock (`0x13`–`0x16`).

The file itself can hold any category `0x00`–`0x1A` in any record (section 6).

| Value  | Offense Name         | Defense Name         |
| :----- | :------------------- | :------------------- |
| `0x00` | Goal Line Run        | Goal Line Run        |
| `0x01` | Razzle Dazzle Run    | Razzle Dazzle Run    |
| `0x02` | Run Left             | Run Left             |
| `0x03` | Run Middle           | Run Middle           |
| `0x04` | Run Right            | Run Right            |
| `0x05` | Goal Line Pass       | Goal Line Pass       |
| `0x06` | Razzle Dazzle Pass   | Razzle Dazzle Pass   |
| `0x07` | Pass Long Left       | Pass Long            |
| `0x08` | Pass Long Middle     | _(unused)_           |
| `0x09` | Pass Long Right      | _(unused)_           |
| `0x0A` | Pass Medium Left     | Pass Medium          |
| `0x0B` | Pass Medium Middle   | _(unused)_           |
| `0x0C` | Pass Medium Right    | _(unused)_           |
| `0x0D` | Pass Short Left      | Pass Short           |
| `0x0E` | Pass Short Middle    | _(unused)_           |
| `0x0F` | Pass Short Right     | _(unused)_           |
| `0x10` | Field Goal / PAT     | Field Goal / PAT     |
| `0x11` | Fake Field Goal Run  | Fake Field Goal Run  |
| `0x12` | Fake Field Goal Pass | Fake Field Goal Pass |
| `0x13` | Punt                 | Punt                 |
| `0x14` | Fake Punt Run        | Fake Punt Run        |
| `0x15` | Fake Punt Pass       | Fake Punt Pass       |
| `0x16` | Run Clock            | _(unused)_           |
| `0x17` | Run Random           | _(unused)_           |
| `0x18` | Pass Long Random     | _(unused)_           |
| `0x19` | Pass Medium Random   | _(unused)_           |
| `0x1A` | Pass Short Random    | _(unused)_           |

Categories `0x17`–`0x1A` are the random-direction member of the run, pass long, pass medium and pass short groups.

Codes `0x80`–`0xC9` pick a specific play instead of a category: the play in game-plan slot code − `0x80`. Slots 0–63 are the plan's normal slots and 64–73 its non-stock special slots for special categories `0x01`–`0x0A` ([pln.md section 3](pln.md#3-play-slots)). A profile with such codes carries its game plan (section 4). Codes `0x1B`–`0x7F` and `0xCA`–`0xFF` are unused.

#### 2.3.3 Weight Encoding

Weight 1 packs the weight and the Stop Clock bit:

| Bit(s) | Mask | Field      | Description                                  |
| -----: | ---: | :--------- | :------------------------------------------- |
|    6–0 | 0x7F | weight     | Selection weight, range `0`–`10` (`0x00`–`0x0A`) |
|      7 | 0x80 | stop clock | Stop Clock setting for this situation        |

Weight 2 and weight 3 are plain weights with no Stop Clock bit; range `0`–`10`.

#### 2.3.4 Situation Number Layout

The 2520-entry array is ordered by the cross-product of five game-state buckets, with one structural exclusion. Fastest-changing bucket is last:

| Bucket            | Cardinality | Values (ordered)                                                      |
| :---------------- | ----------: | :-------------------------------------------------------------------- |
| Minutes remaining |           5 | >5, >2-5, >1-2, >:15-1, 0-:15                                         |
| Down              |           4 | 1, 2, 3, 4                                                            |
| Yards to go       |           4 | 0-1, 2-5, 6-10, >10                                                   |
| Field position    |           5 | <DEF 5, DEF 5 - DEF 35, DEF 35 - OFF 35, OFF 35 - OFF 5, <OFF 5       |
| Point spread      |           7 | Ahead by 8+, 4-7, 1-3; Tied; Behind by 1-3, 4-7, 8+                   |

Dense product is 5 × 4 × 4 × 5 × 7 = 2800. The 280 missing entries are the structurally-invalid combinations where the field position is <DEF 5 and yards to go is 6-10 or >10 (you can't have 6+ yards to a first down when the goal line is within 5 yards). Per (minutes, down) block, the layout is:

| Yards bucket | Cells per block | Field positions present |
| :----------- | --------------: | :---------------------- |
| 0-1          |              35 | all 5                   |
| 2-5          |              35 | all 5                   |
| 6-10         |              28 | 4 (excludes <DEF 5)     |
| >10          |              28 | 4 (excludes <DEF 5)     |

Per (minutes, down) pair: 35 + 35 + 28 + 28 = 126 records. Total: 5 × 4 × 126 = 2520.

Records are laid out by minutes remaining (slowest-changing), then down, then yards to go, then field position, then point spread (fastest-changing). Within each (minutes, down) pair the four yards-to-go groups appear in order; the two upper yards-to-go groups omit the <DEF 5 field-position row, which is what creates the 280-cell shortfall.

Stop Clock is bit 7 of weight 1 on disk (section 2.3.3).

### 2.4 Field Goal Range (1 byte, data offset 0x3B30)

| Offset | Size | Type | Name             | Description                                 |
| -----: | ---: | :--- | :--------------- | :------------------------------------------ |
| 0x3B30 |    1 | u8   | Field goal range | Yard line on the defense's side, `5`–`50`   |

### 2.5 PAT Category Weights (360 bytes, data offset 0x3B31)

60 records using the section 2.3.1 layout. Indexed by the game's internal PAT situation number, shown plus 1 like the others: 1–60.

PAT records do **not** carry a Stop Clock bit — weight 1 is a plain weight in `0`–`10`, identical in semantics to weight 2 and weight 3. A PAT record whose weight 1 falls outside `0`–`10` is invalid (no bit-7 masking).

#### 2.5.1 PAT Situation Number Layout

PAT situations vary along only two game-state buckets (no down, yards to go, or field position):

| Bucket            | Cardinality | Values (ordered)                                                                    |
| :---------------- | ----------: | :---------------------------------------------------------------------------------- |
| Minutes remaining |           4 | >5, >2-5, >1-2, 0-1                                                                 |
| Point spread      |          15 | Ahead by 12+, 9-11, 8, 6-7, 5, 2-4, 1; Tied; Behind by 1, 2, 3-4, 5, 6-8, 9-12, 13+ |

Dense product: 4 × 15 = 60. No exclusions. PAT minutes collapses the regular-situation >:15-1 and 0-:15 buckets into a single 0-1 bucket; PAT point spread uses finer-grained buckets than regular situations (every 1-point difference up to ±8 is distinguished).

Records are laid out by minutes remaining (slowest-changing), then point spread (fastest-changing). A straight linear cross-product, with no exclusions.

### 2.6 Use Audibles (4 bytes, data offset 0x3C99)

| Offset | Size | Type | Name         | Description                            |
| -----: | ---: | :--- | :----------- | :------------------------------------- |
| 0x3C99 |    4 | u32  | Use audibles | `0` = audibles disabled, `1` = enabled |

End of F95 data at offset 0x3C9D (file offset 0x3CA5).

---

## 3. Block: I95 — Profile Metadata

Starts at 0x3CA5 in a plain profile, its data at 0x3CAD; with an embedded game plan (section 4) it follows the game plan blocks.

### 3.1 Header (8 bytes)

| Offset | Size | Type    | Name | Description                        |
| -----: | ---: | :------ | :--- | :--------------------------------- |
| 0x0000 |    4 | char[4] | ID   | `"I95:"`                           |
| 0x0004 |    4 | u32     | Size | Data size in bytes (always `0x0A`) |

### 3.2 Data (10 bytes)

| Offset | Size | Type | Name             | Description                                                              |
| -----: | ---: | :--- | :--------------- | :----------------------------------------------------------------------- |
|     +0 |    1 | u8   | Profile type     | `0` = defense, `1` = offense                                             |
|     +1 |    2 | u16  | Specific plays   | Picks that call a specific play (section 2.3.2); `0` without a game plan |
|     +3 |    1 | u8   | Field goal range | Yard line `5`–`50`; mirrors the F95 field goal range                     |
|     +4 |    2 | u16  | Plan flag        | `0` = no game plan; non-zero = a game plan sits before I95 (section 4)   |
|     +6 |    4 | u32  | Use audibles     | `0` or `1`; mirrors the F95 use audibles                                 |

Field goal range and use audibles are stored redundantly in F95 and I95; a mismatch is invalid. A plan flag other than `0` signals the embedded-game-plan variant (section 4).

Sierra's source can follow the plan flag with a 33-byte profile password, written only when one is set. No sampled profile has one, so where the game keeps it is open (section 7).

---

## 4. Embedded Game Plans

A profile saved with an embedded game plan holds F95, then a G95 + S98 pair starting at 0x3CA5, where a plain profile's I95 sits, then I95, then the trailer. The I95 plan flag is then non-zero (`2` in every sampled file). The trailer is 2 bytes for offense and 3 for defense, keeping the file-size parity of section 5.

A profile holds a game plan when it picks specific plays (section 2.3.2); the I95 specific-play count says how many picks do.

The variant shows as an I95 plan flag other than `0`, or a `G95:` / `S98:` ID where I95 would be.

---

## 5. Trailer

Starts at 0x3CB7 in a plain profile.

Every profile ends with **1 byte (offense)** or **2 bytes (defense)** so the total file size has the parity FbPro98's file-open dialog uses to filter by profile type:

| Profile type | Trailer length | Total file size |
| :----------- | -------------: | :-------------- |
| Offense      |         1 byte | even            |
| Defense      |        2 bytes | odd             |

(Bare blocks total 0x3CB7 = odd, so offense pads +1, defense pads +2.)

Trailer bytes must be `0x00` (NUL). Stock/factory profiles use `0x69` (a single byte for offense, `0x69 0x69` for defense), but they are the older stock layout, whose F95 size is `0x3F69` or `0x4509` rather than `0x3C9D`.

---

## 6. Validity

A file is invalid when any of these holds:

- A bad block ID or size
- An F95 size other than `0x3C9D`; an I95 size other than `0x0A`
- A profile type other than `0` or `1`; an I95 specific-play count other than `0` without a game plan
- A field goal range outside `5`–`50` in F95 or I95
- F95 and I95 disagreeing on the field goal range or use audibles
- Use audibles other than `0` or `1` in either block
- A substitution pair violating `0 ≤ out ≤ in ≤ 100`
- A category-weights play category outside `0x00`–`0x1A` (no side-specific subset)
- A category-weights weight outside `0`–`10` (after masking the Stop Clock bit on weight 1)
- A trailer length other than 1 (offense) or 2 (defense)
- A trailer byte other than `0x00`
- File-size parity wrong for the profile type

A profile with embedded game plans (section 4) is a valid file in a different variant, not an invalid one.

---

## 7. Open Questions

- Where the game keeps a profile password: Sierra's source writes it after the plan flag, but every sampled I95 is 10 bytes
- Whether the plan flag ever holds a value other than `0` or `2`: Sierra's source only tests it for zero
