from datetime import date, timedelta
from app.rules.engine import SchemeEvaluator
from app.rules.types import SchemeEligibilityStatus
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


# ---------------------------------------------------------------------------
# 1. SCLCSS Mixed-Activity & Dedicated SC/ST Ownership Tests
# ---------------------------------------------------------------------------

def test_sclcss_mixed_activities_and_sectors():
    scheme = _MockObj(id=19, scheme_code="SCLCSS_SC_ST", official_scheme_name="SCLCSS")
    ver = _MockObj(id=1, version_string="1.0.0")
    rules = _build_rules("SCLCSS_SC_ST")

    base_app = {"social_category": "SC", "caste_certificate_verified": True}
    base_est = {"udyam_registered": True}
    base_prof = {
        "ownership_form": "PROPRIETARY",
        "term_loan_requested_rs": 800000.0,
        "plant_machinery_investment_rs": 800000.0,
        "is_new_machinery_for_sclcss": True,
    }

    # Manufacturing only -> ELIGIBLE
    res_mfg = SchemeEvaluator.evaluate_scheme(
        scheme, ver, rules,
        {"applicant": base_app, "establishment": base_est, "profile": {**base_prof, "broad_sector": "MANUFACTURING"}},
    )
    assert res_mfg.status == SchemeEligibilityStatus.ELIGIBLE

    # Service only -> ELIGIBLE
    res_srv = SchemeEvaluator.evaluate_scheme(
        scheme, ver, rules,
        {"applicant": base_app, "establishment": base_est, "profile": {**base_prof, "broad_sector": "SERVICES"}},
    )
    assert res_srv.status == SchemeEligibilityStatus.ELIGIBLE

    # Trading only -> INELIGIBLE
    res_trd = SchemeEvaluator.evaluate_scheme(
        scheme, ver, rules,
        {"applicant": base_app, "establishment": base_est, "profile": {**base_prof, "broad_sector": "TRADING"}},
    )
    assert res_trd.status == SchemeEligibilityStatus.INELIGIBLE

    # Mixed + major activity MANUFACTURING + verified undertaking -> ELIGIBLE
    res_mix_ok = SchemeEvaluator.evaluate_scheme(
        scheme, ver, rules,
        {
            "applicant": base_app,
            "establishment": base_est,
            "profile": {
                **base_prof,
                "broad_sector": "MIXED",
                "sclcss_major_activity": "MANUFACTURING",
                "sclcss_mixed_activity_undertaking_verified": True,
            },
        },
    )
    assert res_mix_ok.status == SchemeEligibilityStatus.ELIGIBLE

    # Mixed without undertaking -> NEEDS_VERIFICATION
    res_mix_unk = SchemeEvaluator.evaluate_scheme(
        scheme, ver, rules,
        {
            "applicant": base_app,
            "establishment": base_est,
            "profile": {
                **base_prof,
                "broad_sector": "MIXED",
                "sclcss_major_activity": "SERVICES",
                "sclcss_mixed_activity_undertaking_verified": None,
            },
        },
    )
    assert res_mix_unk.status == SchemeEligibilityStatus.NEEDS_VERIFICATION

    # Mixed with TRADING as major activity -> INELIGIBLE
    res_mix_trd = SchemeEvaluator.evaluate_scheme(
        scheme, ver, rules,
        {
            "applicant": base_app,
            "establishment": base_est,
            "profile": {
                **base_prof,
                "broad_sector": "MIXED",
                "sclcss_major_activity": "TRADING",
                "sclcss_mixed_activity_undertaking_verified": True,
            },
        },
    )
    assert res_mix_trd.status == SchemeEligibilityStatus.INELIGIBLE


