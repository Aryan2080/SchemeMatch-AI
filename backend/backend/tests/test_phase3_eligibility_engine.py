import pytest
from app.models.rule import RuleOperator, RuleCategory
from app.models.profile import Gender, SocialCategory
from app.rules.engine import DeterministicRuleEvaluator, SchemeEvaluator
from app.rules.types import ConditionOutcome, SchemeEligibilityStatus
from app.services.eligibility_service import EligibilityEvaluationService
from backend.tests.test_rule_engine import MockRule
from backend.tests.test_evaluator import MockScheme, MockVersion


def test_stand_up_india_general_male_ineligible():
    """
    STAND-UP INDIA CORRECTNESS TEST:
    General Male applicant fails both SC/ST category and Woman entrepreneur conditions.
    Because SUI_TARGET_BENEFICIARY is a mandatory OR-group, applicant must be INELIGIBLE.
    """
    rules = [
        MockRule(
            "SUI_BENEFICIARY_CATEGORY", "applicant.social_category", "IN", ["SC", "ST"],
            is_mandatory=True, condition_group="SUI_TARGET_BENEFICIARY"
        ),
        MockRule(
            "SUI_WOMAN_ENTREPRENEUR", "applicant.gender", "EQ", "FEMALE",
            is_mandatory=True, condition_group="SUI_TARGET_BENEFICIARY"
        ),
        MockRule(
            "SUI_GREENFIELD_ONLY", "profile.is_new_enterprise", "IS_TRUE", True,
            is_mandatory=True, condition_group=None
        ),
        MockRule(
            "SUI_LOAN_RANGE", "profile.project_cost_rs", "BETWEEN", [1000000.0, 10000000.0],
            is_mandatory=True, condition_group=None
        ),
    ]

    context = {
        "applicant": {
            "gender": "MALE",
            "social_category": "GENERAL",
        },
        "profile": {
            "is_new_enterprise": True,
            "project_cost_rs": 2500000.0,
        },
        "documents": {
            "has_caste_certificate": False,
        }
    }

    summary = SchemeEvaluator.evaluate_scheme(MockScheme(), MockVersion(), rules, context)
    assert summary.status == SchemeEligibilityStatus.INELIGIBLE
    assert summary.failed_count == 2
    assert "SUI_TARGET_BENEFICIARY" in summary.summary_explanation


def test_stand_up_india_sc_male_eligible():
    """
    STAND-UP INDIA CORRECTNESS TEST:
    SC Male applicant with verified caste certificate satisfies the SUI_TARGET_BENEFICIARY OR group.
    """
    rules = [
        MockRule(
            "SUI_BENEFICIARY_CATEGORY", "applicant.social_category", "IN", ["SC", "ST"],
            is_mandatory=True, condition_group="SUI_TARGET_BENEFICIARY"
        ),
        MockRule(
            "SUI_WOMAN_ENTREPRENEUR", "applicant.gender", "EQ", "FEMALE",
            is_mandatory=True, condition_group="SUI_TARGET_BENEFICIARY"
        ),
        MockRule(
            "SUI_GREENFIELD_ONLY", "profile.is_new_enterprise", "IS_TRUE", True,
            is_mandatory=True, condition_group=None
        ),
        MockRule(
            "SUI_LOAN_RANGE", "profile.project_cost_rs", "BETWEEN", [1000000.0, 10000000.0],
            is_mandatory=True, condition_group=None
        ),
    ]

    context = {
        "applicant": {
            "gender": "MALE",
            "social_category": "SC",
            "caste_certificate_verified": True,
        },
        "profile": {
            "is_new_enterprise": True,
            "project_cost_rs": 2500000.0,
        },
        "documents": {
            "has_caste_certificate": True,
        }
    }

    summary = SchemeEvaluator.evaluate_scheme(MockScheme(), MockVersion(), rules, context)
    assert summary.status == SchemeEligibilityStatus.ELIGIBLE


