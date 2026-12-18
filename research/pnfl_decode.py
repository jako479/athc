"""Read-only decoder for FbPro98 league files (PNFL.*). Stdlib only.

usage: python pnfl_decode.py <league folder> <what> [arg]
  what: league | teams | roster <team#> | player <id> | freeagents | schedule |
        champions | draft | tmn (team news) | stats <id|team#> | dump

Findings this is based on: docs/research/pnfl-formats.md.
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path

POS = {
    0: "QB",
    1: "FB",
    2: "HB",
    3: "TE",
    4: "WR",
    5: "C",
    6: "G",
    7: "T",
    8: "DE",
    9: "DT",
    10: "LB",
    11: "CB",
    12: "S",
    13: "K",
    14: "P",
}
ATTR = ["AC", "AG", "DI", "EN", "HA", "IN", "SP", "ST"]  # file order (alphabetical)
STAT_CAT = {
    0: "extra points (att, made)",
    # Values 1-5 each pack two bytes: low byte made, high byte att.
    1: "field goals (long, 10-19, 20-29, 30-39, 40-49, 50+)",
    2: "rushing (att, yds, long, td)",
    3: "passing (att, yds, long, td, comp, int, sacked, sack yds)",
    4: "receiving (rec, yds, long, td)",
    5: "interceptions (int, yds, long, td)",
    6: "punting (punts, yds, long, td, blocked, returns, return yds, touchbacks)",
    7: "punt returns (ret, yds, long, td, fair catches)",
    8: "kick returns (ret, yds, long, td)",
    9: "fumbles (n)",
    10: "fumble recoveries (n, yds, long, td)",
    11: "sacks (n)",
    12: "safeties (n)",
    13: "tackles (n)",
    17: "two-point conversions (att, made)",
}
# Categories 14-16 hold different values by block: player last game, player
# season, player career, then team and opponents. A player category 15 record
# has its own id, not a player id (docs/formats/stats.md, section 5.2).
STAT_CAT_BY_BLOCK = {
    14: (
        "Hall of Fame points (count, conference, points)",
        "Hall of Fame points (count, conference, points)",
        "Hall of Fame points (count, conference, points)",
        "first downs (total, rushing, passing, penalty)",
    ),
    15: (
        "Player of the Game (points, player id, team, opponent)",
        "All-Pro team (?, player id); id 4096 Coach of the Year (?, team)",
        "awards (?, player id)",
        "first downs, third downs (att, made), fourth downs (att, made)",
    ),
    16: (
        "penalties (n)",
        "unused",
        "Hall of Fame nominee (?, points, year retired, year elected)",
        "team: opponent, penalties, penalty yds, possession secs, score, fumbles lost",
    ),
}
STAT_BLOCK = [
    (0, 32, "player, last game"),
    (32, 32, "player, season"),
    (64, 32, "player, career"),
    (96, 34, "team, last game"),
    (130, 34, "team, season"),
    (164, 34, "opponents, last game"),
    (198, 34, "opponents, season"),
]


def cstr(b: bytes) -> str:
    return b.split(b"\x00")[0].decode("latin1")


def chunks(buf: bytes):
    off = 0
    while off < len(buf):
        tag = buf[off : off + 4].decode("latin1")
        ln = struct.unpack_from("<I", buf, off + 4)[0]
        yield tag, buf[off + 8 : off + 8 + ln]
        off += 8 + ln


def unmask(team: int, data: bytes) -> bytes:
    """Team-numbered chunks (T03/R03): byte i is XORed with (0x69*team + i) & 0xFF."""
    return bytes(x ^ ((0x69 * team + i) & 0xFF) for i, x in enumerate(data))


# ---------------------------------------------------------------- players (.pyr)
def sbox_from_pyr(pyr: bytes) -> dict[int, int]:
    """The .pyr cipher is a fixed byte substitution. Bytes 0-1 of record i hold
    player id i+100, so the file itself yields the whole table."""
    table: dict[int, int] = {}
    n = (len(pyr) - 60) // 60
    for i in range(n):
        r = pyr[60 + i * 60 : 60 + i * 60 + 60]
        pid = i + 100
        table.setdefault(pid & 0xFF, r[0])
        table.setdefault(pid >> 8, r[1])
    return table


def parse_players(pyr: bytes) -> dict[int, dict]:
    inv = {c: p for p, c in sbox_from_pyr(pyr).items()}
    out = {}
    n = (len(pyr) - 60) // 60
    for i in range(n):
        p = bytes(inv[x] for x in pyr[60 + i * 60 : 60 + i * 60 + 60])
        out[i + 100] = {
            "id": struct.unpack_from("<H", p, 0)[0],
            "first": cstr(p[2:15]),
            "last": cstr(p[15:28]),
            "potential": dict(zip(ATTR, p[28:36], strict=True)),
            "injury": tuple(p[36:40]),  # all zero when healthy
            "group": p[40],
            "pos": POS.get(p[41], str(p[41])),
            "actual": dict(zip(ATTR, p[42:50], strict=True)),
            "years": p[50],
            "height_in": p[51],  # 0 = not set
            "weight_lb": struct.unpack_from("<H", p, 52)[0],  # 0 = not set
            "skin_color": p[54],
            "nfl_team": p[55],  # 0xFF or 0 = none
            "nfl_jersey": p[56],  # 0xFF = none
            "unknown_57_59": tuple(p[57:60]),
        }
    return out


# ---------------------------------------------------------------- league (.lge)
def parse_lge(lge: bytes) -> dict:
    league = {
        "conferences": [],
        "divisions": [],
        "teams": {},
        "rosters": {},
        "schedule": None,
    }
    for tag, d in chunks(lge):
        if tag == "L03:":
            league["league"] = {
                "raw_head": d[:16].hex(" "),
                "next_player_id": struct.unpack_from("<H", d, 8)[0],
                "base_year": struct.unpack_from("<H", d, 10)[0],
                "name": cstr(d[15:40]),
                "championship": cstr(d[40:65]),
            }
        elif tag == "C03:":
            league["conferences"].append(
                {"id": d[0], "index": d[1], "divisions": list(d[29:])}
            )
        elif tag == "D03:":
            league["divisions"].append(
                {
                    "id": d[0],
                    "conf": d[1],
                    "index": d[2],
                    "name": cstr(d[4:29]),
                    "teams": list(d[29:]),
                }
            )
        elif tag == "T03:":
            n = d[0]
            p = unmask(n, d[1:])
            league["teams"][n] = {
                "conf": p[0],
                "div": p[1],
                "slot": p[2],
                "city_id": p[3],  # CITIES.DAT city id
                "stadium_type": p[4],
                "colors": [
                    tuple(p[9 + 3 * k : 12 + 3 * k]) for k in range(11)
                ],  # RGB 0-63
                "city": cstr(p[54:71]),
                "nickname": cstr(p[71:88]),
                "abbr": cstr(p[88:93]),
                "stadium": cstr(p[93:110]),
                "head_coach": cstr(p[110:135]),
                # 9 bytes at 135; the value is never read out or printed.
                "password": "<not shown>",
                "nfl_team_id": p[144],
                "unused_145_160": p[145:161].hex(" "),
                "draft_profile": cstr(p[161:170]),
            }
        elif tag == "R03:":
            n = struct.unpack_from("<H", d, 0)[0]
            p = unmask(n, d[2:])
            ids = list(struct.unpack_from("<63H", p, 0))
            nums = list(p[126:189])
            league["rosters"][n] = {
                "slots": [(pid, num) for pid, num in zip(ids, nums, strict=True)],
                "draft_strategy_ranks": list(p[189:199]),
                "rating_weights": p[263:323].hex(" "),
            }
        elif tag == "S03:":
            weeks = []
            pos = 3
            while pos < len(d):
                cnt = d[pos]
                pos += 1
                weeks.append(
                    [tuple(d[pos + 6 * g : pos + 6 * g + 6]) for g in range(cnt)]
                )
                pos += 6 * cnt
            league["schedule"] = {
                "regular_weeks": d[0],
                "playoff_rounds": d[1],
                "weeks_played": d[2],
                "weeks": weeks,
            }
    return league


# ---------------------------------------------------------------- small files
def parse_idlist(buf: bytes) -> list[int]:  # PNFL.PYF / PNFL.PYC ("PPD:")
    return list(struct.unpack_from(f"<{(len(buf) - 8) // 2}H", buf, 8))


def parse_dft(buf: bytes) -> dict:  # draft order
    body = buf[8:]
    return {
        "team_count": body[0],
        "current_pick": body[1],
        "round": body[2],
        # (team number, still drafting) pairs in draft order
        "order": [(body[i], body[i + 1]) for i in range(3, len(body) - 1, 2)],
    }


def parse_tmn(buf: bytes) -> list[tuple[str, int, int]]:
    """Team news: (team u8, player id u16) entries. Career-ending injuries come
    first, then a -1, -1 marker (FF FF FF), then retirements. Every sampled
    file starts with the marker, so none shows an entry before it."""
    out = []
    kind = "career-ending injury"
    for i in range(0, len(buf) - 2, 3):
        team, pid = buf[i], struct.unpack_from("<H", buf, i + 1)[0]
        if (team, pid) == (0xFF, 0xFFFF):
            kind = "retirement"
            continue
        out.append((kind, team, pid))
    return out


def parse_lgc(buf: bytes) -> list[tuple[str, int, str, int]]:  # championship history
    out = []
    for i in range(0, len(buf), 44):
        r = buf[i + 8 : i + 44]
        out.append((cstr(r[0:17]), r[17], cstr(r[18:35]), r[35]))
    return out


# ---------------------------------------------------------------- stats (.dat)
def parse_stats(dat: bytes) -> list[tuple[int, int, tuple[int, ...]]]:
    """128-byte header, 12 bytes of fill, then 20-byte slots from offset 140:
    type u16, id u16, 8 x int16.
    A deleted slot starts with 0xFF. Unused trailing fields hold leftover
    memory, not zeros."""
    slots_end = struct.unpack_from("<I", dat, 8)[0]  # last byte of the last slot
    out = []
    for off in range(140, slots_end + 1, 20):
        if dat[off] == 0xFF:
            continue
        ty, rid = struct.unpack_from("<HH", dat, off)
        out.append((ty, rid, struct.unpack_from("<8h", dat, off + 4)))
    return out


def stat_label(ty: int) -> str:
    for block, (base, width, name) in enumerate(STAT_BLOCK):
        if base <= ty < base + width:
            cat = ty - base
            if cat in STAT_CAT_BY_BLOCK:
                # Blocks 3-6 are the team and opponents' blocks: one layout.
                return f"{name}: {STAT_CAT_BY_BLOCK[cat][min(block, 3)]}"
            return f"{name}: {STAT_CAT.get(cat, '?')}"
    return "?"


# ---------------------------------------------------------------- main
def main(argv: list[str]) -> None:
    folder = Path(argv[1])
    what = argv[2] if len(argv) > 2 else "dump"
    arg = argv[3] if len(argv) > 3 else None

    def rd(name: str) -> bytes:
        return (folder / name).read_bytes()

    players = parse_players(rd("PNFL.pyr"))
    lg = parse_lge(rd("PNFL.lge"))

    def name(pid: int) -> str:
        if pid in players:
            return f"{players[pid]['first']} {players[pid]['last']}"
        return f"#{pid}"

    if what == "league":
        print(lg["league"])
        for c in lg["conferences"]:
            print("conference", c)
        for dv in lg["divisions"]:
            print("division", dv)
    elif what == "teams":
        for n, t in lg["teams"].items():
            print(
                n,
                t["city"],
                t["nickname"],
                t["abbr"],
                "|",
                t["stadium"],
                "|",
                t["head_coach"],
                "|",
                t["draft_profile"],
                "| colors",
                t["colors"][:3],
                "...",
            )
    elif what == "roster":
        n = int(arg)
        for slot, (pid, num) in enumerate(lg["rosters"][n]["slots"]):
            if pid:
                v = players[pid]
                print(
                    f"slot {slot:2d} #{num:2d} {pid:5d} {v['first']} {v['last']:14s} {v['pos']:2s} yrs={v['years']:2d} act={list(v['actual'].values())} inj={v['injury']}"
                )
    elif what == "player":
        print(players[int(arg)])
    elif what == "freeagents":
        for pid in parse_idlist(rd("PNFL.PYF")):
            print(pid, name(pid), players[pid]["pos"])
    elif what == "schedule":
        s = lg["schedule"]
        print(
            "regular weeks",
            s["regular_weeks"],
            "playoff rounds",
            s["playoff_rounds"],
            "weeks played",
            s["weeks_played"],
        )
        for w, games in enumerate(s["weeks"], start=1):
            print(
                f"week {w}:",
                "  ".join(
                    f"{a}:{sa}-{b}:{sb}" if sa != 255 else f"{a}-{b}"
                    for a, sa, b, sb, _ot, _st in games
                ),
            )
    elif what == "champions":
        for k, (w, ws, loser, ls) in enumerate(parse_lgc(rd("pnfl.lgc")), start=1):
            print(f"{k:2d} {w} {ws} - {loser} {ls}")
    elif what == "draft":
        dft = parse_dft(rd("PNFL.dft"))
        print(
            "team count",
            dft["team_count"],
            "current pick",
            dft["current_pick"],
            "round",
            dft["round"],
        )
        print(
            [
                (n, lg["teams"][n]["city"], still_drafting)
                for n, still_drafting in dft["order"]
            ]
        )
    elif what == "tmn":
        for kind, team, pid in parse_tmn(rd("PNFL.tmn")):
            print(kind, team, lg["teams"][team]["city"], pid, name(pid))
    elif what == "stats":
        key = int(arg)
        for ty, rid, st in sorted(parse_stats(rd("PNFL.dat"))):
            if rid == key:
                print(f"type {ty:3d} {stat_label(ty):70s} {st}")
    else:
        print(
            "teams:",
            len(lg["teams"]),
            "players:",
            len(players),
            "stat records:",
            len(parse_stats(rd("PNFL.dat"))),
        )


if __name__ == "__main__":
    main(sys.argv)
