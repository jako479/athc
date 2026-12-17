"""Read a Front Page Sports Football Pro '98 injury names file (injury.dat)."""

from athc.fbpro98_injury.model import InjuryFile
from athc.fbpro98_injury.reader import InvalidInjuryError, parse_injury, read_injury

__all__ = ["InjuryFile", "InvalidInjuryError", "parse_injury", "read_injury"]
