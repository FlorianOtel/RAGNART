"""
Tests for ragnart/capability_resolve.py (D93): the availability of each operation on one item, on this host.

The submissions are built in memory (ClientSubmission with Capability entries), so no client card is read. The provider
checks are real but local: a cli is an executable placed on a temporary PATH, a skill is a folder under a temporary HOME.
No URI is fetched; the web connector's claim is the default one (every host, when no web_connector key is given).
"""

from __future__ import annotations

import stat
from pathlib import Path

import pytest

from ragnart import capability_resolve
from ragnart.capability_resolve import OPERATIONS, CapabilityResolveError, resolve
from ragnart.client_card import ClientSubmission
from ragnart.connector_decl import Capability

DOCX_URI = "https://docs.example.invalid/reports/quarterly.docx"
PAGE_URI = "https://docs.example.invalid/notes/page"
DECLARED_HOST = "files.example.invalid"
DECLARED_URI = f"https://{DECLARED_HOST}/shared/brief.pptx"
DECLARED_CONNECTOR = {"type": "examplestore", "hosts": [DECLARED_HOST], "fetcher": "fetchers/examplestore.py:fetch"}


def _sub(card_dir: Path, connectors: dict | None = None, capabilities: dict | None = None) -> ClientSubmission:
    return ClientSubmission(
        registries={},
        connectors=connectors or {},
        card_dir=card_dir,
        submitted={},
        capabilities=capabilities or {},
    )


def _cap(operation: str, types, provider: dict, notes: str | None = None) -> Capability:
    return Capability(operation=operation, types=frozenset(types), provider=provider, notes=notes)


def _url(path: Path, target: str) -> Path:
    path.write_text(f"[InternetShortcut]\nURL={target}\n", encoding="utf-8")
    return path


