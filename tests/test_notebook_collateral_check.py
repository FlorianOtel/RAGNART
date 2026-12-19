"""
Tests for the collateral format check (D69, ragnart/notebook.py check_collateral_format and finding_text), and for
collateral_check and ls_links on a real notebook.

The pure checker is tested with a fixed set of targets, so each finding kind is pinned with its exact line, offending
text, replacement and reason. The notebook tests add resources (one with a page URL, one without) and a collateral file
through the FakeRegistry, then check the files on disk. Placeholders only: ACME-Q2, example.org.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from notebook_fakes import Notebook, make_notebook, write_text
from ragnart.notebook import (
    NotebookError,
    add,
    change_origin,
    check_collateral_format,
    collateral_check,
    finding_text,
    ls_links,
)

# The targets of a notebook with Resource-1 (a file, whatever its origin: D78), Resource-2 (a file), Collateral-1 (a
# file beside it), and a removed Resource-7.
TARGETS = {
    "Resource-1": "../resources/a.md",
    "Resource-2": "../resources/b.md",
    "Collateral-1": "other.md",
}
REMOVED = frozenset({"Resource-7"})


@pytest.fixture
def nb(tmp_path, monkeypatch) -> Notebook:
    """An initialised notebook with a folder of sources beside it (see notebook_fakes.make_notebook)."""
    return make_notebook(tmp_path, monkeypatch)


def check(text: str) -> list[dict]:
    return check_collateral_format(text, TARGETS, REMOVED)


def only(text: str) -> dict:
    """The single finding of a text that has exactly one."""
    findings = check(text)
    assert len(findings) == 1, findings
    return findings[0]


# ---------------------------------------------------------------------------
# Clean files and the exemptions
# ---------------------------------------------------------------------------

def test_a_clean_file_has_no_findings():
    text = "# Summary\nTides [Resource-1](../resources/a.md) and [Resource-2](../resources/b.md).\n"
    assert check(text) == []


def test_front_matter_is_exempt():
    text = "---\ntitle: Resource-1 notes\nsources: Resource-99\n---\n# Body\n[Resource-2](../resources/b.md)\n"
    assert check(text) == []


def test_an_unclosed_front_matter_fence_is_not_an_exemption():
    text = "---\ntitle: Resource-2\n"
    assert only(text)["kind"] == "bare"


def test_the_coverage_line_is_exempt_from_the_link_rule_and_accepts_every_range_form():
    text = (
        "Coverage: Resource-1–Resource-2, Resource-1-Resource-2, Resource-1..Resource-2, Resource-1 - Resource-2\n"
        "# Body\n[Resource-1](../resources/a.md)\n"
    )
    assert check(text) == []


def test_a_bracketed_label_with_a_registry_prefix_is_a_link():
    assert check("[home/Resource-2](../resources/b.md)\n") == []


def test_a_label_inside_a_longer_word_is_not_a_label():
    assert check("MyResource-1 and Resource-12x are not labels.\n") == []


# ---------------------------------------------------------------------------
# Each finding kind, with the exact line, text, fix and reason
# ---------------------------------------------------------------------------

def test_a_bare_label_gets_its_link_target_as_the_fix():
    finding = only("line one\nAlpha Resource-1 here.\n")
    assert finding == {
        "line": 2,
        "kind": "bare",
        "text": "Resource-1",
        "fix": "[Resource-1](../resources/a.md)",
        "why": "bare label: every label is a link",
    }
    assert finding_text(finding) == (
        "line 2: Resource-1 → [Resource-1](../resources/a.md) "
        "(bare label: every label is a link)"
    )


def test_a_bracketed_label_without_a_link_is_unlinked():
    finding = only("See [Resource-2] for more.\n")
    assert (finding["kind"], finding["text"], finding["fix"]) == ("unlinked", "[Resource-2]", "[Resource-2](../resources/b.md)")


def test_a_link_to_the_wrong_target_is_a_mismatch():
    finding = only("[Resource-1](https://wrong)\n")
    assert finding_text(finding) == (
        "line 1: [Resource-1](https://wrong) → [Resource-1](../resources/a.md) "
        "(target does not match provenance)"
    )


def test_a_link_to_the_page_url_of_a_resource_is_a_mismatch_fixed_to_its_local_file():
    # D78: the citation target is the local file; the page URL is written after the link, not as its target.
    finding = only("[Resource-1](https://example.org/zorblax/zorblax-tide-tables)\n")
    assert finding["kind"] == "mismatched_target"
    assert finding["fix"] == "[Resource-1](../resources/a.md)"


def test_an_unknown_label_names_no_such_resource_and_is_not_given_a_link():
    finding = only("Cited Resource-99 here.\n")
    assert finding_text(finding) == (
        "line 1: Resource-99 → (no such resource in this notebook; remove it or add the resource)"
    )


def test_an_unknown_bracketed_label_is_shown_with_its_link():
    finding = only("[Resource-99](https://x)\n")
    assert (finding["kind"], finding["text"]) == ("unknown", "[Resource-99](https://x)")


def test_an_unknown_collateral_label_names_the_collateral_file():
    finding = only("Collateral-5 is not here.\n")
    assert finding["fix"] == "(no such collateral in this notebook; remove it or add the collateral file)"


def test_a_removed_resource_is_named_as_removed():
    finding = only("[Resource-7](https://x)\n")
    assert finding_text(finding) == (
        "line 1: [Resource-7](https://x) → (Resource-7 was removed from this notebook; remove it)"
    )
    assert finding["kind"] == "removed"


def test_a_bare_collateral_label_is_linked_to_the_collateral_file_beside_it():
    finding = only("Built on Collateral-1.\n")
    assert finding["fix"] == "[Collateral-1](other.md)"


def test_a_label_inside_a_code_fence_is_checked_and_says_so():
    text = "Intro.\n```\nResource-1\n```\n"
    finding = only(text)
    assert finding_text(finding) == (
        "line 3: Resource-1 inside a code fence → [Resource-1](../resources/a.md) "
        "(labels in fences are checked; or list it on the Coverage line)"
    )


def test_a_correct_link_inside_a_code_fence_is_fine():
    assert check("```\n[Resource-2](../resources/b.md)\n```\n") == []


def test_the_word_boundary_keeps_resource_1_and_resource_12_apart():
    finding = only("[Resource-1](../resources/a.md) and Resource-12\n")
    assert (finding["kind"], finding["text"]) == ("unknown", "Resource-12")


# ---------------------------------------------------------------------------
# The Coverage line grammar
# ---------------------------------------------------------------------------

def test_a_coverage_entry_naming_an_unknown_label_is_an_unknown_finding():
    finding = only("Coverage: Resource-1, Resource-99\n")
    assert (finding["kind"], finding["line"]) == ("unknown", 1)
    assert finding["text"] == "Resource-99"


def test_a_coverage_range_whose_end_is_unknown_is_an_unknown_finding():
    finding = only("Coverage: Resource-1–Resource-99\n")
    assert (finding["kind"], finding["text"]) == ("unknown", "Resource-99")


def test_a_reversed_range_is_refused_as_bad_coverage():
    finding = only("Coverage: Resource-2–Resource-1\n")
    assert finding["kind"] == "bad_coverage"
    assert finding["text"] == "Resource-2–Resource-1"


def test_a_range_across_kinds_is_bad_coverage():
    assert only("Coverage: Resource-1–Collateral-1\n")["kind"] == "bad_coverage"


def test_a_coverage_item_that_is_not_a_label_is_bad_coverage():
    finding = only("Coverage: Resource-1, banana\n")
    assert finding_text(finding) == (
        "line 1: banana → (not a label or a range; write Resource-N, or Resource-A–Resource-B)"
    )


def test_an_empty_coverage_line_is_bad_coverage():
    finding = only("Coverage:\n")
    assert finding["kind"] == "bad_coverage"
    assert finding["fix"].startswith("(list the labels this file covers")


def test_a_bold_coverage_line_is_one_finding_whose_fix_is_the_plain_line():
    # The labels on a bold line are not reported again: the one finding names the plain line to write (D69 review).
    finding = only("**Coverage:** Resource-1–Resource-2\n")
    assert finding_text(finding) == (
        "line 1: **Coverage:** Resource-1–Resource-2 → Coverage: Resource-1–Resource-2 (use a plain `Coverage:` line)"
    )
    assert (finding["kind"], finding["line"]) == ("bad_coverage", 1)


def test_a_bold_coverage_line_without_items_is_fixed_to_a_bare_coverage_line():
    assert only("**Coverage:**\n")["fix"] == "Coverage:"


# ---------------------------------------------------------------------------
# Citation targets parse as CommonMark: angle form, balanced parentheses, percent-encoding (D85 (7))
# ---------------------------------------------------------------------------

PAREN = "../resources/Report (Q3) – FAQ.pdf"
PAREN_TARGETS = {
    "Resource-3": PAREN,
    "Resource-4": "../resources/Q3 report.pdf",
    "Resource-5": "../resources/a<b>.md",
}


def check_paren(text: str) -> list[dict]:
    return check_collateral_format(text, PAREN_TARGETS, REMOVED)


def only_paren(text: str) -> dict:
    findings = check_paren(text)
    assert len(findings) == 1, findings
    return findings[0]


def test_a_path_with_parentheses_passes_in_the_angle_form():
    assert check_paren("Cited [Resource-3](<../resources/Report (Q3) – FAQ.pdf>).\n") == []


def test_a_path_with_parentheses_passes_percent_encoded():
    encoded = "../resources/Report%20%28Q3%29%20%E2%80%93%20FAQ.pdf"
    assert check_paren(f"[Resource-3](<{encoded}>)\n") == []
    assert check_paren(f"[Resource-3]({encoded})\n") == []


def test_a_raw_target_with_balanced_parentheses_passes():
    assert check_paren("[Resource-3](../resources/Report (Q3) – FAQ.pdf)\n") == []


def test_a_raw_target_with_unbalanced_parentheses_is_not_a_link():
    finding = only_paren("[Resource-3](../resources/Report (Q3 FAQ.pdf)\n")
    assert (finding["kind"], finding["text"]) == ("unlinked", "[Resource-3]")


def test_a_wrong_target_in_the_angle_form_still_fails():
    finding = only_paren("[Resource-3](<../resources/Other (Q3).pdf>)\n")
    assert finding["kind"] == "mismatched_target"
    assert finding["fix"] == "[Resource-3](<../resources/Report (Q3) – FAQ.pdf>)"


def test_an_unclosed_angle_form_is_not_a_link():
    assert [f["kind"] for f in check_paren("[Resource-3](<../resources/Report (Q3) – FAQ.pdf)\n")] == ["unlinked"]


def test_an_unescaped_angle_bracket_inside_the_angle_form_is_not_a_target():
    assert [f["kind"] for f in check_paren("[Resource-5](<../resources/a<b.md>)\n")] == ["unlinked"]


def test_a_label_inside_a_target_is_not_reported_as_a_bare_label():
    findings = check_paren("[Resource-3](<../resources/Resource-4 (copy).pdf>)\n")
    assert [f["kind"] for f in findings] == ["mismatched_target"]


def test_the_fix_for_a_path_with_parentheses_is_in_the_angle_form():
    finding = only_paren("Bare Resource-3 here.\n")
    assert finding["fix"] == "[Resource-3](<../resources/Report (Q3) – FAQ.pdf>)"


def test_the_fix_for_a_path_with_a_space_is_in_the_angle_form_and_passes_when_pasted():
    finding = only_paren("Bare Resource-4 here.\n")
    assert finding["fix"] == "[Resource-4](<../resources/Q3 report.pdf>)"
    assert check_paren(finding["fix"] + "\n") == []


def test_the_fix_for_a_path_with_angle_brackets_escapes_them_and_passes_when_pasted():
    finding = only_paren("Bare Resource-5 here.\n")
    assert finding["fix"] == "[Resource-5](<../resources/a\\<b\\>.md>)"
    assert check_paren(finding["fix"] + "\n") == []


def test_the_fix_for_a_plain_path_stays_in_the_raw_form():
    assert check("Bare Resource-1 here.\n")[0]["fix"] == "[Resource-1](../resources/a.md)"


def test_an_existing_raw_citation_of_a_path_with_spaces_still_passes():
    assert check_paren("[Resource-4](../resources/Q3 report.pdf)\n") == []


def test_a_range_written_with_an_ellipsis_is_a_finding_whose_fix_uses_an_en_dash():
    finding = only("Coverage: Resource-1…Resource-2\n")
    assert finding_text(finding) == (
        "line 1: Resource-1…Resource-2 → Resource-1–Resource-2 (… is not a range separator: write the range with an en dash (–))"
    )
    assert finding["kind"] == "bad_coverage"


def test_an_ellipsis_range_with_spaces_gets_the_same_en_dash_fix():
    assert only("Coverage: Resource-1 … Resource-2\n")["fix"] == "Resource-1–Resource-2"


def test_the_plain_coverage_line_with_en_dash_ranges_is_clean():
    assert check("Coverage: Resource-1–Resource-2, Collateral-1\n") == []


def test_a_bold_coverage_line_inside_a_fence_is_ordinary_text_and_its_label_is_checked():
    # Inside a fence the line is code, not the Coverage line: its label is an ordinary fenced label (line 2).
    assert [(f["line"], f["kind"]) for f in check("```\n**Coverage:** Resource-1\n```\n")] == [(2, "bare")]


def test_a_second_coverage_line_is_a_finding_of_its_own():
    findings = check("Coverage: Resource-1\nCoverage: Resource-2\n")
    assert [(f["line"], f["kind"]) for f in findings] == [(2, "bad_coverage")]
    assert findings[0]["fix"] == "(one Coverage line per file: move these labels onto the first one)"


def test_a_coverage_line_inside_a_code_fence_is_checked_as_text():
    findings = check("```\nCoverage: Resource-1\n```\n")
    assert [f["kind"] for f in findings] == ["bare"]


# ---------------------------------------------------------------------------
# Several findings come back in line order, and a clean text gives none
# ---------------------------------------------------------------------------

def test_findings_come_back_in_line_order():
    text = "Resource-1 first.\n[Resource-2](https://wrong)\n[Resource-99](x)\n"
    assert [(f["line"], f["kind"]) for f in check(text)] == [(1, "bare"), (2, "mismatched_target"), (3, "unknown")]


# ---------------------------------------------------------------------------
# collateral_check on a notebook
# ---------------------------------------------------------------------------

def _two_resources(nb):
    nb.add_resource("a.md", "alpha\n", page_url="../resources/a.md")
    nb.add_resource("b.md", "beta\n")


def test_collateral_check_of_a_clean_committed_file_has_no_findings(nb):
    _two_resources(nb)
    nb.write_collateral("summary.md", "Tides [Resource-1](../resources/a.md).\n"
                                      "Beta [Resource-2](../resources/b.md).\n")

    result = collateral_check(nb.root)

    assert result == {"files": [{"path": "collateral/summary.md", "label": "Collateral-1", "findings": []}]}


def test_collateral_check_reports_a_broken_file_with_its_label_and_findings(nb):
    _two_resources(nb)
    nb.write_collateral("summary.md", "clean first\n")
    # Edited after its commit: indexed as Collateral-1, and the edit is what collateral check finds.
    write_text(nb.root / "collateral" / "summary.md", "Tides [Resource-1](https://wrong).\nBeta Resource-2.\n")

    result = collateral_check(nb.root)

    [entry] = result["files"]
    assert entry["label"] == "Collateral-1"
    assert [finding_text(f) for f in entry["findings"]] == [
        "line 1: [Resource-1](https://wrong) → [Resource-1](../resources/a.md) "
        "(target does not match provenance)",
        "line 2: Resource-2 → [Resource-2](../resources/b.md) (bare label: every label is a link)",
    ]


def test_collateral_check_by_path_checks_a_file_that_has_no_index_item_yet(nb):
    _two_resources(nb)
    write_text(nb.root / "collateral" / "draft-ish.md", "Beta Resource-2.\n")

    result = collateral_check(nb.root, "collateral/draft-ish.md")

    assert result["files"][0]["label"] is None
    assert result["files"][0]["findings"][0]["kind"] == "bare"


def test_collateral_check_with_no_argument_checks_every_file_on_disk_indexed_or_not(nb):
    _two_resources(nb)
    write_text(nb.root / "collateral" / "a.md", "Beta Resource-2.\n")
    write_text(nb.root / "collateral" / "b.md", "clean\n")

    result = collateral_check(nb.root)

    assert [entry["path"] for entry in result["files"]] == ["collateral/a.md", "collateral/b.md"]
    assert [len(entry["findings"]) for entry in result["files"]] == [1, 0]


def test_collateral_check_refuses_an_argument_that_is_neither_a_label_nor_a_collateral_path(nb):
    _two_resources(nb)
    with pytest.raises(NotebookError, match=r"'NoSuchLabel' is not a collateral label or a file under collateral/"):
        collateral_check(nb.root, "NoSuchLabel")


def test_collateral_check_refuses_a_path_that_escapes_collateral_by_dot_dot(nb):
    _two_resources(nb)
    with pytest.raises(NotebookError, match="not a collateral label or a file under collateral/"):
        collateral_check(nb.root, "collateral/../resources/a.md")


def test_collateral_check_refuses_a_notebook_without_a_marker(tmp_path):
    with pytest.raises(NotebookError, match="is not a valid project marker"):
        collateral_check(tmp_path)


# ---------------------------------------------------------------------------
# ls_links
# ---------------------------------------------------------------------------

def test_ls_links_lists_every_resource_in_label_order_with_its_origin_or_empty(nb):
    for index in range(1, 12):
        url = f"https://example.org/zorblax/page-{index}" if index in (1, 10) else None
        nb.add_resource(f"r{index:02d}.md", f"text {index}\n", page_url=url)

    rows = ls_links(nb.root)

    assert [row["label"] for row in rows] == [f"Resource-{n}" for n in range(1, 12)]
    assert rows[0] == {
        "label": "Resource-1",
        "path": "resources/r01.md",
        "url": "https://example.org/zorblax/page-1",
    }
    # r02.md was added from this host with no page URL: its path origin's openable URL is its file URI (LF-16).
    assert rows[1]["url"] == Path(os.path.abspath(nb.downloads / "r02.md")).as_uri()
    assert rows[9]["url"] == "https://example.org/zorblax/page-10"


def test_ls_links_shows_an_external_uri_as_the_url(nb):
    source = write_text(nb.downloads / "ext.md", "external text\n")
    nb.config["external_origins"] = {"schemes": ["https"]}
    add([str(source)], nb.root, nb.registry, nb.config, origin="https://ext.example.invalid/doc/7",
        title="Doc 7", accessed_at="2026-12-02T09:00:00+00:00")

    rows = ls_links(nb.root)

    assert rows == [{"label": "Resource-1", "path": "resources/ext.md", "url": "https://ext.example.invalid/doc/7"}]


def _add_composite(nb, origin: str, *, name: str = "ext.md", parent: str | None = None):
    source = write_text(nb.downloads / name, "external text\n")
    nb.config["external_origins"] = {"schemes": ["slack+https", "aya+file", "https"]}
    return add([str(source)], nb.root, nb.registry, nb.config, origin=origin, parent=parent,
               title="Doc", accessed_at="2026-12-02T09:00:00+00:00")


def test_ls_links_opens_a_composite_origin_with_its_connector_prefix_removed(nb):
    _add_composite(nb, "slack+https://team.example.invalid/archives/C1/p1700000000000100")

    [row] = ls_links(nb.root)

    assert row["url"] == "https://team.example.invalid/archives/C1/p1700000000000100"


def test_ls_links_opens_a_file_composite_origin(nb):
    _add_composite(nb, "aya+file:///meetings/2026-12-02/transcript.md", name="aya.md")

    [row] = ls_links(nb.root)

    assert row["url"] == "file:///meetings/2026-12-02/transcript.md"


def test_ls_links_json_gives_uri_url_and_every_origin_primary_first(nb):
    _add_composite(nb, "slack+https://team.example.invalid/archives/C1/p1")
    change_origin(nb.root, "Resource-1", add="https://wiki.example.invalid/page/9",
                  allowed_schemes=frozenset({"https", "slack+https"}))

    [row] = ls_links(nb.root, as_json=True)

    assert row == {
        "label": "Resource-1",
        "path": "resources/ext.md",
        "uri": "slack+https://team.example.invalid/archives/C1/p1",
        "url": "https://team.example.invalid/archives/C1/p1",
        "origins": [
            {"uri": "slack+https://team.example.invalid/archives/C1/p1",
             "url": "https://team.example.invalid/archives/C1/p1"},
            {"uri": "https://wiki.example.invalid/page/9", "url": "https://wiki.example.invalid/page/9"},
        ],
        "cache": "cached", "refresh_uri": None,
    }


def test_ls_links_of_a_notebook_with_no_resources_is_empty(nb):
    assert ls_links(nb.root) == []


def test_collateral_check_has_no_findings_for_a_non_markdown_collateral_file(nb):
    _two_resources(nb)
    # A bare label and a bold Coverage line: a Markdown file would be refused; a non-Markdown file is not checked.
    nb.write_collateral("brief.pdf", "%PDF-1.4 Resource-1 **Coverage:** Resource-9\n")

    result = collateral_check(nb.root)

    assert result == {"files": [{"path": "collateral/brief.pdf", "label": "Collateral-1", "findings": []}]}


def test_collateral_check_never_lists_a_builtin_matched_file_under_collateral(nb):
    _two_resources(nb)
    nb.write_collateral("summary.md", "clean\n")
    write_text(nb.root / "collateral" / ".DS_Store", "finder\n")
    write_text(nb.root / "collateral" / "~$summary.md", "lock\n")

    result = collateral_check(nb.root)

    assert [entry["path"] for entry in result["files"]] == ["collateral/summary.md"]
