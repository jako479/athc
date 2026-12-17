"""In-memory data model for the FbPro98 injury.dat injury names file.

Every string of the file, in file order: `names[n]` is the injury a `.pyr`
injury byte n names. The model is mutable: edit a name in place, then
`InjuryFile.validate()` checks every rule the spec states.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from athc import gametext
from athc.fbpro98_injury.schema import HEADER_SIZE, MAX_SIZE, OFFSET_BASE, U16


@dataclass(slots=True)
class InjuryFile:
    """Full in-memory representation of `injury.dat`."""

    names: list[str] = field(default_factory=list)
    """Every string in file order; `names[n]` is the name for a `.pyr` injury
    byte n."""

    def validate(self) -> None:
        """Check every rule the spec states, so the file can be written back.

        Raises:
            ValueError: On the first rule broken, in file order; the message
                names the field, then says the rule as a sentence without its
                period (`names[2]: Must hold no NUL character`).
        """
        if not self.names:
            raise ValueError(f"names: Must hold at least 1 name, got {len(self.names)}")
        # The size field counts the file past itself: the rest of the header,
        # one offset per name, then each name with its NUL.
        size = HEADER_SIZE - OFFSET_BASE + U16.size * len(self.names)
        for index, name in enumerate(self.names):
            label = f"names[{index}]"
            try:
                encoded = gametext.encode(name)
            except UnicodeEncodeError:
                raise ValueError(
                    f"{label}: Must be in the Windows ANSI code page"
                ) from None
            if b"\x00" in encoded:
                raise ValueError(f"{label}: Must hold no NUL character")
            size += len(encoded) + 1
        if size > MAX_SIZE:
            raise ValueError(
                f"names: Must fit {MAX_SIZE} bytes after the size field, got {size}"
            )
