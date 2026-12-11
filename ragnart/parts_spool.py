"""
The spool folder of a multi-part upsert (POST /v1/upsert/parts, design D91).

The API writes one folder per request, <db_base_path>/spool/<request id>, holding one file per part and a manifest. The
intake worker reads the manifest back and parses each part. Both sides import this module, so the names they agree on
are defined once here. It imports nothing heavy: the ingestion API must load without docling.

Layout of the folder:
    part-0, part-1, ...   the uploaded bytes of each part, in the order the request sent them. The names are chosen by
                          the server; a name the client sent is never used as a path.
    manifest.json         {"parts": [{"file": "part-0", "file_type": "md", "part_uri": "...", "title": "..." | null}, ...]}
"""

from __future__ import annotations

import json
import re
from pathlib import Path

MANIFEST_NAME = "manifest.json"

# A part's file name: the prefix and its index. read_manifest accepts nothing else.
PART_FILE_PREFIX = "part-"
_PART_FILE_PATTERN = re.compile(rf"{PART_FILE_PREFIX}[0-9]{{1,6}}")


def part_file_name(index: int) -> str:
    """The name of the file that holds part number index (0-based) of a multi-part request."""
    return f"{PART_FILE_PREFIX}{index}"


def read_manifest(folder: str | Path) -> list[dict]:
    """
    Return the entries of a spool folder's manifest, each {"file", "file_type", "part_uri", "title"}.

    Raises ValueError when the manifest is missing, is not the shape above, or names a file that is not a server-chosen part
    name (part_file_name). The entries are returned in request order.
    """
    manifest_path = Path(folder) / MANIFEST_NAME
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"the parts manifest {manifest_path} cannot be read: {exc}") from exc
    entries = manifest.get("parts") if isinstance(manifest, dict) else None
    if not isinstance(entries, list) or not entries:
        raise ValueError(f"the parts manifest {manifest_path} names no parts")
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError(f"the parts manifest {manifest_path} has an entry that is not an object")
        file_name = entry.get("file")
        if not isinstance(file_name, str) or _PART_FILE_PATTERN.fullmatch(file_name) is None:
            raise ValueError(f"the parts manifest {manifest_path} names a part file that is not a part name: {file_name!r}")
        if not isinstance(entry.get("file_type"), str) or not isinstance(entry.get("part_uri"), str):
            raise ValueError(f"the parts manifest {manifest_path} has an entry without a file_type or part_uri")
        if entry.get("title") is not None and not isinstance(entry["title"], str):
            raise ValueError(f"the parts manifest {manifest_path} has a title that is not a string")
    return entries
