"""
The composite origin scheme of an external item (D97, D102): `<connector>+<url>`, the connector's name, '+', and an
absolute http, https or file URL. This module holds the parsing shared by the notebook and the connector declaration;
it imports only the standard library, so connector_decl.py can use it without importing the notebook (which imports
url_fetch, which imports connector_decl).
"""

from __future__ import annotations

import re
from urllib.parse import urlsplit

# An origin URI of an external item is `<connector>+<url>` (LF-8, D97): the connector name, '+', then an absolute URL
# whose scheme is one of these. The URI's scheme is then `<connector>+<inner scheme>`, e.g. slack+https.
OPENABLE_INNER_SCHEMES = frozenset({"http", "https", "file"})

# A connector name: lowercase letters, digits, '.' and '-'. It never holds '+', which separates it from the URL.
_CONNECTOR_NAME = re.compile(r"[a-z0-9.-]+")


def _inner_scheme(scheme: str) -> str:
    """The scheme of the URL after a connector prefix (`slack+https` gives https); the scheme itself when it has none."""
    return scheme.partition("+")[2] if "+" in scheme else scheme


def split_connector_scheme(scheme: str) -> tuple[str, str] | None:
    """
    `(connector, inner scheme)` of a composite scheme such as `slack+https`, or None when it is not one (D97).

    It is composite when it has a '+', its connector part is a connector name ([a-z0-9.-]+), and its inner scheme is
    http, https or file. The scheme is compared lowercased. A bare scheme (`https`, `slack`) is not composite.
    """
    lowered = scheme.lower()
    connector, plus, inner = lowered.partition("+")
    if not plus or _CONNECTOR_NAME.fullmatch(connector) is None or inner not in OPENABLE_INNER_SCHEMES:
        return None
    return connector, inner


def _valid_inner_url(inner: str, rest: str) -> bool:
    """
    True when `rest` (what follows '://') is an absolute URL of the scheme `inner`: a file URL with an absolute path,
    or an http or https URL with a host.
    """
    if inner == "file":
        return rest.startswith("/") and len(rest) > 1
    try:
        host = urlsplit(f"{inner}://{rest}").hostname
    except ValueError:
        return False
    return bool(host)
