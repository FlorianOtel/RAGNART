"""
Tests for the client side of the .url target check (D92, CF-10 C4): a commit resubmits a resources/ .url only when
_needs_submit says so (new, changed, or missing from the registry; a refused one when its pointer changes), and
`commit --refresh` resubmits every one, so the registry checks each target again. A partial commit and `add` never
refresh. The target time and version of a completed .url are recorded on its index item; and resources_changed_at moves
on a .url only when the registry's result says the target changed (changed is not False).

The registry is TargetRegistry, a FakeRegistry from test_notebook_commit.py that can answer a completed .url with the
target fields the registry's status now carries (changed, target_modified_at, target_version). A key with no answer
is an older registry's shape: no target fields at all. No live registry is contacted.
"""

from __future__ import annotations

import time

import pytest

import ragnart.notebook as notebook_module
from ragnart.hashing import hash_file
from ragnart.lock import ENV_HOLDERS
from ragnart.notebook import collateral_show, commit, init, read_index
from test_notebook_commit import PROJECT_NAME, FakeRegistry, Notebook, _config, items_by_path, key_of, write

TARGET_ONE = "2026-12-01T09:00:00+00:00"
TARGET_TWO = "2026-12-10T09:00:00+00:00"
URL_REL = "resources/link.url"


class TargetRegistry(FakeRegistry):
    """
    FakeRegistry whose completed answers can carry the .url target fields of D92.

    target_answers maps a key to the extra fields its completed status carries, for example {"changed": False}.
    A key with no entry answers as an older registry does: no target fields.
    """

    def __init__(self) -> None:
        super().__init__()
        self.target_answers: dict[str, dict] = {}

    def _terminal(self, key, digest, verdict):
        answer = super()._terminal(key, digest, verdict)
        if answer["status"] == "completed" and key in self.target_answers:
            answer = {**answer, **self.target_answers[key]}
        return answer


@pytest.fixture
def nb(tmp_path, monkeypatch) -> Notebook:
    """An initialised notebook whose registry is a TargetRegistry."""
    monkeypatch.delenv(ENV_HOLDERS, raising=False)
    crawl = tmp_path / "crawl"
    crawl.mkdir()
    secret = tmp_path / "nas.secret"
    secret.write_text("not-a-real-secret", encoding="utf-8")
    config = _config(crawl, secret)
    registry = TargetRegistry()
    init(PROJECT_NAME, crawl, registry, config)
    registry.publishes.clear()
    return Notebook(root=crawl / PROJECT_NAME, config=config, registry=registry)


def _uploads_of(nb: Notebook, rel: str) -> list[dict]:
    """The uploads the registry received for the item at `rel`."""
    key = key_of(nb.root, rel)
    return [upload for upload in nb.registry.upserts if upload["key"] == key]


def _stamp(nb: Notebook) -> str | None:
    """The index's resources_changed_at, or None before any resource change."""
    return read_index(nb.root).get("resources_changed_at")


def _full(nb: Notebook) -> dict:
    return commit(nb.root, nb.registry, nb.config)


def _refresh(nb: Notebook) -> dict:
    return commit(nb.root, nb.registry, nb.config, refresh=True)


def _pointer(nb: Notebook, text: str = "https://example.test/a") -> None:
    write(nb.root / URL_REL, text)


def test_a_commit_does_not_resubmit_an_unchanged_indexed_url_resource(nb):
    _pointer(nb)
    _full(nb)
    nb.registry.target_answers[key_of(nb.root, URL_REL)] = {"changed": False}

    result = _full(nb)

    assert len(_uploads_of(nb, URL_REL)) == 1
    assert result["files"] == []
    assert result["unchanged"] == 1
    assert items_by_path(nb.root)[URL_REL]["outcome"] == "indexed"


