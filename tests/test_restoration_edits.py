from copy import deepcopy

import pytest

from mural_tiles.restoration_edits.contracts import StageInputError
from mural_tiles.restoration_edits.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {
    "edits": [
        {"id": "A", "rev": 2, "x": 0, "y": 0, "edge": "reed", "deleted": False},
        {"id": "B", "rev": 1, "x": 1, "y": 0, "edge": "reed", "deleted": False},
        {"id": "B", "rev": 5, "x": 1, "y": 0, "edge": "", "deleted": True},
        {"id": "C", "rev": 1, "x": 0, "y": 1, "edge": "limestone", "deleted": False},
    ],
    "edition": 4,
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_restoration_edits_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "tiles.1.id") == "B"
    assert value_at(data, "sealed_tiles") == []
    assert value_at(data, "tile_conflicts") == []
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_later_mask_does_not_change_the_snapshot(inputs):
    change = {"edition": 5}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "sealed_tiles") == ["B"]
    assert value_at(data, "tiles.1.id") == "C"
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_covers_same_revision_inconsistency(inputs):
    change = {
        "edits": [
            {"id": "A", "rev": 1, "x": 0, "y": 0, "edge": "reed", "deleted": False},
            {
                "id": "A",
                "rev": 1,
                "x": 0,
                "y": 0,
                "edge": "limestone",
                "deleted": False,
            },
        ]
    }
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "tile_conflicts") == ["A"]
    assert value_at(data, "tiles") == []
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_edition_without_edits_keeps_empty(inputs):
    change = {"edits": []}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "tiles") == []
    assert value_at(data, "sealed_tiles") == []
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_edits_is_a_contract_failure(inputs):
    inputs.pop("edits")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "restoration_edits"
    assert invalid.value.fields == [{"field": "edits", "kind": "missing"}]
    assert "edits" in schema()["required"]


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
