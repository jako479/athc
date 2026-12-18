// FBPro98 .boa image archive, ImHex pattern. Layout: boa.md.

#pragma description "Front Page Sports Football Pro '98 image archive (.boa)"
#pragma endian little
#pragma pattern_limit 2000000
#pragma array_limit 4000000

import std.core;
import std.io;
import std.mem;
import std.sys;

// ---- Palette (boa.md section 3) ----

// Red, green and blue, each 0-255.
struct Colour {
    u8 red;
    u8 green;
    u8 blue;
} [[sealed, format("colour_format")]];

fn colour_format(ref auto c) {
    return std::format("{} {} {}", c.red, c.green, c.blue);
};

// ---- Directory (section 4) ----

struct Entry {
    char name[8] [[comment("Padded with spaces")]];
    u32 offset [[comment("Where the image starts")]];
} [[format("entry_format")]];

fn entry_format(ref auto e) {
    if (e.offset == 0)
        return "end";
    return std::format("{} at 0x{:06X}", e.name, e.offset);
};

// ---- Image (section 5) ----

fn flags_format(u32 v) {
    str s = std::format("{}", v);
    if (v & 1) s = s + ", own palette";
    if (v & 2) s = s + ", no pixels";
    return s;
};

struct Image {
    u32 number = std::core::array_index();
    // Images are back to back, except in buccmugs.boa (one extra byte each).
    u32 gap = parent.directory[number].offset - $;
    if (gap > 0)
        padding[gap];
    u32 x;
    u32 y;
    u16 centreX [[comment("Usually x + width / 2")]];
    u16 centreY [[comment("Usually y + height / 2")]];
    u8 firstColour [[comment("First palette entry the art uses, with an own palette")]];
    u8 lastColour [[comment("Last palette entry the art uses")]];
    u8 unused1[2];
    u32 unused2[2];
    u32 width;
    u32 height;
    u32 flags [[format("flags_format")]];
    if (flags & 1)
        Colour palette[256];
    if (!(flags & 2))
        u8 pixels[width * height];
} [[format("image_format")]];

fn image_format(ref auto i) {
    return std::format("{} x {}", i.width, i.height);
};

// ---- File ----

struct Archive {
    u32 unknown0 [[comment("1 in every file")]];
    u32 unknown1 [[comment("0 in every file")]];
    u32 unknown2 [[comment("8 in every file")]];
    u32 count;
    Colour palette[256];
    Entry directory[count + 1];
    Image images[count];
    // buccmugs.boa has one extra byte after each image, the last included.
    if ($ < std::mem::size())
        padding[std::mem::size() - $];
    std::assert(directory[count].offset == 0, "End entry expected");
};

Archive archive @ 0x00;
