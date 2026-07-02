from pydantic_settings import BaseSettings
from typing import List
import os

class Settings(BaseSettings):
    # Skyvern
    SKYVERN_API_KEY: str = os.getenv("SKYVERN_API_KEY", "")
    SKYVERN_BASE_URL: str = os.getenv("SKYVERN_BASE_URL", "https://api.skyvern.com/api/v1")

    # File Storage
    UPLOAD_DIR_RESUMES: str = "uploads/resumes"
    UPLOAD_DIR_DOCUMENTS: str = "uploads/documents"
    MAX_FILE_SIZE_MB: int = 10

    # ✅ Supabase Storage
    SUPABASE_URL: str = os.getenv("SUPABASE_URL", "")
    SUPABASE_KEY: str = os.getenv("SUPABASE_KEY", "")
    SUPABASE_BUCKET: str = os.getenv("SUPABASE_BUCKET", "resumes")

    # CORS
    ALLOWED_ORIGINS: List[str] = ["*"]

    # App
    SECRET_KEY: str = os.getenv("SECRET_KEY", "change-me")
    DEBUG: bool = True

    class Config:
        env_file = ".env"

settings = Settings()