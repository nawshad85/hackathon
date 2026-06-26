from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.analyzer import analyze_ticket as run_analysis
from app.models import AnalysisResponse, TicketRequest


app = FastAPI(
    title="QueueStorm Investigator",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = exc.errors()
    if _has_empty_complaint_error(errors):
        return JSONResponse(status_code=422, content={"detail": "Complaint cannot be empty."})
    return JSONResponse(status_code=400, content={"detail": "Invalid request body."})


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    if exc.status_code == 404:
        return JSONResponse(status_code=404, content={"detail": "Not found."})
    return JSONResponse(status_code=exc.status_code, content={"detail": "Request could not be processed."})


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=500, content={"detail": "Internal server error."})


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/analyze-ticket", response_model=AnalysisResponse)
def analyze_ticket(ticket: TicketRequest) -> AnalysisResponse:
    return run_analysis(ticket)


def _has_empty_complaint_error(errors: list[dict]) -> bool:
    for error in errors:
        location = [str(part) for part in error.get("loc", [])]
        if "complaint" in location and error.get("type") not in {"missing"}:
            return True
    return False