def test_sclcss_dedicated_sc_st_ownership_never_uses_woman_general():
    scheme = _MockObj(id=19, scheme_code="SCLCSS_SC_ST", official_scheme_name="SCLCSS")
    ver = _MockObj(id=1, version_string="1.0.0")
    rules = _build_rules("SCLCSS_SC_ST")

    base_est = {"udyam_registered": True}
    base_prof = {
        "broad_sector": "MANUFACTURING",
        "ownership_form": "PARTNERSHIP",
        "term_loan_requested_rs": 800000.0,
        "plant_machinery_investment_rs": 800000.0,
        "is_new_machinery_for_sclcss": True,
    }

    # 1. Woman-General (100% sc_st_woman_shareholding_pct) is NOT SC/ST ownership -> INELIGIBLE
    res_woman_gen = SchemeEvaluator.evaluate_scheme(
        scheme, ver, rules,
        {
            "applicant": {"social_category": "GENERAL", "gender": "FEMALE", "caste_certificate_verified": False},
            "establishment": base_est,
            "profile": {
                **base_prof,
                "sc_st_woman_shareholding_pct": 100.0,
                "sc_st_woman_controlling_stake": True,
                "sc_st_shareholding_pct": 0.0,
                "sc_st_controlling_stake": False,
                "sc_st_ownership_evidence_verified": True,
            },
        },
    )
    assert res_woman_gen.status == SchemeEligibilityStatus.INELIGIBLE

    # 2. Non-individual SC/ST below 51% -> INELIGIBLE
    res_below = SchemeEvaluator.evaluate_scheme(
        scheme, ver, rules,
        {
            "applicant": {"social_category": "SC", "caste_certificate_verified": True},
            "establishment": base_est,
            "profile": {
                **base_prof,
                "sc_st_shareholding_pct": 49.0,
                "sc_st_controlling_stake": True,
                "sc_st_ownership_evidence_verified": True,
            },
        },
    )
    assert res_below.status == SchemeEligibilityStatus.INELIGIBLE

    # 3. Missing ownership evidence -> NEEDS_VERIFICATION
    res_unverified = SchemeEvaluator.evaluate_scheme(
        scheme, ver, rules,
        {
            "applicant": {"social_category": "SC", "caste_certificate_verified": True},
            "establishment": base_est,
            "profile": {
                **base_prof,
                "sc_st_shareholding_pct": 60.0,
                "sc_st_controlling_stake": True,
                "sc_st_ownership_evidence_verified": None,
            },
        },
    )
    assert res_unverified.status == SchemeEligibilityStatus.NEEDS_VERIFICATION

    # 4. Verified 51% SC/ST ownership and control -> ELIGIBLE
    res_ok = SchemeEvaluator.evaluate_scheme(
        scheme, ver, rules,
        {
            "applicant": {"social_category": "ST", "caste_certificate_verified": True},
            "establishment": base_est,
            "profile": {
                **base_prof,
                "sc_st_shareholding_pct": 51.0,
                "sc_st_controlling_stake": True,
                "sc_st_ownership_evidence_verified": True,
            },
        },
    )
    assert res_ok.status == SchemeEligibilityStatus.ELIGIBLE


# ---------------------------------------------------------------------------
# 2. PMEGP Structured Activity & Trading Exceptions Tests
# ---------------------------------------------------------------------------

