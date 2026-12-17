// FBPro98 .pln game plan — ImHex pattern converted from Hex Workshop .hsl.
// Layout: pln.md. Source: pln.hsl
// Notes:
// - Hex Workshop had: #pragma byteorder(little_endian)
//   ImHex equivalent: #pragma endian little
// - Enum BLOCK_TYPE values in the .hsl were string literals ("G95:", etc.)
//   ImHex doesn't support enum string literals

#pragma description "Front Page Sports Football Pro '98 game plan (.pln)"
#pragma magic [ 47 39 35 3A ] @ 0x00
#pragma endian little
#pragma pattern_limit 200000

import std.mem;
import std.sys;

// ---- 4-byte tags (little-endian) ----
enum BlockType : u32 {
    G95 = 0x3A353947,  // "G95:"
    J95 = 0x3A35394A,  // "J95:"
    S98 = 0x3A383953   // "S98:"
};

// ---- Stock/custom flag ----
enum StockFlag : u8 {
    NOT_STOCK = 0x00,
    STOCK     = 0x01
};

// ---- One play entry (variable-length if not stock) ----
struct PlayInPlan {
    StockFlag stockFlag;   // 0x00 not stock, 0x01 stock
    if (stockFlag != StockFlag::NOT_STOCK && stockFlag != StockFlag::STOCK)
        continue;
    u8        playCategory;
    u8        specialCategory;
    u8        userCategory;

    //std::assert(stockFlag == StockFlag::NOT_STOCK || stockFlag == StockFlag::STOCK, "Invalid stock flag");

    if (stockFlag == StockFlag::NOT_STOCK) {
        char playName[];   // Play file path, NUL-terminated
    } else {
        char  playName[8]; // Stock play name, NUL-padded
        u32   dataOffset;  // Offset of the stock play's data in STOCK98.DAT
        u16   dataSize;    // Size of that data in bytes
    }
};

// ---- Audibles: one play index per direction; dropped from the game ----
struct Audibles {
    u8 up;
    u8 down;
    u8 left;
    u8 right;
};

// ---- G95: header + four ordered offset arrays + play data ----
struct G95 {
    BlockType id;   // "G95:"
    u32       len;  // data length (excludes id+len)

    Audibles audible;     // always 00 01 02 03
    u16 playOffsets[86];  // 64 Normal, 20 Special, 2 Clock
                          // Offset from 0x0C to the start of each play in the
                          // plan; Any empty slots have an offset of 0.
                          // Normal plays have specialCategory of 0.
                          // Special plays go in order of specialCategory,
                          // 1-10, alternating between non-stock and stock
                          // versions of each. Stock specials and clock plays
                          // have playCategory and userCategory 1 on offense,
                          // 0 on defense.

    // Plays continue until the end of the G95 block (id+len header is 8 bytes,
    // then `len` bytes of data).
    PlayInPlan plays[while($ < addressof(this) + 8 + len)];

    std::assert(id == BlockType::G95, "Invalid block ID");
};

// ---- J95: header + 7-byte data (length = 0x07) ----
enum ProfileType : u8 { DEFENSE = 0, OFFENSE = 1 };

struct J95 {
    BlockType   id;   // "J95:"
    u32         len;  // data length (excludes id+len)

    // data (1 + 2 + 2 + 2 = 7 bytes)
    ProfileType profileType;    // 0=DEFENSE, 1=OFFENSE
    u16         numCustomPlays;
    u16         numStockPlays;
    u16         numSpecialPlays;

    std::assert(id == BlockType::J95, "Invalid block ID");
    std::assert(len == 7, "Invalid data length");
};

// ---- S98: header + length-prefixed filename (last block) ----
struct S98 {
    BlockType id;   // "S98:"
    u32       len;  // data length (excludes id+len)

    char      map_filename[len];  // STOCK98.MAP (null-terminated): the stock play index

    std::assert(id == BlockType::S98, "Invalid block ID");
    std::assert(len == 12, "Invalid data length");
};

// ---- Top-level file ----
struct PlnFile {
    G95 g95;    // 0x00
    J95 j95;    // 8 + G95 size
    S98 s98;    // 23 + G95 size
    if (!std::mem::eof())
        u8 pad;     // parity pad, 0x00
};


PlnFile plnfile_at_0x00 @ 0x00;