def test_stand_up_india_general_female_eligible():
    """
    STAND-UP INDIA CORRECTNESS TEST:
    General Female applicant satisfies the SUI_TARGET_BENEFICIARY OR group via gender.
    """
    rules = [
        MockRule(
            "SUI_BENEFICIARY_CATEGORY", "applicant.social_category", "IN", ["SC", "ST"],
            is_mandatory=True, condition_group="SUI_TARGET_BENEFICIARY"
        ),
        MockRule(
            "SUI_WOMAN_ENTREPRENEUR", "applicant.gender", "EQ", "FEMALE",
            is_mandatory=True, condition_group="SUI_TARGET_BENEFICIARY"
        ),
        MockRule(
            "SUI_GREENFIELD_ONLY", "profile.is_new_enterprise", "IS_TRUE", True,
            is_mandatory=True, condition_group=None
        ),
        MockRule(
            "SUI_LOAN_RANGE", "profile.project_cost_rs", "BETWEEN", [1000000.0, 10000000.0],
            is_mandatory=True, condition_group=None
        ),
    ]

    context = {
        "applicant": {
            "gender": "FEMALE",
            "social_category": "GENERAL",
        },
        "profile": {
            "is_new_enterprise": True,
            "project_cost_rs": 2500000.0,
        },
        "documents": {
            "has_caste_certificate": False,
        }
    }

    summary = SchemeEvaluator.evaluate_scheme(MockScheme(), MockVersion(), rules, context)
    assert summary.status == SchemeEligibilityStatus.ELIGIBLE


def test_stand_up_india_sc_male_unverified_caste_needs_verification():
    """
    VERIFICATION SAFEGUARD:
    Applicant claims SC category, but has no verified caste certificate.
    Must produce NEEDS_VERIFICATION, never assume eligible.
    """
    rules = [
        MockRule(
            "SUI_BENEFICIARY_CATEGORY", "applicant.social_category", "IN", ["SC", "ST"],
            is_mandatory=True, condition_group="SUI_TARGET_BENEFICIARY"
        ),
        MockRule(
            "SUI_WOMAN_ENTREPRENEUR", "applicant.gender", "EQ", "FEMALE",
            is_mandatory=True, condition_group="SUI_TARGET_BENEFICIARY"
        ),
        MockRule(
            "SUI_GREENFIELD_ONLY", "profile.is_new_enterprise", "IS_TRUE", True,
            is_mandatory=True, condition_group=None
        ),
        MockRule(
            "SUI_LOAN_RANGE", "profile.project_cost_rs", "BETWEEN", [1000000.0, 10000000.0],
            is_mandatory=True, condition_group=None
        ),
    ]

    context = {
        "applicant": {
            "gender": "MALE",
            "social_category": "SC",
            "caste_certificate_verified": False,
        },
        "profile": {
            "is_new_enterprise": True,
            "project_cost_rs": 2500000.0,
        },
        "documents": {
            "has_caste_certificate": False,  # Missing certificate!
        }
    }

    summary = SchemeEvaluator.evaluate_scheme(MockScheme(), MockVersion(), rules, context)
    assert summary.status == SchemeEligibilityStatus.NEEDS_VERIFICATION
    assert "applicant.social_category" in summary.missing_fields


def test_missing_gender_and_social_category_needs_verification():
    """
    Missing demographics on male or undisclosed applicant must yield NEEDS_VERIFICATION.
    """
    rules = [
        MockRule(
            "SUI_BENEFICIARY_CATEGORY", "applicant.social_category", "IN", ["SC", "ST"],
            is_mandatory=True, condition_group="SUI_TARGET_BENEFICIARY"
        ),
        MockRule(
            "SUI_WOMAN_ENTREPRENEUR", "applicant.gender", "EQ", "FEMALE",
            is_mandatory=True, condition_group="SUI_TARGET_BENEFICIARY"
        ),
    ]

    context = {
        "applicant": {
            "gender": "MALE",
            "social_category": None,
        }
    }

    summary = SchemeEvaluator.evaluate_scheme(MockScheme(), MockVersion(), rules, context)
    assert summary.status == SchemeEligibilityStatus.NEEDS_VERIFICATION
    assert "applicant.social_category" in summary.missing_fields


