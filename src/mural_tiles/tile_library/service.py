import threading

from ..receipt import digest
from .algorithm import select_page
from .contracts import (
    LibraryError,
    decode_cursor,
    decode_select,
    encode_cursor,
)


class TileLibrary:
    """已发布片库的当前象限索引。

    发布新内容会替换索引并推进版次；旧版次签发的翻页入口随即失效，
    避免策展核对继续读到已遮盖撤下的图块。片库内容未变时版次不动，
    相同输入重试取下一批的结果保持一致。
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._generation = 0
        self._extent = None
        self._tiles = []
        self._fingerprint = None

    @property
    def generation(self):
        return self._generation

    def reset(self):
        with self._lock:
            self._generation = 0
            self._extent = None
            self._tiles = []
            self._fingerprint = None

    def status(self):
        with self._lock:
            return {
                "generation": self._generation,
                "extent": list(self._extent) if self._extent else None,
                "tiles": len(self._tiles),
                "has_release": self._fingerprint is not None,
            }

    def publish(self, manifest, *, width, height):
        """写入新发布的图块清单；内容有变化才推进索引版次。"""
        ordered = sorted((dict(tile) for tile in manifest), key=lambda t: t["address"])
        fingerprint = digest({"extent": [width, height], "tiles": ordered})
        with self._lock:
            if fingerprint == self._fingerprint:
                return False
            self._fingerprint = fingerprint
            self._tiles = ordered
            self._extent = [width, height]
            self._generation += 1
            return True

    def query(self, values):
        request = decode_select(values)
        frame = request.frame.model_dump()
        after = None
        with self._lock:
            generation = self._generation
            if request.cursor is not None:
                cursor = decode_cursor(request.cursor)
                if cursor.generation != generation:
                    raise LibraryError(
                        "CURSOR_EXPIRED", "片库索引已更新，旧翻页入口已失效"
                    )
                if cursor.frame.model_dump() != frame or cursor.batch != request.batch:
                    raise LibraryError(
                        "CURSOR_MISMATCH", "检索输入与翻页入口不一致，请重新框选"
                    )
                after = cursor.last
            page, total, done, last = select_page(
                self._tiles, frame, request.batch, after
            )
        return {
            "generation": generation,
            "frame": frame,
            "batch": request.batch,
            "tiles": [dict(tile) for tile in page],
            "returned": len(page),
            "total": total,
            "done": done,
            "cursor": (
                None if done else encode_cursor(generation, frame, request.batch, last)
            ),
        }


def create():
    return TileLibrary()
