from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, JsonValue

from .comparison import compare
from .documents import DocumentError, read_scenario
from .receipt import verify
from .tile_library import service as tile_library
from .tile_library.contracts import LibraryError
from .workflow import STAGES, WorkflowError, probe, run

app = FastAPI(title="壁画数字片库发布台", version="1.0.0")

library = tile_library.create()


class Amendment(BaseModel):
    original: dict[str, JsonValue]
    amendment: dict[str, JsonValue]


@app.exception_handler(WorkflowError)
async def report_error(_, error):
    return JSONResponse(
        status_code=404 if error.code == "UNKNOWN_STAGE" else 422,
        content={"detail": error.payload},
    )


@app.exception_handler(LibraryError)
async def report_library_error(_, error):
    return JSONResponse(
        status_code=410 if error.code == "CURSOR_EXPIRED" else 422,
        content={"detail": error.payload},
    )


@app.get("/healthz")
def health():
    return {"status": "ready", "version": app.version}


@app.get("/api/scenarios/{name}")
def scenario(name: Literal["regular", "exception"]):
    return {"case": name, "values": read_scenario(name)}


@app.exception_handler(DocumentError)
async def unavailable_sample(_, error):
    return JSONResponse({"detail": str(error)}, status_code=503)


@app.get("/api/demo/{name}")
def demo(name: Literal["regular", "exception"]):
    return run(read_scenario(name), summary=True)


app.post("/api/run")(run)


@app.post("/api/compare")
def compare_documents(document: Amendment):
    return compare(document.original, document.amendment)


@app.post("/api/verify")
def check_receipt(document: dict[str, dict[str, JsonValue]]):
    try:
        return verify(document.get("receipt", {}), document.get("source"))
    except (KeyError, ValueError, TypeError) as error:
        raise HTTPException(422, "决策单格式错误") from error


@app.get("/api/library")
def library_status():
    return library.status()


@app.post("/api/library/publish")
def publish_library(document: dict[str, JsonValue]):
    receipt = run(document, summary=True)
    result = receipt["result"]
    released = receipt["completed"] and result["decision"] == "switch-gallery"
    updated = released and library.publish(
        result["handoff"]["tile_manifest"],
        width=document["width"],
        height=document["height"],
    )
    status = library.status()
    return {
        "decision": result["decision"],
        "reason": result["reason"],
        "active_edition": result["handoff"]["active_edition"],
        "released": released,
        "index_updated": updated,
        "generation": status["generation"],
        "library_tiles": status["tiles"],
        "receipt_sha256": receipt["receipt_sha256"],
    }


@app.post("/api/library/query")
def query_library(document: dict[str, JsonValue]):
    return library.query(document)


def read_stage(name):
    def inspect(document: dict[str, dict[str, JsonValue] | None]):
        return probe(name, document.get("values"))

    return inspect


for stage, service in STAGES.items():
    app.add_api_route(
        f"/api/{stage}/schema", service.schema, methods=["GET"], tags=[stage]
    )
    app.add_api_route(
        f"/api/{stage}/inspect", read_stage(stage), methods=["POST"], tags=[stage]
    )

from pathlib import Path
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

web = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=web), name="static")


@app.get("/", include_in_schema=False)
def workbench():
    return FileResponse(web / "index.html")
