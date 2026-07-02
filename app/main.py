from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
import logging
import os

from app.routers import applications, agents, uploads
from app.config import settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    os.makedirs(settings.UPLOAD_DIR_RESUMES, exist_ok=True)
    os.makedirs(settings.UPLOAD_DIR_DOCUMENTS, exist_ok=True)

    # ✅ Test Supabase connection on startup
    if settings.SUPABASE_URL and settings.SUPABASE_KEY:
        try:
            from app.services.supabase_service import supabase_service
            logger.info(f"✅ Supabase connected: {settings.SUPABASE_URL}")
        except Exception as e:
            logger.warning(f"⚠️ Supabase connection failed: {e}")
    else:
        logger.warning("⚠️ Supabase not configured — files will be served locally")

    logger.info("Skyvern Job Agent API started")
    yield
    logger.info("Skyvern Job Agent API shutting down")


app = FastAPI(
    title="Skyvern Job Agent API",
    description="Automate job applications using Skyvern browser agents. Upload resume + job JSON and let AI handle the rest.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ✅ Serve local uploads as fallback (used when Supabase is not configured)
app.mount("/files", StaticFiles(directory="uploads"), name="files")

app.include_router(uploads.router,      prefix="/api/v1/uploads",      tags=["File Uploads"])
app.include_router(applications.router, prefix="/api/v1/applications",  tags=["Job Applications"])
app.include_router(agents.router,       prefix="/api/v1/agents",        tags=["Skyvern Agents"])


@app.get("/", tags=["Health"])
async def root():
    return {
        "service": "Skyvern Job Agent API",
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs",
        "storage": "supabase" if settings.SUPABASE_URL else "local",
    }


@app.get("/health", tags=["Health"])
async def health_check():
    return {
        "status": "healthy",
        "supabase": bool(settings.SUPABASE_URL and settings.SUPABASE_KEY),
        "skyvern": bool(settings.SKYVERN_API_KEY),
    }