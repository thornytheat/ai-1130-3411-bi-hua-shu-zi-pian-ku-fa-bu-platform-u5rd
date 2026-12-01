from copy import deepcopy

import pytest

from mural_tiles.api import library
from mural_tiles.tile_library.contracts import (
    LibraryError,
    decode_cursor,
    encode_cursor,
)
from mural_tiles.tile_library.service import TileLibrary
from mural_tiles.wall_quadrants.service import execute as build_index

FULL = {"x": 0, "y": 0, "width": 2, "height": 2}


@pytest.fixture(autouse=True)
def fresh_library():
    library.reset()
    yield
    library.reset()


@pytest.fixture
def moved_case(case):
    """C 从 (0,1) 挪到 (2,1) 并发布新版次。"""
    doc = deepcopy(case)
    doc["width"] = 3
    doc["edits"] = [
        {**edit, "rev": 2, "x": 2, "y": 1} if edit["id"] == "C" else edit
        for edit in doc["edits"]
    ]
    return doc


@pytest.fixture
def masked_case(case):
    """C 在新版次被遮盖撤下。"""
    doc = deepcopy(case)
    doc["edits"] = [
        {"id": "C", "rev": 2, "x": 0, "y": 1, "edge": "", "deleted": True}
        if edit["id"] == "C"
        else edit
        for edit in doc["edits"]
    ]
    return doc


@pytest.fixture
def frozen_case(case):
    """接缝缺失导致发布冻结，片库保持原样。"""
    doc = deepcopy(case)
    doc["edits"] = [
        edit for edit in doc["edits"] if not (edit["id"] == "B" and edit["rev"] == 1)
    ]
    return doc


def publish(client, document):
    response = client.post("/api/library/publish", json=document)
    assert response.status_code == 200
    return response.json()


def query(client, payload):
    return client.post("/api/library/query", json=payload)


def collect_pages(client, frame, batch):
    pages, cursor = [], None
    while True:
        payload = {"frame": frame, "batch": batch}
        if cursor is not None:
            payload["cursor"] = cursor
        response = query(client, payload)
        assert response.status_code == 200
        page = response.json()
        pages.append(page)
        if page["done"]:
            assert page["cursor"] is None
            return pages
        cursor = page["cursor"]
        assert cursor


def test_publish_release_builds_a_searchable_index(client, case):
    outcome = publish(client, case)
    assert outcome["released"] is True
    assert outcome["index_updated"] is True
    assert outcome["generation"] == 1
    assert outcome["library_tiles"] == 3
    status = client.get("/api/library").json()
    assert status == {
        "generation": 1,
        "extent": [2, 2],
        "tiles": 3,
        "has_release": True,
    }
    page = query(client, {"frame": FULL, "batch": 10}).json()
    assert [tile["id"] for tile in page["tiles"]] == ["A", "B", "C"]
    assert page["done"] is True
    assert page["cursor"] is None
    assert page["total"] == 3
    assert page["generation"] == 1


def test_frame_selects_only_enclosed_tiles(client, case):
    publish(client, case)
    left = query(client, {"frame": {"x": 0, "y": 0, "width": 1, "height": 2}, "batch": 10})
    assert [tile["id"] for tile in left.json()["tiles"]] == ["A", "C"]
    cell = query(client, {"frame": {"x": 1, "y": 0, "width": 1, "height": 1}, "batch": 10})
    assert [tile["id"] for tile in cell.json()["tiles"]] == ["B"]
    outside = query(
        client, {"frame": {"x": 5, "y": 5, "width": 2, "height": 2}, "batch": 10}
    ).json()
    assert outside["tiles"] == []
    assert outside["total"] == 0
    assert outside["done"] is True


def test_paged_retrieval_covers_each_tile_exactly_once(client, case):
    publish(client, case)
    pages = collect_pages(client, FULL, 2)
    assert [page["returned"] for page in pages] == [2, 1]
    hits = [tile["id"] for page in pages for tile in page["tiles"]]
    assert hits == ["A", "B", "C"]
    assert all(page["total"] == 3 for page in pages)


