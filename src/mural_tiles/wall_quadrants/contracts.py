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


POLICY = "将壁画地址编码为象限路径，公开坐标、图块版次和索引中可选的父路径。"
STAGE = "wall_quadrants"


class GeometryValueItem(TypedDict):
    edge: StrictStr
    id: StrictStr
    rev: StrictInt
    x: StrictInt
    y: StrictInt


class WallQuadrants(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    geometry: list[GeometryValueItem]
    width: StrictInt
    height: StrictInt

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (min(self.width, self.height) >= 1):
            raise ValueError("图幅必须保留至少一个像素格")
        if not (
            all(
                0 <= r["x"] < self.width and 0 <= r["y"] < self.height
                for r in self.geometry
            )
        ):
            raise ValueError("创建四分树前须先校验图块地址")
        if not (len({(r["x"], r["y"]) for r in self.geometry}) == len(self.geometry)):
            raise ValueError("片库空间地址必须唯一")
        if not (all(row["rev"] > 0 for row in self.geometry)):
            raise ValueError("空间索引的图块版次必须是正数")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> WallQuadrants:
    try:
        return WallQuadrants.model_validate(values)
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
    model = WallQuadrants.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
