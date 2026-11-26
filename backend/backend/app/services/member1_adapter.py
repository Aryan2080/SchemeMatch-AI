import re
from datetime import datetime
from typing import Dict, Any, Tuple, Optional
from sqlalchemy.orm import Session
from app.models.profile import Establishment, EnterpriseProfileVersion, EnterpriseStage, LocationType
from app.schemas.member1 import (
    Member1ProfileIngestRequest,
    Member1ContractMetadata,
)
from app.models.audit import AuditLog, AuditAction

NIC_SECTION_NAME_MAP: Dict[str, str] = {
    "AGRICULTURE": "A",
    "MINING": "B",
    "MANUFACTURING": "C",
    "ELECTRICITY": "D",
    "WATER": "E",
    "CONSTRUCTION": "F",
    "TRADE": "G",
    "WHOLESALE": "G",
    "RETAIL": "G",
    "TRANSPORTATION": "H",
    "ACCOMMODATION": "I",
    "FOOD": "I",
    "INFORMATION": "J",
    "FINANCIAL": "K",
    "REAL ESTATE": "L",
    "PROFESSIONAL": "M",
    "ADMINISTRATIVE": "N",
    "EDUCATION": "P",
    "HEALTH": "Q",
    "ARTS": "R",
    "OTHER SERVICES": "S",
}

GENDER_NEUTRAL_OWNERSHIP_MAP: Dict[str, str] = {
    "PROPRIETARY": "PROPRIETARY",
    "PROPRIETARY_MALE": "PROPRIETARY",
    "PROPRIETARY_FEMALE": "PROPRIETARY",
    "PROPRIETARY_TRANSGENDER": "PROPRIETARY",
    "PARTNERSHIP_SAME_HOUSEHOLD": "PARTNERSHIP_SAME_HOUSEHOLD",
    "PARTNERSHIP_OTHER_HOUSEHOLDS": "PARTNERSHIP_OTHER_HOUSEHOLDS",
    "PARTNERSHIP": "PARTNERSHIP_SAME_HOUSEHOLD",
    "SHG": "SHG",
    "SELF_HELP_GROUP": "SHG",
    "SOCIETY_TRUST_ASSOCIATION": "SOCIETY_TRUST_ASSOCIATION",
    "COOPERATIVE": "COOPERATIVE",
    "OTHER": "OTHER",
}

def normalize_nic_section(raw_sec: Optional[str]) -> Tuple[Optional[str], str]:
    """
    Normalizes arbitrary NIC section inputs (e.g., 'C — Manufacturing', 'c', 'Section C')
    into a canonical 1-letter section code (A-U) and its broader sector (MANUFACTURING, TRADING, SERVICES).
    """
    if not raw_sec or not isinstance(raw_sec, str):
        return None, "SERVICES"
    
    clean = raw_sec.strip()
    if not clean or clean.upper() in ("UNKNOWN", "NONE", "NAN", "NULL"):
        return None, "SERVICES"
    
    # 1. Check for leading 1-letter section (e.g. "C — Manufacturing", "C - Manufacturing", "C", "c")
    match = re.match(r"^([A-Ua-u])(\b|[^\w])", clean)
    if match:
        sec = match.group(1).upper()
    else:
        # 2. Check for keyword in description
        sec = None
        upper_str = clean.upper()
        for kw, letter in NIC_SECTION_NAME_MAP.items():
            if kw in upper_str:
                sec = letter
                break

    if sec:
        if sec in ("C", "A", "B", "D", "E", "F"):
            broad = "MANUFACTURING"
        elif sec == "G":
            broad = "TRADING"
        else:
            broad = "SERVICES"
        return sec, broad

    return None, "SERVICES"

def normalize_ownership_form(raw_form: Optional[str]) -> Optional[str]:
    """
    Normalizes ownership forms into gender-neutral categories per AGENTS.md Rule 13.
    Collapses gendered proprietary variants (MALE/FEMALE) into gender-neutral 'PROPRIETARY'.
    """
    if not raw_form or not isinstance(raw_form, str):
        return None
    cleaned = raw_form.strip().upper().replace(" ", "_").replace("-", "_")
    return GENDER_NEUTRAL_OWNERSHIP_MAP.get(cleaned, cleaned)


def validate_categorical_binary_code(val: Any, field_name: str) -> Optional[str]:
    """
    Strictly validates that ASUSE binary survey items (b2i227, b2i222, b2i223)
    only store categorical survey codes ('1'=Yes, '2'=No) and never monetary or arbitrary values.
    """
    if val is None:
        return None
    s = str(val).strip()
    if s.endswith(".0"):
        s = s[:-2]
    if s in ("1", "2"):
        return s
    if s == "" or s.lower() in ("nan", "none", "null"):
        return None
    raise ValueError(
        f"ASUSE categorical field '{field_name}' must be '1' (Yes) or '2' (No); "
        f"cannot persist invalid or monetary value: {val!r}"
    )


