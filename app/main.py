"""FastAPI application entry point for TraceLab."""

from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api import ai, analysis, experiments, lab, memory, reports, study
from app.config import get_settings
from app.database.connection import check_db_health, get_db, init_db
from app.services.gemini_service import GeminiConfigurationError, GeminiServiceError
from app.utils.logging import configure_logging, get_logger

settings = get_settings()
configure_logging(settings.log_level)
logger = get_logger("main")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.ensure_directories()
    init_db()
    logger.info("TraceLab AI backend ready (model=%s, db=%s)", settings.gemini_model, settings.database_url)
    yield


app = FastAPI(
    title="TraceLab AI API",
    description="TraceLab AI — Every Experiment. Every Subject. Every Language. Laboratory Research & Universal Study Platform.",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(GeminiConfigurationError)
async def gemini_config_exception_handler(_request: Request, exc: GeminiConfigurationError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.code, "detail": exc.message},
    )


@app.exception_handler(GeminiServiceError)
async def gemini_service_exception_handler(_request: Request, exc: GeminiServiceError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.code, "detail": exc.message},
    )


@app.get("/health", tags=["Health"])
@app.get("/api/health", tags=["Health"])
def health_check(db: Session = Depends(get_db)):
    """Return backend, database, and Gemini configuration status (never exposes secrets)."""
    runtime_settings = get_settings()
    db_ok = check_db_health(db)
    return {
        "status": "ok" if db_ok else "degraded",
        "service": "TraceLab",
        "brand": "TraceLab AI",
        "tagline": "Every Experiment. Every Subject. Every Language.",
        "database": "connected" if db_ok else "error",
        "gemini_configured": runtime_settings.is_gemini_configured,
        "gemini_model": runtime_settings.gemini_model,
    }


app.include_router(experiments.router)
app.include_router(lab.router)
app.include_router(study.router)
app.include_router(ai.router)
app.include_router(memory.router)
app.include_router(analysis.router)
app.include_router(reports.router)
