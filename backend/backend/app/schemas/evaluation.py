from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel
from app.models.evaluation import EvaluationStatus, ConditionOutcome
from app.rules.types import CriterionEvaluationResult, SchemeEvaluationSummary

class EvaluateSingleSchemeRequest(BaseModel):
    establishment_id: int
    scheme_id: int

class EvaluateAllSchemesRequest(BaseModel):
    establishment_id: int
    category_filter: Optional[str] = None
    level_filter: Optional[str] = None

class ConditionResultOut(BaseModel):
    id: int
    rule_code: str
    rule_name: str
    rule_category: str
    is_mandatory: bool
    condition_group: Optional[str] = None
    outcome: ConditionOutcome
    actual_value: Any
    required_condition: str
    explanation: str
    official_source_citation: str

    class Config:
        from_attributes = True

class EligibilityEvaluationOut(BaseModel):
    id: int
    establishment_id: int
    scheme_id: int
    scheme_version_evaluated: str
    status: EvaluationStatus
    statutory_eligibility: Optional[str] = None
    incubator_assessment_status: Optional[str] = None
    incubator_assessment_dimensions: Optional[List[str]] = None
    summary_explanation: str
    total_conditions_evaluated: int
    passed_conditions_count: int
    failed_conditions_count: int
    unknown_conditions_count: int
    missing_fields_checklist: Optional[List[str]] = None
    missing_documents_checklist: Optional[List[str]] = None
    context_cluster_id: Optional[int] = None
    context_cluster_name: Optional[str] = None
    evaluated_at: datetime
    condition_results: Optional[List[ConditionResultOut]] = None

    class Config:
        from_attributes = True

class SchemeRecommendationCard(BaseModel):
    scheme_id: int
    scheme_code: str
    official_scheme_name: str
    ministry_department: str
    scheme_level: str
    scheme_category: str
    benefit_description: str
    benefit_minimum: Optional[float] = None
    benefit_maximum: Optional[float] = None
    status: EvaluationStatus
    statutory_eligibility: Optional[str] = None
    incubator_assessment_status: Optional[str] = None
    incubator_assessment_dimensions: Optional[List[str]] = None
    summary_explanation: str
    passed_conditions_count: int
    failed_conditions_count: int
    unknown_conditions_count: int
    missing_fields: List[str]
    missing_documents: List[str]
    application_url: str
    official_information_url: str
    evaluation_id: Optional[int] = None
