from collections.abc import Mapping
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    JsonValue,
    StrictInt,
    StrictStr,
    ValidationError,
    model_validator,
)


from typing_extensions import TypedDict


POLICY = "版本满足画布、接缝和修复争议条件时才发布，冻结时注明沿用的图册。"
STAGE = "mural_release"


class IndexedTilesValueItem(TypedDict):
    address: StrictStr
    edge: StrictStr
    id: StrictStr
    rev: StrictInt
    x: StrictInt
    y: StrictInt
    zoom: StrictInt


class SeamsValueItem(TypedDict):
    left: StrictStr
    right: StrictStr
    status: StrictStr


class MuralRelease(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    indexed_tiles: list[IndexedTilesValueItem]
    seams: list[SeamsValueItem]
    geometry_rejects: list[JsonValue]
    tile_conflicts: list[StrictStr]
    edition: StrictInt
    previous: StrictStr

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (self.edition > 0 and bool(self.previous.strip())):
            raise ValueError("须指定当前与已上线图册标记")
        if not (
            all(
                row["status"]
                in ("joined", "missing-tile", "not-adjacent", "edge-mismatch")
                for row in self.seams
            )
        ):
            raise ValueError("遮盖后接缝需登记可解释状态")
        if not (
            len({t["address"] for t in self.indexed_tiles}) == len(self.indexed_tiles)
        ):
            raise ValueError("发布片库地址不能重复")
        if not (not ({r["id"] for r in self.indexed_tiles} & set(self.tile_conflicts))):
            raise ValueError("争议图块不得和拟公开图块重叠")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> MuralRelease:
    try:
        return MuralRelease.model_validate(values)
    except ValidationError as error:
        issues = [
            dict(
                field=".".join(map(str, item["loc"])) or "business_data",
                kind=item["type"],
            )
            for item in error.errors(
                include_input=False, include_context=False, include_url=False
            )
        ]
        for item, issue in zip(error.errors(include_input=False), issues, strict=True):
            if not item["loc"]:
                issue["detail"] = item["msg"]
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = MuralRelease.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
