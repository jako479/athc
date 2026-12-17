// FBPro98 .lge league file, ImHex pattern. Layout: lge.md.
// Team (T03) and roster (R03) chunks are masked on disk; their fields show
// the unmasked values, while the hex view highlights the bytes on disk.

#pragma description "Front Page Sports Football Pro '98 league (.lge)"
#pragma magic [ 4C 30 33 3A ] @ 0x00
#pragma endian little

import std.io;
import std.mem;
import std.sys;

// ---- Plain text ----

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

fn hex_bytes(u128 address, u128 size, u32 team, u128 start) {
    str s;
    for (u128 i = 0, i < size, i += 1) {
        if (i > 0)
            s += " ";
        s += std::format("{:02X}", unmask(team, start, address + i));
    }
    return s;
};

// ---- Mask (lge.md section 8) ----

// Byte i of a masked chunk is XORed with (0x69 * team + i) mod 256. Team is the
// chunk's clear team number; Start is the address of its first masked byte.
fn unmask(u32 team, u128 start, u128 address) {
    return std::mem::read_unsigned(address, 1) ^ ((0x69 * team + (address - start)) & 0xFF);
};

struct MU8<auto Team, auto Start> {
    u8 raw;
} [[sealed, format("mu8_format")]];

fn mu8_value(ref auto v) {
    return unmask(v.Team, v.Start, addressof(v));
};

fn mu8_format(ref auto v) {
    return mu8_value(v);
};

struct MU16<auto Team, auto Start> {
    u8 raw[2];
} [[sealed, format("mu16_format")]];

fn mu16_format(ref auto v) {
    u128 a = addressof(v);
    return unmask(v.Team, v.Start, a) | (unmask(v.Team, v.Start, a + 1) << 8);
};

struct MText<auto Team, auto Start, auto Size> {
    u8 raw[Size];
} [[sealed, format("mtext_format")]];

fn mtext_format(ref auto v) {
    str s;
    u128 a = addressof(v);
    for (u128 i = 0, i < sizeof(v), i += 1) {
        u8 c = unmask(v.Team, v.Start, a + i);
        if (c == 0)
            break;
        s += char(c);
    }
    return s;
};

struct MBytes<auto Team, auto Start, auto Size> {
    u8 raw[Size];
} [[sealed, format("mbytes_format")]];

fn mbytes_format(ref auto v) {
    return hex_bytes(addressof(v), sizeof(v), v.Team, v.Start);
};

// One color: red, green, blue, each 0-63.
struct MRGB<auto Team, auto Start> {
    u8 raw[3];
} [[sealed, format("mrgb_format")]];

fn mrgb_format(ref auto v) {
    u128 a = addressof(v);
    return std::format("{}, {}, {}",
        unmask(v.Team, v.Start, a),
        unmask(v.Team, v.Start, a + 1),
        unmask(v.Team, v.Start, a + 2));
};

fn stadium_type_format(ref auto v) {
    u8 x = mu8_value(v);
    match (x) {
        (0): return "0 (outdoor grass)";
        (1): return "1 (outdoor turf)";
        (2): return "2 (indoor turf)";
        (_): return std::format("{}", x);
    }
};

fn computer_human_format(ref auto v) {
    u8 x = mu8_value(v);
    match (x) {
        (0): return "0 (Computer)";
        (1): return "1 (Human)";
        (_): return std::format("{}", x);
    }
};

fn mode_format(ref auto v) {
    u8 x = mu8_value(v);
    match (x) {
        (0): return "0 (Basic)";
        (1): return "1 (Standard)";
        (2): return "2 (Advanced)";
        (_): return std::format("{}", x);
    }
};

// ---- L03: league ----

fn league_size_format(u8 x) {
    match (x) {
        (0): return "0 (8 teams)";
        (1): return "1 (10 teams)";
        (2): return "2 (12 teams)";
        (3): return "3 (18 teams)";
        (4): return "4 (28 teams)";
        (5): return "5 (30 teams)";
        (6): return "6 (2 teams, Pro Bowl)";
        (_): return std::format("{}", x);
    }
};

