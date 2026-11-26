import pytest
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


def test_sui_under_18_ineligible():
    scheme = _MockObj(id=3, scheme_code="STAND_UP_INDIA", official_scheme_name="Stand-Up India")
    version = _MockObj(id=1, version_label="v1")
    rules = _build_rules("STAND_UP_INDIA")
    ctx = {
        "applicant": {
            "age": 17,
            "gender": "FEMALE",
            "social_category": "GENERAL",
            "has_prior_default": False,
        },
        "profile": {
            "broad_sector": "MANUFACTURING",
            "is_new_enterprise": True,
            "project_cost_rs": 2500000.0,
            "ownership_form": "PROPRIETARY",
        },
    }
    res = SchemeEvaluator.evaluate_scheme(scheme, version, rules, ctx)
    assert res.status == SchemeEligibilityStatus.INELIGIBLE


def test_sui_prior_default_ineligible():
    scheme = _MockObj(id=3, scheme_code="STAND_UP_INDIA", official_scheme_name="Stand-Up India")
    version = _MockObj(id=1, version_label="v1")
    rules = _build_rules("STAND_UP_INDIA")
    ctx = {
        "applicant": {
            "age": 30,
            "gender": "FEMALE",
            "social_category": "GENERAL",
            "has_prior_default": True,
        },
        "profile": {
            "broad_sector": "SERVICES",
            "is_new_enterprise": True,
            "project_cost_rs": 2500000.0,
            "ownership_form": "PROPRIETARY",
        },
    }
    res = SchemeEvaluator.evaluate_scheme(scheme, version, rules, ctx)
    assert res.status == SchemeEligibilityStatus.INELIGIBLE


def test_sui_non_individual_shareholding_controls():
    scheme = _MockObj(id=3, scheme_code="STAND_UP_INDIA", official_scheme_name="Stand-Up India")
    version = _MockObj(id=1, version_label="v1")
    rules = _build_rules("STAND_UP_INDIA")

    # 1. Missing shareholding/controlling stake -> NEEDS_VERIFICATION
    ctx_missing = {
        "applicant": {"age": 30, "gender": "FEMALE", "social_category": "GENERAL", "has_prior_default": False},
        "profile": {
            "broad_sector": "TRADING",
            "is_new_enterprise": True,
            "project_cost_rs": 2500000.0,
            "ownership_form": "PARTNERSHIP_SAME_HOUSEHOLD",
            "sc_st_woman_shareholding_pct": None,
            "sc_st_woman_controlling_stake": None,
        },
    }
    res_missing = SchemeEvaluator.evaluate_scheme(scheme, version, rules, ctx_missing)
    assert res_missing.status == SchemeEligibilityStatus.NEEDS_VERIFICATION

    # 2. Below 51% shareholding -> INELIGIBLE
    ctx_low = {
        "applicant": {"age": 30, "gender": "FEMALE", "social_category": "GENERAL", "has_prior_default": False},
        "profile": {
            "broad_sector": "TRADING",
            "is_new_enterprise": True,
            "project_cost_rs": 2500000.0,
            "ownership_form": "COMPANY",
            "sc_st_woman_shareholding_pct": 49.0,
            "sc_st_woman_controlling_stake": True,
        },
    }
    res_low = SchemeEvaluator.evaluate_scheme(scheme, version, rules, ctx_low)
    assert res_low.status == SchemeEligibilityStatus.INELIGIBLE

    # 3. >= 51% shareholding AND controlling stake -> ELIGIBLE
    ctx_pass = {
        "applicant": {"age": 30, "gender": "FEMALE", "social_category": "GENERAL", "has_prior_default": False},
        "profile": {
            "broad_sector": "AGRI_ALLIED",
            "is_new_enterprise": True,
            "project_cost_rs": 2500000.0,
            "ownership_form": "PARTNERSHIP",
            "sc_st_woman_shareholding_pct": 51.0,
            "sc_st_woman_controlling_stake": True,
        },
    }
    res_pass = SchemeEvaluator.evaluate_scheme(scheme, version, rules, ctx_pass)
    assert res_pass.status == SchemeEligibilityStatus.ELIGIBLE


