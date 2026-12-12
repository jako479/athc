"""Singular or plural words for a count."""

import pytest

from athc.plural import count_noun, noun


@pytest.mark.parametrize(
    ("count", "text"), [(0, "0 files"), (1, "1 file"), (2, "2 files")]
)
def test_count_noun_regular(count: int, text: str) -> None:
    assert count_noun(count, "file") == text


@pytest.mark.parametrize(
    ("count", "text"),
    [(0, "0 categories"), (1, "1 category"), (2, "2 categories")],
)
def test_count_noun_irregular(count: int, text: str) -> None:
    assert count_noun(count, "category", "categories") == text


@pytest.mark.parametrize(("count", "word"), [(0, "Teams"), (1, "Team"), (2, "Teams")])
def test_noun_alone(count: int, word: str) -> None:
    assert noun(count, "Team") == word
