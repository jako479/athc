"""Singular or plural words for a count, so messages never print `(s)`."""


def noun(count: int, singular: str, plural: str | None = None) -> str:
    """Return the word alone: `singular` for 1, else `plural` (default `+ "s"`)."""
    if count == 1:
        return singular
    return plural if plural is not None else singular + "s"


def count_noun(count: int, singular: str, plural: str | None = None) -> str:
    """Return the count and its word: `"1 file"`, `"0 files"`, `"2 categories"`."""
    return f"{count} {noun(count, singular, plural)}"
