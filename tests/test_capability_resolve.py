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
from ragnart.capability_resolve import OPERATIONS, Availability, CapabilityResolveError, resolve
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


def _skill(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "SKILL.md").write_text("---\nname: office-skill\n---\n", encoding="utf-8")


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
    _skill(home / ".claude" / "skills" / "office-skill")
    capabilities = {"filesystem": (_cap("read", {"docx"}, {"skill": "office-skill"}),)}

    resolution = resolve(str(doc), _sub(tmp_path, capabilities=capabilities))

    assert resolution.operations["read"].available is True
    assert resolution.operations["read"].detail == "the filesystem connector's skill office-skill"


def test_a_skill_provider_is_found_under_the_opencode_skill_folder(tmp_path, empty_path, home):
    doc = tmp_path / "plan.docx"
    doc.write_bytes(b"x")
    _skill(home / ".config" / "opencode" / "skills" / "office-skill")
    capabilities = {"filesystem": (_cap("read", {"docx"}, {"skill": "office-skill"}),)}

    resolution = resolve(str(doc), _sub(tmp_path, capabilities=capabilities))

    assert resolution.operations["read"].available is True


def test_a_skill_provider_is_not_found_when_no_skill_folder_exists(tmp_path, empty_path, home):
    doc = tmp_path / "plan.docx"
    doc.write_bytes(b"x")
    capabilities = {"filesystem": (_cap("read", {"docx"}, {"skill": "office-skill"}),)}

    resolution = resolve(str(doc), _sub(tmp_path, capabilities=capabilities))

    assert resolution.operations["read"].available is False
    assert resolution.operations["read"].detail == (
        "the filesystem connector's skill office-skill is not found in this host's skill folders"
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



# ---------------------------------------------------------------------------
# F1 (declarations from the configuration and the card), F2 (item type hook), F3 (notebook resource origin).
# The configuration is a dict as load_config gives it; the hooks are small modules written under tmp_path.
# ---------------------------------------------------------------------------

import json  # noqa: E402

from ragnart import notebook  # noqa: E402
from ragnart.connector_decl import DeclarationError  # noqa: E402

EXAMPLE_HOST_CONNECTOR = {"type": "examplestore", "hosts": [DECLARED_HOST], "fetcher": "fetchers/examplestore.py:fetch"}
EXAMPLE_SCHEME_CONNECTOR = {
    "type": "examplestore", "schemes": ["examplestore"], "fetcher": "fetchers/examplestore.py:fetch",
}
EXAMPLE_ITEM_URI = "examplestore://collection/item-1"
ORIGIN_URI = "examplestore://collection/item-9"


def _hook(folder: Path, body: str, name: str = "item_hooks.py") -> str:
    """Write a module with an item_type hook under folder, and return its '<file.py>:item_type' spec."""
    path = folder / name
    path.write_text(body, encoding="utf-8")
    return f"{path}:item_type"


def _with_hook(connector: dict, spec: str) -> dict:
    return {**connector, "item_type": spec}


def _notebook(tmp_path: Path) -> Path:
    root = tmp_path / "notebook"
    (root / ".ragnart" / "provenance").mkdir(parents=True)
    (root / ".ragnart" / "project.toml").write_text('format = 1\nname = "example"\n', encoding="utf-8")
    (root / "resources").mkdir()
    return root


def _index_resource(root: Path, rel: str, label: str, origins: list | None) -> Path:
    """Index one resource file under resources/ with a label; write its provenance when origins are given."""
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("# note\n", encoding="utf-8")
    index = {"format": notebook.INDEX_FORMAT_VERSION, "items": [{"label": label, "path": rel}], "drafts": {}}
    (root / ".ragnart" / "index.json").write_text(json.dumps(index), encoding="utf-8")
    if origins is not None:
        data = {"format": notebook.PROJECT_FORMAT_VERSION, "origins": origins}
        (root / ".ragnart" / "provenance" / f"{label}.json").write_text(json.dumps(data), encoding="utf-8")
    return path


# B1: connectors declared in the configuration are claimed, and the card's own connectors still are.


def test_b1_a_configured_connector_claims_its_https_host(tmp_path, empty_path):
    config = {"connectors": [EXAMPLE_HOST_CONNECTOR]}

    resolution = resolve(DECLARED_URI, _sub(tmp_path), config, tmp_path)

    assert resolution.connector_type == "examplestore"
    assert resolution.item_type == "pptx"
    assert resolution.operations["fetch"] == Availability(True, "the examplestore connector's fetcher")


def test_b1_a_configured_scheme_is_claimed_and_refused_nothing(tmp_path, empty_path):
    config = {"connectors": [EXAMPLE_SCHEME_CONNECTOR]}

    resolution = resolve(EXAMPLE_ITEM_URI, _sub(tmp_path), config, tmp_path)

    assert resolution.connector_type == "examplestore"
    assert resolution.operations["fetch"].available


def test_b1_without_a_configuration_the_card_alone_claims_as_before(tmp_path, empty_path):
    sub = _sub(tmp_path, connectors={"connectors": [dict(DECLARED_CONNECTOR)]})

    assert resolve(DECLARED_URI, sub).connector_type == "examplestore"
    assert resolve(DECLARED_URI, sub, None, None).connector_type == "examplestore"


def test_b1_a_type_in_both_files_takes_the_configured_claim_fields(tmp_path, empty_path):
    card = {"connectors": [{"type": "examplestore", "hosts": ["old.example.invalid"], "fetcher": "fetchers/old.py:fetch"}]}
    config = {"connectors": [EXAMPLE_HOST_CONNECTOR]}
    sub = _sub(tmp_path, connectors=card)

    assert resolve(DECLARED_URI, sub, config, tmp_path).connector_type == "examplestore"
    assert resolve("https://old.example.invalid/notes.pdf", sub, config, tmp_path).connector_type == "web"


def test_b1_card_capabilities_of_a_type_declared_in_both_files_still_apply(tmp_path, monkeypatch):
    _executable(tmp_path / "bin", "fake-slide-edit")
    monkeypatch.setenv("PATH", str(tmp_path / "bin"))
    card = {"connectors": [{"type": "examplestore", "hosts": [DECLARED_HOST], "fetcher": "fetchers/x.py:fetch"}]}
    capability = _cap("edit", ["pptx"], {"cli": "fake-slide-edit"})
    sub = _sub(tmp_path, connectors=card, capabilities={"examplestore": (capability,)})

    resolution = resolve(DECLARED_URI, sub, {"connectors": [EXAMPLE_HOST_CONNECTOR]}, tmp_path)

    assert resolution.operations["edit"] == Availability(True, "the examplestore connector's cli fake-slide-edit")


def test_b1_web_hosts_come_from_the_configuration_when_it_has_the_key(tmp_path, empty_path):
    config = {"web_connector": {"hosts": ["web.example.invalid"]}}
    sub = _sub(tmp_path, connectors={"web_connector": {"hosts": ["card.example.invalid"]}})

    assert resolve("https://web.example.invalid/a.pdf", sub, config, tmp_path).connector_type == "web"
    with pytest.raises(CapabilityResolveError, match="no connector claims https://card.example.invalid/a.pdf"):
        resolve("https://card.example.invalid/a.pdf", sub, config, tmp_path)


def test_b1_web_hosts_come_from_the_card_when_the_configuration_has_no_key(tmp_path, empty_path):
    config = {"connectors": [EXAMPLE_HOST_CONNECTOR]}
    sub = _sub(tmp_path, connectors={"web_connector": {"hosts": ["card.example.invalid"]}})

    assert resolve("https://card.example.invalid/a.pdf", sub, config, tmp_path).connector_type == "web"
    with pytest.raises(CapabilityResolveError):
        resolve("https://other.example.invalid/a.pdf", sub, config, tmp_path)


def test_b1_a_scheme_owned_by_two_types_is_refused(tmp_path):
    config = {"connectors": [{"type": "examplestore", "schemes": ["examplestore"], "fetcher": "fetchers/a.py:fetch"}]}
    card = {"connectors": [{"type": "otherstore", "schemes": ["examplestore"], "fetcher": "fetchers/b.py:fetch"}]}

    with pytest.raises(DeclarationError, match="examplestore"):
        resolve(EXAMPLE_ITEM_URI, _sub(tmp_path, connectors=card), config, tmp_path)


# B2: the item type, from the connector's item_type hook, then the extension, then html for the web connector only.


def test_b2_the_item_type_hook_gives_the_type(tmp_path, empty_path):
    spec = _hook(tmp_path, "def item_type(uri):\n    return 'docx' if 'file=' in uri else None\n")
    config = {"connectors": [_with_hook(EXAMPLE_HOST_CONNECTOR, spec)]}
    uri = "https://files.example.invalid/shared/Doc.aspx?file=Report.docx&action=default"

    resolution = resolve(uri, _sub(tmp_path), config, tmp_path)

    assert resolution.connector_type == "examplestore"
    assert resolution.item_type == "docx"
    assert resolution.type_known
    assert resolution.operations["fetch"].available


def test_b2_the_hook_value_is_lower_cased(tmp_path, empty_path):
    spec = _hook(tmp_path, "def item_type(uri):\n    return 'DOCX'\n")
    config = {"connectors": [_with_hook(EXAMPLE_HOST_CONNECTOR, spec)]}

    assert resolve(DECLARED_URI, _sub(tmp_path), config, tmp_path).item_type == "docx"


def test_b2_a_hook_returning_none_falls_back_to_the_path_extension(tmp_path, empty_path):
    spec = _hook(tmp_path, "def item_type(uri):\n    return None\n")
    config = {"connectors": [_with_hook(EXAMPLE_HOST_CONNECTOR, spec)]}

    assert resolve(DECLARED_URI, _sub(tmp_path), config, tmp_path).item_type == "pptx"


def test_b2_a_hook_that_raises_makes_the_type_unknown_with_the_reason(tmp_path, empty_path):
    spec = _hook(tmp_path, "def item_type(uri):\n    raise RuntimeError('boom')\n")
    config = {"connectors": [_with_hook(EXAMPLE_HOST_CONNECTOR, spec)]}

    resolution = resolve(DECLARED_URI, _sub(tmp_path), config, tmp_path)

    assert resolution.item_type is None
    assert not resolution.type_known
    assert resolution.type_detail == "the examplestore connector's item_type hook failed: RuntimeError: boom"
    assert resolution.operations["read"].available is False
    assert resolution.operations["read"].detail.startswith("the item type is unknown: ")
    assert resolution.operations["fetch"].available


def test_b2_a_hook_that_cannot_be_loaded_makes_the_type_unknown(tmp_path, empty_path):
    config = {"connectors": [_with_hook(EXAMPLE_HOST_CONNECTOR, f"{tmp_path}/missing.py:item_type")]}

    resolution = resolve(DECLARED_URI, _sub(tmp_path), config, tmp_path)

    assert not resolution.type_known
    assert "item_type hook failed" in resolution.type_detail


def test_b2_a_hook_returning_a_non_extension_makes_the_type_unknown(tmp_path, empty_path):
    spec = _hook(tmp_path, "def item_type(uri):\n    return 'not a type'\n")
    config = {"connectors": [_with_hook(EXAMPLE_HOST_CONNECTOR, spec)]}

    resolution = resolve(DECLARED_URI, _sub(tmp_path), config, tmp_path)

    assert not resolution.type_known
    assert "not a lower-case extension" in resolution.type_detail


def test_b2_a_non_web_connector_without_an_extension_is_unknown(tmp_path, empty_path):
    config = {"connectors": [EXAMPLE_SCHEME_CONNECTOR]}

    resolution = resolve(EXAMPLE_ITEM_URI, _sub(tmp_path), config, tmp_path)

    assert resolution.item_type is None
    assert not resolution.type_known
    assert not resolution.native
    for name in ("read", "edit", "live_edit", "render"):
        assert not resolution.operations[name].available
        assert resolution.operations[name].detail.startswith("the item type is unknown: ")
    assert resolution.operations["observe"] == Availability(True, "ragnart observe, harness-reported")


def test_b2_a_web_link_without_an_extension_is_html(tmp_path, empty_path):
    resolution = resolve(PAGE_URI, _sub(tmp_path))

    assert resolution.connector_type == "web"
    assert resolution.item_type == "html"
    assert resolution.type_known


def test_b2_a_hook_is_not_loaded_for_a_local_file(tmp_path, empty_path):
    note = tmp_path / "note.md"
    note.write_text("# note\n", encoding="utf-8")
    config = {"connectors": [_with_hook(EXAMPLE_HOST_CONNECTOR, f"{tmp_path}/missing.py:item_type")]}

    resolution = resolve(str(note), _sub(tmp_path), config, tmp_path)

    assert resolution.native
    assert resolution.type_known


# B3: a notebook resource whose index records an external or page origin is observable, as ragnart observe accepts it.


def test_b3_a_notebook_resource_with_an_external_origin_is_observable(tmp_path, empty_path):
    root = _notebook(tmp_path)
    origins = [{"kind": "external", "uri": ORIGIN_URI, "title": None, "accessed_at": "2026-12-14T13:00:00Z"}]
    path = _index_resource(root, "resources/meeting.md", "Resource-1", origins)

    resolution = resolve(str(path), _sub(tmp_path))

    assert resolution.connector_type == "filesystem"
    assert resolution.origin == ORIGIN_URI
    assert resolution.operations["observe"] == Availability(True, "ragnart observe, harness-reported")


def test_b3_a_notebook_resource_with_a_page_origin_is_observable(tmp_path, empty_path):
    root = _notebook(tmp_path)
    origins = [{"kind": "page", "url": PAGE_URI, "fetched_at": "2026-12-14T13:00:00Z"}]
    path = _index_resource(root, "resources/page.md", "Resource-2", origins)

    resolution = resolve(str(path), _sub(tmp_path))

    assert resolution.origin == PAGE_URI
    assert resolution.operations["observe"].available


def test_b3_a_notebook_resource_without_an_external_or_page_origin_is_not_observable(tmp_path, empty_path):
    root = _notebook(tmp_path)
    origins = [{"kind": "path", "original": "/elsewhere/meeting.md"}]
    path = _index_resource(root, "resources/meeting.md", "Resource-3", origins)

    resolution = resolve(str(path), _sub(tmp_path))

    assert resolution.origin is None
    assert resolution.operations["observe"].available is False


def test_b3_a_notebook_resource_with_no_provenance_is_not_observable(tmp_path, empty_path):
    root = _notebook(tmp_path)
    path = _index_resource(root, "resources/meeting.md", "Resource-4", None)

    resolution = resolve(str(path), _sub(tmp_path))

    assert resolution.operations["observe"].available is False


def test_b3_a_file_outside_resources_is_not_observable_as_a_resource(tmp_path, empty_path):
    root = _notebook(tmp_path)
    path = _index_resource(root, "resources/meeting.md", "Resource-5", [{"kind": "page", "url": PAGE_URI, "fetched_at": "x"}])
    draft = root / "drafts" / "plan.md"
    draft.parent.mkdir()
    draft.write_text("# plan\n", encoding="utf-8")

    assert resolve(str(path), _sub(tmp_path)).origin == PAGE_URI
    assert resolve(str(draft), _sub(tmp_path)).origin is None


def test_b3_a_card_observe_provider_for_the_origin_connector_applies(tmp_path, monkeypatch):
    _executable(tmp_path / "bin", "fake-observer")
    monkeypatch.setenv("PATH", str(tmp_path / "bin"))
    root = _notebook(tmp_path)
    origins = [{"kind": "external", "uri": DECLARED_URI, "title": None, "accessed_at": "2026-12-14T13:00:00Z"}]
    path = _index_resource(root, "resources/brief.md", "Resource-6", origins)
    capability = _cap("observe", ["pptx"], {"cli": "fake-observer"})
    sub = _sub(tmp_path, connectors={"connectors": [dict(DECLARED_CONNECTOR)]}, capabilities={"examplestore": (capability,)})

    resolution = resolve(str(path), sub, None, None)

    assert resolution.operations["observe"] == Availability(
        True, "the examplestore connector's cli fake-observer",
    )


# ---------------------------------------------------------------------------
# D93 fix 2 (G1): a capability-only card entry for a configured connector enables its operations; an undeclared type
# never claims an item, so its entry is ignored by resolution.
# ---------------------------------------------------------------------------


def test_g1_a_capability_only_card_entry_enables_a_configured_connectors_operation(tmp_path, monkeypatch):
    _executable(tmp_path / "bin", "fake-slide-read")
    monkeypatch.setenv("PATH", str(tmp_path / "bin"))
    capabilities = {"examplestore": (_cap("read", {"pptx"}, {"cli": "fake-slide-read"}),)}

    resolution = resolve(DECLARED_URI, _sub(tmp_path, capabilities=capabilities), {"connectors": [EXAMPLE_HOST_CONNECTOR]}, tmp_path)

    assert resolution.connector_type == "examplestore"
    assert resolution.operations["fetch"].detail == "the examplestore connector's fetcher"
    assert resolution.operations["read"] == Availability(True, "the examplestore connector's cli fake-slide-read")


def test_g1_a_capability_only_entry_for_an_undeclared_type_never_claims_or_enables_anything(tmp_path, empty_path):
    capabilities = {"ghoststore": (_cap("read", {"pptx"}, {"cli": "fake-slide-read"}),)}

    resolution = resolve(DECLARED_URI, _sub(tmp_path, capabilities=capabilities), {"connectors": [EXAMPLE_HOST_CONNECTOR]}, tmp_path)

    assert resolution.connector_type == "examplestore"
    assert resolution.operations["read"].available is False
    assert resolution.operations["read"].detail == "no connector on this host enables read for pptx"


# ---------------------------------------------------------------------------
# D93 fix 2 (G2): the skill lookup finds a skill folder with a SKILL.md at the fixed places and in nested layouts.
# ---------------------------------------------------------------------------


def _read_docx(tmp_path: Path, capabilities_skill: str = "office-skill"):
    doc = tmp_path / "plan.docx"
    doc.write_bytes(b"x")
    capabilities = {"filesystem": (_cap("read", {"docx"}, {"skill": capabilities_skill}),)}
    return resolve(str(doc), _sub(tmp_path, capabilities=capabilities)).operations["read"]


def test_g2_a_skill_at_the_fixed_claude_location_is_found(tmp_path, empty_path, home):
    _skill(home / ".claude" / "skills" / "office-skill")
    assert _read_docx(tmp_path).available is True


def test_g2_a_synced_skill_nested_under_claude_skills_is_found(tmp_path, empty_path, home):
    _skill(home / ".claude" / "skills" / "synced" / "a1b2c3" / "office-skill")
    found = _read_docx(tmp_path)
    assert found == Availability(True, "the filesystem connector's skill office-skill")


def test_g2_a_skill_three_levels_below_claude_skills_is_found_and_four_is_not(tmp_path, empty_path, home):
    _skill(home / ".claude" / "skills" / "one" / "two" / "office-skill")
    assert _read_docx(tmp_path).available is True
    (home / ".claude" / "skills" / "one" / "two" / "office-skill" / "SKILL.md").unlink()
    (home / ".claude" / "skills" / "one" / "two" / "office-skill").rmdir()
    _skill(home / ".claude" / "skills" / "one" / "two" / "three" / "office-skill")
    assert _read_docx(tmp_path).available is False


def test_g2_a_skill_nested_under_the_opencode_folder_is_found(tmp_path, empty_path, home):
    _skill(home / ".config" / "opencode" / "skills" / "synced" / "office-skill")
    assert _read_docx(tmp_path).available is True


def test_g2_a_plugin_skill_under_its_skills_folder_is_found(tmp_path, empty_path, home):
    _skill(home / ".claude" / "plugins" / "marketplace" / "example-plugin" / "skills" / "office-skill")
    assert _read_docx(tmp_path).available is True


def test_g2_a_plugin_skill_within_six_levels_is_found(tmp_path, empty_path, home):
    _skill(home / ".claude" / "plugins" / "a" / "b" / "c" / "d" / "skills" / "office-skill")
    assert _read_docx(tmp_path).available is True


def test_g2_a_plugin_skill_deeper_than_six_levels_is_not_found(tmp_path, empty_path, home):
    _skill(home / ".claude" / "plugins" / "a" / "b" / "c" / "d" / "e" / "skills" / "office-skill")
    assert _read_docx(tmp_path).available is False


def test_g2_a_plugin_folder_without_a_skills_parent_is_not_a_skill(tmp_path, empty_path, home):
    _skill(home / ".claude" / "plugins" / "marketplace" / "example-plugin" / "office-skill")
    assert _read_docx(tmp_path).available is False


def test_g2_a_folder_without_a_skill_md_is_not_found(tmp_path, empty_path, home):
    (home / ".claude" / "skills" / "office-skill").mkdir(parents=True)
    found = _read_docx(tmp_path)
    assert found == Availability(
        False, "the filesystem connector's skill office-skill is not found in this host's skill folders"
    )


def test_a_known_type_resolves_for_a_connector_without_a_file(tmp_path, empty_path):
    capabilities = {"filesystem": (_cap("edit", {"docx"}, {"cli": "fake-office-edit"}),)}
    resolution = capability_resolve.resolve_for_type("docx", "filesystem", _sub(tmp_path, capabilities=capabilities))
    assert resolution.target == "<docx>"
    assert resolution.connector_type == "filesystem"
    assert resolution.item_type == "docx"
    assert resolution.native is False
    assert resolution.type_detail is None
    assert _available(resolution, "edit") is False


def test_a_markdown_type_resolves_native_for_read_and_edit(tmp_path, empty_path):
    resolution = capability_resolve.resolve_for_type("md", "filesystem", _sub(tmp_path))
    assert resolution.native is True
    assert _available(resolution, "read") is True
    assert _available(resolution, "edit") is True


# ---------------------------------------------------------------------------
# The built-in file connector (D100) and the multi_part flag of the claiming connector.
# ---------------------------------------------------------------------------


def test_a_bare_file_uri_is_claimed_by_the_file_connector_and_is_single_part(tmp_path, empty_path):
    resolution = resolve("file:///srv/share/a%20report.pdf", _sub(tmp_path))

    assert resolution.connector_type == "file"
    assert resolution.item_type == "pdf"
    assert resolution.multi_part is False


def test_a_built_in_web_connector_is_single_part(tmp_path, empty_path):
    assert resolve(DOCX_URI, _sub(tmp_path)).multi_part is False


def test_a_declared_connector_shows_the_multi_part_flag_it_declares(tmp_path, empty_path):
    config = {"connectors": [dict(EXAMPLE_SCHEME_CONNECTOR, multi_part=True)]}

    assert resolve(EXAMPLE_ITEM_URI, _sub(tmp_path), config, tmp_path).multi_part is True


def test_the_configurations_multi_part_flag_wins_over_the_card_entry(tmp_path, empty_path):
    card = _sub(tmp_path, connectors={"connectors": [dict(EXAMPLE_SCHEME_CONNECTOR, multi_part=False)]})
    config = {"connectors": [dict(EXAMPLE_SCHEME_CONNECTOR, multi_part=True)]}

    assert resolve(EXAMPLE_ITEM_URI, card, config, tmp_path).multi_part is True
