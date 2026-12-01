from .contracts import RestorationEdits
from collections import defaultdict


def calculate(request: RestorationEdits) -> dict:
    edits = request.edits
    edition = request.edition
    by_id = defaultdict(list)
    for edit in edits:
        if edit["rev"] <= edition:
            by_id[edit["id"]].append(edit)
    tiles, sealed, conflicts = [], [], []
    for tile_id, history in sorted(by_id.items()):
        version = max(x["rev"] for x in history)
        variants = {
            (x["x"], x["y"], x["edge"], x["deleted"])
            for x in history
            if x["rev"] == version
        }
        if len(variants) != 1:
            conflicts.append(tile_id)
            continue
        x, y, edge, hidden = variants.pop()
        if hidden:
            sealed.append(tile_id)
        else:
            tiles.append({"id": tile_id, "x": x, "y": y, "edge": edge, "rev": version})
    return {"tiles": tiles, "sealed_tiles": sealed, "tile_conflicts": conflicts}


def make_restoration_edits_receipt(request: RestorationEdits, output: dict) -> dict:
    if not (set(output["sealed_tiles"]).isdisjoint(output["tile_conflicts"])):
        raise ValueError("restoration_edits 结果无法与业务输入对账")
    return {
        "active": len(output["tiles"]),
        "masked": len(output["sealed_tiles"]),
        "restore_edition": request.edition,
        "later_revisions_pending": sorted(
            {e["rev"] for e in request.edits if e["rev"] > request.edition}
        ),
        "retained_revision_by_tile": {a["id"]: a["rev"] for a in output["tiles"]},
        "content_masked_ids": output["sealed_tiles"],
        "ambiguous_restoration_ids": output["tile_conflicts"],
        "published_outline_classes": sorted({a["edge"] for a in output["tiles"]}),
    }
