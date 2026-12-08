"""
Ragnart project markers (`.ragnart/project.toml`): parsing only.

A directory containing `.ragnart/project.toml` is a ragnart project. This module parses the marker.
It does not attach any item to a project: every item is `global` (ragnart/sync_plan_core.py and
ragnart/sync_submit.py). A parsed marker is used only to publish or remove the project
(ragnart/sync_plan_core.py _plan_projects).
"""

from __future__ import annotations

import logging
import tomllib

logger = logging.getLogger(__name__)

# Keys in `project.toml` with a fixed meaning. Every other key becomes a tag.
# `format` is the marker's format version (design §14 D43): `init` writes it, so it must
# not turn into a stray tag.
RESERVED_PROJECT_KEYS = frozenset(
    {
        "name",
        "id",
        "format",
        "inherit_access",
        "mode",
        "scope",
        "grounding",
        "capture",
        "inbox_expiry_days",
    }
)


def parse_project_toml(toml_path: str) -> dict | None:
    """
    Parse a `project.toml` file into a project description.

    Returns a dict with keys ``name``, ``id``, ``inherit_access`` (default True),
    ``mode`` (default None), ``format``, ``grounding``, ``capture``, ``scope`` and
    ``inbox_expiry_days``, and ``tags`` (every non-reserved key, value as str).

    The last five are the raw values of the marker's keys of the same name. A key the
    file does not set is None: the reader applies the design default, so this parser
    never invents a value. ``scope`` is returned as written (a string or a list); the
    notebook logic validates it (ragnart/notebook.py scope_terms, D83).

    Returns None and logs an ERROR naming the path and the reason when the file
    is not valid TOML, or when ``name`` or ``id`` is missing or not a string.
    A directory with an invalid marker stays outside the project model, the same
    way an invalid `.ragignore` is handled.
    """
    # tomllib requires a binary file handle.
    with open(toml_path, "rb") as fh:
        try:
            data = tomllib.load(fh)
        except tomllib.TOMLDecodeError as exc:
            logger.error("project marker %s is not valid TOML: %s", toml_path, exc)
            return None

    for required in ("name", "id"):
        if not isinstance(data.get(required), str):
            logger.error(
                "project marker %s: '%s' must be present and a string",
                toml_path,
                required,
            )
            return None

    # Non-reserved keys are free-form tags for the project.
    tags = {
        key: str(value)
        for key, value in data.items()
        if key not in RESERVED_PROJECT_KEYS
    }

    return {
        "name": data["name"],
        "id": data["id"],
        "inherit_access": data.get("inherit_access", True),
        "mode": data.get("mode"),
        # Needed by the notebook commands (`init` and the commands after it). None when the key is absent.
        "format": data.get("format"),
        "grounding": data.get("grounding"),
        "capture": data.get("capture"),
        "scope": data.get("scope"),
        "inbox_expiry_days": data.get("inbox_expiry_days"),
        "tags": tags,
    }
