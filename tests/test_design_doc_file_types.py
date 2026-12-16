"""
The design doc's file-type tables name the same types as the one table in ragnart/schema.py (D96):

- the §5.1 parsing table (`| Input | Parser |`): the types in its Input cells are keys of FILE_TYPES, and the ones
  labelled docling are DOCLING_TYPES, plus html, which docling's HTML converter builds but which has its own parser kind;
- the §4.7 operation table (`| Operation | Item types (examples) | ...`): the types in its item-types column are keys of
  FILE_TYPES and members of CAPABILITY_TYPES.
"""

from __future__ import annotations

import re
from pathlib import Path

from ragnart.schema import CAPABILITY_TYPES, DOCLING_TYPES, FILE_TYPES

DESIGN_DOC = Path(__file__).resolve().parent.parent / "docs" / "RAGNART-design.md"
PARSING_HEADER = "| Input | Parser |"
OPERATION_HEADER = "| Operation | Item types (examples) | Example providers |"
_TOKEN = re.compile(r"`([^`]+)`")


def _table_rows(header: str) -> list[list[str]]:
    """The cells of each body row of the markdown table whose header line is `header` (separator row skipped)."""
    lines = DESIGN_DOC.read_text(encoding="utf-8").splitlines()
    starts = [index for index, line in enumerate(lines) if line.strip() == header]
    assert len(starts) == 1, f"expected one table with the header {header!r} in {DESIGN_DOC.name}"
    rows: list[list[str]] = []
    for line in lines[starts[0] + 2:]:
        if not line.startswith("|"):
            break
        rows.append([cell.strip() for cell in line.strip().strip("|").split("|")])
    return rows


def _tokens(cell: str) -> set[str]:
    return set(_TOKEN.findall(cell))


def test_parsing_table_input_types_are_keys_of_the_file_type_table():
    named = set()
    for row in _table_rows(PARSING_HEADER):
        named |= _tokens(row[0])
    assert named == {"pdf", "docx", "pptx", "ipynb", "html", "xlsx", "url"}
    assert named <= set(FILE_TYPES)


def test_parsing_table_docling_labelled_types_are_docling_types_plus_html():
    """Rows whose parser cell names docling name the docling types. html is converted by docling's HTML converter but
    has its own parser kind (D87), so it is the one docling-labelled type outside DOCLING_TYPES."""
    labelled: set[str] = set()
    for row in _table_rows(PARSING_HEADER):
        if row[1].startswith("docling"):
            labelled |= _tokens(row[0])
    assert labelled == DOCLING_TYPES | {"html"}
    assert FILE_TYPES["html"].parser == "html"
    assert {t for t in labelled if FILE_TYPES[t].parser == "docling"} == DOCLING_TYPES


def test_operation_table_item_types_are_file_types_and_capability_types():
    named: set[str] = set()
    for row in _table_rows(OPERATION_HEADER):
        named |= _tokens(row[1])
    assert named == {"pdf", "docx", "pptx", "xlsx"}
    assert named <= set(FILE_TYPES)
    assert named <= CAPABILITY_TYPES
