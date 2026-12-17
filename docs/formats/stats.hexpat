// FBPro98 .dat statistics file and its .idx index, ImHex pattern. Layout: stats.md.
// One pattern for both files: the header tells them apart.

#pragma description "Front Page Sports Football Pro '98 statistics (.dat) and index (.idx)"
#pragma endian little
#pragma array_limit 0x100000
#pragma pattern_limit 0x1000000

import std.io;
import std.mem;

// ---- Record types (stats.md sections 4 and 5) ----

fn block_base(u16 type) {
    if (type >= 198) return 198;
    if (type >= 164) return 164;
    if (type >= 130) return 130;
    if (type >= 96) return 96;
    if (type >= 64) return 64;
    if (type >= 32) return 32;
    return 0;
};

fn block_name(u16 base) {
    match (base) {
        (0): return "player last game";
        (32): return "player season";
        (64): return "player career";
        (96): return "team last game";
        (130): return "team season";
        (164): return "opponents last game";
        (198): return "opponents season";
    }
};

// Categories 14-16 hold different values in player and team blocks;
// opponents' blocks use the team layout.
fn block_category_name(u16 base, u16 category) {
    if (base >= 96) {
        if (category == 14) return "first downs";
        if (category == 15) return "third and fourth downs";
        return "game details";
    }
    if (category == 14) return "Hall of Fame points";
    if (category == 15) {
        if (base == 0) return "Player of the Game";
        if (base == 32) return "All-Pro team";
        return "awards";
    }
    if (base == 0) return "penalties";
    if (base == 32) return "unused";
    return "Hall of Fame nominee";
};

fn category_name(u16 base, u16 category) {
    if (category >= 14 && category <= 16)
        return block_category_name(base, category);
    match (category) {
        (0): return "extra points";
        (1): return "field goals";
        (2): return "rushing";
        (3): return "passing";
        (4): return "receiving";
        (5): return "interceptions";
        (6): return "punting";
        (7): return "punt returns";
        (8): return "kick returns";
        (9): return "fumbles";
        (10): return "fumble recoveries";
        (11): return "sacks";
        (12): return "safeties";
        (13): return "tackles";
        (17): return "two-point conversions";
        (_): return std::format("category {}", category);
    }
};

fn type_name(u16 type) {
    u16 base = block_base(type);
    return std::format("{}, {}", block_name(base), category_name(base, type - base));
};

fn type_format(u16 type) {
    return std::format("{} ({})", type, type_name(type));
};

// ---- Values by category; values past the last one hold leftover memory ----

struct ExtraPoints {
    s16 attempts;
    s16 made;
    s16 leftover[6];
};

// Low byte made, high byte attempts.
struct FieldGoalRange {
    u8 made;
    u8 attempts;
} [[format("field_goal_range_format")]];

fn field_goal_range_format(ref auto r) {
    return std::format("{} of {}", r.made, r.attempts);
};

struct FieldGoals {
    s16 long;
    FieldGoalRange from10to19;
    FieldGoalRange from20to29;
    FieldGoalRange from30to39;
    FieldGoalRange from40to49;
    FieldGoalRange from50;
    s16 leftover[2];
};

// Rushing, receiving, interceptions, kick returns and fumble recoveries.
struct YardsAndTouchdowns {
    s16 count;
    s16 yards;
    s16 long;
    s16 touchdowns;
    s16 leftover[4];
};

struct Passing {
    s16 attempts;
    s16 yards;
    s16 long;
    s16 touchdowns;
    s16 completions;
    s16 interceptions;
    s16 sacked;
    s16 sackYards;
};

struct Punting {
    s16 punts;
    s16 yards;
    s16 long;
    s16 touchdowns [[comment("Always 0")]];
    s16 blocked;
    s16 returns;
    s16 returnYards;
    s16 touchbacks;
};

struct PuntReturns {
    s16 returns;
    s16 yards;
    s16 long;
    s16 touchdowns;
    s16 fairCatches;
    s16 leftover[3];
};

struct OneCount {
    s16 count;
    s16 leftover[7];
};

