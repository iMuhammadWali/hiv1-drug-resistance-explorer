# The HTTP API, matching the frontend's src/api/analyze.ts:
#
#     POST /analyze   body {"fasta": "<raw FASTA text>"}
#                     200  AnalysisResponse (frontend/src/domain/types.ts)
#                     4xx  {"detail": "<message the user can read>"}
#     GET  /model-eval
#                     data/model_eval.json: our own model against the lab and
#                     HIVDB on held-out isolates (scripts/train_model.py)
#     GET  /health    {"status": "ok"}
#
# Run from backend/:  uvicorn app.main:app --reload --port 8000
#
# Nothing is written to disk. Unexpected errors are logged here with their
# traceback and reach the user only as a fixed sentence.

from __future__ import annotations

import json
import logging
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.pipeline.analyze import AnalysisError, analyze

MAX_BODY_BYTES = 1_000_000
MODEL_EVAL = Path(__file__).resolve().parent.parent / "data" / "model_eval.json"
ALLOWED_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]

TOO_LARGE = "File too large."
BAD_REQUEST = 'Send JSON like {"fasta": "<FASTA text>"}.'
UNEXPECTED = "Something went wrong analysing this sequence."

log = logging.getLogger("hiv1.api")

app = FastAPI(title="HIV-1 Drug Resistance Explorer")
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


def _error(status: int, detail: str) -> JSONResponse:
    return JSONResponse({"detail": detail}, status_code=status)


# The body, or None once it passes MAX_BODY_BYTES (read no further than that).
async def _read_body(request: Request) -> bytes | None:
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > MAX_BODY_BYTES:
        return None
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_BODY_BYTES:
            return None
    return bytes(body)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/model-eval")
def model_eval() -> JSONResponse:
    return JSONResponse(json.loads(MODEL_EVAL.read_text(encoding="utf-8")))


@app.post("/analyze")
async def analyze_endpoint(request: Request) -> JSONResponse:
    body = await _read_body(request)
    if body is None:
        return _error(413, TOO_LARGE)
    try:
        fasta = json.loads(body)["fasta"]
    except (ValueError, KeyError, TypeError):
        return _error(422, BAD_REQUEST)
    if not isinstance(fasta, str):
        return _error(422, BAD_REQUEST)

    try:
        result = await run_in_threadpool(analyze, fasta)
    except AnalysisError as err:
        return _error(422, err.message)
    except Exception:
        log.exception("analysis failed")
        return _error(500, UNEXPECTED)
    return JSONResponse(result)