def test_optional_condition_failure_does_not_disqualify():
    """
    An optional condition failing (is_mandatory=False) must not cause INELIGIBLE.
    """
    rules = [
        MockRule("MANDATORY_AGE", "applicant.age", "GTE", 18, is_mandatory=True),
        MockRule("OPTIONAL_EDP", "documents.has_edp_training", "IS_TRUE", True, is_mandatory=False),
    ]

    context = {
        "applicant": {"age": 25},
        "documents": {"has_edp_training": False},
    }

    summary = SchemeEvaluator.evaluate_scheme(MockScheme(), MockVersion(), rules, context)
    assert summary.status == SchemeEligibilityStatus.ELIGIBLE
    assert summary.passed_count == 1
    assert summary.failed_count == 1


def test_optional_condition_cannot_override_failed_mandatory():
    """
    Optional condition passing must NEVER override a failed mandatory condition.
    """
    rules = [
        MockRule("MANDATORY_AGE", "applicant.age", "GTE", 18, is_mandatory=True),
        MockRule("OPTIONAL_EDP", "documents.has_edp_training", "IS_TRUE", True, is_mandatory=False),
    ]

    context = {
        "applicant": {"age": 16},  # Underage!
        "documents": {"has_edp_training": True},  # Optional passes
    }

    summary = SchemeEvaluator.evaluate_scheme(MockScheme(), MockVersion(), rules, context)
    assert summary.status == SchemeEligibilityStatus.INELIGIBLE


def test_numeric_boundaries():
    """
    Tests exact inclusive boundaries and outside conditions for numeric ranges.
    Range: [1000000.0, 10000000.0]
    """
    rule = MockRule("LOAN_RANGE", "profile.project_cost_rs", "BETWEEN", [1000000.0, 10000000.0], is_mandatory=True)

    # 1. Exact lower bound (10 Lakh) -> PASS
    res1 = DeterministicRuleEvaluator.evaluate_rule(rule, {"profile": {"project_cost_rs": 1000000.0}})
    assert res1.outcome == ConditionOutcome.PASS

    # 2. Exact upper bound (1 Crore) -> PASS
    res2 = DeterministicRuleEvaluator.evaluate_rule(rule, {"profile": {"project_cost_rs": 10000000.0}})
    assert res2.outcome == ConditionOutcome.PASS

    # 3. 1 Rupee below lower bound -> FAIL
    res3 = DeterministicRuleEvaluator.evaluate_rule(rule, {"profile": {"project_cost_rs": 999999.0}})
    assert res3.outcome == ConditionOutcome.FAIL

    # 4. 1 Rupee above upper bound -> FAIL
    res4 = DeterministicRuleEvaluator.evaluate_rule(rule, {"profile": {"project_cost_rs": 10000001.0}})
    assert res4.outcome == ConditionOutcome.FAIL

    # 5. Missing value -> UNKNOWN
    res5 = DeterministicRuleEvaluator.evaluate_rule(rule, {"profile": {"project_cost_rs": None}})
    assert res5.outcome == ConditionOutcome.UNKNOWN


def test_cluster_id_has_zero_impact_on_statutory_evaluation():
    """
    MANDATORY GOVERNANCE:
    Cluster membership is non-statutory context and must never alter evaluation status.
    """
    rules = [
        MockRule("STATE_RULE", "establishment.state_code", "EQ", "PB", is_mandatory=True),
        MockRule("AGE_RULE", "applicant.age", "GTE", 18, is_mandatory=True),
    ]

    base_context = {
        "establishment": {"state_code": "PB"},
        "applicant": {"age": 30},
    }

    res_c0 = SchemeEvaluator.evaluate_scheme(MockScheme(), MockVersion(), rules, {**base_context, "cluster": {"cluster_id": 0}})
    res_c1 = SchemeEvaluator.evaluate_scheme(MockScheme(), MockVersion(), rules, {**base_context, "cluster": {"cluster_id": 1}})
    res_c2 = SchemeEvaluator.evaluate_scheme(MockScheme(), MockVersion(), rules, {**base_context, "cluster": {"cluster_id": 2}})

    assert res_c0.status == res_c1.status == res_c2.status == SchemeEligibilityStatus.ELIGIBLE
    assert res_c0.passed_count == res_c1.passed_count == res_c2.passed_count


