from datetime import date, timedelta
from app.rules.engine import SchemeEvaluator
from app.rules.types import SchemeEligibilityStatus
from app.seed.schemes_data import SCHEMES_CATALOGUE
from app.seed.rules_data import SCHEME_RULES_MAP


class _MockObj:
    def __init__(self, **kwargs):
        for k, v in kwargs.items():
            setattr(self, k, v)


def _build_rules(scheme_code: str):
    return [
        _MockObj(id=idx + 1, **r)
        for idx, r in enumerate(SCHEME_RULES_MAP[scheme_code])
    ]


def test_clcss_expired_and_sclcss_active():
    clcss = next(s for s in SCHEMES_CATALOGUE if s["scheme_code"] == "CLCSS_TECH")
    sclcss = next(s for s in SCHEMES_CATALOGUE if s["scheme_code"] == "SCLCSS_SC_ST")
    assert clcss["scheme_status"] == "EXPIRED"
    assert sclcss["scheme_status"] == "ACTIVE"


def test_sclcss_trading_excluded_and_no_asuse_asset_inference():
    scheme = _MockObj(id=19, scheme_code="SCLCSS_SC_ST", official_scheme_name="SCLCSS")
    ver = _MockObj(id=1, version_string="1.0.0")
    rules = _build_rules("SCLCSS_SC_ST")

    # 1. Pure trading is excluded -> INELIGIBLE
    ctx_trading = {
        "applicant": {"social_category": "SC", "caste_certificate_verified": True},
        "establishment": {"udyam_registered": True},
        "profile": {
            "broad_sector": "TRADING",
            "ownership_form": "PROPRIETARY",
            "term_loan_requested_rs": 500000.0,
            "plant_machinery_investment_rs": 500000.0,
            "is_new_machinery_for_sclcss": True,
        },
    }
    assert SchemeEvaluator.evaluate_scheme(scheme, ver, rules, ctx_trading).status == SchemeEligibilityStatus.INELIGIBLE

    # 2. ASUSE fixed_assets_owned_market_value_rs present, but plant_machinery_investment_rs is None -> NEEDS_VERIFICATION
    ctx_no_pm = {
        "applicant": {"social_category": "SC", "caste_certificate_verified": True},
        "establishment": {"udyam_registered": True},
        "profile": {
            "broad_sector": "MANUFACTURING",
            "ownership_form": "PROPRIETARY",
            "term_loan_requested_rs": 500000.0,
            "fixed_assets_owned_market_value_rs": 1200000.0,
            "plant_machinery_investment_rs": None,
            "is_new_machinery_for_sclcss": True,
        },
    }
    assert SchemeEvaluator.evaluate_scheme(scheme, ver, rules, ctx_no_pm).status == SchemeEligibilityStatus.NEEDS_VERIFICATION

    # 3. Second-hand machinery -> INELIGIBLE
    ctx_old_mach = {
        "applicant": {"social_category": "ST", "caste_certificate_verified": True},
        "establishment": {"udyam_registered": True},
        "profile": {
            "broad_sector": "SERVICES",
            "ownership_form": "PROPRIETARY",
            "term_loan_requested_rs": 500000.0,
            "plant_machinery_investment_rs": 600000.0,
            "is_new_machinery_for_sclcss": False,
        },
    }
    assert SchemeEvaluator.evaluate_scheme(scheme, ver, rules, ctx_old_mach).status == SchemeEligibilityStatus.INELIGIBLE

    # 4. All valid -> ELIGIBLE
    ctx_valid = {
        "applicant": {"social_category": "SC", "caste_certificate_verified": True},
        "establishment": {"udyam_registered": True},
        "profile": {
            "broad_sector": "MANUFACTURING",
            "ownership_form": "PROPRIETARY",
            "term_loan_requested_rs": 500000.0,
            "plant_machinery_investment_rs": 600000.0,
            "is_new_machinery_for_sclcss": True,
        },
    }
    assert SchemeEvaluator.evaluate_scheme(scheme, ver, rules, ctx_valid).status == SchemeEligibilityStatus.ELIGIBLE