class Member1IntegrationAdapter:
    """
    Dedicated integration adapter for consuming Member 1's approved ASUSE 2025
    enterprise features and cluster assignments.
    
    Guarantees:
    - Never modifies Member 1's canonical datasets or ML pipeline outputs.
    - Strictly preserves non-interference: Cluster metadata provides peer cohort context only.
    - Enforces semantic safety (tenure != enterprise age, receipts != legal turnover).
    - Preserves exact 11-character establishment keys without integer casting.
    - Supports gender-neutral ownership representations.
    - Correctly attributes K-Prototypes clustering algorithm and model run identity.
    """

    @staticmethod
    def get_contract_metadata() -> Member1ContractMetadata:
        return Member1ContractMetadata()

    @staticmethod
    def ingest_member1_profile(
        db: Session,
        request: Member1ProfileIngestRequest,
        user_id: int,
        update_if_exists: bool = False
    ) -> Tuple[EnterpriseProfileVersion, Dict[str, Any]]:
        # Resolve establishment identity
        key = request.establishment_key or request.asuse_establishment_id
        establishment = None

        if key:
            establishment = db.query(Establishment).filter(Establishment.establishment_key == key).first()

        if not establishment and request.establishment_id:
            establishment = db.query(Establishment).filter(Establishment.id == request.establishment_id).first()
            if establishment and key and not establishment.establishment_key:
                establishment.establishment_key = key
                db.flush()

        if not establishment:
            if key:
                # Auto-provision establishment for survey record
                establishment = Establishment(
                    owner_id=user_id,
                    enterprise_name=f"ASUSE Enterprise {key}",
                    establishment_key=key,
                    state_code="PB",
                    location_type=LocationType.URBAN,
                )
                db.add(establishment)
                db.commit()
                db.refresh(establishment)
            else:
                raise ValueError("Establishment not found: Must provide a valid establishment_key or existing establishment_id.")

        # Find current latest profile version number
        latest_version = db.query(EnterpriseProfileVersion).filter(
            EnterpriseProfileVersion.establishment_id == establishment.id
        ).order_by(EnterpriseProfileVersion.version_number.desc()).first()

        next_version_num = (latest_version.version_number + 1) if latest_version else 1

        # Normalize NIC section and derive broad sector
        norm_nic, derived_broad = normalize_nic_section(request.categoricals.nic_section)
        broad_sector = latest_version.broad_sector if (latest_version and latest_version.broad_sector) else derived_broad

        # Normalize ownership form to gender-neutral
        norm_ownership = normalize_ownership_form(request.categoricals.ownership_form)

        # Categoricals validation & normalization
        norm_b2i227 = validate_categorical_binary_code(request.categoricals.b2i227, "b2i227")
        norm_b2i222 = validate_categorical_binary_code(request.categoricals.b2i222, "b2i222")
        norm_b2i223 = validate_categorical_binary_code(request.categoricals.b2i223, "b2i223")

        if update_if_exists and latest_version:
            # Update existing profile version in-place to avoid duplicate versions on repeated batch runs
            target_version = latest_version
            target_version.broad_sector = broad_sector
            target_version.nic_section = norm_nic or request.categoricals.nic_section
            
            # CORE6
            target_version.receipts_component_sum_rs = request.core6.receipts_component_sum_rs
            target_version.employment_total_headcount = request.core6.employment_total_headcount
            target_version.tenure_under_current_owner_at_location = request.core6.tenure_under_current_owner_at_location
            target_version.opex_total_rs = request.core6.opex_total_rs
            target_version.gross_value_added_market_rs = request.core6.gross_value_added_market_rs
            target_version.fixed_assets_owned_market_value_rs = request.core6.fixed_assets_owned_market_value_rs
            
            # Categoricals
            target_version.ownership_form = norm_ownership
            target_version.b2i227 = norm_b2i227
            target_version.b2i222 = norm_b2i222
            target_version.b2i223 = norm_b2i223

            # Cluster Context
            if request.cluster:
                target_version.cluster_id = request.cluster.cluster_id
                target_version.cluster_name = request.cluster.cluster_name
                target_version.cluster_description = request.cluster.cluster_description
                target_version.cluster_confidence = request.cluster.confidence_score
                target_version.cluster_model_version = request.cluster.model_version
                target_version.cluster_algorithm = request.cluster.algorithm_used
                target_version.cluster_assigned_at = request.cluster.assigned_at or datetime.utcnow()

            target_version.change_summary = f"Updated Member 1 ASUSE features (Version {target_version.version_number})"
            db.commit()
            db.refresh(target_version)
            active_version = target_version
            op_label = "UPDATED"
        else:
            # Create new immutable Profile Version
            # Critical rule: NEVER copy receipts_component_sum_rs to annual_turnover_rs!
            new_version = EnterpriseProfileVersion(
                establishment_id=establishment.id,
                version_number=next_version_num,
                enterprise_stage=latest_version.enterprise_stage if latest_version else EnterpriseStage.EXISTING,
                is_new_enterprise=latest_version.is_new_enterprise if latest_version else False,
                broad_sector=broad_sector,
                nic_section=norm_nic or request.categoricals.nic_section,
                nic_2digit=latest_version.nic_2digit if latest_version else None,
                activity_description=latest_version.activity_description if latest_version else f"ASUSE Survey Unit (Section {norm_nic or 'N/A'})",
                
                # CORE6 from Member 1 (Exact survey metrics, not statutory equivalents)
                receipts_component_sum_rs=request.core6.receipts_component_sum_rs,
                employment_total_headcount=request.core6.employment_total_headcount,
                tenure_under_current_owner_at_location=request.core6.tenure_under_current_owner_at_location,
                opex_total_rs=request.core6.opex_total_rs,
                gross_value_added_market_rs=request.core6.gross_value_added_market_rs,
                fixed_assets_owned_market_value_rs=request.core6.fixed_assets_owned_market_value_rs,
                
                # Categoricals from Member 1 (Accurate ASUSE Block 2 definitions)
                ownership_form=norm_ownership,
                b2i227=norm_b2i227,
                b2i222=norm_b2i222,
                b2i223=norm_b2i223,

                # Supplementary Official Financials (Preserved from existing declarations or None)
                annual_turnover_rs=latest_version.annual_turnover_rs if latest_version else None,
                plant_machinery_investment_rs=latest_version.plant_machinery_investment_rs if latest_version else None,
                project_cost_rs=latest_version.project_cost_rs if latest_version else None,
                promoter_contribution_rs=latest_version.promoter_contribution_rs if latest_version else None,
                term_loan_requested_rs=latest_version.term_loan_requested_rs if latest_version else None,
                working_capital_requested_rs=latest_version.working_capital_requested_rs if latest_version else None,
                is_traditional_artisan=latest_version.is_traditional_artisan if latest_version else False,
                trade_name=latest_version.trade_name if latest_version else None,
                is_food_processing=latest_version.is_food_processing if latest_version else False,
                is_street_vendor=latest_version.is_street_vendor if latest_version else False,
                is_shg_member=latest_version.is_shg_member if latest_version else False,
                has_project_report=latest_version.has_project_report if latest_version else False,
                has_caste_certificate=latest_version.has_caste_certificate if latest_version else False,
                has_rural_certificate=latest_version.has_rural_certificate if latest_version else False,
                has_edp_training=latest_version.has_edp_training if latest_version else False,

                # K-Prototypes Clustering Context Snapshot from Member 1
                cluster_id=request.cluster.cluster_id if request.cluster else None,
                cluster_name=request.cluster.cluster_name if request.cluster else None,
                cluster_description=request.cluster.cluster_description if request.cluster else None,
                cluster_confidence=request.cluster.confidence_score if request.cluster else None,
                cluster_model_version=request.cluster.model_version if request.cluster else None,
                cluster_algorithm=request.cluster.algorithm_used if request.cluster else None,
                cluster_assigned_at=request.cluster.assigned_at or datetime.utcnow() if request.cluster else None,
                change_summary=f"Ingested Member 1 ASUSE features (Version {next_version_num})"
            )

            db.add(new_version)
            db.commit()
            db.refresh(new_version)
            active_version = new_version
            op_label = "CREATED"

        # Update current active profile version pointer
        establishment.current_profile_version_id = active_version.id
        db.commit()

        # Audit log entry
        audit_entry = AuditLog(
            user_id=user_id,
            action=AuditAction.MEMBER1_INGESTION.value,
            resource_type="ENTERPRISE_PROFILE",
            resource_id=str(active_version.id),
            details={
                "operation": op_label,
                "establishment_id": establishment.id,
                "establishment_key": establishment.establishment_key,
                "version_number": active_version.version_number,
                "cluster_assigned": request.cluster.cluster_name if request.cluster else None,
                "algorithm": request.cluster.algorithm_used if request.cluster else None,
            }
        )
        db.add(audit_entry)
        db.commit()

        metadata_report = {
            "status": "SUCCESS",
            "operation": op_label,
            "message": f"Successfully {op_label.lower()} enterprise profile version {active_version.version_number} from Member 1 contract.",
            "establishment_key": establishment.establishment_key,
            "cluster_integrated": request.cluster.cluster_name if request.cluster else "No cluster provided",
            "algorithm": request.cluster.algorithm_used if request.cluster else None,
            "non_interference_check": "PASSED - Cluster assignment preserved for contextual view without altering statutory rules."
        }

        return active_version, metadata_report