def test_pmegp_structured_activity_and_retail_exceptions():
    scheme = _MockObj(id=1, scheme_code="PMEGP", official_scheme_name="PMEGP")
    ver = _MockObj(id=1, version_string="1.0.0")
    rules = _build_rules("PMEGP")

    base_app = {"age": 30, "has_prior_govt_subsidy": False, "education_level": "10TH_PASS"}

    # 1. Explicit negative-list activity -> INELIGIBLE
    res_neg = SchemeEvaluator.evaluate_scheme(
        scheme, ver, rules,
        {
            "applicant": base_app,
            "profile": {
                "broad_sector": "MANUFACTURING",
                "is_new_enterprise": True,
                "project_cost_rs": 800000.0,
                "pmegp_activity_category": "PROHIBITED_NEGATIVE_LIST",
                "pmegp_activity_evidence_verified": True,
            },
        },
    )
    assert res_neg.status == SchemeEligibilityStatus.INELIGIBLE

    # 2. Unknown / unverified activity evidence -> NEEDS_VERIFICATION
    res_unk = SchemeEvaluator.evaluate_scheme(
        scheme, ver, rules,
        {
            "applicant": base_app,
            "profile": {
                "broad_sector": "MANUFACTURING",
                "is_new_enterprise": True,
                "project_cost_rs": 800000.0,
                "pmegp_activity_category": "MANUFACTURING",
                "pmegp_activity_evidence_verified": None,
            },
        },
    )
    assert res_unk.status == SchemeEligibilityStatus.NEEDS_VERIFICATION

    # 3. Retail exception in NER (with verification & <= Rs 20L) -> ELIGIBLE
    res_ner = SchemeEvaluator.evaluate_scheme(
        scheme, ver, rules,
        {
            "applicant": base_app,
            "profile": {
                "broad_sector": "TRADING",
                "is_new_enterprise": True,
                "project_cost_rs": 1500000.0,
                "pmegp_activity_category": "RETAIL_TRADING",
                "pmegp_is_retail_outlet": True,
                "pmegp_qualifying_region_exception": "NER",
                "pmegp_activity_evidence_verified": True,
            },
        },
    )
    assert res_ner.status == SchemeEligibilityStatus.ELIGIBLE

    # 4. Retail exception for KVIC/SFURTI products -> ELIGIBLE
    res_kvic = SchemeEvaluator.evaluate_scheme(
        scheme, ver, rules,
        {
            "applicant": base_app,
            "profile": {
                "broad_sector": "TRADING",
                "is_new_enterprise": True,
                "project_cost_rs": 400000.0,
                "pmegp_activity_category": "RETAIL_TRADING",
                "pmegp_is_retail_outlet": True,
                "pmegp_sells_kvic_sfurti_products": True,
                "pmegp_activity_evidence_verified": True,
            },
        },
    )
    assert res_kvic.status == SchemeEligibilityStatus.ELIGIBLE

    # 5. Mfg/service-backed retail outlet -> ELIGIBLE
    res_fac = SchemeEvaluator.evaluate_scheme(
        scheme, ver, rules,
        {
            "applicant": base_app,
            "profile": {
                "broad_sector": "TRADING",
                "is_new_enterprise": True,
                "project_cost_rs": 600000.0,
                "pmegp_activity_category": "RETAIL_TRADING",
                "pmegp_is_retail_outlet": True,
                "pmegp_backed_by_mfg_service": True,
                "pmegp_activity_evidence_verified": True,
            },
        },
    )
    assert res_fac.status == SchemeEligibilityStatus.ELIGIBLE

    # 6. Retail outlet WITHOUT qualifying exception -> INELIGIBLE
    res_no_exc = SchemeEvaluator.evaluate_scheme(
        scheme, ver, rules,
        {
            "applicant": base_app,
            "profile": {
                "broad_sector": "TRADING",
                "is_new_enterprise": True,
                "project_cost_rs": 600000.0,
                "pmegp_activity_category": "RETAIL_TRADING",
                "pmegp_is_retail_outlet": True,
                "pmegp_qualifying_region_exception": "NONE",
                "pmegp_sells_kvic_sfurti_products": False,
                "pmegp_backed_by_mfg_service": False,
                "pmegp_activity_evidence_verified": True,
            },
        },
    )
    assert res_no_exc.status == SchemeEligibilityStatus.INELIGIBLE

    # 7. Retail outlet with exception exceeding Rs 20L cap -> INELIGIBLE
    res_cap = SchemeEvaluator.evaluate_scheme(
        scheme, ver, rules,
        {
            "applicant": base_app,
            "profile": {
                "broad_sector": "TRADING",
                "is_new_enterprise": True,
                "project_cost_rs": 2200000.0,
                "pmegp_activity_category": "RETAIL_TRADING",
                "pmegp_is_retail_outlet": True,
                "pmegp_sells_kvic_sfurti_products": True,
                "pmegp_activity_evidence_verified": True,
            },
        },
    )
    assert res_cap.status == SchemeEligibilityStatus.INELIGIBLE


