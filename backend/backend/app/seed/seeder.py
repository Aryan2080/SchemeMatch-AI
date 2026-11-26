import logging
from datetime import datetime, date
from sqlalchemy.orm import Session
from app.security import hash_password
from app.models.user import User, UserRole
from app.models.scheme import Scheme, SchemeVersion, SchemeSource, SchemeDocumentRequirement, SchemeStatus, SchemeLevel, SchemeCategory
from app.models.rule import EligibilityRule, RuleCategory, RuleOperator
from app.models.profile import Establishment, Applicant, EnterpriseProfileVersion, SocialCategory, Gender, LocationType, EnterpriseStage
from app.seed.schemes_data import SCHEMES_CATALOGUE
from app.seed.rules_data import SCHEME_RULES_MAP
from app.seed.synthetic_profiles import SYNTHETIC_PROFILES
from app.services.eligibility_service import EligibilityEvaluationService

logger = logging.getLogger(__name__)

def seed_database(db: Session):
    logger.info("Initializing database seeding for SchemeMatch...")

    # 1. Seed Users (Admin & Demo Applicant)
    admin_user = db.query(User).filter(User.email == "admin@schemematch.gov.in").first()
    if not admin_user:
        admin_user = User(
            email="admin@schemematch.gov.in",
            hashed_password=hash_password("Admin@12345"),
            full_name="National Scheme Administrator",
            role=UserRole.ADMIN,
            is_active=True,
        )
        db.add(admin_user)
        db.commit()
        db.refresh(admin_user)
        logger.info("Admin user created: admin@schemematch.gov.in")

    demo_user = db.query(User).filter(User.email == "demo@schemematch.gov.in").first()
    if not demo_user:
        demo_user = User(
            email="demo@schemematch.gov.in",
            hashed_password=hash_password("Demo@12345"),
            full_name="Enterprise Applicant Demo",
            role=UserRole.APPLICANT,
            is_active=True,
        )
        db.add(demo_user)
        db.commit()
        db.refresh(demo_user)
        logger.info("Demo user created: demo@schemematch.gov.in")

    # 2. Seed Schemes, Versions, Sources, Documents & Rules
    scheme_code_to_version_map = {}

    for s_data in SCHEMES_CATALOGUE:
        code = s_data["scheme_code"]
        scheme = db.query(Scheme).filter(Scheme.scheme_code == code).first()
        if not scheme:
            scheme = Scheme(
                scheme_code=code,
                official_scheme_name=s_data["official_scheme_name"],
                short_description=s_data["short_description"],
                ministry_department=s_data["ministry_department"],
                implementing_agency=s_data["implementing_agency"],
                scheme_level=SchemeLevel(s_data["scheme_level"]),
                state_code=s_data.get("state_code", "ALL"),
                target_beneficiary=s_data["target_beneficiary"],
                scheme_category=SchemeCategory(s_data["scheme_category"]),
                benefit_description=s_data["benefit_description"],
                benefit_minimum=s_data.get("benefit_minimum"),
                benefit_maximum=s_data.get("benefit_maximum"),
                subsidy_percentage=s_data.get("subsidy_percentage"),
                application_process=s_data["application_process"],
                application_url=s_data["application_url"],
                official_information_url=s_data["official_information_url"],
                scheme_status=SchemeStatus(s_data.get("scheme_status", "ACTIVE")),
                last_verified_at=datetime.utcnow(),
            )
            db.add(scheme)
            db.commit()
            db.refresh(scheme)

            # Add Version 1.0.0
            version = SchemeVersion(
                scheme_id=scheme.id,
                version_string="1.0.0",
                is_active=True,
                effective_date=date(2024, 1, 1),
                changelog="Initial verified baseline version for 2024-2025 financial year."
            )
            db.add(version)
            db.commit()
            db.refresh(version)
            scheme_code_to_version_map[code] = version

            # Add Official Sources
            for src in s_data.get("sources", []):
                pub_date = None
                if src.get("publication_date"):
                    parts = [int(p) for p in src["publication_date"].split("-")]
                    pub_date = date(parts[0], parts[1], parts[2])
                source_record = SchemeSource(
                    scheme_id=scheme.id,
                    source_title=src["source_title"],
                    source_url=src["source_url"],
                    guideline_clause_reference=src.get("guideline_clause_reference"),
                    publication_date=pub_date,
                    verified_by=src.get("verified_by", "SchemeMatch Research Team"),
                    source_notes=src.get("source_notes"),
                    last_verified_at=datetime.utcnow()
                )
                db.add(source_record)

            # Add Document Requirements
            for doc in s_data.get("documents", []):
                doc_record = SchemeDocumentRequirement(
                    scheme_id=scheme.id,
                    document_name=doc["document_name"],
                    is_mandatory=doc.get("is_mandatory", True),
                    issuing_authority=doc.get("issuing_authority"),
                    description=doc.get("description")
                )
                db.add(doc_record)

            db.commit()
        else:
            active_version = db.query(SchemeVersion).filter(
                SchemeVersion.scheme_id == scheme.id,
                SchemeVersion.is_active == True
            ).first()
            scheme_code_to_version_map[code] = active_version

    # 3. Seed Eligibility Rules for each scheme
    for code, rules in SCHEME_RULES_MAP.items():
        version = scheme_code_to_version_map.get(code)
        if not version:
            continue

        for r_data in rules:
            existing_rule = db.query(EligibilityRule).filter(
                EligibilityRule.scheme_version_id == version.id,
                EligibilityRule.rule_code == r_data["rule_code"]
            ).first()

            if not existing_rule:
                rule_rec = EligibilityRule(
                    scheme_version_id=version.id,
                    rule_code=r_data["rule_code"],
                    rule_name=r_data["rule_name"],
                    rule_category=r_data["rule_category"],
                    field_path=r_data["field_path"],
                    operator=r_data["operator"],
                    target_value=r_data["target_value"],
                    is_mandatory=r_data.get("is_mandatory", True),
                    condition_group=r_data.get("condition_group"),
                    official_source_citation=r_data["official_source_citation"],
                    rule_description=r_data["rule_description"],
                    failure_message=r_data["failure_message"],
                    pass_message=r_data["pass_message"],
                    unknown_message=r_data["unknown_message"],
                    is_active=True
                )
                db.add(rule_rec)
            else:
                existing_rule.condition_group = r_data.get("condition_group")
                existing_rule.is_mandatory = r_data.get("is_mandatory", True)

    db.commit()
    logger.info(f"Seeded rules for {len(SCHEME_RULES_MAP)} schemes.")

    # 4. Seed Synthetic Profiles and Initial Evaluation Runs
    for profile_data in SYNTHETIC_PROFILES:
        est_dict = profile_data["establishment"]
        existing_est = db.query(Establishment).filter(
            Establishment.enterprise_name == est_dict["enterprise_name"]
        ).first()

        if not existing_est:
            new_est = Establishment(
                owner_id=demo_user.id,
                enterprise_name=est_dict["enterprise_name"],
                establishment_key=est_dict.get("establishment_key"),
                state_code=est_dict["state_code"],
                district=est_dict.get("district"),
                location_type=LocationType(est_dict["location_type"]),
                is_ner_or_hilly=est_dict.get("is_ner_or_hilly", False),
                is_aspirational_district=est_dict.get("is_aspirational_district", False),
                udyam_registered=est_dict.get("udyam_registered", False),
                udyam_registration_number=est_dict.get("udyam_registration_number"),
                gst_registered=est_dict.get("gst_registered", False),
                pan_available=est_dict.get("pan_available", True),
                bank_account_linked=est_dict.get("bank_account_linked", True),
            )
            db.add(new_est)
            db.commit()
            db.refresh(new_est)

            # Add Applicant Record
            app_dict = profile_data["applicant"]
            gender_val = Gender(app_dict["gender"]) if app_dict.get("gender") else None
            social_val = SocialCategory(app_dict["social_category"]) if app_dict.get("social_category") else None
            applicant_rec = Applicant(
                establishment_id=new_est.id,
                full_name=app_dict["full_name"],
                age=app_dict.get("age"),
                gender=gender_val,
                social_category=social_val,
                is_minority=app_dict.get("is_minority", False),
                is_differently_abled=app_dict.get("is_differently_abled", False),
                is_ex_serviceman=app_dict.get("is_ex_serviceman", False),
                education_level=app_dict.get("education_level"),
                has_prior_default=app_dict.get("has_prior_default", False),
                has_prior_govt_subsidy=app_dict.get("has_prior_govt_subsidy", False),
                prior_subsidy_details=app_dict.get("prior_subsidy_details"),
            )
            db.add(applicant_rec)

            # Add Profile Version 1
            p_dict = profile_data["profile"]
            prof_version = EnterpriseProfileVersion(
                establishment_id=new_est.id,
                version_number=1,
                enterprise_stage=EnterpriseStage(p_dict["enterprise_stage"]),
                is_new_enterprise=p_dict["is_new_enterprise"],
                broad_sector=p_dict["broad_sector"],
                nic_section=p_dict.get("nic_section"),
                nic_2digit=p_dict.get("nic_2digit"),
                activity_description=p_dict.get("activity_description"),
                receipts_component_sum_rs=p_dict.get("receipts_component_sum_rs"),
                employment_total_headcount=p_dict.get("employment_total_headcount"),
                tenure_under_current_owner_at_location=p_dict.get("tenure_under_current_owner_at_location"),
                opex_total_rs=p_dict.get("opex_total_rs"),
                gross_value_added_market_rs=p_dict.get("gross_value_added_market_rs"),
                fixed_assets_owned_market_value_rs=p_dict.get("fixed_assets_owned_market_value_rs"),
                ownership_form=p_dict.get("ownership_form"),
                b2i227=p_dict.get("b2i227"),
                b2i222=p_dict.get("b2i222"),
                b2i223=p_dict.get("b2i223"),
                annual_turnover_rs=p_dict.get("annual_turnover_rs"),
                plant_machinery_investment_rs=p_dict.get("plant_machinery_investment_rs"),
                project_cost_rs=p_dict.get("project_cost_rs"),
                promoter_contribution_rs=p_dict.get("promoter_contribution_rs"),
                term_loan_requested_rs=p_dict.get("term_loan_requested_rs"),
                working_capital_requested_rs=p_dict.get("working_capital_requested_rs"),
                is_traditional_artisan=p_dict.get("is_traditional_artisan", False),
                trade_name=p_dict.get("trade_name"),
                is_food_processing=p_dict.get("is_food_processing", False),
                is_street_vendor=p_dict.get("is_street_vendor", False),
                is_shg_member=p_dict.get("is_shg_member", False),
                has_project_report=p_dict.get("has_project_report", False),
                has_caste_certificate=p_dict.get("has_caste_certificate", False),
                has_rural_certificate=p_dict.get("has_rural_certificate", False),
                has_edp_training=p_dict.get("has_edp_training", False),
                cluster_id=p_dict.get("cluster_id"),
                cluster_name=p_dict.get("cluster_name"),
                cluster_description=p_dict.get("cluster_description"),
                cluster_confidence=p_dict.get("cluster_confidence"),
                cluster_model_version=p_dict.get("cluster_model_version", "synthetic_kproto_k4_benchmark_v1"),
                cluster_algorithm=p_dict.get("cluster_algorithm", "K-Prototypes"),
                cluster_assigned_at=datetime.utcnow(),
                change_summary="Initial benchmark synthetic profile"
            )
            db.add(prof_version)
            db.commit()
            db.refresh(prof_version)

            new_est.current_profile_version_id = prof_version.id
            db.commit()

            # Run preliminary evaluation against all schemes
            try:
                EligibilityEvaluationService.evaluate_all_schemes_for_establishment(db, new_est.id, demo_user.id)
            except Exception as e:
                logger.warning(f"Preliminary evaluation note for {new_est.enterprise_name}: {e}")

    logger.info("Database seeding completed successfully.")
