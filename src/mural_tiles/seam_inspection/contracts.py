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


POLICY = "检查策展交接中每条接缝的两个图块是否同时存在、相邻并且边线编码一致。"
STAGE = "seam_inspection"


class IndexedTilesValueItem(TypedDict):
    address: StrictStr
    edge: StrictStr
    id: StrictStr
    rev: StrictInt
    x: StrictInt
    y: StrictInt
    zoom: StrictInt


class RequiredValueItem(TypedDict):
    left: StrictStr
    right: StrictStr


class SeamInspection(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    indexed_tiles: list[IndexedTilesValueItem]
    required: list[RequiredValueItem]

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (
            len({(r["left"], r["right"]) for r in self.required}) == len(self.required)
        ):
            raise ValueError("关键接缝不可重复登记")
        if not (all(r["left"] != r["right"] for r in self.required)):
            raise ValueError("图块不能和自身对接")
        if not (
            len({row["id"] for row in self.indexed_tiles}) == len(self.indexed_tiles)
        ):
            raise ValueError("接缝证据只能使用唯一版本图块")
        if not (all(s["left"].strip() and s["right"].strip() for s in self.required)):
            raise ValueError("策展接缝两侧均须标记图块")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> SeamInspection:
    try:
        return SeamInspection.model_validate(values)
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
    model = SeamInspection.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
