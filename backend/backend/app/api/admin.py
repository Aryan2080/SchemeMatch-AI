from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User
from app.models.scheme import Scheme, SchemeVersion, SchemeStatus
from app.models.rule import EligibilityRule
from app.models.audit import AuditLog, AuditAction
from app.schemas.scheme import SchemeCreate, SchemeOut
from app.schemas.rule import EligibilityRuleCreate, EligibilityRuleOut, RuleTestRequest, RuleTestResponse
from app.rules.engine import DeterministicRuleEvaluator
from app.rules.types import ConditionOutcome
from app.api.deps import get_current_admin_user
from app.services.scheme_service import SchemeService

router = APIRouter()

@router.post("/schemes", response_model=SchemeOut, status_code=status.HTTP_201_CREATED)
def admin_create_scheme(
    scheme_in: SchemeCreate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_current_admin_user)
):
    existing = db.query(Scheme).filter(Scheme.scheme_code == scheme_in.scheme_code).first()
    if existing:
        raise HTTPException(status_code=400, detail="Scheme code already exists.")

    scheme = SchemeService.create_scheme(db, scheme_in)

    # Audit log
    audit = AuditLog(
        user_id=admin_user.id,
        action=AuditAction.SCHEME_CREATED.value,
        resource_type="SCHEME",
        resource_id=str(scheme.id),
        details={"scheme_code": scheme.scheme_code, "name": scheme.official_scheme_name}
    )
    db.add(audit)
    db.commit()

    return scheme

@router.put("/schemes/{scheme_id}/status")
def admin_toggle_scheme_status(
    scheme_id: int,
    new_status: SchemeStatus,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_current_admin_user)
):
    scheme = SchemeService.get_scheme_by_id(db, scheme_id)
    if not scheme:
        raise HTTPException(status_code=404, detail="Scheme not found")

    old_status = scheme.scheme_status
    scheme.scheme_status = new_status
    db.commit()

    audit = AuditLog(
        user_id=admin_user.id,
        action=AuditAction.SCHEME_UPDATED.value,
        resource_type="SCHEME",
        resource_id=str(scheme.id),
        details={"old_status": old_status.value, "new_status": new_status.value}
    )
    db.add(audit)
    db.commit()

    return {"message": f"Scheme status updated from {old_status.value} to {new_status.value}"}

@router.post("/rules", response_model=EligibilityRuleOut, status_code=status.HTTP_201_CREATED)
def admin_create_rule(
    rule_in: EligibilityRuleCreate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_current_admin_user)
):
    version = db.query(SchemeVersion).filter(SchemeVersion.id == rule_in.scheme_version_id).first()
    if not version:
        raise HTTPException(status_code=404, detail="Scheme version not found")

    new_rule = EligibilityRule(
        scheme_version_id=rule_in.scheme_version_id,
        rule_code=rule_in.rule_code,
        rule_name=rule_in.rule_name,
        rule_category=rule_in.rule_category,
        field_path=rule_in.field_path,
        operator=rule_in.operator,
        target_value=rule_in.target_value,
        is_mandatory=rule_in.is_mandatory,
        official_source_citation=rule_in.official_source_citation,
        rule_description=rule_in.rule_description,
        failure_message=rule_in.failure_message,
        pass_message=rule_in.pass_message,
        unknown_message=rule_in.unknown_message,
        is_active=rule_in.is_active,
    )
    db.add(new_rule)
    db.commit()
    db.refresh(new_rule)

    audit = AuditLog(
        user_id=admin_user.id,
        action=AuditAction.RULE_CREATED.value,
        resource_type="RULE",
        resource_id=str(new_rule.id),
        details={"rule_code": new_rule.rule_code, "scheme_version_id": version.id}
    )
    db.add(audit)
    db.commit()

    return new_rule

@router.post("/rules/test", response_model=RuleTestResponse)
def admin_test_rule(
    req: RuleTestRequest,
    admin_user: User = Depends(get_current_admin_user)
):
    """
    Test a rule definition in memory against a mock profile payload before committing.
    """
    res = DeterministicRuleEvaluator.evaluate_rule(req.rule, req.test_context)
    return RuleTestResponse(
        outcome=res.outcome,
        actual_value=res.actual_value,
        diagnostic_message=res.explanation,
        is_mandatory=res.is_mandatory,
    )

@router.get("/audit-logs")
def admin_get_audit_logs(
    limit: int = 50,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_current_admin_user)
):
    logs = db.query(AuditLog).order_by(AuditLog.timestamp.desc()).limit(limit).all()
    return logs
