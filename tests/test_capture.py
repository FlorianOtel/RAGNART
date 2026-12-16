"""capture.fetch_item: the target's own time and version, read from Last-Modified and ETag (D92)."""

from __future__ import annotations

import httpx
import pytest

from ragnart import capture


def _fetch(headers: dict, body: bytes = b"# Plan\n") -> dict:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, headers={"content-type": "text/markdown", **headers}, content=body),
    )
    return capture.fetch_item("https://public.example/plan.md", transport=transport)


def test_last_modified_is_returned_as_a_utc_iso_time():
    item = _fetch({"last-modified": "Wed, 21 Oct 2015 07:28:00 GMT"})
    assert item["modified_at"] == "2015-10-21T07:28:00+00:00"


def test_last_modified_with_another_zone_is_converted_to_utc():
    item = _fetch({"last-modified": "Wed, 21 Oct 2015 09:28:00 +0200"})
    assert item["modified_at"] == "2015-10-21T07:28:00+00:00"


def test_etag_is_returned_as_sent_including_its_quotes_and_weak_prefix():
    item = _fetch({"etag": 'W/"abc123"'})
    assert item["version"] == 'W/"abc123"'


def test_absent_headers_are_none():
    item = _fetch({})
    assert item["modified_at"] is None
    assert item["version"] is None


@pytest.mark.parametrize("value", ["not a date", "2015-10-21T07:28:00Z", ""])
def test_a_last_modified_that_is_not_an_http_date_is_none_and_the_fetch_still_succeeds(value):
    item = _fetch({"last-modified": value})
    assert item["modified_at"] is None
    assert item["content"] == b"# Plan\n"


def test_file_type_for_yml_by_extension_and_yaml_by_media_type():
    """A missing media type falls back to the extension (yml is its own type); a listed yaml media type says yaml."""
    assert capture.file_type_for("", "foo.yml") == "yml"
    assert capture.file_type_for("application/x-yaml", "foo.yml") == "yaml"