fn league_type_format(u8 x) {
    match (x) {
        (0): return "0 (continuing)";
        (1): return "1 (single season)";
        (2): return "2 (Pro Bowl)";
        (_): return std::format("{}", x);
    }
};

fn stage_format(u8 x) {
    match (x) {
        (0): return "0 (start)";
        (1): return "1 (college draft start)";
        (2): return "2 (college draft paused)";
        (3): return "3 (college draft end)";
        (4): return "4 (supplemental draft start)";
        (5): return "5 (supplemental draft paused)";
        (6): return "6 (supplemental draft end)";
        (7): return "7 (training camp start)";
        (8): return "8 (training camp end)";
        (9): return "9 (season start)";
        (10): return "10 (season running)";
        (11): return "11 (season end)";
        (12): return "12 (playoffs start)";
        (13): return "13 (playoffs end)";
        (14): return "14 (transition)";
        (15): return "15 (no bye info)";
        (_): return std::format("{}", x);
    }
};

fn file_type_format(u8 x) {
    match (x) {
        (0): return "0 (master)";
        (1): return "1 (original)";
        (2): return "2 (copy)";
        (_): return std::format("{}", x);
    }
};

fn quarter_length_format(u8 x) {
    match (x) {
        (0): return "0 (5 minutes)";
        (1): return "1 (10 minutes)";
        (2): return "2 (15 minutes)";
        (_): return std::format("{}", x);
    }
};

// One bit per rule, low bit first.
bitfield GroundRules {
    fatigue : 1;
    fumbles : 1;
    injuries : 1;
    interceptions : 1;
    penalties : 1;
    clock45 : 1 [[comment("45-second clock")]];
    fastSim : 1;
    leftover : 1 [[comment("Never set by the game: leftover memory")]];
};

struct League {
    char tag[4];
    u32 size;
    u8 leagueSize [[format("league_size_format")]];
    u8 conferences;
    u8 leagueType [[format("league_type_format")]];
    u8 stage [[format("stage_format")]];
    u8 fileType [[format("file_type_format")]];
    u8 nflLeague [[comment("1 when every team is an NFL team")]];
    u16 uniqueId [[comment("Unused")]];
    u16 nextPlayerId;
    u16 baseYear;
    u8 seasonsPlayed;
    u8 quarterLength [[format("quarter_length_format")]];
    GroundRules groundRules;
    Text<25> name;
    Text<25> championship;
    Text<17> commissionerPhone [[comment("Unused")]];
    u8 conferenceIds[conferences];
    u8 automaticRetirement;
    u8 salaryCaps;
    u8 tradesDisabled;
    u32 flags;
    std::assert(tag == "L03:", "L03 chunk expected");
} [[format("league_format")]];

fn league_format(ref auto l) {
    return std::format("{} ({})", text_format(l.name), l.baseYear + l.seasonsPlayed);
};

// ---- C03: conference ----

struct ConferenceChunk {
    char tag[4];
    u32 size;
    u8 id;
    u8 index;
    u8 divisions;
    u8 real [[comment("1 a real conference, 0 an internal unit only")]];
    Text<25> name;
    u8 divisionIds[divisions];
    std::assert(tag == "C03:", "C03 chunk expected");
};

// ---- D03: division ----

struct DivisionChunk {
    char tag[4];
    u32 size;
    u8 id;
    u8 conference;
    u8 index;
    u8 teams;
    Text<25> name;
    u8 teamNumbers[teams];
    std::assert(tag == "D03:", "D03 chunk expected");
};

// ---- T03: team, masked ----

