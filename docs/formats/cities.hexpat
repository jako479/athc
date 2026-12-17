// FBPro98 CITIES.DAT city table, ImHex pattern. Layout: cities.md.

#pragma description "Front Page Sports Football Pro '98 city table (CITIES.DAT)"
#pragma magic [ 43 54 4C 3A ] @ 0x00
#pragma endian little

import std.io;
import std.mem;
import std.sys;

// Fixed-size text; bytes after the first NUL are leftovers.
struct Text<auto Size> {
    char raw[Size];
} [[sealed, format("text_format")]];

fn text_format(ref auto t) {
    str s;
    for (u32 i = 0, i < sizeof(t), i += 1) {
        if (t.raw[i] == 0)
            break;
        s += t.raw[i];
    }
    return s;
};

// An inclusive percentage range of a 1-100 roll; 0 0 is an outcome that never
// happens.
struct Range {
    u8 low;
    u8 high;
} [[format("range_format")]];

fn range_format(ref auto r) {
    if (r.low == 0 && r.high == 0)
        return "never";
    return std::format("{}-{}", r.low, r.high);
};

// ---- Header tables ----

// Odds of the five temperature bands for one level.
struct TempLevel {
    Range veryCold;
    Range cold;
    Range ideal;
    Range hot;
    Range veryHot;
};

// CTL: temperature odds, level A (hottest) to G (coldest).
struct CTL {
    char tag[4];
    u32 size;
    TempLevel levelA;
    TempLevel levelB;
    TempLevel levelC;
    TempLevel levelD;
    TempLevel levelE;
    TempLevel levelF;
    TempLevel levelG;
    std::assert(tag == "CTL:", "CTL chunk expected");
};

// The game picks a degree from low to high - 1.
struct Degrees {
    u8 low;
    u8 high;
} [[format("degrees_format")]];

fn degrees_format(ref auto d) {
    return std::format("{}-{} F", d.low, d.high - 1);
};

// CTR: degrees Fahrenheit of each temperature band.
struct CTR {
    char tag[4];
    u32 size;
    Degrees veryCold;
    Degrees cold;
    Degrees ideal;
    Degrees hot;
    Degrees veryHot;
    std::assert(tag == "CTR:", "CTR chunk expected");
};

// Degrees to add at 70-74, 75-79, 80-84, 85-89, 90-94 and 95 F and up.
struct HeatRow {
    s8 values[6];
};

// CHI: heat index, unused by the game. Row n is humidity from 10 x n percent.
struct CHI {
    char tag[4];
    u32 size;
    HeatRow rows[11];
    std::assert(tag == "CHI:", "CHI chunk expected");
};

// Degrees to subtract at 51-55 F, then every 5 degrees down to 10 F and below.
struct ChillRow {
    u8 values[10];
};

// CWC: wind chill, unused by the game. Rows: under 10 mph, 10-14, 15-19,
// 20-24, 25-29, 30-34, 35 mph and up.
struct CWC {
    char tag[4];
    u32 size;
    ChillRow rows[7];
    std::assert(tag == "CWC:", "CWC chunk expected");
};

// ---- CTY: city ----

// Odds of each outcome the game's weather screen shows.
struct Weather {
    Range clear;
    Range partlyCloudy;
    Range cloudy;
    Range rainSnow [[comment("Never read: any other roll is rain or snow")]];
    char tempLevel [[comment("A-G: the CTL level to roll the temperature on")]];
    u8 humidity [[comment("Base humidity percent")]];
};

fn stadium_type_format(u8 v) {
    match (v) {
        (0): return "0 (outdoor grass)";
        (1): return "1 (outdoor turf)";
        (2): return "2 (indoor turf)";
        (_): return std::format("{}", v);
    }
};

struct City {
    char tag[4];
    u32 size;
    u8 id [[comment("The value a .lge team chunk stores")]];
    Text<16> name [[comment("At most 15 characters and a NUL")]];
    u8 wind [[comment("Base wind speed in mph")]];
    Weather augSept;
    Weather october;
    Weather november;
    Weather december;
    Weather january;
    u8 stadiumId [[comment("The stadium art the game draws")]];
    u8 stadiumType [[format("stadium_type_format")]];
    Text<32> stadium;
    std::assert(tag == "CTY:", "CTY chunk expected");
} [[format("city_format")]];

fn city_format(ref auto c) {
    return std::format("{} {}", c.id, text_format(c.name));
};

// ---- File ----

struct CitiesFile {
    CTL ctl;
    CTR ctr;
    CHI chi;
    CWC cwc;
    City cities[while(!std::mem::eof())];
};

CitiesFile cities @ 0x00;
