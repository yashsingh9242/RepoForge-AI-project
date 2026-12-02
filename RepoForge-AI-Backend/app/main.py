import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app import config
from app.api.analysis import router as analysis_router
from app.api.baseline import router as baseline_router
from app.api.harbor_validation import router as harbor_validation_router
from app.api.jobs import router as jobs_router
from app.api.packaging import router as packaging_router
from app.api.quality import router as quality_router
from app.api.reports import router as reports_router
from app.api.repositories import router as repository_router
from app.api.solutions import router as solutions_router
from app.api.tasks import router as tasks_router
from app.api.tests import router as tests_router
from app.api.validation import compat_router as validations_feed_router
from app.api.validation import router as validation_router
from app.visual import llm
from app.api.visual import get_service
from app.api.visual import router as visual_router

logger = logging.getLogger("repoforge")

config.MEDIA_DIR.mkdir(parents=True, exist_ok=True)


@asynccontextmanager
async def lifespan(_: FastAPI):
    service = get_service()
    if config.SEED_DEMO:
        try:
            service.seed_demo()
        except Exception:  # never block start-up on demo data
            logger.exception("Demo seed failed")
    yield


app = FastAPI(
    title="RepoForge AI",
    description="Visual Task Factory API and RepoForge Harbor task pipeline",
    version="1.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)

app.mount("/media", StaticFiles(directory=str(config.MEDIA_DIR)), name="media")


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_: Request, exc: RequestValidationError):
    # The UI renders `detail` as text, so always return a readable string.
    first = exc.errors()[0] if exc.errors() else {}
    field = ".".join(str(p) for p in first.get("loc", []) if p != "body")
    message = f"{field}: {first.get('msg', 'invalid input')}" if field else first.get("msg", "Invalid request.")
    return JSONResponse(status_code=422, content={"detail": message})


@app.exception_handler(Exception)
async def unhandled_exception_handler(_: Request, exc: Exception):
    logger.exception("Unhandled server error: %s", exc)
    return JSONResponse(status_code=500, content={"detail": "Internal server error."})


# Frontend-facing API (Visual Task Factory)
app.include_router(visual_router)

# Legacy pages: repositories + validation feed
app.include_router(repository_router)
app.include_router(validations_feed_router)

# RepoForge Harbor-task pipeline
app.include_router(analysis_router)
app.include_router(baseline_router)
app.include_router(quality_router)
app.include_router(tasks_router)
app.include_router(solutions_router)
app.include_router(tests_router)
app.include_router(packaging_router)
app.include_router(validation_router)
app.include_router(harbor_validation_router)
app.include_router(reports_router)
app.include_router(jobs_router)


@app.get("/")
def home():
    return {"message": "Welcome to RepoForge AI", "docs": "/docs"}


@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "message": "RepoForge AI Backend is running",
        "version": app.version,
        "imageProvider": config.IMAGE_PROVIDER,
        "openaiConfigured": bool(config.OPENAI_API_KEY),
        "models": llm.status(),
    }
