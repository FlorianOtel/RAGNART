"""
The public example/ folders must hold no identifying value.

The public repository is public. Nothing under example/ may name a real address, a real host path, a real
macOS home folder or an email address: every such value is a placeholder (YOUR_HOST, YOUR_USERNAME,
YOUR_HOME, a /path/to/... form). This test scans every file under example/ and fails on any match.
"""

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
EXAMPLE_DIR = REPO_ROOT / "example"

# Each forbidden shape, with a plain-language label for the failure message.
FORBIDDEN_SHAPES = {
    "IPv4 address": re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b"),
    "NAS or host mount path (/mnt/nfs)": re.compile(r"/mnt/nfs"),
    "macOS home folder path (/Users/)": re.compile(r"/Users/"),
    "email address": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
}


def test_example_folders_hold_no_identifying_value():
    offenders: list[str] = []
    for path in sorted(EXAMPLE_DIR.rglob("*")):
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for label, pattern in FORBIDDEN_SHAPES.items():
            for match in pattern.finditer(text):
                # Name the file relative to the repository, the line it is on, and what matched.
                line_number = text.count("\n", 0, match.start()) + 1
                relative = path.relative_to(REPO_ROOT)
                offenders.append(f"{relative}:{line_number}: {label}: {match.group(0)!r}")

    assert not offenders, "identifying values found under example/:\n" + "\n".join(offenders)