def _executable(folder: Path, name: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    script = folder / name
    script.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    script.chmod(script.stat().st_mode | stat.S_IXUSR)


@pytest.fixture
def empty_path(tmp_path, monkeypatch) -> Path:
    """A PATH with no executables in it, so no cli provider is found."""
    folder = tmp_path / "empty-bin"
    folder.mkdir()
    monkeypatch.setenv("PATH", str(folder))
    return folder


@pytest.fixture
def home(tmp_path, monkeypatch) -> Path:
    folder = tmp_path / "home"
    folder.mkdir()
    monkeypatch.setenv("HOME", str(folder))
    return folder


def _available(resolution, operation: str) -> bool:
    return resolution.operations[operation].available


def _all_not_available(resolution, *, except_for=()) -> None:
    for name in OPERATIONS:
        if name not in except_for:
            assert not _available(resolution, name), name


# ---------------------------------------------------------------------------
# Native Markdown and text, and the operation table's shape
# ---------------------------------------------------------------------------


def test_operations_are_the_six_names_in_order():
    assert OPERATIONS == ("read", "edit", "live_edit", "render", "fetch", "observe")


def test_a_native_markdown_file_has_read_and_edit_native_and_nothing_else_without_a_uri(tmp_path, empty_path):
    note = tmp_path / "notes.md"
    note.write_text("# notes\n", encoding="utf-8")

    resolution = resolve(str(note), _sub(tmp_path))

    assert resolution.connector_type == "filesystem"
    assert resolution.item_type == "md"
    assert resolution.native is True
    assert resolution.operations["read"].available is True
    assert resolution.operations["read"].detail == "native"
    assert resolution.operations["edit"].available is True
    assert resolution.operations["edit"].detail == "native"
    for name in ("live_edit", "render"):
        assert not _available(resolution, name)
        assert "native" in resolution.operations[name].detail
    assert not _available(resolution, "fetch")
    assert not _available(resolution, "observe")


def test_a_local_file_with_no_extension_is_native(tmp_path, empty_path):
    plain = tmp_path / "README"
    plain.write_text("text\n", encoding="utf-8")

    resolution = resolve(str(plain), _sub(tmp_path))

    assert resolution.native is True
    assert resolution.item_type is None
    assert resolution.operations["read"].available is True
    assert resolution.operations["edit"].available is True


# ---------------------------------------------------------------------------
# Local non-Markdown items: nothing enables an operation without a card
# ---------------------------------------------------------------------------


def test_a_local_docx_with_no_card_has_every_operation_not_available(tmp_path, empty_path):
    doc = tmp_path / "plan.docx"
    doc.write_bytes(b"not really a docx")

    resolution = resolve(str(doc), _sub(tmp_path))

    assert resolution.native is False
    assert resolution.item_type == "docx"
    _all_not_available(resolution)
    assert resolution.operations["read"].detail == "no connector on this host enables read for docx"
    assert "fetch applies to a URI" in resolution.operations["fetch"].detail


def test_a_local_file_of_an_unknown_type_is_not_available_by_default(tmp_path, empty_path):
    blob = tmp_path / "data.bin"
    blob.write_bytes(b"\x00")

    resolution = resolve(str(blob), _sub(tmp_path))

    assert resolution.native is False
    _all_not_available(resolution)


def test_a_local_docx_with_a_card_capability_for_edit_only_enables_edit(tmp_path, empty_path, monkeypatch):
    doc = tmp_path / "plan.docx"
    doc.write_bytes(b"x")
    _executable(tmp_path / "bin", "fake-office-edit")
    monkeypatch.setenv("PATH", str(tmp_path / "bin"))
    capabilities = {"filesystem": (_cap("edit", {"docx"}, {"cli": "fake-office-edit"}),)}

    resolution = resolve(str(doc), _sub(tmp_path, capabilities=capabilities))

    assert resolution.operations["edit"].available is True
    assert resolution.operations["edit"].detail == "the filesystem connector's cli fake-office-edit"
    _all_not_available(resolution, except_for=("edit",))


def test_a_capability_for_another_type_does_not_enable_the_docx(tmp_path, empty_path, monkeypatch):
    doc = tmp_path / "plan.docx"
    doc.write_bytes(b"x")
    _executable(tmp_path / "bin", "fake-slides")
    monkeypatch.setenv("PATH", str(tmp_path / "bin"))
    capabilities = {"filesystem": (_cap("edit", {"pptx"}, {"cli": "fake-slides"}),)}

    resolution = resolve(str(doc), _sub(tmp_path, capabilities=capabilities))

    _all_not_available(resolution)


# ---------------------------------------------------------------------------
# Provider verification: cli on PATH, skill folder, mcp never checked
# ---------------------------------------------------------------------------


def test_a_cli_provider_absent_from_path_is_reported_not_available_with_the_reason(tmp_path, empty_path):
    doc = tmp_path / "plan.docx"
    doc.write_bytes(b"x")
    capabilities = {"filesystem": (_cap("edit", {"docx"}, {"cli": "fake-office-edit"}),)}

    resolution = resolve(str(doc), _sub(tmp_path, capabilities=capabilities))

    assert resolution.operations["edit"].available is False
    assert resolution.operations["edit"].detail == "the filesystem connector's cli fake-office-edit is not on PATH"


def test_a_skill_provider_is_available_when_its_folder_exists_under_claude_skills(tmp_path, empty_path, home):
    doc = tmp_path / "plan.docx"
    doc.write_bytes(b"x")
    (home / ".claude" / "skills" / "office-skill").mkdir(parents=True)
    capabilities = {"filesystem": (_cap("read", {"docx"}, {"skill": "office-skill"}),)}

    resolution = resolve(str(doc), _sub(tmp_path, capabilities=capabilities))

    assert resolution.operations["read"].available is True
    assert resolution.operations["read"].detail == "the filesystem connector's skill office-skill"


def test_a_skill_provider_is_found_under_the_opencode_skill_folder(tmp_path, empty_path, home):
    doc = tmp_path / "plan.docx"
    doc.write_bytes(b"x")
    (home / ".config" / "opencode" / "skills" / "office-skill").mkdir(parents=True)
    capabilities = {"filesystem": (_cap("read", {"docx"}, {"skill": "office-skill"}),)}

    resolution = resolve(str(doc), _sub(tmp_path, capabilities=capabilities))

    assert resolution.operations["read"].available is True


def test_a_skill_provider_is_not_available_when_no_skill_folder_exists(tmp_path, empty_path, home):
    doc = tmp_path / "plan.docx"
    doc.write_bytes(b"x")
    capabilities = {"filesystem": (_cap("read", {"docx"}, {"skill": "office-skill"}),)}

    resolution = resolve(str(doc), _sub(tmp_path, capabilities=capabilities))

    assert resolution.operations["read"].available is False
    assert resolution.operations["read"].detail == (
        "the filesystem connector's skill office-skill is not installed on this host"
    )


def test_an_mcp_provider_is_always_available_and_says_it_is_unverifiable(tmp_path, empty_path):
    doc = tmp_path / "plan.docx"
    doc.write_bytes(b"x")
    capabilities = {"filesystem": (_cap("live_edit", {"docx"}, {"mcp": "office-live", "tool": "open"}),)}

    resolution = resolve(str(doc), _sub(tmp_path, capabilities=capabilities))

    assert resolution.operations["live_edit"].available is True
    assert resolution.operations["live_edit"].detail == (
        "the filesystem connector's mcp office-live tool open; MCP registration is this session's to see"
    )


def test_a_capability_note_is_appended_to_its_detail(tmp_path, empty_path):
    doc = tmp_path / "plan.docx"
    doc.write_bytes(b"x")
    capabilities = {"filesystem": (_cap("render", {"docx"}, {"mcp": "renderer"}, notes="pages only"),)}

    resolution = resolve(str(doc), _sub(tmp_path, capabilities=capabilities))

    assert resolution.operations["render"].detail.endswith("; pages only")


# ---------------------------------------------------------------------------
# URIs and .url shortcuts: fetch, observe, the claiming connector
# ---------------------------------------------------------------------------


def test_a_url_file_to_a_web_docx_is_claimed_by_the_web_connector_by_default(tmp_path, empty_path):
    shortcut = _url(tmp_path / "report.url", DOCX_URI)

    resolution = resolve(str(shortcut), _sub(tmp_path))

    assert resolution.target == DOCX_URI
    assert resolution.connector_type == "web"
    assert resolution.item_type == "docx"
    assert resolution.native is False
    assert resolution.operations["fetch"].available is True
    assert resolution.operations["fetch"].detail == "the web connector's fetcher"
    assert resolution.operations["observe"].available is True
    assert resolution.operations["observe"].detail == "ragnart observe, harness-reported"
    for name in ("read", "edit", "live_edit", "render"):
        assert not _available(resolution, name)


def test_a_uri_of_a_markdown_target_is_native_for_read_and_edit(tmp_path, empty_path):
    resolution = resolve("https://docs.example.invalid/wiki/page.md", _sub(tmp_path))

    assert resolution.native is True
    assert resolution.operations["read"].detail == "native"
    assert resolution.operations["edit"].detail == "native"
    assert resolution.operations["observe"].available is True


def test_a_uri_with_no_extension_is_typed_as_html(tmp_path, empty_path):
    resolution = resolve(PAGE_URI, _sub(tmp_path))

    assert resolution.item_type == "html"
    assert resolution.native is False
    assert resolution.operations["fetch"].available is True
    assert not _available(resolution, "read")


def test_a_web_capability_for_read_of_a_docx_is_available_through_its_mcp_provider(tmp_path, empty_path):
    shortcut = _url(tmp_path / "report.url", DOCX_URI)
    capabilities = {"web": (_cap("read", {"docx"}, {"mcp": "doc-reader", "tool": "convert"}),)}

    resolution = resolve(str(shortcut), _sub(tmp_path, capabilities=capabilities))

    assert resolution.operations["read"].available is True
    assert resolution.operations["read"].detail.startswith("the web connector's mcp doc-reader tool convert")


def test_a_declared_connector_claims_its_host_and_its_capability_is_checked_on_this_host(tmp_path, empty_path):
    shortcut = _url(tmp_path / "brief.url", DECLARED_URI)
    connectors = {"connectors": [DECLARED_CONNECTOR]}
    capabilities = {
        "examplestore": (
            _cap("read", {"pptx"}, {"cli": "examplestore-read"}),
            _cap("live_edit", {"pptx"}, {"mcp": "slides"}),
        ),
    }

    resolution = resolve(str(shortcut), _sub(tmp_path, connectors=connectors, capabilities=capabilities))

    assert resolution.connector_type == "examplestore"
    assert resolution.operations["fetch"].detail == "the examplestore connector's fetcher"
    assert resolution.operations["read"].available is False
    assert resolution.operations["read"].detail == "the examplestore connector's cli examplestore-read is not on PATH"
    assert resolution.operations["live_edit"].available is True


def test_a_declared_observe_provider_is_shown_instead_of_the_generic_observe(tmp_path, empty_path):
    capabilities = {"web": (_cap("observe", {"html"}, {"mcp": "page-watch"}),)}

    resolution = resolve(PAGE_URI, _sub(tmp_path, capabilities=capabilities))

    assert resolution.operations["observe"].available is True
    assert resolution.operations["observe"].detail.startswith("the web connector's mcp page-watch")


def test_a_bad_url_file_is_refused_with_the_reason(tmp_path, empty_path):
    broken = tmp_path / "broken.url"
    broken.write_text("[InternetShortcut]\nURL=ftp://files.example.invalid/x\n", encoding="utf-8")

    with pytest.raises(CapabilityResolveError, match="not an http or https URL"):
        resolve(str(broken), _sub(tmp_path))


def test_an_unclaimed_uri_raises_the_unsupported_item_type_refusal(tmp_path, empty_path):
    with pytest.raises(CapabilityResolveError) as caught:
        resolve("ftp://files.example.invalid/archive.zip", _sub(tmp_path))

    assert str(caught.value) == "unsupported item type: no connector claims ftp://files.example.invalid/archive.zip"


def test_a_web_host_excluded_from_the_web_connector_is_an_unclaimed_uri(tmp_path, empty_path):
    connectors = {"web_connector": {"exclude_hosts": ["docs.example.invalid"]}}

    with pytest.raises(CapabilityResolveError, match="no connector claims"):
        resolve(DOCX_URI, _sub(tmp_path, connectors=connectors))


def test_an_input_that_is_neither_a_file_nor_a_uri_is_refused_by_name(tmp_path, empty_path):
    with pytest.raises(CapabilityResolveError, match="no-such-item.docx"):
        resolve("no-such-item.docx", _sub(tmp_path))


def test_the_home_relative_path_of_an_existing_file_is_expanded(tmp_path, empty_path, home):
    note = home / "expanded.md"
    note.write_text("# x\n", encoding="utf-8")

    resolution = resolve("~/expanded.md", _sub(tmp_path))

    assert resolution.target == str(note)
    assert resolution.item_type == "md"

