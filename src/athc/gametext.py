"""Game text: the Windows ANSI code page, one byte per character.

FbPro98 stores every name it keeps in a file (team, player, play, file name)
one byte per character in the machine's Windows ANSI code page, and the game
shows a play named É from such a file. Every library reads and writes those
fields through `decode` and `encode`, both strict: a byte the code page lacks
makes a file invalid on read, a character it lacks is refused before a write.
Nothing is replaced or guessed. athc's own files (TOML, workbooks, reports)
stay Unicode.
"""

from __future__ import annotations

# Python's name for the Windows ANSI code page; read at call time so a test
# can point it at a narrower codec.
CODEC = "mbcs"

FOLDER_NAME_UNSTORABLE = "The folder name has a character the game cannot store."


def decode(data: bytes) -> str:
    """Game bytes to text; raises UnicodeDecodeError at the first bad byte."""
    return data.decode(CODEC)


def encode(text: str) -> bytes:
    """Text to game bytes; raises UnicodeEncodeError on a character it lacks."""
    return text.encode(CODEC)


def encodable(text: str) -> bool:
    """True when the game can store `text`."""
    try:
        encode(text)
    except UnicodeEncodeError:
        return False
    return True