def test_pmegp_conditional_education_and_negative_list():
    scheme = _MockObj(id=1, scheme_code="PMEGP", official_scheme_name="PMEGP")
    ver = _MockObj(id=1, version_string="1.0.0")
    rules = _build_rules("PMEGP")

    # 1. Mfg <= Rs 10L with PRIMARY education -> ELIGIBLE
    ctx_mfg_low = {
        "applicant": {"age": 25, "has_prior_govt_subsidy": False, "education_level": "PRIMARY"},
        "profile": {
            "broad_sector": "MANUFACTURING",
            "is_new_enterprise": True,
            "project_cost_rs": 900000.0,
            "pmegp_activity_category": "MANUFACTURING",
            "pmegp_activity_evidence_verified": True,
        },
    }
    assert SchemeEvaluator.evaluate_scheme(scheme, ver, rules, ctx_mfg_low).status == SchemeEligibilityStatus.ELIGIBLE

    # 2. Mfg > Rs 10L with PRIMARY education -> INELIGIBLE
    ctx_mfg_high_fail = {
        "applicant": {"age": 25, "has_prior_govt_subsidy": False, "education_level": "PRIMARY"},
        "profile": {
            "broad_sector": "MANUFACTURING",
            "is_new_enterprise": True,
            "project_cost_rs": 1200000.0,
            "pmegp_activity_category": "MANUFACTURING",
            "pmegp_activity_evidence_verified": True,
        },
    }
    assert SchemeEvaluator.evaluate_scheme(scheme, ver, rules, ctx_mfg_high_fail).status == SchemeEligibilityStatus.INELIGIBLE

    # 3. Services <= Rs 5L with ILLITERATE -> ELIGIBLE
    ctx_srv_low = {
        "applicant": {"age": 25, "has_prior_govt_subsidy": False, "education_level": "ILLITERATE"},
        "profile": {
            "broad_sector": "SERVICES",
            "is_new_enterprise": True,
            "project_cost_rs": 500000.0,
            "pmegp_activity_category": "SERVICES",
            "pmegp_activity_evidence_verified": True,
        },
    }
    assert SchemeEvaluator.evaluate_scheme(scheme, ver, rules, ctx_srv_low).status == SchemeEligibilityStatus.ELIGIBLE

    # 4. Services > Rs 5L with ILLITERATE -> INELIGIBLE; with 8TH_PASS -> ELIGIBLE
    ctx_srv_high_fail = {
        "applicant": {"age": 25, "has_prior_govt_subsidy": False, "education_level": "ILLITERATE"},
        "profile": {
            "broad_sector": "SERVICES",
            "is_new_enterprise": True,
            "project_cost_rs": 700000.0,
            "pmegp_activity_category": "SERVICES",
            "pmegp_activity_evidence_verified": True,
        },
    }
    assert SchemeEvaluator.evaluate_scheme(scheme, ver, rules, ctx_srv_high_fail).status == SchemeEligibilityStatus.INELIGIBLE

    ctx_srv_high_pass = {
        "applicant": {"age": 25, "has_prior_govt_subsidy": False, "education_level": "8TH_PASS"},
        "profile": {
            "broad_sector": "SERVICES",
            "is_new_enterprise": True,
            "project_cost_rs": 700000.0,
            "pmegp_activity_category": "SERVICES",
            "pmegp_activity_evidence_verified": True,
        },
    }
    assert SchemeEvaluator.evaluate_scheme(scheme, ver, rules, ctx_srv_high_pass).status == SchemeEligibilityStatus.ELIGIBLE

    # 5. Negative list activity -> INELIGIBLE; missing -> NEEDS_VERIFICATION
    ctx_neg = {
        "applicant": {"age": 25, "has_prior_govt_subsidy": False, "education_level": "8TH_PASS"},
        "profile": {
            "broad_sector": "SERVICES",
            "is_new_enterprise": True,
            "project_cost_rs": 400000.0,
            "is_pmegp_negative_list_activity": True,
        },
    }
    assert SchemeEvaluator.evaluate_scheme(scheme, ver, rules, ctx_neg).status == SchemeEligibilityStatus.INELIGIBLE


