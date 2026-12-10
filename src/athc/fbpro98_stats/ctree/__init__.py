"""The database layer of a stats file: a `.dat` as a c-tree Plus data file,
its header and its raw records. Knows nothing of football; the football
layer gives the records their meaning.
"""

from athc.fbpro98_stats.ctree.model import DataFile, Header, Record
from athc.fbpro98_stats.ctree.reader import (
    InvalidDataFileError,
    parse_data_file,
    read_data_file,
)

__all__ = [
    "DataFile",
    "Header",
    "InvalidDataFileError",
    "Record",
    "parse_data_file",
    "read_data_file",
]
