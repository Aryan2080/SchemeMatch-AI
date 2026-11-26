from typing import List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User
from app.models.profile import Establishment
from app.schemas.member1 import (
    Member1ProfileIngestRequest,
    Member1ContractMetadata,
)
from app.schemas.profile import EnterpriseProfileVersionOut
from app.services.member1_adapter import Member1IntegrationAdapter
from app.seed.synthetic_profiles import SYNTHETIC_PROFILES
from app.api.deps import get_current_active_user

router = APIRouter()

@router.get("/member1/schema", response_model=Member1ContractMetadata)
def get_member1_schema_contract():
    """
    Returns official Member 1 Data Science Integration Contract:
    - Feature definitions (Numerical CORE6, Categoricals)
    - Unsupervised Cluster Metadata payload specs
    - Explicit Semantic Disclaimers & Non-Interference Guarantees
    """
    return Member1IntegrationAdapter.get_contract_metadata()

@router.post("/member1/ingest")
def ingest_member1_profile(
    request: Member1ProfileIngestRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Consumes approved Member 1 feature outputs and cluster assignment.
    Creates a new immutable profile version for the establishment without touching
    canonical ASUSE datasets or experimental artifacts.
    """
    try:
        new_version, metadata = Member1IntegrationAdapter.ingest_member1_profile(
            db=db,
            request=request,
            user_id=current_user.id
        )
        return {
            "version": EnterpriseProfileVersionOut.model_validate(new_version),
            "report": metadata
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/member1/synthetic-samples")
def get_synthetic_samples():
    """
    Returns representative synthetic enterprise profiles matching Member 1 schemas
    for end-to-end testing and stakeholder demonstrations.
    """
    return {
        "count": len(SYNTHETIC_PROFILES),
        "profiles": SYNTHETIC_PROFILES
    }