def test_a_refresh_commit_resubmits_an_unchanged_url_resource(nb):
    _pointer(nb)
    _full(nb)
    nb.registry.target_answers[key_of(nb.root, URL_REL)] = {"changed": False}

    _refresh(nb)

    uploads = _uploads_of(nb, URL_REL)
    assert len(uploads) == 2
    assert uploads[1]["file_type"] == "url"
    assert items_by_path(nb.root)[URL_REL]["outcome"] == "indexed"


def test_a_new_url_resource_is_submitted_without_a_refresh(nb):
    _pointer(nb)

    result = _full(nb)

    assert len(_uploads_of(nb, URL_REL)) == 1
    assert [row["path"] for row in result["files"]] == [URL_REL]
    assert items_by_path(nb.root)[URL_REL]["outcome"] == "indexed"


def test_a_changed_url_resource_is_submitted_without_a_refresh(nb):
    _pointer(nb)
    _full(nb)

    _pointer(nb, "https://example.test/changed")
    _full(nb)

    assert len(_uploads_of(nb, URL_REL)) == 2


def test_an_add_does_not_refresh_an_unchanged_url_resource(nb):
    _pointer(nb)
    _full(nb)
    other = nb.root.parent / "other.md"
    write(other, "a note")

    config = {**nb.config, "db_base_path": str(nb.root.parent / "db")}
    notebook_module.add([str(other)], nb.root, nb.registry, config)

    assert len(_uploads_of(nb, URL_REL)) == 1
    assert "resources/other.md" in items_by_path(nb.root)


def test_a_refresh_with_a_partial_commit_is_ignored_for_the_url(nb):
    _pointer(nb)
    _full(nb)

    commit(nb.root, nb.registry, nb.config, only={"resources/other.md"}, refresh=True)

    assert len(_uploads_of(nb, URL_REL)) == 1


def test_a_partial_commit_does_not_resubmit_an_unchanged_url_resource(nb):
    _pointer(nb)
    _full(nb)
    nb.registry.target_answers[key_of(nb.root, URL_REL)] = {"changed": False}

    result = commit(nb.root, nb.registry, nb.config, only={"resources/other.md"})

    assert len(_uploads_of(nb, URL_REL)) == 1
    assert result["files"] == []


def test_a_partial_commit_of_the_url_itself_does_not_resubmit_it_either(nb):
    _pointer(nb)
    _full(nb)

    commit(nb.root, nb.registry, nb.config, only={URL_REL})

    assert len(_uploads_of(nb, URL_REL)) == 1


def test_changed_true_records_the_target_fields_and_advances_resources_changed_at(nb):
    _pointer(nb)
    nb.registry.target_answers[key_of(nb.root, URL_REL)] = {
        "changed": True, "target_modified_at": TARGET_ONE, "target_version": "v1",
    }
    _full(nb)
    before = _stamp(nb)
    assert before is not None
    item = items_by_path(nb.root)[URL_REL]
    assert item["target_modified_at"] == TARGET_ONE
    assert item["target_version"] == "v1"
    assert item["observed_at"] is not None
    time.sleep(0.01)

    nb.registry.target_answers[key_of(nb.root, URL_REL)] = {
        "changed": True, "target_modified_at": TARGET_TWO, "target_version": "v2",
    }
    _refresh(nb)

    assert _stamp(nb) != before
    item = items_by_path(nb.root)[URL_REL]
    assert item["target_modified_at"] == TARGET_TWO
    assert item["target_version"] == "v2"


def test_changed_false_records_the_target_fields_and_leaves_resources_changed_at_alone(nb):
    _pointer(nb)
    nb.registry.target_answers[key_of(nb.root, URL_REL)] = {
        "changed": True, "target_modified_at": TARGET_ONE, "target_version": "v1",
    }
    _full(nb)
    before = _stamp(nb)
    time.sleep(0.01)

    nb.registry.target_answers[key_of(nb.root, URL_REL)] = {
        "changed": False, "target_modified_at": TARGET_TWO, "target_version": "v2",
    }
    updated_before = items_by_path(nb.root)[URL_REL]["updated_at"]
    _refresh(nb)

    assert _stamp(nb) == before
    item = items_by_path(nb.root)[URL_REL]
    assert item["updated_at"] == updated_before
    assert item["target_modified_at"] == TARGET_TWO
    assert item["target_version"] == "v2"
    assert item["outcome"] == "indexed"


