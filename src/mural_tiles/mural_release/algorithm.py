from .contracts import MuralRelease


def calculate(request: MuralRelease) -> dict:
    indexed_tiles = request.indexed_tiles
    seams = request.seams
    geometry_rejects = request.geometry_rejects
    tile_conflicts = request.tile_conflicts
    edition = request.edition
    previous = request.previous
    holds = []
    if not indexed_tiles:
        holds.append("empty-mosaic")
    if tile_conflicts or geometry_rejects:
        holds.append("tile-review")
    if any(row["status"] != "joined" for row in seams):
        holds.append("seam-review")
    release = not holds
    return {
        "decision": "switch-gallery" if release else "retain-gallery",
        "reason": "seams-verified" if release else holds[0],
        "holds": holds,
        "handoff": {
            "active_edition": f"gallery-{edition}" if release else previous,
            "tile_manifest": indexed_tiles if release else [],
            "seams": seams,
            "tile_conflicts": tile_conflicts,
        },
    }


def make_mural_release_receipt(request: MuralRelease, output: dict) -> dict:
    if not ((output["decision"] == "switch-gallery") == (not output["holds"])):
        raise ValueError("mural_release 结果无法与业务输入对账")
    return {
        "pending": output["holds"],
        "prior_gallery": request.previous,
        "blocks_for_display": len(output["handoff"]["tile_manifest"]),
        "needs_digital_editor": "tile-review" in output["holds"],
        "needs_seam_editor": "seam-review" in output["holds"],
        "desired_edition": request.edition,
        "actual_display_manifest": output["handoff"]["active_edition"],
    }
