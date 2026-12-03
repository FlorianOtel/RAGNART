#!/usr/bin/env bash
# Run the instance-values guard alone: tests/test_no_instance_values.py.
#
# The guard scans every tracked file (git ls-files, minus three history files under docs/) for the shapes of instance values
# (addresses, real home and mount paths, emails, install roots), plus the private denylist named by
# RAGNART_DENYLIST when it is set. It is meant for a pre-push hook; this script installs no hook. To use it as one,
# call it from .git/hooks/pre-push yourself.
#
# Usage: bash scripts/check-instance-values.sh
# Environment (optional):
#   RAGNART_PYTHON    the python to run pytest with (default: python3 on PATH)
#   RAGNART_DENYLIST  a private file of extra patterns, one regular expression per line (see the test's docstring)
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="${RAGNART_PYTHON:-python3}"

cd "${REPO_ROOT}"
PYTHONDONTWRITEBYTECODE=1 exec "${PYTHON}" -m pytest -q --ignore-glob='*/._*' tests/test_no_instance_values.py
