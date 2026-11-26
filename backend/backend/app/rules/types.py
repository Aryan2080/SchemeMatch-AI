from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

class RuleOperator(str, Enum):
    EQ = "EQ"                   # Equal
    NEQ = "NEQ"                 # Not equal
    GT = "GT"                   # Greater than
    GTE = "GTE"                 # Greater than or equal
    LT = "LT"                   # Less than
    LTE = "LTE"                 # Less than or equal
    IN = "IN"                   # Value in list
    NOT_IN = "NOT_IN"           # Value not in list
    BETWEEN = "BETWEEN"         # Value between [min, max] inclusive
    CONTAINS = "CONTAINS"       # String contains substring
    IS_TRUE = "IS_TRUE"         # Boolean is True
    IS_FALSE = "IS_FALSE"       # Boolean is False
    ANY_OF = "ANY_OF"           # Multi-match (subset overlap)
    ALL_OF = "ALL_OF"           # Multi-match (subset inclusion)

class ConditionOutcome(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    UNKNOWN = "UNKNOWN"

class SchemeEligibilityStatus(str, Enum):
    ELIGIBLE = "ELIGIBLE"
    INELIGIBLE = "INELIGIBLE"
    NEEDS_VERIFICATION = "NEEDS_VERIFICATION"

class CriterionEvaluationResult(BaseModel):
    rule_id: int
    rule_code: str
    rule_name: str
    rule_category: str
    field_path: str
    operator: str
    target_value: Any
    actual_value: Any
    is_mandatory: bool
    condition_group: Optional[str] = None
    outcome: ConditionOutcome
    required_condition_text: str
    explanation: str
    official_source_citation: str

class SchemeEvaluationSummary(BaseModel):
    scheme_id: int
    scheme_code: str
    official_scheme_name: str
    scheme_version: str
    status: SchemeEligibilityStatus
    statutory_eligibility: Optional[str] = None
    incubator_assessment_status: Optional[str] = None
    incubator_assessment_dimensions: Optional[List[str]] = None
    summary_explanation: str
    total_conditions: int
    passed_count: int
    failed_count: int
    unknown_count: int
    criteria_results: List[CriterionEvaluationResult] = Field(default_factory=list)
    missing_fields: List[str] = Field(default_factory=list)
    missing_documents: List[str] = Field(default_factory=list)
    context_cluster_id: Optional[int] = None
    context_cluster_name: Optional[str] = None
    disclaimer: str = (
        "Preliminary eligibility assessed deterministically by SchemeMatch rule engine. "
        "Final eligibility sanction rests solely with the designated implementing ministry or department."
    )