def test_single_tile_batches_flip_through_every_tile(client, case):
    publish(client, case)
    pages = collect_pages(client, FULL, 1)
    assert [page["returned"] for page in pages] == [1, 1, 1]
    hits = [tile["id"] for page in pages for tile in page["tiles"]]
    assert hits == ["A", "B", "C"]


def test_same_input_retry_returns_the_same_next_batch(client, case):
    publish(client, case)
    first = query(client, {"frame": FULL, "batch": 2}).json()
    retry = query(client, {"frame": FULL, "batch": 2}).json()
    assert first == retry
    followup = {"frame": FULL, "batch": 2, "cursor": first["cursor"]}
    again = query(client, followup).json()
    repeated = query(client, followup).json()
    assert again == repeated
    assert [tile["id"] for tile in again["tiles"]] == ["C"]
    assert again["done"] is True


def test_moved_tile_is_only_found_at_its_new_position(client, case, moved_case):
    publish(client, case)
    before = query(
        client, {"frame": {"x": 0, "y": 1, "width": 1, "height": 1}, "batch": 5}
    ).json()
    assert [tile["id"] for tile in before["tiles"]] == ["C"]
    outcome = publish(client, moved_case)
    assert outcome["index_updated"] is True
    assert outcome["generation"] == 2
    old_spot = query(
        client, {"frame": {"x": 0, "y": 1, "width": 1, "height": 1}, "batch": 5}
    ).json()
    assert old_spot["tiles"] == []
    new_spot = query(
        client, {"frame": {"x": 2, "y": 1, "width": 1, "height": 1}, "batch": 5}
    ).json()
    assert [tile["id"] for tile in new_spot["tiles"]] == ["C"]
    assert new_spot["tiles"][0]["rev"] == 2


def test_masked_tile_cannot_be_read_through_the_old_paging_entry(
    client, case, masked_case
):
    publish(client, case)
    first = query(client, {"frame": FULL, "batch": 1}).json()
    assert [tile["id"] for tile in first["tiles"]] == ["A"]
    outcome = publish(client, masked_case)
    assert outcome["released"] is True
    assert outcome["index_updated"] is True
    stale = query(client, {"frame": FULL, "batch": 1, "cursor": first["cursor"]})
    assert stale.status_code == 410
    assert stale.json()["detail"]["code"] == "CURSOR_EXPIRED"
    page = query(client, {"frame": FULL, "batch": 10}).json()
    assert [tile["id"] for tile in page["tiles"]] == ["A", "B"]
    assert page["total"] == 2


def test_unchanged_library_keeps_the_paging_entry_valid(client, case, frozen_case):
    publish(client, case)
    first = query(client, {"frame": FULL, "batch": 2}).json()
    identical = publish(client, case)
    assert identical["index_updated"] is False
    assert identical["generation"] == 1
    frozen = publish(client, frozen_case)
    assert frozen["released"] is False
    assert frozen["index_updated"] is False
    assert frozen["generation"] == 1
    followup = query(client, {"frame": FULL, "batch": 2, "cursor": first["cursor"]})
    assert followup.status_code == 200
    assert [tile["id"] for tile in followup.json()["tiles"]] == ["C"]


def test_query_before_any_release_returns_an_empty_page(client):
    status = client.get("/api/library").json()
    assert status == {
        "generation": 0,
        "extent": None,
        "tiles": 0,
        "has_release": False,
    }
    page = query(client, {"frame": FULL, "batch": 5}).json()
    assert page["tiles"] == []
    assert page["total"] == 0
    assert page["done"] is True
    assert page["generation"] == 0


