// FBPro98 FILE.DAT resource archive, ImHex pattern. Layout: file.md.

#pragma description "Front Page Sports Football Pro '98 resource archive (FILE.DAT)"
#pragma endian little
#pragma pattern_limit 2000000
#pragma array_limit 4000000

import std.core;
import std.io;
import std.mem;
import std.sys;

// ---- Index (file.md section 3) ----

// A member's name is not stored, only its hash; the member ends where the
// next entry's member starts.
struct Entry {
    u32 hash;
    u32 offset;
} [[format("entry_format")]];

// ---- Packed data (section 6) ----

// LZSS: groups of a flag byte and up to 8 items; a flag bit of 1 is a u16
// copy (low 4 bits + 3 bytes, from high 12 bits + 1 back), 0 is one byte.
struct Packed<auto Size> {
    u16 groups [[comment("Full groups of 8 items")]];
    u8 rest [[comment("Items in the short last group")]];
    u8 data[Size - 3];
};

// ---- Shape file (section 5) ----

struct Shape {
    u32 number = std::core::array_index();
    u8 flags [[comment("Bit 0: the pixels are packed")]];
    u8 unused;
    u16 width;
    u16 height;
    u16 size [[comment("width x height")]];
    if (flags & 1) {
        // No stored length: a packed shape ends where the next one starts.
        u32 end = number + 1 < parent.count ? parent.offsets[number + 1] : parent.size;
        Packed<end - parent.offsets[number] - 8> pixels;
    } else {
        u8 pixels[size];
    }
    std::assert(size == width * height, "Shape size is not width x height");
} [[format("shape_format")]];

fn shape_format(ref auto s) {
    return std::format("{} x {}{}", s.width, s.height, s.flags & 1 ? ", packed" : "");
};

struct ShapeFile {
    char tag[4];
    u32 size [[comment("Bytes after this field")]];
    u32 offsets[while(std::mem::read_unsigned($, 4) != 0)]
        [[comment("Shape starts, counted from the first offset")]];
    u32 end;
    u32 count = sizeof(offsets) / 4;
    Shape shapes[count];
};

// ---- Palette (section 7) ----

// Red, green and blue, each 0-63.
struct Colour {
    u8 red;
    u8 green;
    u8 blue;
} [[sealed, format("colour_format")]];

fn colour_format(ref auto c) {
    return std::format("{} {} {}", c.red, c.green, c.blue);
};

struct Palette {
    char tag[4];
    u32 size [[comment("0x80000308: 776 bytes; the top bit marks a chunk of chunks")]];
    char vgaTag[4];
    u32 vgaSize;
    Colour colours[256];
    std::assert(vgaTag == "VGA:", "VGA chunk expected");
    std::assert(vgaSize == 768, "768 colour bytes expected");
};

// ---- Screen (section 9) ----

// Up to 10 rows of the image.
struct Strip {
    u32 packed [[comment("Bytes of packed data that follow")]];
    Packed<packed> data;
};

struct Screen {
    char tag[4];
    u32 size [[comment("Bytes after this field")]];
    u32 start = $;
    u32 width;
    u32 height;
    Strip strips[while($ < start + size)];
} [[format("screen_format")]];

fn screen_format(ref auto s) {
    return std::format("{} x {}", s.width, s.height);
};

// ---- Font (section 10) ----

fn font_type_format(u8 v) {
    match (v) {
        (1): return "1 (one bit per pixel)";
        (3): return "3 (one byte per pixel)";
        (_): return std::format("{}", v);
    }
};

struct Font {
    char tag[4];
    u32 size [[comment("Bytes after this field")]];
    u32 offsetsStart [[comment("Counted from this field, like the next two")]];
    u32 widthsStart;
    u32 glyphsStart;
    u8 type [[format("font_type_format")]];
    u8 unknown;
    u8 first [[comment("Character code of the first glyph")]];
    u8 count;
    u8 maxWidth;
    u8 height;
    u16 offsets[count] [[comment("Glyph starts, counted from the glyph data")]];
    u8 widths[count];
    u8 glyphs[size - glyphsStart];
};

// ---- Script (section 11) ----

