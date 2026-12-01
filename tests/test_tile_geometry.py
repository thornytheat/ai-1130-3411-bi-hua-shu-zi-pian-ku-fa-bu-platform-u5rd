from copy import deepcopy

import pytest

from mural_tiles.tile_geometry.contracts import StageInputError
from mural_tiles.tile_geometry.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {
    "tiles": [
        {"id": "A", "x": 0, "y": 0, "edge": "reed", "rev": 2},
        {"id": "B", "x": 1, "y": 0, "edge": "reed", "rev": 1},
        {"id": "C", "x": 0, "y": 1, "edge": "limestone", "rev": 1},
    ],
    "width": 2,
    "height": 2,
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_tile_geometry_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "geometry.2.id") == "C"
    assert value_at(data, "geometry_rejects") == []
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_exclusive_canvas_edge_rejects_the_overflowing_tile(inputs):
    change = {"width": 1}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "geometry_rejects.0.id") == "B"
    assert value_at(data, "geometry_rejects.0.reason") == "out-of-canvas"
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_no_tile_in_empty_geometry(inputs):
    change = {"tiles": []}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "geometry") == []
    assert value_at(data, "geometry_rejects") == []
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_duplicate_cells_never_pick_last_item(inputs):
    change = {
        "tiles": [
            {"id": "A", "x": 0, "y": 0, "edge": "reed", "rev": 1},
            {"id": "B", "x": 0, "y": 0, "edge": "reed", "rev": 2},
        ]
    }
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "geometry") == []
    assert value_at(data, "geometry_rejects.1.reason") == "occupied-cell"
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_tiles_is_a_contract_failure(inputs):
    inputs.pop("tiles")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "tile_geometry"
    assert invalid.value.fields == [{"field": "tiles", "kind": "missing"}]
    assert "tiles" in schema()["required"]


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
