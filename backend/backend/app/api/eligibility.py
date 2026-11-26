from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User, UserRole
from app.models.evaluation import EligibilityEvaluation, ConditionResult
from app.models.profile import Establishment
from app.schemas.evaluation import (
    EvaluateSingleSchemeRequest,
    EvaluateAllSchemesRequest,
    EligibilityEvaluationOut,
    ConditionResultOut,
    SchemeRecommendationCard,
)
from app.api.deps import get_current_active_user
from app.services.eligibility_service import EligibilityEvaluationService

router = APIRouter()

@router.post("/evaluate", response_model=EligibilityEvaluationOut)
def evaluate_single_scheme(
    req: EvaluateSingleSchemeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    est = db.query(Establishment).filter(Establishment.id == req.establishment_id).first()
    if not est:
        raise HTTPException(status_code=404, detail="Establishment not found")
    if current_user.role.value != "ADMIN" and est.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to evaluate this establishment")

    evaluation = EligibilityEvaluationService.evaluate_single_scheme(
        db=db,
        establishment_id=req.establishment_id,
        scheme_id=req.scheme_id,
        user_id=current_user.id
    )
    return evaluation

@router.post("/evaluate-all", response_model=List[EligibilityEvaluationOut])
def evaluate_all_schemes(
    req: EvaluateAllSchemesRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    est = db.query(Establishment).filter(Establishment.id == req.establishment_id).first()
    if not est:
        raise HTTPException(status_code=404, detail="Establishment not found")
    if current_user.role.value != "ADMIN" and est.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to evaluate this establishment")

    evaluations = EligibilityEvaluationService.evaluate_all_schemes_for_establishment(
        db=db,
        establishment_id=req.establishment_id,
        user_id=current_user.id
    )
    return evaluations

@router.get("/recommendations/{establishment_id}", response_model=List[SchemeRecommendationCard])
def get_recommendations(
    establishment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    est = db.query(Establishment).filter(Establishment.id == establishment_id).first()
    if not est:
        raise HTTPException(status_code=404, detail="Establishment not found")
    if current_user.role not in (UserRole.ADMIN, UserRole.ANALYST) and est.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to view recommendations for this establishment")

    return EligibilityEvaluationService.get_recommendations(db, establishment_id)

@router.get("/criterion-results/{evaluation_id}", response_model=List[ConditionResultOut])
def get_criterion_results(
    evaluation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    eval_rec = db.query(EligibilityEvaluation).filter(EligibilityEvaluation.id == evaluation_id).first()
    if not eval_rec:
        raise HTTPException(status_code=404, detail="Evaluation record not found")
    est = db.query(Establishment).filter(Establishment.id == eval_rec.establishment_id).first()
    if est and current_user.role not in (UserRole.ADMIN, UserRole.ANALYST) and est.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to view criterion results for this establishment")

    return db.query(ConditionResult).filter(ConditionResult.evaluation_id == evaluation_id).all()

@router.get("/history/{establishment_id}", response_model=List[EligibilityEvaluationOut])
def get_evaluation_history(
    establishment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    est = db.query(Establishment).filter(Establishment.id == establishment_id).first()
    if not est:
        raise HTTPException(status_code=404, detail="Establishment not found")
    if current_user.role not in (UserRole.ADMIN, UserRole.ANALYST) and est.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to view evaluation history for this establishment")

    return db.query(EligibilityEvaluation).filter(
        EligibilityEvaluation.establishment_id == establishment_id
    ).order_by(EligibilityEvaluation.evaluated_at.desc()).all()
