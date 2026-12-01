from copy import deepcopy

import pytest

from mural_tiles.seam_inspection.contracts import StageInputError
from mural_tiles.seam_inspection.service import execute, inspect, schema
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
    "required": [{"left": "A", "right": "B"}],
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_seam_inspection_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "seams.0.status") == "joined"
    assert value_at(data, "seams.0.right") == "B"
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_absent_tile_is_not_edge_agreement(inputs):
    change = {"indexed_tiles": []}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "seams.0.status") == "missing-tile"
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_diagonal_tiles_do_not_share_seam(inputs):
    change = {"required": [{"left": "C", "right": "B"}]}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "seams.0.status") == "not-adjacent"
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_different_pigment_seam_is_reviewed(inputs):
    change = {"required": [{"left": "C", "right": "A"}]}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "seams.0.status") == "edge-mismatch"
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_indexed_tiles_is_a_contract_failure(inputs):
    inputs.pop("indexed_tiles")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "seam_inspection"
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