def test_query_contract_failures_are_machine_readable(client, case):
    publish(client, case)
    missing = query(client, {"batch": 2})
    assert missing.status_code == 422
    problem = missing.json()["detail"]
    assert problem["code"] == "INVALID_QUERY"
    assert problem["domain"] == "tile_library"
    assert problem["fields"] == [{"field": "frame", "kind": "missing"}]
    for bad_batch in (0, -1, 101):
        response = query(client, {"frame": FULL, "batch": bad_batch})
        assert response.status_code == 422
        assert response.json()["detail"]["code"] == "INVALID_QUERY"
    negative = query(
        client, {"frame": {"x": -1, "y": 0, "width": 1, "height": 1}, "batch": 2}
    )
    assert negative.status_code == 422
    assert negative.json()["detail"]["fields"][0]["field"] == "frame.x"


def test_mismatched_input_cannot_ride_an_old_cursor(client, case):
    publish(client, case)
    first = query(client, {"frame": FULL, "batch": 1}).json()
    wider = {"x": 0, "y": 0, "width": 2, "height": 3}
    shifted = query(client, {"frame": wider, "batch": 1, "cursor": first["cursor"]})
    assert shifted.status_code == 422
    assert shifted.json()["detail"]["code"] == "CURSOR_MISMATCH"
    resized = query(client, {"frame": FULL, "batch": 2, "cursor": first["cursor"]})
    assert resized.status_code == 422
    assert resized.json()["detail"]["code"] == "CURSOR_MISMATCH"


def test_damaged_cursor_is_rejected(client, case):
    publish(client, case)
    for token in ("not-a-cursor", "", "eyJmb28iOiAxfQ"):
        response = query(client, {"frame": FULL, "batch": 2, "cursor": token})
        assert response.status_code == 422
        assert response.json()["detail"]["code"] == "CURSOR_INVALID"


def test_publish_rejects_invalid_documents(client, case):
    del case["edition"]
    response = client.post("/api/library/publish", json=case)
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "INVALID_DOCUMENT"
    assert client.get("/api/library").json()["has_release"] is False


def test_cursor_round_trip():
    frame = {"x": 0, "y": 1, "width": 2, "height": 2}
    token = encode_cursor(3, frame, 5, "root/012")
    cursor = decode_cursor(token)
    assert cursor.generation == 3
    assert cursor.batch == 5
    assert cursor.last == "root/012"
    assert cursor.frame.model_dump() == frame


def test_cursor_with_impossible_payload_is_invalid():
    token = encode_cursor(-1, {"x": 0, "y": 0, "width": 1, "height": 1}, 1, "root")
    with pytest.raises(LibraryError) as problem:
        decode_cursor(token)
    assert problem.value.code == "CURSOR_INVALID"


def test_library_service_without_http():
    lib = TileLibrary()
    manifest = [
        {"id": "B", "x": 1, "y": 0, "rev": 1, "edge": "reed", "address": "root/1", "zoom": 1},
        {"id": "A", "x": 0, "y": 0, "rev": 2, "edge": "reed", "address": "root/0", "zoom": 1},
    ]
    assert lib.publish(manifest, width=2, height=2) is True
    assert lib.publish(manifest, width=2, height=2) is False
    page = lib.query({"frame": FULL, "batch": 1})
    assert [tile["id"] for tile in page["tiles"]] == ["A"]
    page["tiles"][0]["id"] = "tampered"
    assert lib.query({"frame": FULL, "batch": 1})["tiles"][0]["id"] == "A"


def test_pagination_covers_a_large_frame_exactly_once():
    geometry = [
        {"id": f"T{i}", "x": i % 4, "y": i // 4, "edge": "reed", "rev": 1}
        for i in range(7)
    ]
    indexed = build_index({"geometry": geometry, "width": 4, "height": 2})
    lib = TileLibrary()
    lib.publish(indexed["indexed_tiles"], width=4, height=2)
    seen, cursor = [], None
    while True:
        payload = {"frame": {"x": 0, "y": 0, "width": 4, "height": 2}, "batch": 3}
        if cursor is not None:
            payload["cursor"] = cursor
        page = lib.query(payload)
        seen.extend(tile["id"] for tile in page["tiles"])
        if page["done"]:
            break
        cursor = page["cursor"]
    assert len(seen) == len(set(seen)) == 7
    assert sorted(seen) == [f"T{i}" for i in range(7)]
