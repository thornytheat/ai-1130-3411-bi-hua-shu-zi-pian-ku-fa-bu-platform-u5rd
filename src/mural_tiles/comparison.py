from .workflow import run


def compare(original: dict, amendment: dict) -> dict:
    baseline, revised = run(original), run(amendment)
    entries = []
    for prior, update in zip(baseline["stages"], revised["stages"], strict=True):
        if prior["output_sha256"] != update["output_sha256"]:
            entries.append(
                {
                    "stage": prior["stage"],
                    "before": prior["data"],
                    "after": update["data"],
                }
            )
    before, after = baseline["result"], revised["result"]
    return dict(
        before=before,
        after=after,
        changes=entries,
        first_changed_stage=entries[0]["stage"] if entries else None,
        decisions_differ=before["decision"] != after["decision"],
        action=business_action(before, after),
    )


def business_action(before, after):
    new = after["handoff"]
    work = [
        {"left": seam["left"], "right": seam["right"], "failure": seam["status"]}
        for seam in new["seams"]
        if seam["status"] != "joined"
    ]
    previous_tiles = {tile["id"]: tile for tile in before["handoff"]["tile_manifest"]}
    visually_changed = [
        tile["id"]
        for tile in new["tile_manifest"]
        if previous_tiles.get(tile["id"]) != tile
    ]
    return {
        "live_gallery": new["active_edition"],
        "retry_seams": work,
        "resolve_tile_edits": new["tile_conflicts"],
        "rebuild_previews": visually_changed,
        "publishing_blocked": bool(after["holds"]),
    }
