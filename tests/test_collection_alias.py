"""
Tests for the registrar alias in ragnart/collection.py: alias_name(), check_alias() in all four cases
(correct, missing, pointing elsewhere, Qdrant unreachable), and the collection_name parameter of
ensure_payload_indexes() and collection_has_sparse().

Everything runs against a MagicMock Qdrant client. No Qdrant server is contacted.
"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from ragnart import collection
from ragnart.collection import AliasError, alias_name, check_alias
from ragnart.schema import SPARSE_VECTOR_NAME


def _fake_qdrant(aliases: dict[str, str]) -> MagicMock:
    """A mock Qdrant client whose get_aliases() reports the given {alias: collection} mapping."""
    client = MagicMock(name="qdrant")
    client.get_aliases.return_value = SimpleNamespace(
        aliases=[SimpleNamespace(alias_name=a, collection_name=c) for a, c in aliases.items()]
    )
    return client


@pytest.fixture(autouse=True)
def _clear_payload_index_cache():
    """The payload-index cache is process-wide; clear it so each test starts from nothing."""
    collection._payload_indexes_ready.clear()
    yield
    collection._payload_indexes_ready.clear()


# ---------------------------------------------------------------------------
# alias_name
# ---------------------------------------------------------------------------

def test_alias_name_is_the_registrar_name_with_documents_suffix():
    assert alias_name("home") == "home--documents"


# ---------------------------------------------------------------------------
# check_alias
# ---------------------------------------------------------------------------

def test_check_alias_passes_when_the_alias_points_at_the_configured_collection():
    client = _fake_qdrant({"home--documents": "documents"})
    check_alias(client, "home--documents", "documents")  # no exception


def test_check_alias_refuses_a_missing_alias():
    client = _fake_qdrant({"other--documents": "documents"})
    with pytest.raises(AliasError, match="does not exist"):
        check_alias(client, "home--documents", "documents")


def test_check_alias_refuses_an_alias_that_points_elsewhere():
    client = _fake_qdrant({"home--documents": "documents_new"})
    with pytest.raises(AliasError, match="'documents_new'.*'documents'"):
        check_alias(client, "home--documents", "documents")


def test_check_alias_tolerates_an_unreachable_qdrant():
    client = MagicMock(name="qdrant")
    client.get_aliases.side_effect = ConnectionError("connection refused")
    check_alias(client, "home--documents", "documents")  # returns quietly, does not raise


def test_check_alias_never_creates_the_alias():
    # The check reads only. Creating an alias is the job of utils/rag_registrar_setup.py alone.
    client = _fake_qdrant({})
    with pytest.raises(AliasError):
        check_alias(client, "home--documents", "documents")
    client.update_collection_aliases.assert_not_called()


# ---------------------------------------------------------------------------
# collection_name parameter
# ---------------------------------------------------------------------------

def test_ensure_payload_indexes_indexes_the_named_collection():
    client = MagicMock(name="qdrant")
    client.get_collection.return_value = SimpleNamespace(payload_schema={})

    collection.ensure_payload_indexes(client, collection_name="home-physical")

    client.get_collection.assert_called_with("home-physical")
    created_in = {c.kwargs["collection_name"] for c in client.create_payload_index.call_args_list}
    assert created_in == {"home-physical"}


def test_payload_index_cache_is_kept_per_collection():
    # Indexing one collection must not mark the same field as done for another collection.
    client = MagicMock(name="qdrant")
    client.get_collection.return_value = SimpleNamespace(payload_schema={})

    collection.ensure_payload_indexes(client, collection_name="first")
    client.create_payload_index.reset_mock()
    collection.ensure_payload_indexes(client, collection_name="second")

    created_in = {c.kwargs["collection_name"] for c in client.create_payload_index.call_args_list}
    assert created_in == {"second"}


def test_collection_has_sparse_reads_the_named_collection():
    client = MagicMock(name="qdrant")
    client.get_collection.return_value = SimpleNamespace(
        config=SimpleNamespace(params=SimpleNamespace(sparse_vectors={SPARSE_VECTOR_NAME: object()}))
    )
    assert collection.collection_has_sparse(client, collection_name="home-physical") is True
    client.get_collection.assert_called_with("home-physical")
