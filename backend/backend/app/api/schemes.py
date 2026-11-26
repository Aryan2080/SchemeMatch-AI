from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.scheme import Scheme, SchemeVersion, SchemeLevel, SchemeCategory
from app.models.rule import EligibilityRule
from app.schemas.scheme import SchemeOut, SchemeFilterParams
from app.schemas.rule import EligibilityRuleOut
from app.services.scheme_service import SchemeService

router = APIRouter()

@router.get("/", response_model=List[SchemeOut])
def list_schemes(
    skip: int = 0,
    limit: int = 100,
    level: Optional[SchemeLevel] = Query(None, description="Filter by Central or State level"),
    state: Optional[str] = Query(None, description="2-letter state code (e.g. PB, MH)"),
    category: Optional[SchemeCategory] = Query(None, description="Filter by scheme category"),
    search: Optional[str] = Query(None, description="Search by keyword, ministry or beneficiary"),
    db: Session = Depends(get_db)
):
    filters = SchemeFilterParams(
        scheme_level=level,
        state_code=state,
        scheme_category=category,
        search=search,
    )
    return SchemeService.get_schemes(db, skip=skip, limit=limit, filters=filters)

@router.get("/{scheme_id}", response_model=SchemeOut)
def get_scheme_by_id(scheme_id: int, db: Session = Depends(get_db)):
    scheme = SchemeService.get_scheme_by_id(db, scheme_id)
    if not scheme:
        raise HTTPException(status_code=404, detail="Scheme not found")
    return scheme

@router.get("/{scheme_id}/rules", response_model=List[EligibilityRuleOut])
def get_scheme_rules(scheme_id: int, db: Session = Depends(get_db)):
    scheme = SchemeService.get_scheme_by_id(db, scheme_id)
    if not scheme:
        raise HTTPException(status_code=404, detail="Scheme not found")

    active_version = SchemeService.get_active_scheme_version(db, scheme_id)
    if not active_version:
        return []

    rules = db.query(EligibilityRule).filter(
        EligibilityRule.scheme_version_id == active_version.id,
        EligibilityRule.is_active == True
    ).all()
    return rules