struct Colors<auto Team, auto Start> {
    MRGB<Team, Start> helmet;
    MRGB<Team, Start> lightJersey [[comment("Also the shoes")]];
    MRGB<Team, Start> darkJersey;
    MRGB<Team, Start> lightPants [[comment("Also the helmet trim")]];
    MRGB<Team, Start> darkPants;
    MRGB<Team, Start> lightJerseyStripe;
    MRGB<Team, Start> darkJerseyStripe;
    MRGB<Team, Start> lightPantsStripe [[comment("Also the helmet stripe and facemask")]];
    MRGB<Team, Start> darkPantsStripe;
    MRGB<Team, Start> lightSockStripe;
    MRGB<Team, Start> darkSockStripe;
};

// Team Profile weights.
struct Profile<auto Team, auto Start> {
    MU8<Team, Start> passAggressive;
    MU8<Team, Start> passBalanced;
    MU8<Team, Start> passConservative;
    MU8<Team, Start> rushAggressive;
    MU8<Team, Start> rushBalanced;
    MU8<Team, Start> rushConservative;
};

struct TeamFields<auto Team, auto Start> {
    MU8<Team, Start> conference;
    MU8<Team, Start> division;
    MU8<Team, Start> slot;
    MU8<Team, Start> cityId [[comment("CITIES.DAT city id")]];
    MU8<Team, Start> stadiumType [[format("stadium_type_format")]];
    MU8<Team, Start> ownership [[format("computer_human_format")]];
    MU8<Team, Start> playcallMode [[format("mode_format")]];
    MU8<Team, Start> actionMode [[format("mode_format")]];
    MU8<Team, Start> management [[format("computer_human_format")]];
    Colors<Team, Start> colors;
    Profile<Team, Start> offenseProfile;
    Profile<Team, Start> defenseProfile;
    MText<Team, Start, 17> teamName;
    MText<Team, Start, 17> nickname;
    MText<Team, Start, 5> abbreviation;
    MText<Team, Start, 17> stadium;
    MText<Team, Start, 25> headCoach;
    u8 password[9] [[comment("Team password, left masked")]];
    MU8<Team, Start> nflTeamId [[comment("0 = custom team")]];
    MBytes<Team, Start, 16> unused;
    MText<Team, Start, 9> draftProfile;
};

struct TeamChunk {
    char tag[4];
    u32 size;
    u8 team;
    TeamFields<team, $> fields [[inline]];
    std::assert(tag == "T03:", "T03 chunk expected");
} [[format("team_chunk_format")]];

fn team_chunk_format(ref auto t) {
    return std::format("{} {} {}", t.team,
        mtext_format(t.fields.teamName), mtext_format(t.fields.nickname));
};

// ---- R03: roster, masked ----

// Draft strategy ranks, 0-9, one per strategy; trade stays at 0.
struct StrategyRanks<auto Team, auto Start> {
    MU8<Team, Start> runInside;
    MU8<Team, Start> runOutside;
    MU8<Team, Start> passLong;
    MU8<Team, Start> passShort;
    MU8<Team, Start> defendRun;
    MU8<Team, Start> defendPass;
    MU8<Team, Start> rushPass;
    MU8<Team, Start> kicking;
    MU8<Team, Start> punting;
    MU8<Team, Start> trade;
};

// One Training Camp row: a percentage per rating, in .pyr order.
struct CampRow<auto Team, auto Start> {
    MU8<Team, Start> ratings[8] [[comment("AC AG DI EN HA IN SP ST")]];
};

// One position's rating weights: 8 four-bit values, low nibble first,
// in .pyr ratings order.
struct MWeights<auto Team, auto Start> {
    u8 raw[4];
} [[sealed, format("mweights_format")]];

fn mweights_format(ref auto v) {
    u128 a = addressof(v);
    str s;
    for (u128 i = 0, i < 4, i += 1) {
        u8 b = unmask(v.Team, v.Start, a + i);
        if (i > 0)
            s += " ";
        s += std::format("{} {}", b & 0x0F, b >> 4);
    }
    return s;
};

