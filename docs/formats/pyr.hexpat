// FBPro98 .pyr player file, ImHex pattern. Layout: pyr.md.
// Every byte after the header is coded on disk; the fields show the decoded
// values, while the hex view highlights the bytes on disk.

#pragma description "Front Page Sports Football Pro '98 players (.pyr)"
#pragma endian little
#pragma array_limit 0x100000
#pragma pattern_limit 0x1000000
#pragma loop_limit 0x100000

import std.io;
import std.mem;

// ---- Coding (pyr.md section 3) ----

// The header key builds the table: low byte start, high byte step. Fill every
// slot with start - 1, then write start + n at a pointer that moves on by step
// and then to the next slot still holding the fill value. A plain byte is
// written as the table applied three times; decodeTable maps a byte on disk
// back to its plain value.
std::mem::Section codingSection = std::mem::create_section("pyr coding tables");
std::mem::set_section_size(codingSection, 512);
u8 keyTable[256] @ 0x00 in codingSection;
u8 decodeTable[256] @ 0x100 in codingSection;

fn build_tables() {
    u32 start = std::mem::read_unsigned(0x00, 1);
    u32 step = std::mem::read_unsigned(0x01, 1);
    u32 fill = (start + 255) % 256;
    for (u32 i = 0, i < 256, i += 1)
        keyTable[i] = fill;
    u32 p = 0;
    for (u32 n = 0, n < 256, n += 1) {
        keyTable[p] = (start + n) % 256;
        p = (p + step) % 256;
        while (keyTable[p] != fill)
            p = (p + 1) % 256;
    }
    for (u32 plain = 0, plain < 256, plain += 1)
        decodeTable[keyTable[keyTable[keyTable[plain]]]] = plain;
};

build_tables();

fn decode(u128 address) {
    u32 v = decodeTable[std::mem::read_unsigned(address, 1)];
    return v;
};

struct CU8 {
    u8 raw;
} [[sealed, format("cu8_format")]];

fn cu8_format(ref auto v) {
    return std::format("{}", decode(addressof(v)));
};

struct CU16 {
    u8 raw[2];
} [[sealed, format("cu16_format")]];

fn cu16_value(ref auto v) {
    u128 a = addressof(v);
    u32 lo = decode(a);
    u32 hi = decode(a + 1);
    return lo | (hi << 8);
};

fn cu16_format(ref auto v) {
    return std::format("{}", cu16_value(v));
};

// Text up to the first NUL; the bytes after it are leftovers.
struct CText<auto Size> {
    u8 raw[Size];
} [[sealed, format("ctext_format")]];

fn ctext_format(ref auto v) {
    str s;
    u128 a = addressof(v);
    for (u128 i = 0, i < sizeof(v), i += 1) {
        u32 c = decode(a + i);
        if (c == 0)
            break;
        s += char(c);
    }
    return s;
};

struct CBytes<auto Size> {
    u8 raw[Size];
} [[sealed, format("cbytes_format")]];

fn cbytes_format(ref auto v) {
    str s;
    u128 a = addressof(v);
    for (u128 i = 0, i < sizeof(v), i += 1) {
        if (i > 0)
            s += " ";
        s += std::format("{:02X}", decode(a + i));
    }
    return s;
};

// ---- Codes (pyr.md section 5) ----

fn position_name(u32 p) {
    match (p) {
        (0): return "QB";
        (1): return "FB";
        (2): return "HB";
        (3): return "TE";
        (4): return "WR";
        (5): return "C";
        (6): return "G";
        (7): return "T";
        (8): return "DE";
        (9): return "DT";
        (10): return "LB";
        (11): return "CB";
        (12): return "S";
        (13): return "K";
        (14): return "P";
        (_): return "";
    }
};

fn position_format(ref auto v) {
    u32 p = decode(addressof(v));
    str name = position_name(p);
    if (name == "")
        return std::format("{}", p);
    return std::format("{} ({})", p, name);
};

fn group_name(u32 g) {
    match (g) {
        (0): return "QB";
        (10): return "LB";
        (13): return "K";
        (14): return "P";
        (15): return "RB";
        (16): return "REC";
        (17): return "OL";
        (18): return "DL";
        (19): return "DB";
        (_): return "";
    }
};

fn group_format(ref auto v) {
    u32 g = decode(addressof(v));
    str name = group_name(g);
    if (name == "")
        return std::format("{}", g);
    return std::format("{} ({})", g, name);
};

// ---- Injury (pyr.md section 6) ----

fn level_name(u32 level) {
    if (level == 0)
        return "Healthy";
    if (level <= 150)
        return "Probable";
    if (level <= 300)
        return "Questionable";
    if (level <= 450)
        return "Doubtful";
    if (level < 9999)
        return "Out";
    if (level == 9999)
        return "Career-ending";
    return "";
};

fn level_format(ref auto v) {
    u32 level = cu16_value(v);
    str name = level_name(level);
    if (name == "")
        return std::format("{}", level);
    return std::format("{} ({})", level, name);
};

// Ratings 0-99, in file order.
struct Ratings {
    CU8 acceleration;
    CU8 agility;
    CU8 discipline;
    CU8 endurance;
    CU8 hands;
    CU8 intelligence;
    CU8 speed;
    CU8 strength;
};

// The injury and week stay after the player heals.
struct Injury {
    CU16 level [[format("level_format")]];
    CU8 injury [[comment("Index into injury.dat's names (injury.md)")]];
    CU8 week [[comment("Week injured - 1")]];
};

// ---- Records ----

// Laid out like a player record, not coded.
struct Header {
    u16 key [[comment("Builds the coding table: low byte start, high byte step")]];
    u8 zero0[13];
    char name[13] [[comment("SYNERGISTIC1 in stock files")]];
    u8 zero1[26];
    u8 skinColor [[comment("As in a player record")]];
    u8 nflTeam [[comment("0xFF = none")]];
    u8 nflJersey [[comment("0xFF = none")]];
    u8 unknown[3];
};

struct Player {
    CU16 id;
    CText<13> firstName;
    CText<13> lastName;
    Ratings potential [[comment("Not shown in the game")]];
    Injury injury;
    CU8 group [[format("group_format"), comment("Position group")]];
    CU8 position [[format("position_format")]];
    Ratings actual [[comment("The ratings the game shows")]];
    CU8 years [[comment("Years in the league")]];
    CU8 height [[comment("Inches; 0 = not set")]];
    CU16 weight [[comment("Pounds; 0 = not set")]];
    CU8 skinColor [[comment("Named only in Sierra's Fb98 File Formats.txt")]];
    CU8 nflTeam [[comment("Real NFL team of a 1997 stock player, 1-30, or 31-37 on its rookies; 0xFF or 0 = none")]];
    CU8 nflJersey [[comment("Real NFL jersey number of a 1997 stock player; 0xFF = none")]];
    CBytes<3> unknown [[comment("Three of the four flags in Sierra's Fb98 File Formats.txt: B&W picture, color picture, player card, audio play-by-play")]];
} [[format("player_format")]];

fn player_format(ref auto p) {
    str position = position_name(decode(addressof(p.position)));
    return std::format("{} {} {} {}", cu16_format(p.id),
        ctext_format(p.firstName), ctext_format(p.lastName), position);
};

Header header @ 0x00;
Player players[(std::mem::size() - 60) / 60] @ 0x3C;
