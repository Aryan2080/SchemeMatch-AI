import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.database import engine, Base, SessionLocal
from app.api import api_router
from app.seed.seeder import seed_database
import app.models # Ensure all models are registered with Base metadata

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("schemematch")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: create tables and seed default data if needed
    logger.info("Initializing SchemeMatch Database & Tables...")
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
    except Exception as e:
        logger.error(f"Error during seeding: {e}")
    finally:
        db.close()
    yield
    # Shutdown
    logger.info("SchemeMatch API shutdown.")

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description=(
        "SchemeMatch — AI-Powered Beneficiary Clustering & Government Scheme Matching Platform. "
        "Member 2 Application Layer: Deterministic Eligibility Engine, Verified Scheme Knowledge Base, "
        "and Member 1 ASUSE ML Contract Integration."
    ),
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url=f"{settings.API_V1_STR}/docs",
    redoc_url=f"{settings.API_V1_STR}/redoc",
    lifespan=lifespan,
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.API_V1_STR)

@app.get("/health", tags=["Health"])
def health_check():
    return {
        "status": "healthy",
        "service": "SchemeMatch Application Backend",
        "version": settings.VERSION,
        "member1_contract_version": settings.MEMBER1_CONTRACT_VERSION,
        "asuse_survey_year": settings.ASUSE_SURVEY_YEAR,
    }
