# Proposal — PCFL team art

Status: proposal; nothing built.

## Why

The PCFL's 18 college teams have no art of their own: `PCFL.lge` has the NFL league flag off and every team's NFL team id at `0` ([lge.md](../../formats/lge.md) sections 2 and 5). Sierra's source ties the team logos on the screens to that flag, and the game only turns it on for a league of NFL teams. The fix is to give each college team an NFL team's slot and put the college art in that slot.

## The steps

1. **League file:** give each `PCFL.lge` team its own NFL team id, `1`-`30`, and set the NFL league flag to `1`. The game never does this for college teams, so athc writes both bytes.
2. **Separate art files:** make the PCFL its own copy of `FILE.DAT` and of the `boa` files, and change only those. The PNFL keeps the game's NFL art, and the PCFL can use any of the 30 slots.
3. **End zones:** in the PCFL's `FILE.DAT`, for each borrowed id, replace the field art: `GFTEXT<id>`, `MFTEXT<id>` and `SFTEXT<id>`, a shape file and a palette each, for grass, mud and snow ([file.md](../../formats/file.md) section 8). There is no turf set.
4. **Screen art:** in the PCFL's `boa` files, for each borrowed id, replace that NFL team's image in the 14 team art files: logos, helmets, banners (12 frames each), small banners, small logos and team names ([boa.md](../../formats/boa.md) section 6).
5. **Limits:** each new image keeps its set's size and colour range: 16 colours for a 3D logo or team name, 32 for a helmet or banner, 8 for a small logo, entries 144-191 for an end zone. `0` fills the area around a logo or helmet.
6. **Check in the game:** end zones on all three surfaces, the team selection logos, helmets and banners, and that the PNFL still shows its NFL art.

## What athc needs

- Write the `.lge` flag and team ids.
- Make a league's own copy of `FILE.DAT` and the `boa` files.
- Write `FILE.DAT` members back, with a new index. A shape can be stored unpacked (file.md section 5), so no packer is needed.
- Write `.boa` images back.
- Turn a picture into an image of the right size and colour range.

## Separate art per league

The game folder holds one `FILE.DAT` and one `boa` folder, not one per league, so the PCFL's copies must be the ones in place when a PCFL game is played. `CITIES.DAT` already works this way: the game folder's copy has the 128 cities the PCFL's teams need, and the PNFL keeps its own 56-city copy with its league files. Every PCFL coach who watches games needs the PCFL's art in their own game folder.

## Open questions

- Where the art comes from: a picture per team and set, or one logo per team made into every set
- How the PCFL's `FILE.DAT` and `boa` files get in place for PCFL games: a separate game folder, or swapping them in
- How the art reaches each coach
- Which screen shows each art set (boa.md section 7)
