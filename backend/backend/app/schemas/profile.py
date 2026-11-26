from datetime import datetime, date
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, field_validator
from app.models.profile import SocialCategory, Gender, LocationType, EnterpriseStage

class ApplicantBase(BaseModel):
    full_name: str
    age: Optional[int] = None
    gender: Optional[Gender] = Gender.MALE
    social_category: Optional[SocialCategory] = SocialCategory.GENERAL
    is_minority: bool = False
    is_differently_abled: bool = False
    is_ex_serviceman: bool = False
    education_level: Optional[str] = "10th Pass"
    has_prior_default: bool = False
    has_prior_govt_subsidy: bool = False
    has_repaid_prior_tarun_loan: Optional[bool] = None
    prior_subsidy_details: Optional[str] = None
    caste_certificate_verified: bool = False
    verification_records: Optional[Dict[str, Any]] = None

class ApplicantCreate(ApplicantBase):
    pass

class ApplicantUpdate(BaseModel):
    full_name: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[Gender] = None
    social_category: Optional[SocialCategory] = None
    is_minority: Optional[bool] = None
    is_differently_abled: Optional[bool] = None
    is_ex_serviceman: Optional[bool] = None
    education_level: Optional[str] = None
    has_prior_default: Optional[bool] = None
    has_prior_govt_subsidy: Optional[bool] = None
    has_repaid_prior_tarun_loan: Optional[bool] = None
    prior_subsidy_details: Optional[str] = None
    caste_certificate_verified: Optional[bool] = None
    verification_records: Optional[Dict[str, Any]] = None

class ApplicantOut(ApplicantBase):
    id: int
    establishment_id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class EnterpriseProfileVersionBase(BaseModel):
    enterprise_stage: EnterpriseStage = EnterpriseStage.EXISTING
    is_new_enterprise: bool = False
    broad_sector: str = "MANUFACTURING" # MANUFACTURING, SERVICES, TRADING
    nic_section: Optional[str] = "C"
    nic_2digit: Optional[str] = "13"
    activity_description: Optional[str] = None

    # Member 1 ASUSE CORE6 Features
    receipts_component_sum_rs: Optional[float] = None
    employment_total_headcount: Optional[int] = None
    tenure_under_current_owner_at_location: Optional[float] = None
    opex_total_rs: Optional[float] = None
    gross_value_added_market_rs: Optional[float] = None
    fixed_assets_owned_market_value_rs: Optional[float] = None

    # Member 1 Categoricals
    ownership_form: Optional[str] = "PROPRIETARY"
    b2i227: Optional[str] = None
    b2i222: Optional[str] = None
    b2i223: Optional[str] = None

    @field_validator("b2i227", "b2i222", "b2i223", mode="before")
    @classmethod
    def validate_asuse_binary_categorical(cls, v: Any, info) -> Optional[str]:
        if v is None:
            return None
        s = str(v).strip()
        if s.endswith(".0"):
            s = s[:-2]
        if s in ("1", "2"):
            return s
        if s == "" or s.lower() in ("nan", "none", "null"):
            return None
        raise ValueError(
            f"Field '{info.field_name}' must be an ASUSE binary survey response ('1'=Yes, '2'=No). "
            f"Received invalid or non-categorical value: {v!r}"
        )

    # Supplementary Official Financials & Statutory Attributes
    annual_turnover_rs: Optional[float] = None
    turnover_verified: bool = False
    statutory_enterprise_age_years: Optional[float] = None
    sc_st_woman_shareholding_pct: Optional[float] = None
    sc_st_woman_controlling_stake: Optional[bool] = None
    sc_st_shareholding_pct: Optional[float] = None
    sc_st_controlling_stake: Optional[bool] = None
    sc_st_ownership_evidence_verified: Optional[bool] = None
    plant_machinery_investment_rs: Optional[float] = None
    is_new_machinery_for_sclcss: Optional[bool] = None
    sclcss_major_activity: Optional[str] = None
    sclcss_mixed_activity_undertaking_verified: Optional[bool] = None
    is_pmegp_negative_list_activity: Optional[bool] = None
    pmegp_activity_category: Optional[str] = None
    pmegp_proposed_activity_detail: Optional[str] = None
    pmegp_is_retail_outlet: Optional[bool] = None
    pmegp_qualifying_region_exception: Optional[str] = None
    pmegp_sells_kvic_sfurti_products: Optional[bool] = None
    pmegp_backed_by_mfg_service: Optional[bool] = None
    pmegp_activity_evidence_verified: Optional[bool] = None
    dpiit_recognized: Optional[bool] = None
    dpiit_recognition_number: Optional[str] = None
    legal_entity_structure: Optional[str] = None
    incorporation_date: Optional[date] = None
    indian_promoter_shareholding_pct: Optional[float] = None
    prior_govt_monetary_support_rs: Optional[float] = None
    project_cost_rs: Optional[float] = None
    promoter_contribution_rs: Optional[float] = None
    term_loan_requested_rs: Optional[float] = None
    working_capital_requested_rs: Optional[float] = None

    # Sector specific flags
    is_traditional_artisan: bool = False
    trade_name: Optional[str] = None
    is_food_processing: bool = False
    is_street_vendor: bool = False
    is_shg_member: bool = False

    # Document availability
    has_project_report: bool = False
    has_caste_certificate: bool = False
    has_rural_certificate: bool = False
    has_edp_training: bool = False

    # Member 1 Contextual Cluster Info
    cluster_id: Optional[int] = None
    cluster_name: Optional[str] = None
    cluster_description: Optional[str] = None
    cluster_confidence: Optional[float] = None
    cluster_model_version: Optional[str] = None
    cluster_algorithm: Optional[str] = None

