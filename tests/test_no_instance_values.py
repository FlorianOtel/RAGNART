"""
The public repository holds functionality only: no instance value of any deployment.

Every instance value (a host address, a real path, a person's name, a collection name) is a configuration key or
a file of the operator's private instance repository. This guard scans every tracked file (`git ls-files`) for the
shapes such values take, and fails on any match that tests/instance_values_exemptions.txt does not exempt.

Two layers:
  - Public shapes, in this file (SHAPES): an IPv4 address other than 127.0.0.1 and 0.0.0.0, an NFS mount path
    (mnt, then nfs), a named user's folder under Users (macOS) or home (Linux), an email address outside the
    example.* domains, and an install root under /usr/local (a folder other than bin, lib, share and the like).
    Placeholder names are allowed in the home folders: owner-*, YOUR_*, and a single character.
  - A private denylist: the file named by the RAGNART_DENYLIST environment variable, one Python regular expression
    per line (blank lines and lines starting with '#' are skipped). It holds the values that have no public shape:
    real names, host names, collection names. When the variable is unset, or names no file, the layer is skipped.

Scope: every tracked file, docs/ included, except EXCLUDED_DOCS: three history files whose records name the values
they were written with (the design history, the implementation log, and the implementation plan's session records).
Those files are exempt as whole files, not line by line; every other document must hold placeholders only.

Exemptions: tests/instance_values_exemptions.txt, one entry per line, `path:pattern  # rationale`. `path` is a
repository-relative path (fnmatch wildcards allowed), `pattern` is a regular expression searched in the matched
text. Every entry must carry a rationale. Keep the file small: an exemption is for a value that must stay.

scripts/check-instance-values.sh runs this test alone, for a pre-push hook.
"""

from __future__ import annotations

import fnmatch
import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
EXEMPTIONS_FILE = REPO_ROOT / "tests" / "instance_values_exemptions.txt"
DENYLIST_ENV = "RAGNART_DENYLIST"

# The history files, exempt as whole files: their records name the values they were written with.
EXCLUDED_DOCS: tuple[str, ...] = (
    "docs/design-history.md",
    "docs/v0--Implementation-log.md",
    "docs/Implementation-plan.md",
)

IPV4_LABEL = "IPv4 address"
ALLOWED_IPV4 = frozenset({"127.0.0.1", "0.0.0.0"})

# A placeholder folder name: owner-a, owner-b, ..., YOUR_HOME, YOUR_USERNAME, or a single character (/home/x).
_PLACEHOLDER_NAME = r"(?!owner-[A-Za-z0-9]+/)(?!YOUR_[A-Z_]*/)(?![^/\s]/)"

# The standard folders of /usr/local. A folder outside this list is an install root, which is an instance value.
_USR_LOCAL_STANDARD = r"(?!(?:bin|lib|lib64|share|include|etc|opt|sbin|var|src|man|libexec|Cellar|Homebrew)/)"

# The shapes, each with a plain-language label for the failure message. The path shapes are built from pieces, so
# this file's own source text does not match them.
SHAPES: dict[str, re.Pattern] = {
    IPV4_LABEL: re.compile(r"(?<![\d.])\d{1,3}(?:\.\d{1,3}){3}(?![\d.])"),
    "NFS mount path": re.compile("/mnt" + "/nfs/"),
    "macOS home folder": re.compile("/Users/" + _PLACEHOLDER_NAME + r"[^/\s\"'`]+/"),
    "Linux home folder": re.compile("/home/" + _PLACEHOLDER_NAME + r"[^/\s\"'`]+/"),
    "email address": re.compile(r"[A-Za-z0-9._%+-]+@(?!example\.)[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b"),
    "install root under /usr/local": re.compile("/usr/local/" + _USR_LOCAL_STANDARD + r"[^/\s\"'`]+/?"),
}


@dataclass(frozen=True)
class Exemption:
    """One line of the exemptions file."""

    path: str
    pattern: re.Pattern
    rationale: str
    lineno: int


