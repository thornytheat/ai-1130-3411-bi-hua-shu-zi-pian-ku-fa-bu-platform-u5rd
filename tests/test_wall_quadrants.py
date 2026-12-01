from copy import deepcopy

import pytest

from mural_tiles.wall_quadrants.contracts import StageInputError
from mural_tiles.wall_quadrants.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {
    "geometry": [
        {"edge": "reed", "id": "A", "rev": 2, "x": 0, "y": 0},
        {"edge": "reed", "id": "B", "rev": 1, "x": 1, "y": 0},
        {"edge": "limestone", "id": "C", "rev": 1, "x": 0, "y": 1},
    ],
    "width": 2,
    "height": 2,
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_wall_quadrants_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "indexed_tiles.0.address") == "root/0"
    assert value_at(data, "indexed_tiles.2.address") == "root/2"
    assert value_at(data, "zoom_levels") == 1
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_non_power_two_canvas_pads_index_extent(inputs):
    change = {"width": 3, "height": 3}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "indexed_tiles.1.address") == "root/01"
    assert value_at(data, "zoom_levels") == 2
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_single_tile_extent_has_root_address(inputs):
    change = {
        "width": 1,
        "height": 1,
        "geometry": [{"id": "A", "x": 0, "y": 0, "edge": "reed", "rev": 1}],
    }
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "indexed_tiles.0.address") == "root"
    assert value_at(data, "zoom_levels") == 0
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_empty_canvas_keeps_scale_metadata(inputs):
    change = {"geometry": []}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "indexed_tiles") == []
    assert value_at(data, "zoom_levels") == 1
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_geometry_is_a_contract_failure(inputs):
    inputs.pop("geometry")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "wall_quadrants"
    assert invalid.value.fields == [{"field": "geometry", "kind": "missing"}]
    assert "geometry" in schema()["required"]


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
