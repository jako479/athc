# .boa - Front Page Sports Football Pro '98 Image Archive Format

- **Owner:** none yet
- **Encoding:** Integers little-endian; names ASCII, padded with spaces. Not masked, not packed.

A `.boa` file is an archive of named 256-colour images: the game's screen backgrounds, buttons and panels, team logos and helmets, stadiums and player photos. The files sit in the game folder's `boa` folder. Sample: the 182 files in `E:\SIERRA\FbPro98\boa`, every one of which parses as below.

---

## 1. File Layout

| Offset              |      Size | Type       | Name      | Description                                  | Section |
| :------------------ | --------: | :--------- | :-------- | :------------------------------------------- | :------ |
| 0x0000              |        16 | Header     | Header    | Three fixed values and the image count n     | 2       |
| 0x0010              |       768 | Colour[256] | Palette  | The file's palette                           | 3       |
| 0x0310              | 12(n + 1) | Entry[n+1] | Directory | One entry per image, then an end entry       | 4       |
| 0x0310 + 12(n + 1)  |           | Image[n]   | Images    | The images, in directory order               | 5       |

The images lie back to back, the first right after the end entry and the last ending at the file's last byte. The one exception is `buccmugs.boa`, which has one extra byte after each of its 50 images; a directory entry's offset is always where its image starts.

---

## 2. Header (16 bytes)

| Offset | Size | Type | Name    | Description                 |
| -----: | ---: | :--- | :------ | :-------------------------- |
| 0x0000 |    4 | u32  | Unknown | `1` in every file           |
| 0x0004 |    4 | u32  | Unknown | `0` in every file           |
| 0x0008 |    4 | u32  | Unknown | `8` in every file           |
| 0x000C |    4 | u32  | Count   | Number of images n          |

---

## 3. Palette (768 bytes)

256 colours: red, green and blue, one byte each, `0`-`255` (not the VGA `0`-`63` of `FILE.DAT`).

An image with a palette of its own carries the same layout before its pixels (section 5).

---

## 4. Directory (12 bytes per entry)

Starts at 0x0310: Count + 1 entries.

| Offset | Size | Type    | Name   | Description                                      |
| -----: | ---: | :------ | :----- | :----------------------------------------------- |
|   0x00 |    8 | char[8] | Name   | Image name, padded with spaces (`BEARS   `)      |
|   0x08 |    4 | u32     | Offset | Where the image starts, from the start of the file |

The end entry is all zeros.

---

## 5. Image (36-byte header, then the data)

| Offset | Size | Type        | Name         | Description                                                                 |
| -----: | ---: | :---------- | :----------- | :-------------------------------------------------------------------------- |
|   0x00 |    4 | u32         | X            | Left edge on the 640 × 480 screen                                           |
|   0x04 |    4 | u32         | Y            | Top edge                                                                    |
|   0x08 |    2 | u16         | Centre X     | Usually X + Width / 2 (12,598 of 14,846 images)                             |
|   0x0A |    2 | u16         | Centre Y     | Usually Y + Height / 2                                                      |
|   0x0C |    1 | u8          | First colour | With a palette of its own: the first palette entry the image's art uses     |
|   0x0D |    1 | u8          | Last colour  | The last such entry; `0` and `255` in most images with no palette of their own |
|   0x0E |    2 | u8[2]       | Unused       | `0`                                                                         |
|   0x10 |    8 | u32[2]      | Unused       | `0`                                                                         |
|   0x18 |    4 | u32         | Width        | Pixels per row                                                              |
|   0x1C |    4 | u32         | Height       | Rows                                                                        |
|   0x20 |    4 | u32         | Flags        | Bits below                                                                  |
|   0x24 |  768 | Colour[256] | Palette      | Only when Flags bit 0 is set                                                |
|        |  W×H | u8[]        | Pixels       | Absent when Flags bit 1 is set                                              |

Pixels: one byte per pixel, a palette index, rows top to bottom, left to right.

Flags:

| Bit | Value | Meaning                                                                                          | Images |
| --: | ----: | :----------------------------------------------------------------------------------------------- | -----: |
|   0 |     1 | The image has a palette of its own, before the pixels                                           |    599 |
|   1 |     2 | No pixels are stored: the next image starts right after this header                              |    105 |
|   2 |     4 | Unknown                                                                                          | 13,030 |

The values seen are `0` (1,718 images), `1` (98), `4` (12,424), `5` (501) and `6` (105).

---

## 6. Team Art

Fourteen files hold one image per NFL team, all in the same order:

Cardinals, Falcons, Panthers, Bears, Cowboys, Lions, Packers, Vikings, Saints, Giants, Eagles, Rams, 49ers, Buccaneers, Redskins, Ravens, Bills, Bengals, Broncos, Oilers, Colts, Jaguars, Chiefs, Dolphins, Patriots, Jets, Raiders, Steelers, Chargers, Seahawks, then AFC, NFC and Sierra. The 3D logo, 3D helmet and banner files end with a modem image too.

| File                            | Images     | Size          | Holds                          | Colours  |
| :------------------------------ | :--------- | :------------ | :----------------------------- | :------- |
| `L_3DLOGO.BOA`                  | 34         | up to 163 × 128 | Team logos                   | 214-229  |
| `R_3DLOGO.BOA`                  | 34         | up to 163 × 128 | Team logos                   | 230-245  |
| `L_3DHELM.BOA`                  | 34         | 235 × 139     | Helmets                        | 182-213  |
| `R_3DHELM.BOA`                  | 34         | 234 × 139     | Helmets                        | 214-245  |
| `l_8color.boa`                  | 33         | 62 × 55       | Small logos                    | 238-245  |
| `r_8color.boa`                  | 33         | 62 × 55       | Small logos                    | 230-237  |
| `l_banner.boa`                  | 34 × 12    | 147 × 154     | Banners, 12 frames per team    | 182-213  |
| `r_banner.boa`                  | 34 × 12    | 147 × 154     | Banners, 12 frames per team    | 214-245  |
| `l_sbaner.boa`                  | 33         | 103 × 108     | Small banners                  | 182-213  |
| `r_sbaner.boa`                  | 33         | 103 × 108     | Small banners                  | 214-245  |
| `FSIMHLMT.BOA`                  | 33         | 138 × 115     | Helmets                        | 182-213  |
| `FSIMHLMB.BOA`, `righthlm.boa`  | 33 each    | 138 × 115     | Helmets                        | 214-245  |
| `teamtype.boa`                  | 33         | 202 × 75      | Team names                     | 230-245  |

- Colours: the image's First and Last colour. Every image in these files has a palette of its own, except banner frames 2-12.
- The `L_` and `R_` copies of a set use different colours, so a left and a right image can be on screen together.
- 3D logos and all helmets, modem images aside: every pixel is `0`, a colour in the range, or an entry below 10 or above 245. Their palettes hold magenta (`255 0 255`) in entries 10-245 outside the range. `0` fills the area around the art.
- Small logos and team names: every pixel is a colour in the range or an entry below 10 or above 245, and the top-left pixel is never `0`.
- Banners and small banners also use colours outside their range.

Other files keyed by team, such as the `*MUGS.BOA` player photos (about 94 × 105, named by a 4-digit number), are not covered here.

---

## 7. Open Questions

- What the three fixed header values (`1`, `0`, `8`) mean
- What Flags bit 2 means
- What Centre X and Y mean when they are not the image's centre
- Which screen shows each team art set
