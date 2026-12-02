"""
Calculadora Científica — API FastAPI + interfaz web estática.

Ejecutar en local:
    uvicorn app.main:app --reload
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import List, Literal, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .evaluator import (
    CONSTANTS,
    FUNCTION_DOCS,
    CalculationError,
    evaluate,
    format_result,
)

APP_VERSION = "1.0.0"
STATIC_DIR = Path(__file__).parent / "static"

app = FastAPI(
    title="Calculadora Científica API",
    description="API para evaluar expresiones matemáticas científicas de forma segura.",
    version=APP_VERSION,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


# --------------------------------------------------------------------------- #
# Modelos
# --------------------------------------------------------------------------- #
class CalculateRequest(BaseModel):
    expression: str = Field(..., examples=["sin(30) + sqrt(16) * 2^3"], max_length=500)
    angle_mode: Literal["deg", "rad"] = "deg"
    ans: Optional[float] = Field(None, description="Valor de la respuesta anterior (variable `ans`)")


class CalculateResponse(BaseModel):
    expression: str
    result: float
    formatted: str
    angle_mode: str
    timestamp: str


class BatchRequest(BaseModel):
    expressions: List[str] = Field(..., min_length=1, max_length=50)
    angle_mode: Literal["deg", "rad"] = "deg"


class BatchItem(BaseModel):
    expression: str
    result: Optional[float] = None
    formatted: Optional[str] = None
    error: Optional[str] = None


# --------------------------------------------------------------------------- #
# Endpoints API
# --------------------------------------------------------------------------- #
@app.get("/api/health", tags=["Sistema"])
def health():
    return {"status": "ok", "version": APP_VERSION}


@app.post("/api/calculate", response_model=CalculateResponse, tags=["Cálculo"])
def calculate(req: CalculateRequest):
    try:
        value = evaluate(req.expression, req.angle_mode, req.ans)
    except CalculationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return CalculateResponse(
        expression=req.expression,
        result=value,
        formatted=format_result(value),
        angle_mode=req.angle_mode,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


@app.post("/api/calculate/batch", response_model=List[BatchItem], tags=["Cálculo"])
def calculate_batch(req: BatchRequest):
    results: List[BatchItem] = []
    for expr in req.expressions:
        try:
            value = evaluate(expr, req.angle_mode)
            results.append(BatchItem(expression=expr, result=value, formatted=format_result(value)))
        except CalculationError as exc:
            results.append(BatchItem(expression=expr, error=str(exc)))
    return results


@app.get("/api/functions", tags=["Referencia"])
def list_functions():
    return {
        "functions": [{"name": k, "description": v} for k, v in FUNCTION_DOCS.items()],
        "constants": [{"name": k, "value": v} for k, v in CONSTANTS.items() if k != "π"],
        "operators": ["+", "-", "*", "/", "%", "^", "!", "( )"],
        "variables": ["ans"],
    }


# --------------------------------------------------------------------------- #
# Interfaz web
# --------------------------------------------------------------------------- #
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC_DIR / "index.html")
