"""FastAPI application entry point."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from src.config import settings
from src.routers import spirometry_router
from src.routers.upload import router as upload_router
from src.routers.metrics import router as metrics_router
from src.routers.settings import router as settings_router
from src.database.connection import init_db, close_db

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events."""
    # Startup
    logger.info("Starting AI Spirometry Reporter...")
    await init_db()
    logger.info("Database initialized")
    yield
    # Shutdown
    logger.info("Shutting down...")
    await close_db()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="AI system for spirometry interpretation and automated medical report generation",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Static files directory
STATIC_DIR = Path(__file__).parent / "static"
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(spirometry_router)
app.include_router(upload_router)
app.include_router(metrics_router)
app.include_router(settings_router)


@app.get("/health")
async def health_check() -> dict[str, str]:
    """
    Health check endpoint.

    Returns:
        Status indicating service health
    """
    return {"status": "ok"}


@app.get("/api")
async def api_info() -> dict[str, str]:
    """
    API information endpoint.

    Returns:
        Application name and version
    """
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "guidelines": settings.guidelines_version,
        "reference_equations": settings.gli_version,
    }


@app.get("/")
async def root():
    """
    Serve the main web interface.

    Returns:
        HTML page for the spirometry reporter
    """
    index_path = STATIC_DIR / "index.html"
    if index_path.exists():
        return FileResponse(str(index_path))
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "message": "Web interface available at /static/index.html"
    }
