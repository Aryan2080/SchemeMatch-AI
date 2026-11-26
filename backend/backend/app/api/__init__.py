from fastapi import APIRouter
from app.api.auth import router as auth_router
from app.api.profiles import router as profiles_router
from app.api.schemes import router as schemes_router
from app.api.eligibility import router as eligibility_router
from app.api.integration import router as integration_router
from app.api.admin import router as admin_router

api_router = APIRouter()
api_router.include_router(auth_router, prefix="/auth", tags=["Authentication"])
api_router.include_router(profiles_router, prefix="/profiles", tags=["Enterprise Profiles"])
api_router.include_router(schemes_router, prefix="/schemes", tags=["Schemes Knowledge Base"])
api_router.include_router(eligibility_router, prefix="/eligibility", tags=["Eligibility Evaluation Engine"])
api_router.include_router(integration_router, prefix="/integration", tags=["Member 1 ML Integration"])
api_router.include_router(admin_router, prefix="/admin", tags=["Administration"])
