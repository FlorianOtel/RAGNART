"""
Tests for conversion_settings in ragnart/conversion.py: the rag.conversion block (D88).

Every key has a code default, so a missing block or a partial block is valid. A bad value raises ValueError
that names the key. No process is started and no file is read.
"""

import pytest

from ragnart.conversion import conversion_settings


def test_missing_block_gives_the_defaults():
    assert conversion_settings({}) == (0.8, 3600.0, 10)


def test_an_empty_block_gives_the_defaults():
    assert conversion_settings({"conversion": None}) == (0.8, 3600.0, 10)
    assert conversion_settings({"conversion": {}}) == (0.8, 3600.0, 10)


def test_a_partial_block_overrides_only_the_keys_it_names():
    assert conversion_settings({"conversion": {"timeout_s": 120}}) == (0.8, 120.0, 10)
    assert conversion_settings({"conversion": {"split_min_pages": 4}}) == (0.8, 3600.0, 4)


def test_every_key_can_be_set():
    assert conversion_settings({"conversion": {
        "memory_fraction": 0.5, "timeout_s": 90.5, "split_min_pages": 25,
    }}) == (0.5, 90.5, 25)


def test_memory_fraction_of_one_is_allowed():
    assert conversion_settings({"conversion": {"memory_fraction": 1}})[0] == 1.0


@pytest.mark.parametrize("value", [0, -0.1, 1.01, float("nan"), "0.8", True, None])
def test_a_bad_memory_fraction_names_the_key(value):
    with pytest.raises(ValueError, match="rag.conversion.memory_fraction"):
        conversion_settings({"conversion": {"memory_fraction": value}})


@pytest.mark.parametrize("value", [0, -5, float("nan"), "3600", False])
def test_a_bad_timeout_names_the_key(value):
    with pytest.raises(ValueError, match="rag.conversion.timeout_s"):
        conversion_settings({"conversion": {"timeout_s": value}})


@pytest.mark.parametrize("value", [0, -1, 2.5, "10", True])
def test_a_bad_split_min_pages_names_the_key(value):
    with pytest.raises(ValueError, match="rag.conversion.split_min_pages"):
        conversion_settings({"conversion": {"split_min_pages": value}})


def test_a_block_that_is_not_a_mapping_is_refused():
    with pytest.raises(ValueError, match="rag.conversion must be a mapping"):
        conversion_settings({"conversion": ["0.8"]})
