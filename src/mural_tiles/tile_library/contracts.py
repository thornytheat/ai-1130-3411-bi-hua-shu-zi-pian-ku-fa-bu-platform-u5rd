import base64
import json
from collections.abc import Mapping

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictInt,
    StrictStr,
    ValidationError,
)

DOMAIN = "tile_library"
MAX_BATCH = 100


class Frame(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    x: StrictInt = Field(ge=0)
    y: StrictInt = Field(ge=0)
    width: StrictInt = Field(ge=1)
    height: StrictInt = Field(ge=1)


class FrameSelect(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    frame: Frame
    batch: StrictInt = Field(ge=1, le=MAX_BATCH)
    cursor: StrictStr | None = None


class CursorPayload(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    generation: StrictInt = Field(ge=0)
    frame: Frame
    batch: StrictInt = Field(ge=1, le=MAX_BATCH)
    last: StrictStr


class LibraryError(ValueError):
    def __init__(self, code: str, detail: str, fields: list | None = None):
        super().__init__(detail)
        self.code = code
        self.payload = dict(
            code=code, domain=DOMAIN, detail=detail, fields=fields or []
        )


def decode_select(values: Mapping) -> FrameSelect:
    try:
        return FrameSelect.model_validate(values)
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
        raise LibraryError("INVALID_QUERY", "框选检索请求无效", issues) from error


def encode_cursor(generation: int, frame: dict, batch: int, last: str) -> str:
    payload = dict(generation=generation, frame=frame, batch=batch, last=last)
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")


def decode_cursor(token: str) -> CursorPayload:
    try:
        padded = token + "=" * (-len(token) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")))
        return CursorPayload.model_validate(payload)
    except ValueError as error:
        raise LibraryError("CURSOR_INVALID", "翻页入口无法识别或已损坏") from error
