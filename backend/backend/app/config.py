import os
from pathlib import Path
from pydantic_settings import BaseSettings
from typing import Optional

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "schemematch.db"

class Settings(BaseSettings):
    PROJECT_NAME: str = "SchemeMatch API"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api"
    SECRET_KEY: str = "schemematch-super-secret-jwt-key-2026-secure-production-ready"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days
    
    # SQLite default anchored to backend directory, PostgreSQL configurable
    DATABASE_URL: str = os.getenv("DATABASE_URL", f"sqlite:///{DEFAULT_DB_PATH.as_posix()}")
    
    # Member 1 Integration
    MEMBER1_CONTRACT_VERSION: str = "2.0.0"
    ASUSE_SURVEY_YEAR: str = "2025"
    
    class Config:
        case_sensitive = True

settings = Settings()
