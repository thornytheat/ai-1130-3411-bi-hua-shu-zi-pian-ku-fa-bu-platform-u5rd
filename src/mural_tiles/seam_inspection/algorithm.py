from .contracts import SeamInspection


def calculate(request: SeamInspection) -> dict:
    indexed_tiles = request.indexed_tiles
    required = request.required
    by_id = {tile["id"]: tile for tile in indexed_tiles}
    reports = []
    for seam in required:
        left, right = [by_id.get(seam[role]) for role in ("left", "right")]
        if left is None or right is None:
            status = "missing-tile"
        elif abs(left["x"] - right["x"]) + abs(left["y"] - right["y"]) != 1:
            status = "not-adjacent"
        elif not left["edge"] or left["edge"] != right["edge"]:
            status = "edge-mismatch"
        else:
            status = "joined"
        reports.append(seam | {"status": status})
    return {"seams": reports}


def make_seam_inspection_receipt(request: SeamInspection, output: dict) -> dict:
    if not (len(output["seams"]) == len(request.required)):
        raise ValueError("seam_inspection 结果无法与业务输入对账")
    return {
        "joined": sum(r["status"] == "joined" for r in output["seams"]),
        "uncertain_edges": [
            [r["left"], r["right"]] for r in output["seams"] if r["status"] != "joined"
        ],
        "missing_restoration_neighbors": [
            r["right"] for r in output["seams"] if r["status"] == "missing-tile"
        ],
        "disjoint_neighbors": [
            r["left"] for r in output["seams"] if r["status"] == "not-adjacent"
        ],
        "pigment_lapses": [
            r["left"] for r in output["seams"] if r["status"] == "edge-mismatch"
        ],
        "attempted_joins": len(request.required),
        "trusted_index_nodes": len(request.indexed_tiles),
    }
