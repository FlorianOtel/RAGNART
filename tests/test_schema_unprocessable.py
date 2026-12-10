"""
Tests for the unprocessable marker of ragnart/schema.py (D88): the prefix both senders read, and is_unprocessable().

Pure functions only. The UnprocessableError text is checked too, because the registry records it verbatim.
"""

from __future__ import annotations

import pytest

from ragnart.conversion import UnprocessableError
from ragnart.schema import UNPROCESSABLE_PREFIX, is_unprocessable


def test_the_prefix_is_the_registry_marker():
    assert UNPROCESSABLE_PREFIX == "unprocessable:"


@pytest.mark.parametrize("error", [
    "unprocessable: interrupted twice",
    "unprocessable: the windows reached the floor of 10 pages",
])
def test_an_error_with_the_prefix_is_unprocessable(error):
    assert is_unprocessable(error) is True


@pytest.mark.parametrize("error", [
    None,
    "",
    "embedding timed out",
    "docling failed: unprocessable by the parser",
    "Unprocessable: capital letter does not match",
    " unprocessable: leading space",
])
def test_any_other_error_is_not_unprocessable(error):
    assert is_unprocessable(error) is False


def test_the_conversion_error_text_carries_the_prefix():
    exc = UnprocessableError("the windows reached the floor", "/srv/nas/a.pdf", "pdf", 10, 40, [])

    assert str(exc) == "unprocessable: the windows reached the floor"
    assert is_unprocessable(str(exc)) is True