class EnterpriseProfileVersionCreate(EnterpriseProfileVersionBase):
    change_summary: Optional[str] = "Updated profile attributes"

class EnterpriseProfileVersionOut(EnterpriseProfileVersionBase):
    id: int
    establishment_id: int
    version_number: int
    created_at: datetime

    class Config:
        from_attributes = True


class EnterpriseProfileKYCUpdate(BaseModel):
    """Partial KYC update schema preserving existing ML/ASUSE and profile fields."""
    broad_sector: Optional[str] = None
    ownership_form: Optional[str] = None
    is_new_enterprise: Optional[bool] = None
    project_cost_rs: Optional[float] = Field(default=None, ge=0)
    term_loan_requested_rs: Optional[float] = Field(default=None, ge=0)
    working_capital_requested_rs: Optional[float] = Field(default=None, ge=0)
    plant_machinery_investment_rs: Optional[float] = Field(default=None, ge=0)
    sc_st_woman_shareholding_pct: Optional[float] = Field(default=None, ge=0, le=100)
    sc_st_woman_controlling_stake: Optional[bool] = None
    sc_st_shareholding_pct: Optional[float] = Field(default=None, ge=0, le=100)
    sc_st_controlling_stake: Optional[bool] = None
    sc_st_ownership_evidence_verified: Optional[bool] = None
    is_new_machinery_for_sclcss: Optional[bool] = None
    sclcss_major_activity: Optional[str] = None
    sclcss_mixed_activity_undertaking_verified: Optional[bool] = None
    is_pmegp_negative_list_activity: Optional[bool] = None
    pmegp_activity_category: Optional[str] = None
    pmegp_proposed_activity_detail: Optional[str] = None
    pmegp_is_retail_outlet: Optional[bool] = None
    pmegp_qualifying_region_exception: Optional[str] = None
    pmegp_sells_kvic_sfurti_products: Optional[bool] = None
    pmegp_backed_by_mfg_service: Optional[bool] = None
    pmegp_activity_evidence_verified: Optional[bool] = None
    dpiit_recognized: Optional[bool] = None
    dpiit_recognition_number: Optional[str] = None
    legal_entity_structure: Optional[str] = None
    incorporation_date: Optional[date] = None
    indian_promoter_shareholding_pct: Optional[float] = Field(default=None, ge=0, le=100)
    prior_govt_monetary_support_rs: Optional[float] = Field(default=None, ge=0)


class VerifierEvidenceUpdate(BaseModel):
    """Dedicated schema for authorized ADMIN/ANALYST evidence verification."""
    caste_certificate_verified: Optional[bool] = None
    sc_st_ownership_evidence_verified: Optional[bool] = None
    sclcss_mixed_activity_undertaking_verified: Optional[bool] = None
    pmegp_activity_evidence_verified: Optional[bool] = None
    turnover_verified: Optional[bool] = None
    verification_notes: Optional[str] = None

class EstablishmentBase(BaseModel):
    enterprise_name: str
    establishment_key: Optional[str] = Field(None, min_length=11, max_length=11, description="11-character ASUSE composite identifier")
    state_code: str = "PB" # 2-letter state code, e.g. PB, MH, DL
    district: Optional[str] = None
    location_type: LocationType = LocationType.URBAN
    is_ner_or_hilly: bool = False
    is_aspirational_district: bool = False
    udyam_registered: bool = False
    udyam_registration_number: Optional[str] = None
    gst_registered: bool = False
    pan_available: bool = True
    bank_account_linked: bool = True

class EstablishmentCreate(EstablishmentBase):
    applicant: ApplicantCreate
    initial_profile: EnterpriseProfileVersionCreate

class EstablishmentOut(EstablishmentBase):
    id: int
    owner_id: int
    current_profile_version_id: Optional[int] = None
    applicant: Optional[ApplicantOut] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class UnifiedEvaluationContext(BaseModel):
    """
    Combined context representation passed directly to the rule engine
    """
    establishment: Dict[str, Any]
    applicant: Dict[str, Any]
    profile: Dict[str, Any]
    documents: Dict[str, Any]
    cluster: Dict[str, Any]
