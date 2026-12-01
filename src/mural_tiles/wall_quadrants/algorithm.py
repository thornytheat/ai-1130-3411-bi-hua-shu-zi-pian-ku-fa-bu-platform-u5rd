from .contracts import WallQuadrants


def calculate(request: WallQuadrants) -> dict:
    geometry = request.geometry
    width = request.width
    height = request.height
    side = 1 << (max(width, height) - 1).bit_length()
    levels = side.bit_length() - 1
    output = []
    for tile in geometry:
        path = "".join(
            str(((tile["y"] >> shift) & 1) * 2 + ((tile["x"] >> shift) & 1))
            for shift in range(levels - 1, -1, -1)
        )
        output.append(
            tile | {"address": "root/" + path if path else "root", "zoom": levels}
        )
    return {
        "indexed_tiles": sorted(output, key=lambda t: t["address"]),
        "zoom_levels": levels,
    }


def make_wall_quadrants_receipt(request: WallQuadrants, output: dict) -> dict:
    if not (len(output["indexed_tiles"]) == len(request.geometry)):
        raise ValueError("wall_quadrants 结果无法与业务输入对账")
    return {
        "zoom_levels": output["zoom_levels"],
        "registered_zoom_extent": [request.width, request.height],
        "first_address": next((r["address"] for r in output["indexed_tiles"]), None),
        "address_of_restored_block": {
            r["id"]: r["address"] for r in output["indexed_tiles"]
        },
        "cardinal_zoom_states": 2 ** output["zoom_levels"],
        "currently_indexed_revisions": sorted(
            {r["rev"] for r in output["indexed_tiles"]}
        ),
        "spatial_code_glyphs": sorted(
            {i for r in output["indexed_tiles"] for i in r["address"] if i.isdigit()}
        ),
    }
