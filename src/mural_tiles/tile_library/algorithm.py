def in_frame(tile, frame):
    """图块坐标落在框选区域内（半开区间，右下沿不吞并相邻格）。"""
    return (
        frame["x"] <= tile["x"] < frame["x"] + frame["width"]
        and frame["y"] <= tile["y"] < frame["y"] + frame["height"]
    )


def select_page(tiles, frame, batch, after=None):
    """按象限地址序取出一批框内图块。

    tiles 须已按 address 升序排列，after 为上一批末尾的地址。
    返回 (本批图块, 框内总数, 是否翻完, 本批末尾地址)。
    """
    total = 0
    remaining = []
    for tile in tiles:
        if not in_frame(tile, frame):
            continue
        total += 1
        if after is None or tile["address"] > after:
            remaining.append(tile)
    page = remaining[:batch]
    done = len(remaining) <= batch
    last = page[-1]["address"] if page else after
    return page, total, done, last