def test_mudra_tarun_plus_repayment_history():
    scheme = _MockObj(id=20, scheme_code="MUDRA_TARUN_PLUS", official_scheme_name="MUDRA Tarun Plus")
    ver = _MockObj(id=1, version_string="1.0.0")
    rules = _build_rules("MUDRA_TARUN_PLUS")

    # 1. Missing repayment history (even when has_prior_default=False) -> NEEDS_VERIFICATION
    ctx_missing = {
        "applicant": {"has_prior_default": False, "has_repaid_prior_tarun_loan": None},
        "establishment": {"udyam_registered": True},
        "profile": {"term_loan_requested_rs": 1500000.0},
    }
    assert SchemeEvaluator.evaluate_scheme(scheme, ver, rules, ctx_missing).status == SchemeEligibilityStatus.NEEDS_VERIFICATION

    # 2. No prior Tarun loan repaid -> INELIGIBLE
    ctx_false = {
        "applicant": {"has_prior_default": False, "has_repaid_prior_tarun_loan": False},
        "establishment": {"udyam_registered": True},
        "profile": {"term_loan_requested_rs": 1500000.0},
    }
    assert SchemeEvaluator.evaluate_scheme(scheme, ver, rules, ctx_false).status == SchemeEligibilityStatus.INELIGIBLE

    # 3. Prior Tarun loan repaid and valid amount -> ELIGIBLE
    ctx_pass = {
        "applicant": {"has_prior_default": False, "has_repaid_prior_tarun_loan": True},
        "establishment": {"udyam_registered": True},
        "profile": {"term_loan_requested_rs": 1500000.0},
    }
    assert SchemeEvaluator.evaluate_scheme(scheme, ver, rules, ctx_pass).status == SchemeEligibilityStatus.ELIGIBLE


def test_sisfs_complete_eligibility_and_missing_fields():
    scheme = _MockObj(id=11, scheme_code="STARTUP_INDIA_SEED", official_scheme_name="SISFS")
    ver = _MockObj(id=1, version_string="1.0.0")
    rules = _build_rules("STARTUP_INDIA_SEED")

    recent_inc_date = (date.today() - timedelta(days=365)).isoformat()
    old_inc_date = (date.today() - timedelta(days=900)).isoformat()

    # 1. Missing DPIIT recognition -> NEEDS_VERIFICATION
    ctx_missing = {
        "profile": {
            "dpiit_recognized": None,
            "dpiit_recognition_number": None,
            "legal_entity_structure": "PRIVATE_LIMITED",
            "incorporation_date": recent_inc_date,
            "indian_promoter_shareholding_pct": 80.0,
            "prior_govt_monetary_support_rs": 0.0,
        }
    }
    assert SchemeEvaluator.evaluate_scheme(scheme, ver, rules, ctx_missing).status == SchemeEligibilityStatus.NEEDS_VERIFICATION

    # 2. Proprietorship -> INELIGIBLE
    ctx_prop = {
        "profile": {
            "dpiit_recognized": True,
            "dpiit_recognition_number": "DIPP12345",
            "legal_entity_structure": "PROPRIETORSHIP",
            "incorporation_date": recent_inc_date,
            "indian_promoter_shareholding_pct": 100.0,
            "prior_govt_monetary_support_rs": 0.0,
        }
    }
    assert SchemeEvaluator.evaluate_scheme(scheme, ver, rules, ctx_prop).status == SchemeEligibilityStatus.INELIGIBLE

    # 3. Prior govt support > Rs 10L -> INELIGIBLE
    ctx_support = {
        "profile": {
            "dpiit_recognized": True,
            "dpiit_recognition_number": "DIPP12345",
            "legal_entity_structure": "LLP",
            "incorporation_date": recent_inc_date,
            "indian_promoter_shareholding_pct": 60.0,
            "prior_govt_monetary_support_rs": 1200000.0,
        }
    }
    assert SchemeEvaluator.evaluate_scheme(scheme, ver, rules, ctx_support).status == SchemeEligibilityStatus.INELIGIBLE

    # 4. Incorporation > 2 years (even if ASUSE tenure_under_current_owner_at_location=1.0) -> INELIGIBLE
    ctx_old = {
        "profile": {
            "dpiit_recognized": True,
            "dpiit_recognition_number": "DIPP12345",
            "legal_entity_structure": "PRIVATE_LIMITED",
            "incorporation_date": old_inc_date,
            "tenure_under_current_owner_at_location": 1.0,
            "indian_promoter_shareholding_pct": 60.0,
            "prior_govt_monetary_support_rs": 200000.0,
        }
    }
    assert SchemeEvaluator.evaluate_scheme(scheme, ver, rules, ctx_old).status == SchemeEligibilityStatus.INELIGIBLE

    # 5. All valid -> ELIGIBLE
    ctx_valid = {
        "profile": {
            "dpiit_recognized": True,
            "dpiit_recognition_number": "DIPP12345",
            "legal_entity_structure": "PRIVATE_LIMITED",
            "incorporation_date": recent_inc_date,
            "indian_promoter_shareholding_pct": 75.0,
            "prior_govt_monetary_support_rs": 200000.0,
        }
    }
    assert SchemeEvaluator.evaluate_scheme(scheme, ver, rules, ctx_valid).status == SchemeEligibilityStatus.ELIGIBLE