@dataclass(frozen=True)
class Finding:
    """One match of a shape or a denylist pattern."""

    path: str
    lineno: int
    label: str
    text: str

    def __str__(self) -> str:
        return f"{self.path}:{self.lineno}: {self.label}: {self.text!r}"


# ---------------------------------------------------------------------------
# Inputs: the tracked files, the exemptions, the private denylist
# ---------------------------------------------------------------------------

def tracked_files() -> list[str]:
    """Every file `git ls-files` lists, minus the EXCLUDED_DOCS history files and the macOS ._* sidecars."""
    result = subprocess.run(
        ["git", "ls-files", "-z"], cwd=REPO_ROOT, capture_output=True, check=True,
    )
    paths = [p for p in result.stdout.decode("utf-8", errors="surrogateescape").split("\0") if p]
    return [
        p for p in paths
        if p not in EXCLUDED_DOCS and not os.path.basename(p).startswith("._")
    ]


def parse_exemptions(text: str) -> list[Exemption]:
    """
    Parse the exemptions file. Raises ValueError naming the line for a malformed entry or a missing rationale.
    """
    entries: list[Exemption] = []
    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        body, sep, rationale = line.partition("  # ")
        if not sep or not rationale.strip():
            raise ValueError(f"exemptions line {lineno}: every entry needs a rationale ('path:pattern  # why')")
        path, colon, pattern = body.strip().partition(":")
        if not colon or not path or not pattern:
            raise ValueError(f"exemptions line {lineno}: the entry must be 'path:pattern', not {body.strip()!r}")
        entries.append(Exemption(path, re.compile(pattern), rationale.strip(), lineno))
    return entries


def load_denylist() -> list[re.Pattern]:
    """The private denylist named by RAGNART_DENYLIST, or [] when it is unset or names no file."""
    location = os.environ.get(DENYLIST_ENV)
    if not location or not os.path.isfile(os.path.expanduser(location)):
        return []
    patterns: list[re.Pattern] = []
    with open(os.path.expanduser(location), encoding="utf-8") as handle:
        for raw in handle:
            line = raw.strip()
            if line and not line.startswith("#"):
                patterns.append(re.compile(line))
    return patterns


# ---------------------------------------------------------------------------
# The scan
# ---------------------------------------------------------------------------

def _ipv4_allowed(text: str) -> bool:
    """True for an allowed address, or for a dotted number with an octet over 255 (a version, not an address)."""
    return text in ALLOWED_IPV4 or any(int(octet) > 255 for octet in text.split("."))


def findings_in(path: str, text: str, denylist: list[re.Pattern]) -> list[Finding]:
    """Every shape and denylist match in text, in the order of the shapes, then of the denylist."""
    found: list[Finding] = []

    def add(label: str, match: re.Match) -> None:
        found.append(Finding(path, text.count("\n", 0, match.start()) + 1, label, match.group(0)))

    for label, pattern in SHAPES.items():
        for match in pattern.finditer(text):
            if label == IPV4_LABEL and _ipv4_allowed(match.group(0)):
                continue
            add(label, match)
    for pattern in denylist:
        for match in pattern.finditer(text):
            add(f"private denylist {pattern.pattern!r}", match)
    return found


def is_exempt(finding: Finding, exemptions: list[Exemption]) -> bool:
    """True when an exemption names the finding's file and its pattern is found in the matched text."""
    return any(
        fnmatch.fnmatchcase(finding.path, e.path) and e.pattern.search(finding.text) for e in exemptions
    )


def scan(paths: list[str], exemptions: list[Exemption], denylist: list[re.Pattern]) -> list[Finding]:
    """Scan the files and return every finding no exemption covers. Binary files are skipped."""
    offenders: list[Finding] = []
    for path in paths:
        full = REPO_ROOT / path
        if not full.is_file():
            # Listed by git but deleted in the working tree: nothing to scan.
            continue
        data = full.read_bytes()
        if b"\0" in data:
            continue
        text = data.decode("utf-8", errors="replace")
        offenders.extend(f for f in findings_in(path, text, denylist) if not is_exempt(f, exemptions))
    return offenders


