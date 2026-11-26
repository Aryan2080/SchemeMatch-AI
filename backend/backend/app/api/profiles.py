from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User, UserRole
from app.models.profile import Establishment, Applicant, EnterpriseProfileVersion, Gender, SocialCategory, LocationType, EnterpriseStage
from app.schemas.profile import (
    EstablishmentCreate, EstablishmentOut,
    EnterpriseProfileVersionCreate, EnterpriseProfileVersionOut,
    EnterpriseProfileKYCUpdate,
    VerifierEvidenceUpdate,
    ApplicantOut, ApplicantCreate, ApplicantUpdate,
)
from app.api.deps import get_current_active_user, get_current_verifier_user
from app.services.eligibility_service import EligibilityEvaluationService

router = APIRouter()

VERIFIER_APPLICANT_FIELDS = {"caste_certificate_verified", "verification_records"}
VERIFIER_PROFILE_FIELDS = {
    "sc_st_ownership_evidence_verified",
    "sclcss_mixed_activity_undertaking_verified",
    "pmegp_activity_evidence_verified",
    "turnover_verified",
}

@router.post("/", response_model=EstablishmentOut, status_code=status.HTTP_201_CREATED)
def create_establishment(
    est_in: EstablishmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    # 1. Create Establishment
    establishment = Establishment(
        owner_id=current_user.id,
        enterprise_name=est_in.enterprise_name,
        state_code=est_in.state_code.upper(),
        district=est_in.district,
        location_type=est_in.location_type,
        is_ner_or_hilly=est_in.is_ner_or_hilly,
        is_aspirational_district=est_in.is_aspirational_district,
        udyam_registered=est_in.udyam_registered,
        udyam_registration_number=est_in.udyam_registration_number,
        gst_registered=est_in.gst_registered,
        pan_available=est_in.pan_available,
        bank_account_linked=est_in.bank_account_linked,
    )
    db.add(establishment)
    db.commit()
    db.refresh(establishment)

    # 2. Create Applicant Demographics
    app_in = est_in.applicant
    applicant = Applicant(
        establishment_id=establishment.id,
        full_name=app_in.full_name,
        age=app_in.age,
        gender=app_in.gender,
        social_category=app_in.social_category,
        is_minority=app_in.is_minority,
        is_differently_abled=app_in.is_differently_abled,
        is_ex_serviceman=app_in.is_ex_serviceman,
        education_level=app_in.education_level,
        has_prior_default=app_in.has_prior_default,
        has_prior_govt_subsidy=app_in.has_prior_govt_subsidy,
        prior_subsidy_details=app_in.prior_subsidy_details,
    )
    db.add(applicant)

    # 3. Create EnterpriseProfileVersion 1
    prof_in = est_in.initial_profile
    profile_ver = EnterpriseProfileVersion(
        establishment_id=establishment.id,
        version_number=1,
        enterprise_stage=prof_in.enterprise_stage,
        is_new_enterprise=prof_in.is_new_enterprise,
        broad_sector=prof_in.broad_sector.upper(),
        nic_section=prof_in.nic_section,
        nic_2digit=prof_in.nic_2digit,
        activity_description=prof_in.activity_description,
        # CORE6
        receipts_component_sum_rs=prof_in.receipts_component_sum_rs,
        employment_total_headcount=prof_in.employment_total_headcount,
        tenure_under_current_owner_at_location=prof_in.tenure_under_current_owner_at_location,
        opex_total_rs=prof_in.opex_total_rs,
        gross_value_added_market_rs=prof_in.gross_value_added_market_rs,
        fixed_assets_owned_market_value_rs=prof_in.fixed_assets_owned_market_value_rs,
        # Categoricals
        ownership_form=prof_in.ownership_form,
        b2i227=prof_in.b2i227,
        b2i222=prof_in.b2i222,
        b2i223=prof_in.b2i223,
        # Financials
        annual_turnover_rs=prof_in.annual_turnover_rs,
        plant_machinery_investment_rs=prof_in.plant_machinery_investment_rs,
        project_cost_rs=prof_in.project_cost_rs,
        promoter_contribution_rs=prof_in.promoter_contribution_rs,
        term_loan_requested_rs=prof_in.term_loan_requested_rs,
        working_capital_requested_rs=prof_in.working_capital_requested_rs,
        # Sector specific
        is_traditional_artisan=prof_in.is_traditional_artisan,
        trade_name=prof_in.trade_name,
        is_food_processing=prof_in.is_food_processing,
        is_street_vendor=prof_in.is_street_vendor,
        is_shg_member=prof_in.is_shg_member,
        # Documents
        has_project_report=prof_in.has_project_report,
        has_caste_certificate=prof_in.has_caste_certificate,
        has_rural_certificate=prof_in.has_rural_certificate,
        has_edp_training=prof_in.has_edp_training,
        # Cluster snapshot
        cluster_id=prof_in.cluster_id,
        cluster_name=prof_in.cluster_name,
        cluster_description=prof_in.cluster_description,
        cluster_confidence=prof_in.cluster_confidence,
        change_summary="Initial establishment onboarding"
    )
    db.add(profile_ver)
    db.commit()
    db.refresh(profile_ver)

    # Link current profile version
    establishment.current_profile_version_id = profile_ver.id
    db.commit()
    db.refresh(establishment)

    # Trigger initial scheme matching in background
    try:
        EligibilityEvaluationService.evaluate_all_schemes_for_establishment(db, establishment.id, current_user.id)
    except Exception:
        pass

    return establishment

@router.get("/", response_model=List[EstablishmentOut])
def get_user_establishments(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    # Admins see all, applicants see their own
    if current_user.role.value == "ADMIN":
        return db.query(Establishment).all()
    return db.query(Establishment).filter(Establishment.owner_id == current_user.id).all()

@router.get("/by-key/{establishment_key}", response_model=EstablishmentOut)
def get_establishment_by_key(
    establishment_key: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    est = db.query(Establishment).filter(Establishment.establishment_key == establishment_key).first()
    if not est:
        raise HTTPException(status_code=404, detail=f"Establishment with key '{establishment_key}' not found")
    if current_user.role not in (UserRole.ADMIN, UserRole.ANALYST) and est.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to view this establishment")
    return est

@router.get("/by-key/{establishment_key}/active-profile", response_model=EnterpriseProfileVersionOut)
def get_active_profile_by_key(
    establishment_key: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    est = db.query(Establishment).filter(Establishment.establishment_key == establishment_key).first()
    if not est:
        raise HTTPException(status_code=404, detail=f"Establishment with key '{establishment_key}' not found")
    if current_user.role.value != "ADMIN" and est.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to view this establishment")

    profile = None
    if est.current_profile_version_id:
        profile = db.query(EnterpriseProfileVersion).filter(EnterpriseProfileVersion.id == est.current_profile_version_id).first()
    if not profile:
        profile = db.query(EnterpriseProfileVersion).filter(EnterpriseProfileVersion.establishment_id == est.id).order_by(EnterpriseProfileVersion.version_number.desc()).first()

    if not profile:
        raise HTTPException(status_code=404, detail="No profile version found for this establishment")
    return profile

@router.get("/by-key/{establishment_key}/applicant", response_model=ApplicantOut)
def get_applicant_by_key(
    establishment_key: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    est = db.query(Establishment).filter(Establishment.establishment_key == establishment_key).first()
    if not est:
        raise HTTPException(status_code=404, detail=f"Establishment with key '{establishment_key}' not found")
    if current_user.role.value != "ADMIN" and est.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to view this establishment")
    
    applicant = db.query(Applicant).filter(Applicant.establishment_id == est.id).first()
    if not applicant:
        raise HTTPException(status_code=404, detail="No applicant attached to this establishment")
    return applicant

@router.put("/by-key/{establishment_key}/applicant", response_model=ApplicantOut)
def update_applicant_by_key(
    establishment_key: str,
    app_in: ApplicantUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    est = db.query(Establishment).filter(Establishment.establishment_key == establishment_key).first()
    if not est:
        raise HTTPException(status_code=404, detail=f"Establishment with key '{establishment_key}' not found")
    if current_user.role.value != "ADMIN" and est.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to update this establishment")

    applicant = db.query(Applicant).filter(Applicant.establishment_id == est.id).first()
    if not applicant:
        applicant = Applicant(
            establishment_id=est.id,
            full_name=app_in.full_name or "Applicant",
        )
        db.add(applicant)

    # Update fields if provided; block applicants from setting verifier-controlled fields
    updates = app_in.model_dump(exclude_unset=True)
    if current_user.role not in (UserRole.ADMIN, UserRole.ANALYST):
        forbidden = VERIFIER_APPLICANT_FIELDS & set(updates.keys())
        if forbidden:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Applicants cannot modify verifier-controlled fields: {sorted(forbidden)}",
            )
    for field, val in updates.items():
        setattr(applicant, field, val)

    db.commit()
    db.refresh(applicant)

    # Automatically re-evaluate all schemes with fresh applicant data
    try:
        EligibilityEvaluationService.evaluate_all_schemes_for_establishment(db, est.id, current_user.id)
    except Exception:
        pass

    return applicant

@router.get("/{establishment_id}/applicant", response_model=ApplicantOut)
def get_applicant_by_id(
    establishment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    est = db.query(Establishment).filter(Establishment.id == establishment_id).first()
    if not est:
        raise HTTPException(status_code=404, detail="Establishment not found")
    if current_user.role not in (UserRole.ADMIN, UserRole.ANALYST) and est.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to view this establishment")

    applicant = db.query(Applicant).filter(Applicant.establishment_id == establishment_id).first()
    if not applicant:
        raise HTTPException(status_code=404, detail="No applicant attached to this establishment")
    return applicant

@router.put("/{establishment_id}/applicant", response_model=ApplicantOut)
def update_applicant_by_id(
    establishment_id: int,
    app_in: ApplicantUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    est = db.query(Establishment).filter(Establishment.id == establishment_id).first()
    if not est:
        raise HTTPException(status_code=404, detail="Establishment not found")
    if current_user.role.value != "ADMIN" and est.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to update this establishment")

    applicant = db.query(Applicant).filter(Applicant.establishment_id == establishment_id).first()
    if not applicant:
        applicant = Applicant(
            establishment_id=establishment_id,
            full_name=app_in.full_name or "Applicant",
        )
        db.add(applicant)

    updates = app_in.model_dump(exclude_unset=True)
    if current_user.role not in (UserRole.ADMIN, UserRole.ANALYST):
        forbidden = VERIFIER_APPLICANT_FIELDS & set(updates.keys())
        if forbidden:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Applicants cannot modify verifier-controlled fields: {sorted(forbidden)}",
            )
    for field, val in updates.items():
        setattr(applicant, field, val)

    db.commit()
    db.refresh(applicant)

    # Automatically re-evaluate all schemes with fresh applicant data
    try:
        EligibilityEvaluationService.evaluate_all_schemes_for_establishment(db, establishment_id, current_user.id)
    except Exception:
        pass

    return applicant

@router.get("/{establishment_id}", response_model=EstablishmentOut)
def get_establishment(
    establishment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    est = db.query(Establishment).filter(Establishment.id == establishment_id).first()
    if not est:
        raise HTTPException(status_code=404, detail="Establishment not found")
    if current_user.role not in (UserRole.ADMIN, UserRole.ANALYST) and est.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to view this establishment")
    return est

@router.get("/{establishment_id}/active-profile", response_model=EnterpriseProfileVersionOut)
def get_active_profile_version(
    establishment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    est = db.query(Establishment).filter(Establishment.id == establishment_id).first()
    if not est:
        raise HTTPException(status_code=404, detail="Establishment not found")
    if current_user.role not in (UserRole.ADMIN, UserRole.ANALYST) and est.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to view this establishment profile")

    profile = None
    if est.current_profile_version_id:
        profile = db.query(EnterpriseProfileVersion).filter(EnterpriseProfileVersion.id == est.current_profile_version_id).first()
    if not profile:
        profile = db.query(EnterpriseProfileVersion).filter(EnterpriseProfileVersion.establishment_id == establishment_id).order_by(EnterpriseProfileVersion.version_number.desc()).first()
    
    if not profile:
        raise HTTPException(status_code=404, detail="No profile version found for this establishment")
    return profile

@router.patch("/{establishment_id}/active-profile", response_model=EnterpriseProfileVersionOut)
def patch_active_profile_kyc(
    establishment_id: int,
    kyc_in: EnterpriseProfileKYCUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    est = db.query(Establishment).filter(Establishment.id == establishment_id).first()
    if not est:
        raise HTTPException(status_code=404, detail="Establishment not found")
    if current_user.role.value != "ADMIN" and est.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to update this establishment")

    profile = None
    if est.current_profile_version_id:
        profile = db.query(EnterpriseProfileVersion).filter(EnterpriseProfileVersion.id == est.current_profile_version_id).first()
    if not profile:
        profile = db.query(EnterpriseProfileVersion).filter(EnterpriseProfileVersion.establishment_id == establishment_id).order_by(EnterpriseProfileVersion.version_number.desc()).first()
    if not profile:
        raise HTTPException(status_code=404, detail="No profile version found for this establishment")

    updates = kyc_in.model_dump(exclude_unset=True)
    if current_user.role not in (UserRole.ADMIN, UserRole.ANALYST):
        forbidden = VERIFIER_PROFILE_FIELDS & set(updates.keys())
        if forbidden:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Applicants cannot modify verifier-controlled fields: {sorted(forbidden)}",
            )
    for field, val in updates.items():
        if field == "broad_sector" and isinstance(val, str):
            val = val.upper()
        setattr(profile, field, val)

    db.commit()
    db.refresh(profile)

    try:
        EligibilityEvaluationService.evaluate_all_schemes_for_establishment(db, establishment_id, current_user.id)
    except Exception:
        pass

    return profile

@router.get("/{establishment_id}/history", response_model=List[EnterpriseProfileVersionOut])
def get_profile_history(
    establishment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    est = db.query(Establishment).filter(Establishment.id == establishment_id).first()
    if not est:
        raise HTTPException(status_code=404, detail="Establishment not found")
    if current_user.role not in (UserRole.ADMIN, UserRole.ANALYST) and est.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to view this establishment history")
    return db.query(EnterpriseProfileVersion).filter(
        EnterpriseProfileVersion.establishment_id == establishment_id
    ).order_by(EnterpriseProfileVersion.version_number.desc()).all()

@router.post("/{establishment_id}/update-profile", response_model=EnterpriseProfileVersionOut)
def update_profile_version(
    establishment_id: int,
    prof_in: EnterpriseProfileVersionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    est = db.query(Establishment).filter(Establishment.id == establishment_id).first()
    if not est:
        raise HTTPException(status_code=404, detail="Establishment not found")
    if current_user.role.value != "ADMIN" and est.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to update this establishment")

    latest_ver = db.query(EnterpriseProfileVersion).filter(
        EnterpriseProfileVersion.establishment_id == establishment_id
    ).order_by(EnterpriseProfileVersion.version_number.desc()).first()

    next_ver_num = (latest_ver.version_number + 1) if latest_ver else 1

    new_profile = EnterpriseProfileVersion(
        establishment_id=est.id,
        version_number=next_ver_num,
        enterprise_stage=prof_in.enterprise_stage,
        is_new_enterprise=prof_in.is_new_enterprise,
        broad_sector=prof_in.broad_sector.upper(),
        nic_section=prof_in.nic_section,
        nic_2digit=prof_in.nic_2digit,
        activity_description=prof_in.activity_description,
        receipts_component_sum_rs=prof_in.receipts_component_sum_rs,
        employment_total_headcount=prof_in.employment_total_headcount,
        tenure_under_current_owner_at_location=prof_in.tenure_under_current_owner_at_location,
        opex_total_rs=prof_in.opex_total_rs,
        gross_value_added_market_rs=prof_in.gross_value_added_market_rs,
        fixed_assets_owned_market_value_rs=prof_in.fixed_assets_owned_market_value_rs,
        ownership_form=prof_in.ownership_form,
        b2i227=prof_in.b2i227,
        b2i222=prof_in.b2i222,
        b2i223=prof_in.b2i223,
        annual_turnover_rs=prof_in.annual_turnover_rs,
        plant_machinery_investment_rs=prof_in.plant_machinery_investment_rs,
        project_cost_rs=prof_in.project_cost_rs,
        promoter_contribution_rs=prof_in.promoter_contribution_rs,
        term_loan_requested_rs=prof_in.term_loan_requested_rs,
        working_capital_requested_rs=prof_in.working_capital_requested_rs,
        is_traditional_artisan=prof_in.is_traditional_artisan,
        trade_name=prof_in.trade_name,
        is_food_processing=prof_in.is_food_processing,
        is_street_vendor=prof_in.is_street_vendor,
        is_shg_member=prof_in.is_shg_member,
        has_project_report=prof_in.has_project_report,
        has_caste_certificate=prof_in.has_caste_certificate,
        has_rural_certificate=prof_in.has_rural_certificate,
        has_edp_training=prof_in.has_edp_training,
        cluster_id=prof_in.cluster_id,
        cluster_name=prof_in.cluster_name,
        cluster_description=prof_in.cluster_description,
        cluster_confidence=prof_in.cluster_confidence,
        change_summary=prof_in.change_summary or f"Updated profile version {next_ver_num}"
    )
    db.add(new_profile)
    db.commit()
    db.refresh(new_profile)

    est.current_profile_version_id = new_profile.id
    db.commit()

    # Re-evaluate all schemes automatically
    try:
        EligibilityEvaluationService.evaluate_all_schemes_for_establishment(db, est.id, current_user.id)
    except Exception:
        pass

    return new_profile


@router.post("/{establishment_id}/verify-evidence")
def verify_establishment_evidence(
    establishment_id: int,
    verify_in: VerifierEvidenceUpdate,
    db: Session = Depends(get_db),
    current_verifier: User = Depends(get_current_verifier_user),
):
    """
    Authorized verifier endpoint (ADMIN or ANALYST with valid JWT only).
    Updates documentary verification flags and logs provenance without modifying applicant declarations.
    """
    est = db.query(Establishment).filter(Establishment.id == establishment_id).first()
    if not est:
        raise HTTPException(status_code=404, detail="Establishment not found")

    applicant = db.query(Applicant).filter(Applicant.establishment_id == establishment_id).first()
    profile = None
    if est.current_profile_version_id:
        profile = db.query(EnterpriseProfileVersion).filter(
            EnterpriseProfileVersion.id == est.current_profile_version_id
        ).first()
    if not profile:
        profile = db.query(EnterpriseProfileVersion).filter(
            EnterpriseProfileVersion.establishment_id == establishment_id
        ).order_by(EnterpriseProfileVersion.version_number.desc()).first()

    updates = verify_in.model_dump(exclude_unset=True)
    notes = updates.pop("verification_notes", None)
    now_iso = datetime.now(timezone.utc).isoformat()
    prev_values = {}

    if applicant and "caste_certificate_verified" in updates:
        prev_values["caste_certificate_verified"] = applicant.caste_certificate_verified
        applicant.caste_certificate_verified = updates["caste_certificate_verified"]

    if profile:
        for field in (
            "sc_st_ownership_evidence_verified",
            "sclcss_mixed_activity_undertaking_verified",
            "pmegp_activity_evidence_verified",
            "turnover_verified",
        ):
            if field in updates:
                prev_values[field] = getattr(profile, field, None)
                setattr(profile, field, updates[field])

    if applicant:
        records = dict(applicant.verification_records or {})
        history = list(records.get("history", []))
        for field_name, new_val in updates.items():
            history.append({
                "verifier_user_id": current_verifier.id,
                "verifier_email": current_verifier.email,
                "verifier_role": current_verifier.role.value,
                "establishment_id": establishment_id,
                "field_verified": field_name,
                "previous_status": prev_values.get(field_name),
                "new_status": new_val,
                "verified_at": now_iso,
                "verification_notes": notes,
            })
            records[field_name] = new_val
        records["history"] = history
        records["last_verified_by"] = current_verifier.email
        records["last_verified_user_id"] = current_verifier.id
        records["last_verified_role"] = current_verifier.role.value
        records["last_verified_at"] = now_iso
        if notes:
            records["verification_notes"] = notes
        applicant.verification_records = records

    db.commit()

    try:
        EligibilityEvaluationService.evaluate_all_schemes_for_establishment(
            db, establishment_id, current_verifier.id
        )
    except Exception:
        pass

    return {
        "establishment_id": establishment_id,
        "verified_by": current_verifier.email,
        "role": current_verifier.role.value,
        "updated_fields": list(updates.keys()),
    }
