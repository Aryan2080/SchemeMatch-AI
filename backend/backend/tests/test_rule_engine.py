import pytest
from app.rules.types import RuleOperator, ConditionOutcome, SchemeEligibilityStatus
from app.rules.operators import EvaluatorOperator
from app.rules.engine import DeterministicRuleEvaluator, SchemeEvaluator, resolve_field_path

class MockRule:
    def __init__(self, rule_code, field_path, operator, target_value, is_mandatory=True, condition_group=None):
        self.id = 1
        self.rule_code = rule_code
        self.rule_name = f"Test {rule_code}"
        self.rule_category = "TEST"
        self.field_path = field_path
        self.operator = operator
        self.target_value = target_value
        self.is_mandatory = is_mandatory
        self.condition_group = condition_group
        self.official_source_citation = "Official Test Reference"
        self.failure_message = "Failed condition"
        self.pass_message = "Passed condition"
        self.unknown_message = "Missing data"

def test_resolve_field_path():
    data = {
        "applicant": {"age": 28, "name": "Rajesh"},
        "profile": {"project_cost_rs": 1500000.0, "is_new": True},
        "state_code": "PB"
    }
    assert resolve_field_path(data, "applicant.age") == 28
    assert resolve_field_path(data, "profile.project_cost_rs") == 1500000.0
    assert resolve_field_path(data, "state_code") == "PB"
    assert resolve_field_path(data, "non_existent.field") is None
    assert resolve_field_path({}, "anything") is None

def test_operators_equality():
    assert EvaluatorOperator.evaluate("EQ", "MANUFACTURING", "MANUFACTURING")[0] == ConditionOutcome.PASS
    assert EvaluatorOperator.evaluate("EQ", "Services", "SERVICES")[0] == ConditionOutcome.PASS
    assert EvaluatorOperator.evaluate("EQ", "TRADING", "MANUFACTURING")[0] == ConditionOutcome.FAIL
    assert EvaluatorOperator.evaluate("NEQ", "TRADING", "MANUFACTURING")[0] == ConditionOutcome.PASS

def test_operators_numeric_comparison():
    # GT
    assert EvaluatorOperator.evaluate("GT", 19, 18)[0] == ConditionOutcome.PASS
    assert EvaluatorOperator.evaluate("GT", 18, 18)[0] == ConditionOutcome.FAIL
    # GTE
    assert EvaluatorOperator.evaluate("GTE", 18, 18)[0] == ConditionOutcome.PASS
    assert EvaluatorOperator.evaluate("GTE", 17, 18)[0] == ConditionOutcome.FAIL
    # LT
    assert EvaluatorOperator.evaluate("LT", 49000, 50000)[0] == ConditionOutcome.PASS
    assert EvaluatorOperator.evaluate("LT", 50000, 50000)[0] == ConditionOutcome.FAIL
    # LTE
    assert EvaluatorOperator.evaluate("LTE", 50000, 50000)[0] == ConditionOutcome.PASS
    assert EvaluatorOperator.evaluate("LTE", 50001, 50000)[0] == ConditionOutcome.FAIL

def test_operators_between():
    assert EvaluatorOperator.evaluate("BETWEEN", 250000, [50001, 500000])[0] == ConditionOutcome.PASS
    assert EvaluatorOperator.evaluate("BETWEEN", 50001, [50001, 500000])[0] == ConditionOutcome.PASS
    assert EvaluatorOperator.evaluate("BETWEEN", 500000, [50001, 500000])[0] == ConditionOutcome.PASS
    assert EvaluatorOperator.evaluate("BETWEEN", 45000, [50001, 500000])[0] == ConditionOutcome.FAIL
    assert EvaluatorOperator.evaluate("BETWEEN", 600000, [50001, 500000])[0] == ConditionOutcome.FAIL

def test_operators_membership_in_not_in():
    assert EvaluatorOperator.evaluate("IN", "SC", ["SC", "ST"])[0] == ConditionOutcome.PASS
    eval_outcome = EvaluatorOperator.evaluate("IN", "GENERAL", ["SC", "ST"])[0]
    assert eval_outcome == ConditionOutcome.FAIL
    assert EvaluatorOperator.evaluate("NOT_IN", "GENERAL", ["SC", "ST"])[0] == ConditionOutcome.PASS

def test_operators_boolean():
    assert EvaluatorOperator.evaluate("IS_TRUE", True, True)[0] == ConditionOutcome.PASS
    assert EvaluatorOperator.evaluate("IS_TRUE", False, True)[0] == ConditionOutcome.FAIL
    assert EvaluatorOperator.evaluate("IS_FALSE", False, False)[0] == ConditionOutcome.PASS
    assert EvaluatorOperator.evaluate("IS_FALSE", True, False)[0] == ConditionOutcome.FAIL

def test_missing_value_returns_unknown():
    # If the profile value is None/missing, outcome must strictly be UNKNOWN
    res, diag = EvaluatorOperator.evaluate("GTE", None, 18)
    assert res == ConditionOutcome.UNKNOWN
    assert "missing" in diag.lower() or "not provided" in diag.lower()

    res_bool, _ = EvaluatorOperator.evaluate("IS_TRUE", None, True)
    assert res_bool == ConditionOutcome.UNKNOWN

def test_rule_evaluator_dispatch():
    rule = MockRule("PMEGP_AGE", "applicant.age", RuleOperator.GTE, 18, is_mandatory=True)
    
    # Case: PASS
    ctx_pass = {"applicant": {"age": 25}}
    result_pass = DeterministicRuleEvaluator.evaluate_rule(rule, ctx_pass)
    assert result_pass.outcome == ConditionOutcome.PASS
    assert result_pass.actual_value == 25

    # Case: FAIL
    ctx_fail = {"applicant": {"age": 16}}
    result_fail = DeterministicRuleEvaluator.evaluate_rule(rule, ctx_fail)
    assert result_fail.outcome == ConditionOutcome.FAIL

    # Case: UNKNOWN (missing field)
    ctx_unk = {"applicant": {"age": None}}
    result_unk = DeterministicRuleEvaluator.evaluate_rule(rule, ctx_unk)
    assert result_unk.outcome == ConditionOutcome.UNKNOWN
