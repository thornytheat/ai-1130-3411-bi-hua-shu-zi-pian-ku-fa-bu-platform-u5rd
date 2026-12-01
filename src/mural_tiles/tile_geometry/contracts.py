from collections.abc import Mapping
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    StrictInt,
    StrictStr,
    ValidationError,
    model_validator,
)


from typing_extensions import TypedDict


POLICY = "验证图块坐标的边框和唯一性，重复坐标一并隔离避免盖图。"
STAGE = "tile_geometry"


class TilesValueItem(TypedDict):
    edge: StrictStr
    id: StrictStr
    rev: StrictInt
    x: StrictInt
    y: StrictInt


class TileGeometry(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    tiles: list[TilesValueItem]
    width: StrictInt
    height: StrictInt

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (self.width > 0 and self.height > 0):
            raise ValueError("图幅宽高必须为正数")
        if not (len({x["id"] for x in self.tiles}) == len(self.tiles)):
            raise ValueError("一个图块不可分配两个几何坐标")
        if not (self.width * self.height <= 16_777_216):
            raise ValueError("图块数量上限为一千六百七十七万")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> TileGeometry:
    try:
        return TileGeometry.model_validate(values)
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
    model = TileGeometry.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
