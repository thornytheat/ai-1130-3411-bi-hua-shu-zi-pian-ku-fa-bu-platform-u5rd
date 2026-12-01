from collections.abc import Mapping
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    StrictBool,
    StrictInt,
    StrictStr,
    ValidationError,
    model_validator,
)


from typing_extensions import TypedDict


POLICY = "只处理目标版次内的修复编辑。相同图块同版多种编辑标为争议。"
STAGE = "restoration_edits"


class EditsValueItem(TypedDict):
    deleted: StrictBool
    edge: StrictStr
    id: StrictStr
    rev: StrictInt
    x: StrictInt
    y: StrictInt


class RestorationEdits(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    edits: list[EditsValueItem]
    edition: StrictInt

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (self.edition > 0 and all(x["rev"] > 0 for x in self.edits)):
            raise ValueError("版次应该大于零")
        if not (all(row["id"].strip() for row in self.edits)):
            raise ValueError("壁画编辑必须指明原图块")
        if not (all(row["deleted"] or row["edge"].strip() for row in self.edits)):
            raise ValueError("未遮盖的编辑要提供接缝标识")
        if not (all(len(tile["id"]) <= 80 for tile in self.edits)):
            raise ValueError("壁画图块编号不可超出馆藏系统长度")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> RestorationEdits:
    try:
        return RestorationEdits.model_validate(values)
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
    model = RestorationEdits.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