# ---------------------------------------------------------------------------
# 3. SISFS Statutory vs Incubator Selection Separation Tests
# ---------------------------------------------------------------------------

def test_sisfs_statutory_vs_incubator_separation():
    scheme = _MockObj(id=11, scheme_code="STARTUP_INDIA_SEED", official_scheme_name="Startup India Seed Fund Scheme")
    ver = _MockObj(id=1, version_string="1.0.0")
    rules = _build_rules("STARTUP_INDIA_SEED")

    recent_inc = (date.today() - timedelta(days=200)).isoformat()
    res = SchemeEvaluator.evaluate_scheme(
        scheme, ver, rules,
        {
            "profile": {
                "dpiit_recognized": True,
                "dpiit_recognition_number": "DIPP99887",
                "legal_entity_structure": "PRIVATE_LIMITED",
                "incorporation_date": recent_inc,
                "indian_promoter_shareholding_pct": 85.0,
                "prior_govt_monetary_support_rs": 0.0,
            }
        },
    )
    assert res.status == SchemeEligibilityStatus.ELIGIBLE
    assert res.statutory_eligibility == "PASS"
    assert res.incubator_assessment_status == "NOT_ASSESSED"
    assert len(res.incubator_assessment_dimensions) == 7
    assert "incubator evaluation and selection remain separate" in res.summary_explanation.lower()


# ---------------------------------------------------------------------------
# 4. API Partial KYC Update, Preservation & Validation Error Tests
# ---------------------------------------------------------------------------

def test_api_partial_profile_kyc_preserves_existing_data(api_client, temp_db):
    session, _ = temp_db
    from app.models.profile import Establishment, EnterpriseProfileVersion, Applicant

    est = Establishment(
        id=202,
        establishment_key="09999888877",
        owner_id=1,
        enterprise_name="Kaveri Agro Tech",
        state_code="KA",
        udyam_registered=True,
    )
    session.add(est)
    session.commit()

    prof = EnterpriseProfileVersion(
        establishment_id=est.id,
        version_number=1,
        broad_sector="MANUFACTURING",
        is_new_enterprise=True,
        receipts_component_sum_rs=450000.0,
        cluster_id=2,
        cluster_name="Cluster 2: Emerging Urban Services",
    )
    session.add(prof)
    session.commit()
    est.current_profile_version_id = prof.id

    app = Applicant(
        establishment_id=est.id,
        full_name="Ananya Rao",
        age=29,
        has_repaid_prior_tarun_loan=None,
    )
    session.add(app)
    session.commit()

    # 1. Partial PATCH updating only DPIIT fields preserves ASUSE receipts and ML cluster
    resp = api_client.patch(
        f"/api/profiles/{est.id}/active-profile",
        json={"dpiit_recognized": True, "dpiit_recognition_number": "DIPP55443"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["dpiit_recognized"] is True
    assert body["dpiit_recognition_number"] == "DIPP55443"
    assert body["receipts_component_sum_rs"] == 450000.0
    assert body["cluster_id"] == 2
    assert body["cluster_name"] == "Cluster 2: Emerging Urban Services"

    # 2. Unknown applicant field remains None (not silently converted to False)
    app_resp = api_client.get(f"/api/profiles/{est.id}/applicant")
    assert app_resp.status_code == 200
    assert app_resp.json()["has_repaid_prior_tarun_loan"] is None

    # 3. Validation error (>100% shareholding) returns 422
    bad_resp = api_client.patch(
        f"/api/profiles/{est.id}/active-profile",
        json={"sc_st_shareholding_pct": 150.0},
    )
    assert bad_resp.status_code == 422