// The code's low 4 bits are the argument count; 15 is one text argument.
struct Command {
    u16 code;
    if ((code & 0xF) == 0xF) {
        char text[];
        if (sizeof(text) % 2 == 1)
            u8 pad;
    } else if ((code & 0xF) > 0) {
        s16 arguments[code & 0xF];
    }
} [[format("command_format")]];

fn command_format(ref auto c) {
    if ((c.code & 0xF) == 0xF)
        return std::format("0x{:04X} {}", c.code, c.text);
    return std::format("0x{:04X}", c.code);
};

struct Script<auto Size> {
    u32 start = $;
    u16 frames [[comment("Number of 0x0FF0 commands")]];
    u16 size [[comment("Bytes after this field")]];
    Command commands[while($ < start + Size)];
};

// ---- Members (section 4) ----

// The kind shows in the first bytes; box layouts, raw images and tables
// have no tag and stay plain bytes.
struct Member {
    u32 number = std::core::array_index();
    u32 hash = parent.index[number].hash;
    u32 size = parent.index[number + 1].offset - parent.index[number].offset;
    u32 start = $;
    str tag = std::mem::read_string($, 4);
    if (tag == "SHP:")
        ShapeFile shapeFile;
    else if (tag == "PAL:")
        Palette palette;
    else if (tag == "SCR:")
        Screen screen;
    else if (tag == "FNT:")
        Font font;
    else if (std::mem::read_unsigned($ + 4, 2) == 0x1111)
        Script<size> script;
    else
        u8 data[size];
    std::assert($ == start + size, "Member does not end where the next one starts");
} [[format("member_format")]];

// ---- Member names (section 4) ----