@pytest.mark.parametrize("answer", [{}, {"changed": None}], ids=["field-absent", "changed-none"])
def test_a_result_without_a_changed_answer_counts_as_changed(nb, answer):
    # An older registry sends no target fields; a .url the registry does not check sends changed None.
    _pointer(nb)
    _full(nb)
    nb.registry.target_answers[key_of(nb.root, URL_REL)] = answer
    before = _stamp(nb)
    time.sleep(0.01)

    _refresh(nb)

    assert _stamp(nb) != before
    item = items_by_path(nb.root)[URL_REL]
    assert item["target_modified_at"] is None
    assert item["target_version"] is None
    assert item["outcome"] == "indexed"


def test_a_pointer_edit_the_registry_reports_unchanged_does_not_advance_resources_changed_at(nb):
    _pointer(nb)
    _full(nb)
    key = key_of(nb.root, URL_REL)
    nb.registry.target_answers[key] = {"changed": False, "target_modified_at": TARGET_TWO, "target_version": "v2"}
    before = _stamp(nb)
    time.sleep(0.01)

    _pointer(nb, "https://example.test/moved-pointer")
    _full(nb)

    assert _stamp(nb) == before
    new_digest = hash_file(str(nb.root / URL_REL))[1]
    item = items_by_path(nb.root)[URL_REL]
    assert item["content_hash"] == new_digest
    assert item["outcome"] == "indexed"
    # The registry holds the uploaded pointer's hash, so a later partial commit has nothing to resubmit.
    assert nb.registry.held[key] == new_digest
    uploads_before = len(_uploads_of(nb, URL_REL))
    commit(nb.root, nb.registry, nb.config, only={URL_REL})
    assert len(_uploads_of(nb, URL_REL)) == uploads_before


def test_a_pending_url_request_completed_by_a_later_poll_records_the_target_fields(nb):
    _pointer(nb)
    _full(nb)
    key = key_of(nb.root, URL_REL)
    nb.registry.verdicts[key] = "timeout"
    _refresh(nb)
    item = items_by_path(nb.root)[URL_REL]
    assert item["outcome"] == "pending"
    assert item.get("request_id")
    before = _stamp(nb)
    uploads_before = len(_uploads_of(nb, URL_REL))
    time.sleep(0.01)

    nb.registry.verdicts[key] = "completed"
    nb.registry.target_answers[key] = {
        "changed": True, "target_modified_at": TARGET_TWO, "target_version": "v2",
    }
    _full(nb)

    assert len(_uploads_of(nb, URL_REL)) == uploads_before
    item = items_by_path(nb.root)[URL_REL]
    assert item["outcome"] == "indexed"
    assert item["target_modified_at"] == TARGET_TWO
    assert item["target_version"] == "v2"
    assert item["observed_at"] is not None
    assert _stamp(nb) != before


def test_a_refused_url_is_retried_only_by_a_refresh_or_a_changed_pointer(nb):
    # A refused .url is not retried by a plain commit, nor by a partial one; a refresh retries it.
    _pointer(nb)
    nb.registry.verdicts[key_of(nb.root, URL_REL)] = "ignored"
    _full(nb)
    assert items_by_path(nb.root)[URL_REL]["outcome"] == "refused"

    commit(nb.root, nb.registry, nb.config, only={URL_REL})
    _full(nb)
    assert len(_uploads_of(nb, URL_REL)) == 1

    nb.registry.verdicts[key_of(nb.root, URL_REL)] = "completed"
    _refresh(nb)

    assert len(_uploads_of(nb, URL_REL)) == 2
    assert items_by_path(nb.root)[URL_REL]["outcome"] == "indexed"