# ---------------------------------------------------------------------------
# The guard
# ---------------------------------------------------------------------------

@pytest.mark.skipif(shutil.which("git") is None, reason="git not on PATH: the tracked files cannot be listed")
def test_no_tracked_file_holds_an_instance_value():
    exemptions = parse_exemptions(EXEMPTIONS_FILE.read_text(encoding="utf-8"))
    offenders = scan(tracked_files(), exemptions, load_denylist())

    assert not offenders, (
        "instance values found in tracked files (move them to a config key or an instance file, or exempt them "
        f"with a rationale in {EXEMPTIONS_FILE.relative_to(REPO_ROOT)}):\n" + "\n".join(map(str, offenders))
    )


def test_every_exemption_parses_and_has_a_rationale():
    # parse_exemptions raises on a malformed line or a missing rationale.
    entries = parse_exemptions(EXEMPTIONS_FILE.read_text(encoding="utf-8"))
    assert all(e.rationale for e in entries)


# ---------------------------------------------------------------------------
# The shapes themselves. Offending samples are assembled at run time, so this file never holds one.
# ---------------------------------------------------------------------------

def _labels(text: str, denylist: list[re.Pattern] | None = None) -> list[str]:
    return [f.label for f in findings_in("sample", text, denylist or [])]


def test_ipv4_allows_only_loopback_and_any_address():
    assert _labels("--host 127.0.0.1 and bind 0.0.0.0") == []
    assert _labels("version 1.2.300.4") == []
    for octets in (("10", "0", "0", "1"), ("192", "168", "1", "1"), ("127", "0", "0", "10")):
        assert _labels(".".join(octets)) == [IPV4_LABEL]


def test_home_folders_allow_placeholders_only():
    for allowed in ("/Users/owner-a/src-a/x", "/home/owner-b/x", "/Users/YOUR_HOME/x", "/home/x/y", "/Users/x/p"):
        assert _labels(allowed) == [], allowed
    assert _labels("/Users/" + "someone/x") == ["macOS home folder"]
    assert _labels("/home/" + "someone/x") == ["Linux home folder"]


def test_mount_install_root_and_email_shapes():
    assert _labels("/mnt" + "/nfs/x") == ["NFS mount path"]
    assert _labels("/usr/local/bin/python") == []
    assert _labels("/usr/local/" + "Someapp/x") == ["install root under /usr/local"]
    assert _labels("tester@example.com and a@example.org") == []
    assert _labels("someone" + "@" + "mail.test") == ["email address"]


def test_the_private_denylist_adds_its_patterns(tmp_path, monkeypatch):
    denylist_file = tmp_path / "denylist"
    denylist_file.write_text("# a comment\n\nsecret-host-[0-9]+\n", encoding="utf-8")
    monkeypatch.setenv(DENYLIST_ENV, str(denylist_file))

    patterns = load_denylist()

    assert [p.pattern for p in patterns] == ["secret-host-[0-9]+"]
    assert _labels("reach secret-host-7 now", patterns) == ["private denylist 'secret-host-[0-9]+'"]


def test_the_private_denylist_is_skipped_when_unset_or_missing(tmp_path, monkeypatch):
    monkeypatch.delenv(DENYLIST_ENV, raising=False)
    assert load_denylist() == []
    monkeypatch.setenv(DENYLIST_ENV, str(tmp_path / "no-such-file"))
    assert load_denylist() == []


def test_an_exemption_needs_a_rationale_and_covers_only_its_file():
    with pytest.raises(ValueError, match="rationale"):
        parse_exemptions("tests/x.py:10\\.0\\.0\\.1\n")
    (entry,) = parse_exemptions("tests/x.py:^10\\.  # a sample address of a guard test\n")

    sample = ".".join(("10", "0", "0", "1"))
    assert is_exempt(Finding("tests/x.py", 1, IPV4_LABEL, sample), [entry])
    assert not is_exempt(Finding("tests/y.py", 1, IPV4_LABEL, sample), [entry])