// The computer's player-value weights, one row per .pyr position. The game
// writes its built-in table on every save.
struct RatingWeights<auto Team, auto Start> {
    MWeights<Team, Start> qb [[comment("AC AG DI EN HA IN SP ST")]];
    MWeights<Team, Start> fb;
    MWeights<Team, Start> hb;
    MWeights<Team, Start> te;
    MWeights<Team, Start> wr;
    MWeights<Team, Start> c;
    MWeights<Team, Start> g;
    MWeights<Team, Start> t;
    MWeights<Team, Start> de;
    MWeights<Team, Start> dt;
    MWeights<Team, Start> lb;
    MWeights<Team, Start> cb;
    MWeights<Team, Start> s;
    MWeights<Team, Start> k;
    MWeights<Team, Start> p;
};

struct RosterFields<auto Team, auto Start> {
    MU16<Team, Start> players[63] [[comment("Player ids (.pyr), 0 = empty. Slots 1-34 Assigned, 35-46 Open Active, 47-53 Open Inactive, 54-63 Injured Reserve")]];
    MU8<Team, Start> numbers[63] [[comment("Jersey number per slot")]];
    StrategyRanks<Team, Start> strategyRanks;
    CampRow<Team, Start> trainingCamp[8] [[comment("One row per group QB, RB, REC, OL, DL, LB, DB, P/K")]];
    RatingWeights<Team, Start> ratingWeights;
};

struct RosterChunk {
    char tag[4];
    u32 size;
    u16 team;
    RosterFields<team, $> fields [[inline]];
    std::assert(tag == "R03:", "R03 chunk expected");
};

// ---- Tree ----

struct Team {
    TeamChunk team;
    RosterChunk roster;
} [[format("team_format")]];

fn team_format(ref auto t) {
    return team_chunk_format(t.team);
};

struct Division {
    DivisionChunk division;
    Team teams[division.teams];
} [[format("division_format")]];

fn division_format(ref auto d) {
    return text_format(d.division.name);
};

struct Conference {
    ConferenceChunk conference;
    Division divisions[conference.divisions];
};

// ---- S03: schedule ----

fn status_format(s8 x) {
    if (x == -2)
        return "-2 (play paused)";
    if (x == -1)
        return "-1 (sim paused)";
    match (x) {
        (0): return "0 (done)";
        (1): return "1 (sim)";
        (2): return "2 (play)";
        (3): return "3 (paused)";
        (_): return std::format("{}", x);
    }
};

struct Game {
    s8 teamA [[comment("Home team number; -1 when not yet known")]];
    s8 scoreA [[comment("-1 when not played")]];
    s8 teamB [[comment("Away team number; -1 when not yet known")]];
    s8 scoreB [[comment("-1 when not played")]];
    u8 overtime;
    s8 status [[format("status_format")]];
} [[format("game_format")]];

fn game_format(ref auto g) {
    str s = std::format("{} vs {}", g.teamA, g.teamB);
    if (g.status == 0)
        s += std::format(": {}-{}", g.scoreA, g.scoreB);
    if (g.overtime != 0)
        s += " OT";
    return s;
};

struct Week {
    u8 gameCount;
    Game games[gameCount];
} [[format("week_format")]];

fn week_format(ref auto w) {
    return std::format("{} games", w.gameCount);
};

struct Schedule {
    char tag[4];
    u32 size;
    u8 regularWeeks;
    u8 playoffRounds;
    u8 weeksPlayed [[comment("255 after the last playoff game")]];
    Week weeks[regularWeeks + playoffRounds];
    if ($ < addressof(this) + 8 + size)
        u8 leftover[addressof(this) + 8 + size - $];
    std::assert(tag == "S03:", "S03 chunk expected");
};

// ---- File ----

struct LeagueFile {
    League league;
    Conference conferences[league.conferences];
    Schedule schedule;
    if (!std::mem::eof())
        u8 trailing[std::mem::size() - $];
};

LeagueFile lge @ 0x00;