struct TwoPoint {
    s16 attempts;
    s16 made;
    s16 leftover[6];
};

struct Unmapped {
    s16 values[8];
};

// ---- Categories 14-16, by block (stats.md section 5.2) ----

struct FirstDowns {
    s16 total;
    s16 rushing;
    s16 passing;
    s16 penalty;
    s16 leftover[4];
};

struct ThirdAndFourthDowns {
    s16 firstDowns;
    s16 thirdAttempts;
    s16 thirdMade;
    s16 fourthAttempts;
    s16 fourthMade;
    s16 leftover[3];
};

// Score = own x 256 + opponent's, so the low byte is the opponent's.
struct GameDetails {
    s16 opponent [[comment("Team number")]];
    s16 penalties;
    s16 penaltyYards;
    s16 possessionSeconds;
    u8 opponentScore;
    u8 score;
    s16 fumblesLost;
    s16 leftover[2];
};

struct HallOfFamePoints {
    s16 count;
    s16 conference [[comment("Conference index")]];
    s16 points;
    s16 leftover[5];
};

struct PlayerOfTheGame {
    s16 points [[comment("Hall of Fame points for the game, bonus included")]];
    s16 player;
    s16 team;
    s16 opponent;
    s16 leftover[4];
};

// All-Pro team, Coach of the Year (season id 4096) and awards.
struct Winner {
    s16 leftover0;
    s16 winner [[comment("Player id; team number for Coach of the Year")]];
    s16 leftover[6];
};

struct HallOfFameNominee {
    s16 unused0 [[comment("Holds leftover memory")]];
    s16 points [[comment("Career Hall of Fame points at retirement")]];
    s16 yearRetired;
    s16 yearElected [[comment("0 until elected")]];
    s16 leftover[4];
};

struct Category14<auto Type> {
    if (Type >= 96)
        FirstDowns values [[inline]];
    else
        HallOfFamePoints values [[inline]];
};

struct Category15<auto Type> {
    if (Type >= 96)
        ThirdAndFourthDowns values [[inline]];
    else if (Type < 32)
        PlayerOfTheGame values [[inline]];
    else
        Winner values [[inline]];
};

struct Category16<auto Type> {
    if (Type >= 96)
        GameDetails values [[inline]];
    else if (Type < 32)
        OneCount values [[inline, comment("Penalties")]];
    else if (Type >= 64)
        HallOfFameNominee values [[inline]];
    else
        Unmapped values [[inline]];
};

// ---- File header (stats.md section 2): c-tree's, the same in both files ----

struct FileHeader {
    u32 fileEnd [[comment("File size - 1")]];
    u32 deleteStack [[comment("Last deleted slot (.dat) or last freed node (.idx); 0 when none")]];
    u32 usedEnd [[comment("Last byte ever used; never shrinks")]];
    u32 resourceHeader;
    u32 lastMember;
    u32 serialNumber [[comment("Records ever added")]];
    u32 entries [[comment("Records in use, or index entries")]];
    u32 root [[comment("Root node; 0 when empty")]];
    u32 fileId;
    u32 serverId;
    u16 version [[comment("c-tree configuration at creation")]];
    u16 nodeSize [[comment("Index node size")]];
    u16 recordSize [[comment("Record length")]];
    u16 growth [[comment("File growth step")]];
    u16 fileMode [[comment("1 shared; the game creates both files with 1")]];
    u16 permanentMode;
    u16 leafBytes [[comment("Most entry bytes in a leaf")]];
    u16 nonLeafBytes [[comment("Most entry bytes in a non-leaf node")]];
    u8 updateFlag [[comment("0 clean")]];
    u8 keyType;
    u8 duplicates [[comment("0 in the .idx: no duplicate keys")]];
    u8 deleteType;
    u8 keyPadding;
    u8 flavor;
    u8 alignment;
    u8 pointerSize;
    u16 fileType [[comment("0 data, 1 index")]];
    u16 keySize [[comment("Type then id, 2 bytes each")]];
    u16 members;
    u16 memberNumber;
    u32 firstLeaf [[comment("Leftmost leaf; 0 when empty")]];
    u32 superfileMember;
    u32 headerPosition;
    u32 superfileHeader;
    u32 timeId;
    u16 superfileType;
    u16 markEntries;
    u16 nameLength;
    u16 extendedMode;
    u32 definitionMask;
    u32 transactionMark;
    u32 headerSequence;
    u32 timeStamp;
    u8 reserved[12];
};

