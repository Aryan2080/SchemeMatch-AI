import pytest
from app.rules.types import RuleOperator, ConditionOutcome, SchemeEligibilityStatus
from app.rules.engine import SchemeEvaluator
from backend.tests.test_rule_engine import MockRule

class MockScheme:
    def __init__(self, id=1, code="PMEGP", name="PMEGP Scheme"):
        self.id = id
        self.scheme_code = code
        self.official_scheme_name = name
        self.documents = []

class MockVersion:
    def __init__(self, version_string="1.0.0"):
        self.version_string = version_string

def test_scheme_evaluator_eligible():
    rules = [
        MockRule("AGE", "applicant.age", RuleOperator.GTE, 18, is_mandatory=True),
        MockRule("SECTOR", "profile.broad_sector", RuleOperator.IN, ["MANUFACTURING", "SERVICES"], is_mandatory=True),
        MockRule("NEW", "profile.is_new", RuleOperator.IS_TRUE, True, is_mandatory=True),
    ]
    ctx = {
        "applicant": {"age": 28},
        "profile": {"broad_sector": "MANUFACTURING", "is_new": True}
    }
    summary = SchemeEvaluator.evaluate_scheme(MockScheme(), MockVersion(), rules, ctx)
    assert summary.status == SchemeEligibilityStatus.ELIGIBLE
    assert summary.passed_count == 3
    assert summary.failed_count == 0
    assert summary.unknown_count == 0
    assert len(summary.missing_fields) == 0

def test_scheme_evaluator_ineligible_on_mandatory_fail():
    rules = [
        MockRule("AGE", "applicant.age", RuleOperator.GTE, 18, is_mandatory=True),
        MockRule("SECTOR", "profile.broad_sector", RuleOperator.IN, ["MANUFACTURING", "SERVICES"], is_mandatory=True),
    ]
    ctx = {
        "applicant": {"age": 16}, # FAILS mandatory condition!
        "profile": {"broad_sector": "MANUFACTURING"}
    }
    summary = SchemeEvaluator.evaluate_scheme(MockScheme(), MockVersion(), rules, ctx)
    assert summary.status == SchemeEligibilityStatus.INELIGIBLE
    assert summary.failed_count == 1
    assert summary.passed_count == 1

def test_scheme_evaluator_needs_verification_on_missing_mandatory():
    rules = [
        MockRule("AGE", "applicant.age", RuleOperator.GTE, 18, is_mandatory=True),
        MockRule("SECTOR", "profile.broad_sector", RuleOperator.IN, ["MANUFACTURING", "SERVICES"], is_mandatory=True),
    ]
    ctx = {
        "applicant": {"age": None}, # MISSING mandatory field!
        "profile": {"broad_sector": "MANUFACTURING"}
    }
    summary = SchemeEvaluator.evaluate_scheme(MockScheme(), MockVersion(), rules, ctx)
    assert summary.status == SchemeEligibilityStatus.NEEDS_VERIFICATION
    assert summary.passed_count == 1
    assert summary.failed_count == 0
    assert summary.unknown_count == 1
    assert "applicant.age" in summary.missing_fields

def test_non_mandatory_rule_failure_does_not_disqualify():
    rules = [
        MockRule("MANDATORY_1", "applicant.age", RuleOperator.GTE, 18, is_mandatory=True),
        MockRule("OPTIONAL_CASTE", "applicant.social_category", RuleOperator.EQ, "SC", is_mandatory=False),
    ]
    ctx = {
        "applicant": {"age": 25, "social_category": "GENERAL"} # Optional fails
    }
    summary = SchemeEvaluator.evaluate_scheme(MockScheme(), MockVersion(), rules, ctx)
    # Since only non-mandatory failed, overall status remains ELIGIBLE
    assert summary.status == SchemeEligibilityStatus.ELIGIBLE
    assert summary.passed_count == 1
    assert summary.failed_count == 1
