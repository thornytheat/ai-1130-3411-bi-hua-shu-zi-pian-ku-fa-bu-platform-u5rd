from copy import deepcopy

import pytest

from mural_tiles.mural_release.contracts import StageInputError
from mural_tiles.mural_release.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {
    "indexed_tiles": [
        {
            "edge": "reed",
            "id": "A",
            "rev": 2,
            "x": 0,
            "y": 0,
            "address": "root/0",
            "zoom": 1,
        },
        {
            "edge": "reed",
            "id": "B",
            "rev": 1,
            "x": 1,
            "y": 0,
            "address": "root/1",
            "zoom": 1,
        },
        {
            "edge": "limestone",
            "id": "C",
            "rev": 1,
            "x": 0,
            "y": 1,
            "address": "root/2",
            "zoom": 1,
        },
    ],
    "seams": [{"left": "A", "right": "B", "status": "joined"}],
    "geometry_rejects": [],
    "tile_conflicts": [],
    "edition": 4,
    "previous": "gallery-3",
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_mural_release_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "decision") == "switch-gallery"
    assert value_at(data, "handoff.active_edition") == "gallery-4"
    assert value_at(data, "handoff.seams.0.status") == "joined"
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_missing_seam_keeps_previous_gallery_readable(inputs):
    change = {"seams": [{"left": "A", "right": "B", "status": "missing-tile"}]}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "decision") == "retain-gallery"
    assert value_at(data, "handoff.active_edition") == "gallery-3"
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_empty_manifest_cannot_replace_gallery(inputs):
    change = {"indexed_tiles": []}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "holds") == ["empty-mosaic"]
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_unresolved_edit_remains_a_release_hold(inputs):
    change = {"tile_conflicts": ["D"]}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "handoff.tile_conflicts") == ["D"]
    assert value_at(data, "reason") == "tile-review"
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_indexed_tiles_is_a_contract_failure(inputs):
    inputs.pop("indexed_tiles")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "mural_release"
    assert invalid.value.fields == [{"field": "indexed_tiles", "kind": "missing"}]
    assert "indexed_tiles" in schema()["required"]


def test_reinspection_preserves_the_original_document(inputs):
    original = deepcopy(inputs)
    first = inspect(inputs)
    reordered = dict(reversed(tuple(inputs.items())))
    second = inspect({**reordered, "unrelated_document_reference": "R-extern"})
    assert first == second
    assert inputs == original
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64


def test_result_edits_do_not_contaminate_a_second_review(inputs):
    prior = inspect(inputs)
    expected = deepcopy(prior)
    prior["data"].clear()
    prior["observations"].clear()
    assert inspect(inputs) == expected
    assert set(expected["inputs"]) == inputs.keys()
