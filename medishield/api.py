"""Local, aggregate-only HTTP interface to the protected research engine."""

import os
from pathlib import Path

from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, model_validator
from starlette.exceptions import HTTPException

from .privacy import FIELDS, release_patient_count
from .research import (
    MANDATORY,
    OPERATORS,
    UNITS,
    ResearchError,
    ResearchQuery,
    protected_connection,
    run_query,
)
from .vocabulary import INGREDIENT_CODES


class Filters(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)

    diagnosis: str | None = None
    medication_code: str | None = None
    generic_name: str | None = None
    observation: str | None = None
    operator: str | None = None
    threshold: int | float | None = None
    unit: str | None = None
    minimum_age: int | None = None
    after_first_start: bool = False


class ReleasedCount(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", hide_input_in_errors=True)

    suppressed: bool
    count: int | None

    @model_validator(mode="after")
    def validate_release(self) -> "ReleasedCount":
        if self.suppressed != (self.count is None):
            raise ValueError("Inconsistent release.")
        if self.count is not None and release_patient_count(self.count)["suppressed"]:
            raise ValueError("Invalid release.")
        return self


class Health(BaseModel):
    application: str
    database: str


class Overview(BaseModel):
    patient_range: str | None
    clinical_domains: list[str]


class PipelineStage(BaseModel):
    dataset: str
    ingestion_reconciled: bool
    normalization_reconciled: bool
    retained_record_range: str | None


class Options(BaseModel):
    diagnosis_codes: list[str]
    medication_codes: list[str]
    generic_names: list[str]
    observation_units: dict[str, str]
    operators: tuple[str, ...]


class Policy(BaseModel):
    safeguards: list[str]
    limitations: list[str]


class ErrorResponse(BaseModel):
    error: str


def _error(status: int, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content=ErrorResponse(error=message).model_dump())


def _volume_band(total: int) -> str | None:
    """Publish an order of magnitude only after passing the release floor."""
    if release_patient_count(total)["suppressed"]:
        return None
    lower = 10 ** (len(str(total)) - 1)
    return f"{lower}-{lower * 10 - 1}"


def create_app(database: Path | None = None) -> FastAPI:
    path = database or Path(os.environ.get("MEDISHIELD_DATABASE", "outputs/phase4.duckdb"))
    app = FastAPI(title="MediShield Research API", version="1.0.0",
                  redirect_slashes=False)
    router = APIRouter(prefix="/api/v1", responses={
        422: {"model": ErrorResponse}, 503: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
    })

    @app.middleware("http")
    async def safe_boundary(request: Request, call_next):
        # Catch failures before ASGI's default traceback logging.
        try:
            if request.url.path.startswith("/api/") and request.scope["query_string"]:
                return _error(422, "Invalid request.")
            response = await call_next(request)
        except Exception:
            return _error(500, "Internal service error.")
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, error: RequestValidationError) -> JSONResponse:
        return _error(422, "Invalid request.")

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, error: HTTPException) -> JSONResponse:
        messages = {404: "Route not found.", 405: "Method not allowed."}
        response = _error(error.status_code, messages.get(error.status_code, "Invalid request."))
        if error.status_code == 405 and error.headers:
            response.headers["Allow"] = error.headers["Allow"]
        return response

    @app.exception_handler(ResearchError)
    async def unavailable(request: Request, error: ResearchError) -> JSONResponse:
        return _error(503, "Protected database unavailable.")

    @router.get("/health")
    def health() -> Health:
        """A successful schema check means the configured snapshot can be opened."""
        with protected_connection(path):
            return Health(application="ok", database="available")

    @router.get("/overview")
    def overview() -> Overview:
        """Report dataset scale without an exact denominator for subtraction."""
        with protected_connection(path) as db:
            total = db.execute("SELECT count(*) FROM main.patients").fetchone()[0]
        return Overview(patient_range=_volume_band(total), clinical_domains=list(FIELDS))

    @router.get("/pipeline/summary")
    def pipeline_summary() -> list[PipelineStage]:
        """Expose reconciliation checks and one coarse volume per fixed input."""
        with protected_connection(path) as db:
            rows = db.execute("""
                SELECT i.source_file,
                       i.source_count = i.staged_count + i.rejected_count,
                       i.staged_count = n.staged_count AND
                       n.staged_count = n.retained_count + n.rejected_count,
                       n.retained_count
                FROM main.ingestion_stats i JOIN main.normalization_stats n USING (source_file)
            """).fetchall()
        if len(rows) != len(FIELDS) or {row[0] for row in rows} != {
            f"{table}.csv" for table in FIELDS
        }:
            raise ResearchError("Invalid report.")
        return [
            PipelineStage(dataset=name.removesuffix(".csv"), ingestion_reconciled=staged,
                          normalization_reconciled=normalized,
                          retained_record_range=_volume_band(total))
            for name, staged, normalized, total in sorted(rows)
        ]

    @router.get("/research/featured")
    def featured() -> ReleasedCount:
        """Count qualifying adults at first metformin treatment."""
        return ReleasedCount(**run_query(path, MANDATORY))

    @router.post("/research/query")
    def research_query(filters: Filters) -> ReleasedCount:
        """Combine supplied filters with AND. Use the canonical unit for comparisons."""
        try:
            query = ResearchQuery(**filters.model_dump())
        except ResearchError:
            raise HTTPException(422) from None
        return ReleasedCount(**run_query(path, query))

    @router.get("/research/options")
    def options() -> Options:
        """Reviewed suggestions, independent of patient frequencies."""
        return Options(
            diagnosis_codes=[MANDATORY.diagnosis],
            medication_codes=sorted(
                code for codes in INGREDIENT_CODES.values() for code in codes.split()
            ),
            generic_names=sorted(INGREDIENT_CODES),
            observation_units=UNITS,
            operators=OPERATORS,
        )

    @router.get("/privacy/policy")
    def policy() -> Policy:
        return Policy(
            safeguards=[
                "Only aggregate research results are released.",
                "Distinct patient counts below 10 are suppressed, including zero.",
                "Protected data uses pseudonymous linkage and restricted clinical fields.",
            ],
            limitations=[
                "Pseudonymized data remains sensitive.",
                "Overlapping and repeated queries can reveal small groups by subtraction.",
                "Authentication, authorization, rate limits and query history controls are absent.",
            ],
        )

    app.include_router(router)
    return app

