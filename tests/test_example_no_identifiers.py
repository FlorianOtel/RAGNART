"""
The public example/ folders must hold no identifying value.

The public repository is public. Nothing under example/ may name a real address, a real host path, a real
macOS home folder or an email address: every such value is a placeholder (YOUR_HOST, YOUR_USERNAME,
YOUR_HOME, a /path/to/... form). This test scans every file under example/ and fails on any match.

The one IPv4-shaped value allowed is the loopback address 127.0.0.1, as a whole token. Every other
IPv4-shaped text is refused, including 127.0.0.10 and 127.0.0.1.5.
"""

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
EXAMPLE_DIR = REPO_ROOT / "example"

IPV4_LABEL = "IPv4 address"
LOOPBACK_ADDRESS = "127.0.0.1"

# Each forbidden shape, with a plain-language label for the failure message.
FORBIDDEN_SHAPES = {
    IPV4_LABEL: re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b"),
    "NAS or host mount path (/mnt/nfs)": re.compile(r"/mnt/nfs"),
    "macOS home folder path (/Users/)": re.compile(r"/Users/"),
    "email address": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
}


def _continues_a_number(ch: str) -> bool:
    """True for a character that would extend a dotted number (a digit or a dot). The empty string is not one."""
    return bool(ch) and (ch.isdigit() or ch == ".")


def _is_allowed(label: str, text: str, match: re.Match) -> bool:
    """The loopback address is the only allowed IPv4-shaped value, and only as a whole token."""
    if label != IPV4_LABEL or match.group(0) != LOOPBACK_ADDRESS:
        return False
    before = text[match.start() - 1] if match.start() > 0 else ""
    after = text[match.end()] if match.end() < len(text) else ""
    return not (_continues_a_number(before) or _continues_a_number(after))


def offenders_in(text: str) -> list[str]:
    """Every forbidden match in text, as (label, matched text), in the order they occur."""
    found: list[str] = []
    for label, pattern in FORBIDDEN_SHAPES.items():
        for match in pattern.finditer(text):
            if not _is_allowed(label, text, match):
                found.append(f"{label}: {match.group(0)!r}")
    return found


def test_example_folders_hold_no_identifying_value():
    offenders: list[str] = []
    for path in sorted(EXAMPLE_DIR.rglob("*")):
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for label, pattern in FORBIDDEN_SHAPES.items():
            for match in pattern.finditer(text):
                if _is_allowed(label, text, match):
                    continue
                # Name the file relative to the repository, the line it is on, and what matched.
                line_number = text.count("\n", 0, match.start()) + 1
                relative = path.relative_to(REPO_ROOT)
                offenders.append(f"{relative}:{line_number}: {label}: {match.group(0)!r}")

    assert not offenders, "identifying values found under example/:\n" + "\n".join(offenders)


def test_loopback_is_the_only_ipv4_shape_allowed():
    assert offenders_in("--host 127.0.0.1 (loopback)") == []
    for bad in ("127.0.0.10", "127.0.0.1.5", "x.127.0.0.1", "10.0.0.1", "0.0.0.0", "192.168.1.1"):
        assert offenders_in(bad), f"{bad!r} must be refused"
