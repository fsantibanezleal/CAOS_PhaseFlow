from __future__ import annotations

import json

import pytest

from scripts.check_live import case_ids_from_index


@pytest.fixture(autouse=True)
def _sandboxed_pipeline():
    """These parser tests do not need the data-pipeline fixture from conftest."""
    yield


def test_case_ids_from_live_index_produces_every_route_once():
    body = json.dumps({"cases": [{"case_id": "newman1-published"}, {"case_id": "twin-porphyry-s"}]}).encode()
    assert case_ids_from_index(body) == ["newman1-published", "twin-porphyry-s"]


@pytest.mark.parametrize(
    "body, message",
    [
        (b"not-json", "valid JSON"),
        (b'{"cases": []}', "has no cases"),
        (b'{"cases": [{}]}', "invalid case_id"),
        (b'{"cases": [{"case_id": "../private"}]}', "invalid case_id"),
        (b'{"cases": [{"case_id": "same"}, {"case_id": "same"}]}', "duplicate"),
    ],
)
def test_case_ids_from_live_index_fails_closed(body: bytes, message: str):
    with pytest.raises(ValueError, match=message):
        case_ids_from_index(body)