def test_pmegp_sector_project_cost_ceiling():
    scheme = _MockObj(id=1, scheme_code="PMEGP", official_scheme_name="PMEGP")
    version = _MockObj(id=1, version_label="v1")
    rules = _build_rules("PMEGP")

    # Rs 30 Lakh in SERVICES exceeds Rs 20 Lakh service cap -> INELIGIBLE
    ctx_srv = {
        "applicant": {"age": 28, "has_prior_govt_subsidy": False},
        "profile": {"broad_sector": "SERVICES", "is_new_enterprise": True, "project_cost_rs": 3000000.0},
    }
    res_srv = SchemeEvaluator.evaluate_scheme(scheme, version, rules, ctx_srv)
    assert res_srv.status == SchemeEligibilityStatus.INELIGIBLE

    # Rs 30 Lakh in MANUFACTURING is within Rs 50 Lakh mfg cap -> ELIGIBLE
    ctx_mfg = {
        "applicant": {"age": 28, "has_prior_govt_subsidy": False, "education_level": "GRADUATE"},
        "profile": {
            "broad_sector": "MANUFACTURING",
            "is_new_enterprise": True,
            "project_cost_rs": 3000000.0,
            "pmegp_activity_category": "MANUFACTURING",
            "pmegp_activity_evidence_verified": True,
        },
    }
    res_mfg = SchemeEvaluator.evaluate_scheme(scheme, version, rules, ctx_mfg)
    assert res_mfg.status == SchemeEligibilityStatus.ELIGIBLE


def test_svanidhi_and_mudra_tarun_missing_guards():
    # PM SVANidhi requires age >= 18
    sv_scheme = _MockObj(id=7, scheme_code="PM_SVANIDHI", official_scheme_name="PM SVANidhi")
    sv_res = SchemeEvaluator.evaluate_scheme(
        sv_scheme,
        _MockObj(id=1, version_label="v1"),
        _build_rules("PM_SVANIDHI"),
        {"applicant": {"age": 16}, "profile": {"is_street_vendor": True}},
    )
    assert sv_res.status == SchemeEligibilityStatus.INELIGIBLE

    # MUDRA Tarun requires non-defaulter status
    tarun_scheme = _MockObj(id=4, scheme_code="MUDRA_TARUN", official_scheme_name="MUDRA Tarun")
    tarun_res = SchemeEvaluator.evaluate_scheme(
        tarun_scheme,
        _MockObj(id=1, version_label="v1"),
        _build_rules("MUDRA_TARUN"),
        {
            "applicant": {"has_prior_default": True},
            "establishment": {"udyam_registered": True},
            "profile": {"term_loan_requested_rs": 800000.0},
        },
    )
    assert tarun_res.status == SchemeEligibilityStatus.INELIGIBLE


def test_sisfs_uses_statutory_age_not_owner_tenure():
    sisfs_scheme = _MockObj(id=11, scheme_code="STARTUP_INDIA_SEED", official_scheme_name="SISFS")
    version = _MockObj(id=1, version_label="v1")
    rules = _build_rules("STARTUP_INDIA_SEED")

    # Even if ASUSE owner tenure is 1.0 yr, missing statutory_enterprise_age_years -> NEEDS_VERIFICATION
    res_missing = SchemeEvaluator.evaluate_scheme(
        sisfs_scheme,
        version,
        rules,
        {"profile": {"tenure_under_current_owner_at_location": 1.0, "statutory_enterprise_age_years": None}},
    )
    assert res_missing.status == SchemeEligibilityStatus.NEEDS_VERIFICATION

    # Statutory incorporation age > 2 years -> INELIGIBLE
    res_old = SchemeEvaluator.evaluate_scheme(
        sisfs_scheme,
        version,
        rules,
        {"profile": {"tenure_under_current_owner_at_location": 1.0, "statutory_enterprise_age_years": 3.0}},
    )
    assert res_old.status == SchemeEligibilityStatus.INELIGIBLE


def test_clcss_general_is_marked_expired():
    clcss = next(s for s in SCHEMES_CATALOGUE if s["scheme_code"] == "CLCSS_TECH")
    assert clcss.get("scheme_status") == "EXPIRED"
