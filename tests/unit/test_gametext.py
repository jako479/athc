"""Tests for athc.gametext."""

from __future__ import annotations

import pytest

from athc import gametext
from athc.gametext import decode, encodable, encode

ACCENTED = "É"
EMOJI = "\U0001f600"


def test_encode_is_one_byte_per_character() -> None:
    assert encode(ACCENTED) == ACCENTED.encode("mbcs")
    assert len(encode(ACCENTED)) == 1


def test_decode_round_trips() -> None:
    assert decode(encode(ACCENTED)) == ACCENTED


def test_decode_rejects_a_byte_the_code_page_lacks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(gametext, "CODEC", "ascii")
    with pytest.raises(UnicodeDecodeError) as exc:
        decode(b"Jos\xe9")
    assert exc.value.start == 3


def test_encode_rejects_a_character_the_code_page_lacks() -> None:
    with pytest.raises(UnicodeEncodeError):
        encode(EMOJI)


@pytest.mark.parametrize(
    ("text", "expected"), [(ACCENTED, True), (EMOJI, False), ("", True)]
)
def test_encodable(text: str, expected: bool) -> None:
    assert encodable(text) is expected