// ---- .dat ----

// A slot holds a record, or is deleted: a deleted slot starts with 0xFF,
// which no record type uses.
struct Slot {
    if (std::mem::read_unsigned($, 1) == 0xFF) {
        u8 mark;
        u32 next [[comment("Slot deleted before this one; 0 ends the stack")]];
        u8 leftover[15];
    } else {
        u16 type [[format("type_format")]];
        u16 id [[comment("Player id in player blocks, team number in team blocks; category 15 player records have their own ids; never 0")]];
        match (type - block_base(type)) {
            (0): ExtraPoints values;
            (1): FieldGoals values;
            (2): YardsAndTouchdowns values;
            (3): Passing values;
            (4): YardsAndTouchdowns values;
            (5): YardsAndTouchdowns values;
            (6): Punting values;
            (7): PuntReturns values;
            (8): YardsAndTouchdowns values;
            (9): OneCount values;
            (10): YardsAndTouchdowns values;
            (11): OneCount values;
            (12): OneCount values;
            (13): OneCount values;
            (14): Category14<type> values;
            (15): Category15<type> values;
            (16): Category16<type> values;
            (17): TwoPoint values;
            (_): Unmapped values;
        }
    }
} [[format("slot_format")]];

fn slot_format(ref auto s) {
    if (std::mem::read_unsigned(addressof(s), 1) == 0xFF)
        return "deleted";
    return std::format("{} {}", s.id, type_name(s.type));
};

struct Dat {
    FileHeader header;
    u8 fill[12] [[comment("All 0xFF, up to the first slot")]];
    Slot slots[(header.usedEnd - 139) / 20];
    if (!std::mem::eof())
        u8 unused[std::mem::size() - $] [[comment("All 0xFF")]];
};

// ---- .idx ----

// The key is type then id, big-endian, so entries sort by type, then id.
struct Entry {
    u32 pointer [[comment("Leaf: .dat offset of the record. Non-leaf: .idx offset of the child")]];
    be u16 type;
    be u16 id;
} [[format("entry_format")]];

fn entry_format(ref auto e) {
    if (e.type == 0xFFFF && e.id == 0xFFFF)
        return std::format("last -> 0x{:X}", e.pointer);
    return std::format("{} {} -> 0x{:X}", e.id, type_name(e.type), e.pointer);
};

struct Node {
    u32 next [[comment("Next node on the same level; 0 on the last")]];
    u32 previous [[comment("Previous leaf; 0 on the first leaf and every non-leaf node; 0xFFFFFFFF on a freed node")]];
    u16 entryCount;
    u16 bytes [[comment("8 x entries")]];
    u8 zero[5];
    u8 leaf [[comment("1 leaf, 0 non-leaf")]];
    Entry entries[entryCount];
    u8 leftover[494 - 8 * entryCount];
} [[format("node_format")]];

fn node_format(ref auto n) {
    str kind = "non-leaf";
    if (n.leaf == 1)
        kind = "leaf";
    return std::format("{}, {} entries", kind, n.entryCount);
};

struct Idx {
    FileHeader header;
    u8 fill[384] [[comment("All 0xFF, the rest of block 0")]];
    Node nodes[(header.usedEnd + 1) / 512 - 1];
    if (!std::mem::eof())
        u8 unused[std::mem::size() - $] [[comment("All 0xFF")]];
};

// ---- File ----

// The header's node size (0x2A) is 512 in an .idx and 0 in a .dat.
struct StatsFile {
    if (std::mem::read_unsigned(0x2A, 2) == 512)
        Idx idx [[inline]];
    else
        Dat dat [[inline]];
};

StatsFile file @ 0x00;