def test_invalid_rule_operator_handled_safely():
    """
    Rules with invalid or unhandled operators evaluate to UNKNOWN without crashing.
    """
    rule = MockRule("INVALID_OP", "applicant.age", "NONEXISTENT_OPERATOR", 18, is_mandatory=True)
    res = DeterministicRuleEvaluator.evaluate_rule(rule, {"applicant": {"age": 25}})
    assert res.outcome == ConditionOutcome.UNKNOWN
    assert "Unrecognized operator" in res.explanation


def test_api_applicant_kyc_and_live_eligibility_update(api_client, temp_db):
    """
    END-TO-END WORKFLOW INTEGRATION TEST:
    1. Retrieve applicant KYC via API.
    2. Update demographics (General Male -> SC Male -> Female) and observe real-time
       statutory eligibility transition for Stand-Up India in /recommendations.
    """
    session, _ = temp_db
    from app.models.profile import Establishment, EnterpriseProfileVersion, Applicant
    from app.models.scheme import Scheme, SchemeVersion, SchemeStatus
    from app.models.rule import EligibilityRule

    # Create test establishment with a greenfield project cost in SUI range (Rs 25 Lakh)
    est = Establishment(
        id=101,
        establishment_key="09911223344",
        owner_id=1,
        enterprise_name="Pioneer Greenfield Technologies",
        state_code="PB",
    )
    session.add(est)
    session.commit()

    prof = EnterpriseProfileVersion(
        establishment_id=est.id,
        version_number=1,
        broad_sector="MANUFACTURING",
        is_new_enterprise=True,
        project_cost_rs=2500000.0,
        has_caste_certificate=False,
    )
    session.add(prof)
    session.commit()
    est.current_profile_version_id = prof.id
    session.commit()

    # Create Scheme SUI and active version
    scheme = Scheme(
        id=301,
        scheme_code="STAND_UP_INDIA",
        official_scheme_name="Stand-Up India Scheme",
        short_description="Bank loans from 10L to 1Cr for greenfield ventures",
        ministry_department="Department of Financial Services",
        implementing_agency="Banks",
        scheme_level="CENTRAL",
        state_code="ALL",
        target_beneficiary="SC, ST or Women entrepreneurs",
        scheme_category="CREDIT_LOAN",
        benefit_description="Loans up to 1Cr",
        benefit_minimum=1000000.0,
        benefit_maximum=10000000.0,
        application_process="Apply online via Stand-Up Mitra portal",
        application_url="https://www.standupmitra.in",
        official_information_url="https://www.standupmitra.in",
        scheme_status=SchemeStatus.ACTIVE,
    )
    session.add(scheme)
    session.commit()

    ver = SchemeVersion(
        scheme_id=scheme.id,
        version_string="1.0.0",
        is_active=True,
    )
    session.add(ver)
    session.commit()

    # Add SUI rules
    rules = [
        EligibilityRule(
            scheme_version_id=ver.id,
            rule_code="SUI_BENEFICIARY_CATEGORY",
            rule_name="Target Beneficiary (SC or ST)",
            rule_category=RuleCategory.OWNERSHIP,
            field_path="applicant.social_category",
            operator=RuleOperator.IN,
            target_value=["SC", "ST"],
            is_mandatory=True,
            condition_group="SUI_TARGET_BENEFICIARY",
            official_source_citation="SUI Guidelines 2.1",
            rule_description="SC/ST or woman",
            failure_message="Not SC/ST",
            pass_message="SC/ST passed",
            unknown_message="Category needed",
            is_active=True,
        ),
        EligibilityRule(
            scheme_version_id=ver.id,
            rule_code="SUI_WOMAN_ENTREPRENEUR",
            rule_name="Woman Entrepreneur Condition",
            rule_category=RuleCategory.OWNERSHIP,
            field_path="applicant.gender",
            operator=RuleOperator.EQ,
            target_value="FEMALE",
            is_mandatory=True,
            condition_group="SUI_TARGET_BENEFICIARY",
            official_source_citation="SUI Guidelines 2.1",
            rule_description="Woman entrepreneur",
            failure_message="Not female",
            pass_message="Woman entrepreneur passed",
            unknown_message="Gender needed",
            is_active=True,
        ),
        EligibilityRule(
            scheme_version_id=ver.id,
            rule_code="SUI_GREENFIELD_ONLY",
            rule_name="Greenfield Unit Requirement",
            rule_category=RuleCategory.ENTERPRISE_STAGE,
            field_path="profile.is_new_enterprise",
            operator=RuleOperator.IS_TRUE,
            target_value=True,
            is_mandatory=True,
            condition_group=None,
            official_source_citation="SUI Guidelines 2.2",
            rule_description="Greenfield required",
            failure_message="Not greenfield",
            pass_message="Greenfield passed",
            unknown_message="Greenfield needed",
            is_active=True,
        ),
        EligibilityRule(
            scheme_version_id=ver.id,
            rule_code="SUI_LOAN_RANGE",
            rule_name="Loan Requirement Bracket",
            rule_category=RuleCategory.FINANCIAL_PROJECT_COST,
            field_path="profile.project_cost_rs",
            operator=RuleOperator.BETWEEN,
            target_value=[1000000.0, 10000000.0],
            is_mandatory=True,
            condition_group=None,
            official_source_citation="SUI Guidelines 2.3",
            rule_description="Between 10L and 1Cr",
            failure_message="Cost out of bounds",
            pass_message="Cost in bounds",
            unknown_message="Cost needed",
            is_active=True,
        ),
    ]
    for r in rules:
        session.add(r)
    session.commit()

    # Step A: No applicant attached yet -> Needs verification
    resp_init = api_client.get(f"/api/eligibility/recommendations/{est.id}")
    assert resp_init.status_code == 200
    cards_init = resp_init.json()
    sui_card = next(c for c in cards_init if c["scheme_code"] == "STAND_UP_INDIA")
    assert sui_card["status"] == "NEEDS_VERIFICATION"

    # Step B: Attach General Male applicant via API -> Must become INELIGIBLE
    update_payload = {
        "full_name": "Vikram Sharma",
        "age": 35,
        "gender": "MALE",
        "social_category": "GENERAL",
        "caste_certificate_verified": False,
    }
    resp_put = api_client.put(f"/api/profiles/by-key/{est.establishment_key}/applicant", json=update_payload)
    assert resp_put.status_code == 200
    app_data = resp_put.json()
    assert app_data["full_name"] == "Vikram Sharma"
    assert app_data["gender"] == "MALE"
    assert app_data["social_category"] == "GENERAL"

    # Verify recommendations reflect INELIGIBLE for General Male
    resp_rec1 = api_client.get(f"/api/eligibility/recommendations/{est.id}")
    assert resp_rec1.status_code == 200
    cards1 = resp_rec1.json()
    sui_card1 = next(c for c in cards1 if c["scheme_code"] == "STAND_UP_INDIA")
    assert sui_card1["status"] == "INELIGIBLE"
    assert "SUI_TARGET_BENEFICIARY" in sui_card1["summary_explanation"]

    # Step C: Update to SC Male with verified caste certificate -> Must become ELIGIBLE
    update_payload_sc = {
        "full_name": "Vikram Sharma",
        "age": 35,
        "gender": "MALE",
        "social_category": "SC",
        "caste_certificate_verified": True,
    }
    # Also set profile document flag to True
    prof.has_caste_certificate = True
    session.commit()

    resp_put2 = api_client.put(f"/api/profiles/by-key/{est.establishment_key}/applicant", json=update_payload_sc)
    assert resp_put2.status_code == 200

    resp_rec2 = api_client.get(f"/api/eligibility/recommendations/{est.id}")
    cards2 = resp_rec2.json()
    sui_card2 = next(c for c in cards2 if c["scheme_code"] == "STAND_UP_INDIA")
    assert sui_card2["status"] == "ELIGIBLE"

    # Step D: Update to General Female applicant -> Must become ELIGIBLE
    update_payload_fem = {
        "full_name": "Pooja Sharma",
        "age": 32,
        "gender": "FEMALE",
        "social_category": "GENERAL",
        "caste_certificate_verified": False,
    }
    resp_put3 = api_client.put(f"/api/profiles/{est.id}/applicant", json=update_payload_fem)
    assert resp_put3.status_code == 200

    resp_rec3 = api_client.get(f"/api/eligibility/recommendations/{est.id}")
    cards3 = resp_rec3.json()
    sui_card3 = next(c for c in cards3 if c["scheme_code"] == "STAND_UP_INDIA")
    assert sui_card3["status"] == "ELIGIBLE"

