// FBPro98 injury.dat injury names, ImHex pattern. Layout: injury.md.
// msg.dat has the same layout.

#pragma description "Front Page Sports Football Pro '98 injury names (injury.dat)"
#pragma endian little

import std.core;
import std.mem;
import std.string;
import std.sys;

// ---- Header (injury.md section 2) ----

struct Header {
    u16 size [[comment("Bytes after this field: the file size - 2")]];
    u16 groupCount;
    std::assert(size == std::mem::size() - 2, "Size is not the file size - 2");
    std::assert(groupCount == 1, "Group count 1 expected");
};

// ---- Offset table (section 3) ----

// An offset counts from 0x02; show where its string starts in the file too.
struct Offset {
    u16 value;
} [[sealed, format("offset_format")]];

fn offset_format(ref auto o) {
    return std::format("0x{:04X} (at 0x{:04X})", o.value, o.value + 2);
};

// ---- Strings (section 4) ----

struct String {
    u32 index = std::core::array_index();
    std::string::NullString text;
} [[format("string_format")]];

fn string_format(ref auto s) {
    return std::format("{}: {}", s.index, s.text);
};

// ---- File ----

// The first offset is the table's end, 2 + 2n, so it gives the count n.
u32 count = (std::mem::read_unsigned(0x04, 2) - 2) / 2;

struct InjuryFile {
    Header header;
    Offset offsets[count];
    String strings[count];
};

InjuryFile injury @ 0x00;
