from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from app.models.profile import Establishment, Applicant, EnterpriseProfileVersion
from app.models.scheme import Scheme, SchemeVersion, SchemeStatus
from app.models.rule import EligibilityRule
from app.models.evaluation import EligibilityEvaluation, ConditionResult, EvaluationStatus, ConditionOutcome
from app.rules.engine import SchemeEvaluator
from app.rules.types import SchemeEvaluationSummary, SchemeEligibilityStatus
from app.schemas.evaluation import SchemeRecommendationCard

class EligibilityEvaluationService:

    @staticmethod
    def build_unified_context(db: Session, establishment_id: int) -> Dict[str, Any]:
        """
        Assembles a comprehensive, typed dictionary from Establishment, Applicant,
        and current EnterpriseProfileVersion for deterministic rule execution.
        """
        establishment = db.query(Establishment).filter(Establishment.id == establishment_id).first()
        if not establishment:
            raise ValueError(f"Establishment with id {establishment_id} not found.")

        applicant = db.query(Applicant).filter(Applicant.establishment_id == establishment_id).first()

        # Find active profile version
        profile = None
        if establishment.current_profile_version_id:
            profile = db.query(EnterpriseProfileVersion).filter(
                EnterpriseProfileVersion.id == establishment.current_profile_version_id
            ).first()

        if not profile:
            # Fallback to latest version
            profile = db.query(EnterpriseProfileVersion).filter(
                EnterpriseProfileVersion.establishment_id == establishment_id
            ).order_by(EnterpriseProfileVersion.version_number.desc()).first()

        # Build Establishment Dictionary
        est_dict = {
            "enterprise_name": establishment.enterprise_name,
            "state_code": establishment.state_code,
            "district": establishment.district,
            "location_type": establishment.location_type.value if hasattr(establishment.location_type, "value") else establishment.location_type,
            "is_ner_or_hilly": establishment.is_ner_or_hilly,
            "is_aspirational_district": establishment.is_aspirational_district,
            "udyam_registered": establishment.udyam_registered,
            "udyam_registration_number": establishment.udyam_registration_number,
            "gst_registered": establishment.gst_registered,
            "pan_available": establishment.pan_available,
            "bank_account_linked": establishment.bank_account_linked,
        }

        # Build Applicant Dictionary
        app_dict = {}
        if applicant:
            app_dict = {
                "full_name": applicant.full_name,
                "age": applicant.age,
                "gender": applicant.gender.value if (applicant.gender and hasattr(applicant.gender, "value")) else applicant.gender,
                "social_category": applicant.social_category.value if (applicant.social_category and hasattr(applicant.social_category, "value")) else applicant.social_category,
                "is_minority": applicant.is_minority,
                "is_differently_abled": applicant.is_differently_abled,
                "is_ex_serviceman": applicant.is_ex_serviceman,
                "education_level": applicant.education_level,
                "has_prior_default": applicant.has_prior_default,
                "has_prior_govt_subsidy": applicant.has_prior_govt_subsidy,
                "has_repaid_prior_tarun_loan": getattr(applicant, "has_repaid_prior_tarun_loan", None),
                "prior_subsidy_details": applicant.prior_subsidy_details,
                "caste_certificate_verified": applicant.caste_certificate_verified if hasattr(applicant, "caste_certificate_verified") else False,
                "verification_records": applicant.verification_records if hasattr(applicant, "verification_records") else {},
            }

        # Build Profile Dictionary
        prof_dict = {}
        docs_dict = {}
        cluster_dict = {}

        if profile:
            prof_dict = {
                "enterprise_stage": profile.enterprise_stage.value if hasattr(profile.enterprise_stage, "value") else profile.enterprise_stage,
                "is_new_enterprise": profile.is_new_enterprise,
                "broad_sector": profile.broad_sector,
                "nic_section": profile.nic_section,
                "nic_2digit": profile.nic_2digit,
                "activity_description": profile.activity_description,
                # Member 1 ASUSE CORE6
                "receipts_component_sum_rs": profile.receipts_component_sum_rs,
                "employment_total_headcount": profile.employment_total_headcount,
                "tenure_under_current_owner_at_location": profile.tenure_under_current_owner_at_location,
                "opex_total_rs": profile.opex_total_rs,
                "gross_value_added_market_rs": profile.gross_value_added_market_rs,
                "fixed_assets_owned_market_value_rs": profile.fixed_assets_owned_market_value_rs,
                # Member 1 Categoricals
                "ownership_form": profile.ownership_form,
                "b2i227": profile.b2i227,
                "b2i222": profile.b2i222,
                "b2i223": profile.b2i223,
                # Supplementary Financials & Statutory Attributes
                "annual_turnover_rs": profile.annual_turnover_rs,
                "turnover_verified": profile.turnover_verified if hasattr(profile, "turnover_verified") else False,
                "statutory_enterprise_age_years": profile.statutory_enterprise_age_years if hasattr(profile, "statutory_enterprise_age_years") else None,
                "sc_st_woman_shareholding_pct": profile.sc_st_woman_shareholding_pct if hasattr(profile, "sc_st_woman_shareholding_pct") else None,
                "sc_st_woman_controlling_stake": profile.sc_st_woman_controlling_stake if hasattr(profile, "sc_st_woman_controlling_stake") else None,
                "sc_st_shareholding_pct": getattr(profile, "sc_st_shareholding_pct", None),
                "sc_st_controlling_stake": getattr(profile, "sc_st_controlling_stake", None),
                "sc_st_ownership_evidence_verified": getattr(profile, "sc_st_ownership_evidence_verified", None),
                "plant_machinery_investment_rs": profile.plant_machinery_investment_rs,
                "is_new_machinery_for_sclcss": getattr(profile, "is_new_machinery_for_sclcss", None),
                "sclcss_major_activity": getattr(profile, "sclcss_major_activity", None),
                "sclcss_mixed_activity_undertaking_verified": getattr(profile, "sclcss_mixed_activity_undertaking_verified", None),
                "is_pmegp_negative_list_activity": getattr(profile, "is_pmegp_negative_list_activity", None),
                "pmegp_activity_category": getattr(profile, "pmegp_activity_category", None),
                "pmegp_proposed_activity_detail": getattr(profile, "pmegp_proposed_activity_detail", None),
                "pmegp_is_retail_outlet": getattr(profile, "pmegp_is_retail_outlet", None),
                "pmegp_qualifying_region_exception": getattr(profile, "pmegp_qualifying_region_exception", None),
                "pmegp_sells_kvic_sfurti_products": getattr(profile, "pmegp_sells_kvic_sfurti_products", None),
                "pmegp_backed_by_mfg_service": getattr(profile, "pmegp_backed_by_mfg_service", None),
                "pmegp_activity_evidence_verified": getattr(profile, "pmegp_activity_evidence_verified", None),
                "dpiit_recognized": getattr(profile, "dpiit_recognized", None),
                "dpiit_recognition_number": getattr(profile, "dpiit_recognition_number", None),
                "legal_entity_structure": getattr(profile, "legal_entity_structure", None),
                "incorporation_date": getattr(profile, "incorporation_date", None),
                "indian_promoter_shareholding_pct": getattr(profile, "indian_promoter_shareholding_pct", None),
                "prior_govt_monetary_support_rs": getattr(profile, "prior_govt_monetary_support_rs", None),
                "project_cost_rs": profile.project_cost_rs,
                "promoter_contribution_rs": profile.promoter_contribution_rs,
                "term_loan_requested_rs": profile.term_loan_requested_rs,
                "working_capital_requested_rs": profile.working_capital_requested_rs,
                "is_traditional_artisan": profile.is_traditional_artisan,
                "trade_name": profile.trade_name,
                "is_food_processing": profile.is_food_processing,
                "is_street_vendor": profile.is_street_vendor,
                "is_shg_member": profile.is_shg_member,
            }

            docs_dict = {
                "has_project_report": profile.has_project_report,
                "has_caste_certificate": profile.has_caste_certificate,
                "has_rural_certificate": profile.has_rural_certificate,
                "has_edp_training": profile.has_edp_training,
            }

            cluster_dict = {
                "cluster_id": profile.cluster_id,
                "cluster_name": profile.cluster_name,
                "cluster_description": profile.cluster_description,
                "cluster_confidence": profile.cluster_confidence,
            }

        return {
            "establishment": est_dict,
            "applicant": app_dict,
            "profile": prof_dict,
            "documents": docs_dict,
            "cluster": cluster_dict,
            # Flattened shortcuts for top-level resolution
            **est_dict,
            **app_dict,
            **prof_dict,
            **docs_dict,
        }

    @classmethod
    def evaluate_single_scheme(
        cls,
        db: Session,
        establishment_id: int,
        scheme_id: int,
        user_id: Optional[int] = None
    ) -> EligibilityEvaluation:
        scheme = db.query(Scheme).filter(Scheme.id == scheme_id).first()
        if not scheme:
            raise ValueError(f"Scheme with id {scheme_id} does not exist.")

        active_version = db.query(SchemeVersion).filter(
            SchemeVersion.scheme_id == scheme_id,
            SchemeVersion.is_active == True
        ).first()

        if not active_version:
            raise ValueError(f"No active scheme version available for {scheme.official_scheme_name}.")

        rules = db.query(EligibilityRule).filter(
            EligibilityRule.scheme_version_id == active_version.id,
            EligibilityRule.is_active == True
        ).all()

        context = cls.build_unified_context(db, establishment_id)

        # Run deterministic evaluation
        summary: SchemeEvaluationSummary = SchemeEvaluator.evaluate_scheme(
            scheme=scheme,
            version=active_version,
            rules=rules,
            context=context
        )

        # Delete older evaluation for same establishment & scheme to maintain clean latest state
        db.query(EligibilityEvaluation).filter(
            EligibilityEvaluation.establishment_id == establishment_id,
            EligibilityEvaluation.scheme_id == scheme_id
        ).delete()
        db.commit()

        # Persist new evaluation
        status_enum = EvaluationStatus(summary.status.value)
        evaluation_record = EligibilityEvaluation(
            establishment_id=establishment_id,
            scheme_id=scheme_id,
            user_id=user_id,
            scheme_version_evaluated=summary.scheme_version,
            status=status_enum,
            summary_explanation=summary.summary_explanation,
            total_conditions_evaluated=summary.total_conditions,
            passed_conditions_count=summary.passed_count,
            failed_conditions_count=summary.failed_count,
            unknown_conditions_count=summary.unknown_count,
            missing_fields_checklist=summary.missing_fields,
            missing_documents_checklist=summary.missing_documents,
            context_cluster_id=summary.context_cluster_id,
            context_cluster_name=summary.context_cluster_name,
        )
        db.add(evaluation_record)
        db.commit()
        db.refresh(evaluation_record)

        # Persist criterion-by-criterion condition results
        for res in summary.criteria_results:
            cond_res = ConditionResult(
                evaluation_id=evaluation_record.id,
                rule_id=res.rule_id,
                rule_code=res.rule_code,
                rule_name=res.rule_name,
                rule_category=res.rule_category,
                is_mandatory=res.is_mandatory,
                condition_group=res.condition_group,
                outcome=ConditionOutcome(res.outcome.value),
                actual_value=res.actual_value,
                required_condition=res.required_condition_text,
                explanation=res.explanation,
                official_source_citation=res.official_source_citation,
            )
            db.add(cond_res)

        db.commit()
        db.refresh(evaluation_record)
        return evaluation_record

    @classmethod
    def evaluate_all_schemes_for_establishment(
        cls,
        db: Session,
        establishment_id: int,
        user_id: Optional[int] = None
    ) -> List[EligibilityEvaluation]:
        active_schemes = db.query(Scheme).filter(Scheme.scheme_status == SchemeStatus.ACTIVE).all()
        evaluations = []
        for scheme in active_schemes:
            try:
                eval_rec = cls.evaluate_single_scheme(db, establishment_id, scheme.id, user_id)
                evaluations.append(eval_rec)
            except Exception as e:
                # Log and continue so one broken rule does not crash batch matching
                continue
        return evaluations

    @classmethod
    def get_recommendations(
        cls,
        db: Session,
        establishment_id: int
    ) -> List[SchemeRecommendationCard]:
        """
        Retrieves recommendations ordered by:
        1. ELIGIBLE (ready to apply)
        2. NEEDS_VERIFICATION (high potential with missing docs/fields checklist)
        3. INELIGIBLE (clear explanations of statutory blocks)
        """
        evaluations = db.query(EligibilityEvaluation).filter(
            EligibilityEvaluation.establishment_id == establishment_id
        ).all()

        if not evaluations:
            # Run evaluations on-the-fly
            evaluations = cls.evaluate_all_schemes_for_establishment(db, establishment_id)

        cards: List[SchemeRecommendationCard] = []
        for ev in evaluations:
            scheme = ev.scheme
            if not scheme:
                continue

            stat_map = {
                EvaluationStatus.ELIGIBLE: "PASS",
                EvaluationStatus.INELIGIBLE: "FAIL",
                EvaluationStatus.NEEDS_VERIFICATION: "NEEDS_VERIFICATION",
            }
            is_sisfs = scheme.scheme_code == "STARTUP_INDIA_SEED"
            sisfs_dims = [
                "1. Market need and problem being addressed",
                "2. Feasibility and technical claims",
                "3. Potential impact",
                "4. Novelty and differentiation",
                "5. Team capability",
                "6. Fund-utilization plan",
                "7. Presentation and incubator-specific assessment",
            ] if is_sisfs else None

            card = SchemeRecommendationCard(
                scheme_id=scheme.id,
                scheme_code=scheme.scheme_code,
                official_scheme_name=scheme.official_scheme_name,
                ministry_department=scheme.ministry_department,
                scheme_level=scheme.scheme_level.value if hasattr(scheme.scheme_level, "value") else scheme.scheme_level,
                scheme_category=scheme.scheme_category.value if hasattr(scheme.scheme_category, "value") else scheme.scheme_category,
                benefit_description=scheme.benefit_description,
                benefit_minimum=scheme.benefit_minimum,
                benefit_maximum=scheme.benefit_maximum,
                status=ev.status,
                statutory_eligibility=stat_map.get(ev.status, "NEEDS_VERIFICATION"),
                incubator_assessment_status="NOT_ASSESSED" if is_sisfs else None,
                incubator_assessment_dimensions=sisfs_dims,
                summary_explanation=ev.summary_explanation,
                passed_conditions_count=ev.passed_conditions_count,
                failed_conditions_count=ev.failed_conditions_count,
                unknown_conditions_count=ev.unknown_conditions_count,
                missing_fields=ev.missing_fields_checklist or [],
                missing_documents=ev.missing_documents_checklist or [],
                application_url=scheme.application_url,
                official_information_url=scheme.official_information_url,
                evaluation_id=ev.id,
            )
            cards.append(card)

        # Sort order: ELIGIBLE first, then NEEDS_VERIFICATION, then INELIGIBLE
        status_priority = {
            EvaluationStatus.ELIGIBLE: 0,
            EvaluationStatus.NEEDS_VERIFICATION: 1,
            EvaluationStatus.INELIGIBLE: 2,
        }
        cards.sort(key=lambda c: (status_priority.get(c.status, 3), -c.passed_conditions_count))
        return cards