// Found outside the archive and confirmed by hash; "" for the unnamed.
fn member_name(u32 hash) {
    match (hash) {
        (0x411735E4): return "A7-26.SHP";
        (0x414435C3): return "ADVSUB1.DAT";
        (0x414438DA): return "ADVSUB2.DAT";
        (0x4151EFB1): return "ARCADE.PAL";
        (0x4151F394): return "ARCADE.TBL";
        (0x424140F4): return "BACKPAGE.64K";
        (0x4340D7D5): return "CAMS.BOX";
        (0x4340E3E7): return "CAMS.CFG";
        (0x43410F65): return "CAMS.SHP";
        (0x4341651A): return "CAMSASS.BOX";
        (0x4347D28B): return "CHAT.BOX";
        (0x4347ED9B): return "CHAT.PAL";
        (0x43480CF8): return "CHAT.SCX";
        (0x4352396D): return "CROWD.DAT";
        (0x4353CB5F): return "CTDB2.BOX";
        (0x43540C59): return "CTSNOW.PAL";
        (0x43542603): return "CTTURF.PAL";
        (0x43544801): return "CTMUD.PAL";
        (0x4354832E): return "CTGRASS.PAL";
        (0x435532AC): return "CURSOR.SHP";
        (0x4444F90C): return "DETAIL.PAL";
        (0x44451730): return "DETAIL.DAT";
        (0x444535CC): return "DETAIL.SCX";
        (0x46421D2A): return "FBHUGE.FON";
        (0x46424B6D): return "FBMEDIUM.FON";
        (0x46428112): return "FBSMALL.FON";
        (0x46477914): return "FGFLGSLO.SHP";
        (0x464B9F53): return "FLAG90.SHP";
        (0x464BB633): return "FLAG45.SHP";
        (0x464BCC73): return "FLAG0.SHP";
        (0x464BCFCE): return "FLAG180.SHP";
        (0x464BE55E): return "FLAG225.SHP";
        (0x464BE8F6): return "FLAG315.SHP";
        (0x464BEA5E): return "FLAG270.SHP";
        (0x464BEAF6): return "FLAG135.SHP";
        (0x464C18ED): return "FLAGS180.SHP";
        (0x464C28EF): return "FLAGS0.SHP";
        (0x464C3328): return "FLAGS135.SHP";
        (0x464C3528): return "FLAGS315.SHP";
        (0x464C3961): return "FLAGS270.SHP";
        (0x464C3966): return "FLAGS225.SHP";
        (0x464C49AB): return "FLAGS90.SHP";
        (0x464C5923): return "FLAGS45.SHP";
        (0x464C866E): return "FLDGOAL.PAL";
        (0x464C9727): return "FLAGSLO.SHP";
        (0x464C98D9): return "FLDGOAL.TTX";
        (0x474159FE): return "GADGETS.SHP";
        (0x47416005): return "GAMESET.SHP";
        (0x47416322): return "GAMESET.SCX";
        (0x47417CA5): return "GAMESET.DAT";
        (0x4741A03D): return "GAMESET.PAL";
        (0x47460D0E): return "GFTEXT9.SHP";
        (0x47460FB1): return "GFTEXT8.SHP";
        (0x474619B9): return "GFTEXT29.PAL";
        (0x47461C5B): return "GFTEXT28.PAL";
        (0x47461EFC): return "GFTEXT18.PAL";
        (0x474621EE): return "GFTEXT1.SHP";
        (0x4746222A): return "GFTEXT19.PAL";
        (0x47462435): return "GFTEXT25.PAL";
        (0x47462436): return "GFTEXT16.PAL";
        (0x47462481): return "GFTEXT0.SHP";
        (0x474626CF): return "GFTEXT24.PAL";
        (0x47462764): return "GFTEXT17.PAL";
        (0x4746283A): return "GFTEXT3.SHP";
        (0x47462968): return "GFTEXT14.PAL";
        (0x47462A93): return "GFTEXT27.PAL";
        (0x47462ACD): return "GFTEXT2.SHP";
        (0x47462C96): return "GFTEXT15.PAL";
        (0x47462D2D): return "GFTEXT26.PAL";
        (0x47462E8E): return "GFTEXT5.SHP";
        (0x47462E90): return "GFTEXT30.PAL";
        (0x47462E91): return "GFTEXT21.PAL";
        (0x47462E92): return "GFTEXT12.PAL";
        (0x47463121): return "GFTEXT4.SHP";
        (0x47463123): return "GFTEXT20.PAL";
        (0x474631C0): return "GFTEXT13.PAL";
        (0x474633B4): return "GFTEXT10.PAL";
        (0x474634EA): return "GFTEXT7.SHP";
        (0x474634EF): return "GFTEXT23.PAL";
        (0x474636E2): return "GFTEXT11.PAL";
        (0x4746377D): return "GFTEXT6.SHP";
        (0x47463781): return "GFTEXT22.PAL";
        (0x47464058): return "GFTEXT18.SHP";
        (0x4746439E): return "GFTEXT19.SHP";
        (0x474646E5): return "GFTEXT29.SHP";
        (0x474647F2): return "GFTEXT9.PAL";
        (0x47464987): return "GFTEXT28.SHP";
        (0x47464A71): return "GFTEXT8.PAL";
        (0x47464CEE): return "GFTEXT7.PAL";
        (0x47464F69): return "GFTEXT6.PAL";
        (0x474651E2): return "GFTEXT5.PAL";
        (0x47465459): return "GFTEXT4.PAL";
        (0x47465530): return "GFTEXT10.SHP";
        (0x47465693): return "GFTEXT23.SHP";
        (0x474656CE): return "GFTEXT3.PAL";
        (0x47465876): return "GFTEXT11.SHP";
        (0x47465929): return "GFTEXT22.SHP";
        (0x47465941): return "GFTEXT2.PAL";
        (0x47465BB2): return "GFTEXT1.PAL";
        (0x47465BBC): return "GFTEXT30.SHP";
        (0x47465BBD): return "GFTEXT21.SHP";
        (0x47465BBE): return "GFTEXT12.SHP";
        (0x47465E21): return "GFTEXT0.PAL";
        (0x47465E4F): return "GFTEXT20.SHP";
        (0x47465F08): return "GFTEXT13.SHP";
        (0x47466254): return "GFTEXT14.SHP";
        (0x474663C7): return "GFTEXT27.SHP";
        (0x474665A2): return "GFTEXT15.SHP";
        (0x4746665D): return "GFTEXT26.SHP";
        (0x474668F1): return "GFTEXT25.SHP";
        (0x474668F2): return "GFTEXT16.SHP";
        (0x47466B83): return "GFTEXT24.SHP";
        (0x47466C44): return "GFTEXT17.SHP";
        (0x47523117): return "GRASHEAD.SCX";
        (0x4752344D): return "GRASS.64K";
        (0x47524E8F): return "GRASTAIL.SCX";
        (0x4B47336E): return "KGADGETS.SHP";
        (0x4B48EC41): return "KICK.BOX";
        (0x4D460D0E): return "MFTEXT3.SHP";
        (0x4D460E14): return "MFTEXT14.PAL";
        (0x4D460F17): return "MFTEXT27.PAL";
        (0x4D460FB1): return "MFTEXT2.SHP";
        (0x4D46113E): return "MFTEXT15.PAL";
        (0x4D4611C1): return "MFTEXT26.PAL";
        (0x4D461252): return "MFTEXT1.SHP";
        (0x4D461469): return "MFTEXT25.PAL";
        (0x4D46146A): return "MFTEXT16.PAL";
        (0x4D4614F1): return "MFTEXT0.SHP";
        (0x4D46170F): return "MFTEXT24.PAL";
        (0x4D461798): return "MFTEXT17.PAL";
        (0x4D4618A0): return "MFTEXT10.PAL";
        (0x4D4619AE): return "MFTEXT7.SHP";
        (0x4D4619B3): return "MFTEXT23.PAL";
        (0x4D461BCA): return "MFTEXT11.PAL";
        (0x4D461C51): return "MFTEXT6.SHP";
        (0x4D461C55): return "MFTEXT22.PAL";
        (0x4D461EF2): return "MFTEXT5.SHP";
        (0x4D461EF4): return "MFTEXT30.PAL";
        (0x4D461EF5): return "MFTEXT21.PAL";
        (0x4D461EF6): return "MFTEXT12.PAL";
        (0x4D462191): return "MFTEXT4.SHP";
        (0x4D462193): return "MFTEXT20.PAL";
        (0x4D462224): return "MFTEXT13.PAL";
        (0x4D462BB2): return "MFTEXT9.SHP";
        (0x4D462E51): return "MFTEXT8.SHP";
        (0x4D463228): return "MFTEXT18.PAL";
        (0x4D463562): return "MFTEXT19.PAL";
        (0x4D46378E): return "MFTEXT5.PAL";
        (0x4D46389D): return "MFTEXT29.PAL";
        (0x4D463A15): return "MFTEXT4.PAL";
        (0x4D463B3B): return "MFTEXT28.PAL";
        (0x4D463DE2): return "MFTEXT7.PAL";
        (0x4D464050): return "MFTEXT30.SHP";
        (0x4D464051): return "MFTEXT21.SHP";
        (0x4D464052): return "MFTEXT12.SHP";
        (0x4D464069): return "MFTEXT6.PAL";
        (0x4D46419E): return "MFTEXT1.PAL";
        (0x4D4642F3): return "MFTEXT20.SHP";
        (0x4D464398): return "MFTEXT13.SHP";
        (0x4D46441D): return "MFTEXT0.PAL";
        (0x4D464594): return "MFTEXT10.SHP";
        (0x4D4646DF): return "MFTEXT23.SHP";
        (0x4D4647F2): return "MFTEXT3.PAL";
        (0x4D4648DA): return "MFTEXT11.SHP";
        (0x4D464981): return "MFTEXT22.SHP";
        (0x4D464A71): return "MFTEXT2.PAL";
        (0x4D464D75): return "MFTEXT25.SHP";
        (0x4D464D76): return "MFTEXT16.SHP";
        (0x4D465017): return "MFTEXT24.SHP";
        (0x4D4650C4): return "MFTEXT17.SHP";
        (0x4D4652B8): return "MFTEXT14.SHP";
        (0x4D465413): return "MFTEXT27.SHP";
        (0x4D465606): return "MFTEXT15.SHP";
        (0x4D4656B5): return "MFTEXT26.SHP";
        (0x4D465AB9): return "MFTEXT29.SHP";
        (0x4D465B1E): return "MFTEXT9.PAL";
        (0x4D465D5B): return "MFTEXT28.SHP";
        (0x4D465D9D): return "MFTEXT8.PAL";
        (0x4D465FFC): return "MFTEXT18.SHP";
        (0x4D466352): return "MFTEXT19.SHP";
        (0x4D537C80): return "MSG.SHP";
        (0x4D556786): return "MUDTAIL.SCX";
        (0x4D557636): return "MUDHEAD.SCX";
        (0x4E461C69): return "NFLPA.PAL";
        (0x4E463C5A): return "NFLPA.SCX";
        (0x4E4646B8): return "NFL.SCX";
        (0x4E466A3D): return "NFL.PAL";
        (0x504C24EA): return "PLIST.BOX";
        (0x504C5463): return "PLAYSEL.BOX";
        (0x504C5E4E): return "PLAYSEL.TTX";
        (0x504C980F): return "PLAYSEL.SHP";
        (0x52454034): return "REFMUD.PAL";
        (0x52454490): return "REF.PAL";
        (0x52455B83): return "REFGRASS.PAL";
        (0x52456477): return "REFSNOW.PAL";
        (0x52457022): return "REFATURF.PAL";
        (0x5245FAE3): return "RFGOOD.TTX";
        (0x5246061B): return "RFTURF.SHP";
        (0x52461883): return "RFRSTL.SHP";
        (0x5246190C): return "RFILHA.TTX";
        (0x5246199B): return "RFGRND.SHP";
        (0x52461BFD): return "RFHOLD.TTX";
        (0x524626D5): return "RFTDWN.TTX";
        (0x524628A2): return "RFSFTY.SHP";
        (0x52462A44): return "RFNOGOOD.TTX";
        (0x52462E53): return "RFMUD.SHP";
        (0x52463AE6): return "RFILHA.SHP";
        (0x524643E3): return "RFHOLD.SHP";
        (0x52464523): return "RFTDWN.SHP";
        (0x52464633): return "RFSNOW.SHP";
        (0x5246483B): return "RFRSTR.SHP";
        (0x52464A41): return "RFGRND.TTX";
        (0x52464D0E): return "RFDELAY.SHP";
        (0x524650A9): return "RFILPAS.TTX";
        (0x5246512D): return "RFPSINT.SHP";
        (0x524657AF): return "RFINLBL.TTX";
        (0x52465A92): return "RFMOSHN.SHP";
        (0x52465B66): return "RFPFOUL.TTX";
        (0x52465DB3): return "RFFRSTR.TTX";
        (0x5246604C): return "RFSFTY.TTX";
        (0x5246622B): return "RFFSTRT.TTX";
        (0x52466263): return "RFGRASS.SHP";
        (0x5246680A): return "RFTMOUT.SHP";
        (0x52466E29): return "RFOFFSD.SHP";
        (0x52467E36): return "RFINLBL.SHP";
        (0x524683EA): return "RFILPAS.SHP";
        (0x524687B6): return "RFPSINT.TTX";
        (0x524687F1): return "RFDELAY.TTX";
        (0x52468995): return "RFPFOUL.SHP";
        (0x52468A95): return "RFMOSHN.TTX";
        (0x52469342): return "RFINCPS.SHP";
        (0x52469726): return "RFFSTRT.SHP";
        (0x52469939): return "RFTMOUT.TTX";
        (0x5246A37E): return "RFOFFSD.TTX";
        (0x5246B09B): return "RFFRSTL.TTX";
        (0x53461252): return "SFTEXT9.PAL";
        (0x534614F1): return "SFTEXT8.PAL";
        (0x53462018): return "SFTEXT18.SHP";
        (0x534621EE): return "SFTEXT3.PAL";
        (0x5346235E): return "SFTEXT19.SHP";
        (0x53462481): return "SFTEXT2.PAL";
        (0x534626A5): return "SFTEXT29.SHP";
        (0x53462712): return "SFTEXT1.PAL";
        (0x5346295F): return "SFTEXT28.SHP";
        (0x534629A1): return "SFTEXT0.PAL";
        (0x53462AF4): return "SFTEXT14.SHP";
        (0x53462C17): return "SFTEXT27.SHP";
        (0x53462E3A): return "SFTEXT15.SHP";
        (0x53462E8E): return "SFTEXT7.PAL";
        (0x53462ECD): return "SFTEXT26.SHP";
        (0x53463121): return "SFTEXT6.PAL";
        (0x53463181): return "SFTEXT25.SHP";
        (0x53463182): return "SFTEXT16.SHP";
        (0x534633B2): return "SFTEXT5.PAL";
        (0x53463433): return "SFTEXT24.SHP";
        (0x534634CC): return "SFTEXT17.SHP";
        (0x534635B0): return "SFTEXT10.SHP";
        (0x53463641): return "SFTEXT4.PAL";
        (0x534636E3): return "SFTEXT23.SHP";
        (0x534638F6): return "SFTEXT11.SHP";
        (0x53463991): return "SFTEXT22.SHP";
        (0x53463C3C): return "SFTEXT30.SHP";
        (0x53463C3D): return "SFTEXT21.SHP";
        (0x53463C3E): return "SFTEXT12.SHP";
        (0x53463EE7): return "SFTEXT20.SHP";
        (0x53463F88): return "SFTEXT13.SHP";
        (0x53464059): return "SFTEXT29.PAL";
        (0x534642FB): return "SFTEXT28.PAL";
        (0x5346459C): return "SFTEXT18.PAL";
        (0x534648E2): return "SFTEXT19.PAL";
        (0x53464ACE): return "SFTEXT9.SHP";
        (0x53464D69): return "SFTEXT8.SHP";
        (0x5346552E): return "SFTEXT5.SHP";
        (0x53465530): return "SFTEXT30.PAL";
        (0x53465531): return "SFTEXT21.PAL";
        (0x53465532): return "SFTEXT12.PAL";
        (0x534657C1): return "SFTEXT4.SHP";
        (0x534657C3): return "SFTEXT20.PAL";
        (0x53465878): return "SFTEXT13.PAL";
        (0x53465A54): return "SFTEXT10.PAL";
        (0x53465BBA): return "SFTEXT7.SHP";
        (0x53465BBF): return "SFTEXT23.PAL";
        (0x53465D9A): return "SFTEXT11.PAL";
        (0x53465E4D): return "SFTEXT6.SHP";
        (0x53465E51): return "SFTEXT22.PAL";
        (0x53465F6E): return "SFTEXT1.SHP";
        (0x534661F9): return "SFTEXT0.SHP";
        (0x53466255): return "SFTEXT25.PAL";
        (0x53466256): return "SFTEXT16.PAL";
        (0x534664E7): return "SFTEXT24.PAL";
        (0x534665A4): return "SFTEXT17.PAL";
        (0x534665FA): return "SFTEXT3.SHP";
        (0x53466778): return "SFTEXT14.PAL";
        (0x53466885): return "SFTEXT2.SHP";
        (0x534668F3): return "SFTEXT27.PAL";
        (0x53466AC6): return "SFTEXT15.PAL";
        (0x53466B85): return "SFTEXT26.PAL";
        (0x53494008): return "SIMULATE.PAL";
        (0x53496A45): return "SIMULATE.SCX";
        (0x534B1CDC): return "SKY.64K";
        (0x534E3F2B): return "SNOWHEAD.SCX";
        (0x534E5DA3): return "SNOWTAIL.SCX";
        (0x5355893F): return "SUB.BOX";
        (0x54552541): return "TURFTAIL.SCX";
        (0x54557259): return "TURFHEAD.SCX";
        (0x56434BC8): return "VCR.SHP";
        (0x56436E83): return "VCRDISK.BOX";
        (0x564383B8): return "VCR.BOX";
        (0x56439967): return "VCRDISK.SHP";
        (_): return "";
    }
};

fn entry_format(ref auto e) {
    if (e.hash == 0)
        return std::format("end at 0x{:06X}", e.offset);
    str name = member_name(e.hash);
    if (name == "")
        return std::format("0x{:08X} at 0x{:06X}", e.hash, e.offset);
    return std::format("{} at 0x{:06X}", name, e.offset);
};

fn member_format(ref auto m) {
    str name = member_name(m.hash);
    if (name == "")
        return std::format("0x{:08X}, {} bytes", m.hash, m.size);
    return std::format("{}, {} bytes", name, m.size);
};

// ---- File ----

struct Archive {
    u8 key[4] [[comment("The name positions the hash packs")]];
    u16 count;
    Entry index[count + 1];
    Member members[count];
    std::assert(index[count].hash == 0, "End entry with hash 0 expected");
    std::assert(index[count].offset == std::mem::size(), "End entry is not the file size");
};

Archive archive @ 0x00;
