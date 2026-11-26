from datetime import datetime
from typing import Any, Optional, Dict
from pydantic import BaseModel
from app.models.rule import RuleCategory, RuleOperator
from app.rules.types import ConditionOutcome

class EligibilityRuleBase(BaseModel):
    rule_code: str
    rule_name: str
    rule_category: RuleCategory
    field_path: str
    operator: RuleOperator
    target_value: Any
    is_mandatory: bool = True
    official_source_citation: str
    rule_description: str
    failure_message: str
    pass_message: str
    unknown_message: str
    is_active: bool = True

class EligibilityRuleCreate(EligibilityRuleBase):
    scheme_version_id: int

class EligibilityRuleOut(EligibilityRuleBase):
    id: int
    scheme_version_id: int
    created_at: datetime

    class Config:
        from_attributes = True

class RuleTestRequest(BaseModel):
    rule: EligibilityRuleBase
    test_context: Dict[str, Any]

class RuleTestResponse(BaseModel):
    outcome: ConditionOutcome
    actual_value: Any
    diagnostic_message: str
    is_mandatory: bool