def test_a_refused_url_is_resubmitted_when_its_pointer_changes(nb):
    _pointer(nb)
    nb.registry.verdicts[key_of(nb.root, URL_REL)] = "ignored"
    _full(nb)

    nb.registry.verdicts[key_of(nb.root, URL_REL)] = "completed"
    _pointer(nb, "https://example.test/another")
    _full(nb)

    assert len(_uploads_of(nb, URL_REL)) == 2
    assert items_by_path(nb.root)[URL_REL]["outcome"] == "indexed"


def test_an_unrecognised_status_is_recorded_as_pending_without_a_crash(nb):
    _pointer(nb)
    _full(nb)
    index = read_index(nb.root)
    item = items_by_path(nb.root)[URL_REL]
    before = index.get("resources_changed_at")

    notebook_module._record_status(item, {"status": "some-future-state", "changed": True}, index)

    assert item["outcome"] == "pending"
    assert index.get("resources_changed_at") == before


def test_a_non_url_resource_is_resubmitted_only_when_it_changed(nb):
    md = nb.root / "resources" / "note.md"
    write(md, "alpha")
    _full(nb)
    before = _stamp(nb)
    time.sleep(0.01)

    _full(nb)

    assert len(_uploads_of(nb, "resources/note.md")) == 1
    assert _stamp(nb) == before
    assert "target_modified_at" not in items_by_path(nb.root)["resources/note.md"]

    write(md, "alpha, revised")
    _full(nb)

    assert len(_uploads_of(nb, "resources/note.md")) == 2
    assert _stamp(nb) != before
    assert "target_modified_at" not in items_by_path(nb.root)["resources/note.md"]


def test_a_failed_url_result_changes_nothing_in_the_index(nb):
    _pointer(nb)
    nb.registry.target_answers[key_of(nb.root, URL_REL)] = {
        "changed": True, "target_modified_at": TARGET_ONE, "target_version": "v1",
    }
    _full(nb)
    before_stamp = _stamp(nb)
    before = items_by_path(nb.root)[URL_REL]
    time.sleep(0.01)

    _pointer(nb, "https://example.test/edited")
    nb.registry.verdicts[key_of(nb.root, URL_REL)] = "failed"
    _full(nb)

    item = items_by_path(nb.root)[URL_REL]
    assert item["outcome"] == "failed"
    assert _stamp(nb) == before_stamp
    assert item["updated_at"] == before["updated_at"]
    assert item["target_modified_at"] == TARGET_ONE


def test_an_ignored_url_result_moves_resources_changed_at(nb):
    _pointer(nb)
    _full(nb)
    before = _stamp(nb)
    time.sleep(0.01)

    nb.registry.verdicts[key_of(nb.root, URL_REL)] = "ignored"
    _refresh(nb)

    assert items_by_path(nb.root)[URL_REL]["outcome"] == "refused"
    assert _stamp(nb) != before


def test_a_collateral_citing_an_unchanged_url_stays_fresh_and_a_changed_one_goes_stale(nb):
    _pointer(nb)
    nb.registry.target_answers[key_of(nb.root, URL_REL)] = {"changed": True, "target_version": "v1"}
    _full(nb)
    write(nb.root / "collateral" / "summary.md", "Link [Resource-1](../resources/link.url).\n")
    _full(nb)
    [item] = collateral_show(nb.root)["items"]
    assert item["stale"] is False
    time.sleep(0.01)

    nb.registry.target_answers[key_of(nb.root, URL_REL)] = {"changed": False, "target_version": "v1"}
    _refresh(nb)
    [item] = collateral_show(nb.root)["items"]
    assert item["stale"] is False
    assert item["changed"] == []
    time.sleep(0.01)

    nb.registry.target_answers[key_of(nb.root, URL_REL)] = {"changed": True, "target_version": "v2"}
    _refresh(nb)
    [item] = collateral_show(nb.root)["items"]
    assert item["stale"] is True
    assert [change["label"] for change in item["changed"]] == ["Resource-1"]
