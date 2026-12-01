from .contracts import TileGeometry
from collections import Counter


def calculate(request: TileGeometry) -> dict:
    tiles = request.tiles
    width = request.width
    height = request.height
    occupancy = Counter((tile["x"], tile["y"]) for tile in tiles)
    good, bad = [], []
    for t in tiles:
        point = (t["x"], t["y"])
        if not (0 <= t["x"] < width and 0 <= t["y"] < height):
            bad.append({"id": t["id"], "reason": "out-of-canvas"})
        elif occupancy[point] > 1:
            bad.append({"id": t["id"], "reason": "occupied-cell"})
        else:
            good.append(t)
    return {"geometry": good, "geometry_rejects": bad}


def make_tile_geometry_receipt(request: TileGeometry, output: dict) -> dict:
    if not (
        len(output["geometry"]) + len(output["geometry_rejects"]) == len(request.tiles)
    ):
        raise ValueError("tile_geometry 结果无法与业务输入对账")
    return {
        "cells": len(output["geometry"]),
        "canvas_dimensions": [request.width, request.height],
        "crowded_cells": [
            r["id"]
            for r in output["geometry_rejects"]
            if r["reason"] == "occupied-cell"
        ],
        "overflow_tile_ids": [
            r["id"]
            for r in output["geometry_rejects"]
            if r["reason"] == "out-of-canvas"
        ],
        "acceptable_centers": [[r["x"], r["y"]] for r in output["geometry"]],
        "empty_canvas_cells": request.width * request.height - len(output["geometry"]),
        "usable_cells_by_row": {
            str(y): sum(r["y"] == y for r in output["geometry"])
            for y in sorted({r["y"] for r in output["geometry"]})
        },
    }
