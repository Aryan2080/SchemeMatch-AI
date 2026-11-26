from typing import Optional, Dict, Any, List
from datetime import datetime
from pydantic import BaseModel, Field, model_validator, field_validator

class Member1ASUSECore6Features(BaseModel):
    """
    ASUSE 2025 Numerical CORE6 features engineered and approved by Member 1
    """
    receipts_component_sum_rs: Optional[float] = Field(
        None,
        description="ASUSE gross receipts component sum. NOTE: Not legally certified turnover."
    )
    employment_total_headcount: Optional[int] = Field(
        None,
        description="Total headcount of full-time and part-time workers."
    )
    tenure_under_current_owner_at_location: Optional[float] = Field(
        None,
        description="Years under current owner at current premises. NOTE: Not overall enterprise age."
    )
    opex_total_rs: Optional[float] = Field(
        None,
        description="Total operational expenditures."
    )
    gross_value_added_market_rs: Optional[float] = Field(
        None,
        description="GVA at market prices. NOTE: Not enterprise profit or net personal income."
    )
    fixed_assets_owned_market_value_rs: Optional[float] = Field(
        None,
        description="Market value of owned fixed assets. NOTE: Not eligible plant & machinery investment."
    )

class Member1ASUSECategoricalFeatures(BaseModel):
    """
    ASUSE 2025 Categorical enterprise codes from Block 2
    """
    ownership_form: Optional[str] = Field(
        None,
        description="Gender-neutral ownership legal form (PROPRIETARY, PARTNERSHIP_SAME_HOUSEHOLD, PARTNERSHIP_OTHER_HOUSEHOLDS, SHG, SOCIETY_TRUST_ASSOCIATION, COOPERATIVE, OTHER)."
    )
    nic_section: Optional[str] = Field(
        None,
        description="National Industrial Classification 1-letter section (e.g. C, G, I) or section string."
    )
    b2i227: Optional[str] = Field(
        None,
        description="ASUSE survey item B2.i.227 - Whether enterprise registered under any Act/Authority (1=Yes, 2=No)."
    )
    b2i222: Optional[str] = Field(
        None,
        description="ASUSE survey item B2.i.222 - Whether enterprise used computer during last 365 days (1=Yes, 2=No)."
    )
    b2i223: Optional[str] = Field(
        None,
        description="ASUSE survey item B2.i.223 - Whether enterprise used internet during last 365 days (1=Yes, 2=No)."
    )

    @field_validator("b2i227", "b2i222", "b2i223", mode="before")
    @classmethod
    def validate_asuse_binary_categorical(cls, v: Any, info) -> Optional[str]:
        if v is None:
            return None
        # Handle string, float, int representations (e.g. 1, 2, "1", "2", 1.0, 2.0)
        s = str(v).strip()
        if s.endswith(".0"):
            s = s[:-2]
        if s in ("1", "2"):
            return s
        if s == "" or s.lower() in ("nan", "none", "null"):
            return None
        raise ValueError(
            f"Field '{info.field_name}' must be an ASUSE binary survey response ('1'=Yes, '2'=No). "
            f"Received invalid or non-categorical value: {v!r}"
        )

class Member1ClusterMetadata(BaseModel):
    """
    Member 1 Unsupervised Clustering output
    Strict Rule: Provides contextual cohort information only; NEVER serves as legal eligibility evidence.
    """
    cluster_id: int
    cluster_name: str
    cluster_description: Optional[str] = None
    confidence_score: Optional[float] = None
    model_version: Optional[str] = Field(
        None,
        description="Model version or run identifier originating from verified model metadata. Must not falsely claim real P2-PILOT run on synthetic data."
    )
    algorithm_used: Optional[str] = Field(
        "K-Prototypes",
        description="Clustering algorithm used (K-Prototypes)."
    )
    feature_order: Optional[List[str]] = None
    assigned_at: Optional[datetime] = None

class Member1ProfileIngestRequest(BaseModel):
    establishment_key: Optional[str] = Field(
        None,
        min_length=11,
        max_length=11,
        description="Canonical 11-character ASUSE composite identifier (fsu+segno+sss+estno) preserving leading zeros."
    )
    establishment_id: Optional[int] = Field(
        None,
        description="Internal backend integer ID (optional for backward compatibility)."
    )
    asuse_establishment_id: Optional[str] = Field(
        None,
        description="Alias for establishment_key."
    )
    core6: Member1ASUSECore6Features
    categoricals: Member1ASUSECategoricalFeatures
    cluster: Optional[Member1ClusterMetadata] = None

    @model_validator(mode="after")
    def validate_identifier_presence(self):
        if not self.establishment_key and not self.establishment_id and not self.asuse_establishment_id:
            raise ValueError("Must provide either establishment_key (11-char string) or establishment_id (integer).")
        # Sync alias
        if not self.establishment_key and self.asuse_establishment_id:
            self.establishment_key = self.asuse_establishment_id
        return self

class Member1ContractMetadata(BaseModel):
    contract_version: str = "2.0.0"
    asuse_dataset_version: str = "ASUSE-2025-V1-CANONICAL"
    field_data_dictionary: Dict[str, str] = {
        "receipts_component_sum_rs": "Float: Sum of receipts components from ASUSE enterprise schedule (INR). NOTE: Operational survey receipts, not audited legal turnover.",
        "employment_total_headcount": "Integer: Headcount of hired and family workers",
        "tenure_under_current_owner_at_location": "Float: Operating tenure under current entrepreneur (Years). NOTE: Not overall enterprise age.",
        "opex_total_rs": "Float: Total operational expenditure (INR)",
        "gross_value_added_market_rs": "Float: Gross Value Added at market price (INR). NOTE: Not net profit.",
        "fixed_assets_owned_market_value_rs": "Float: Estimated market value of owned physical assets (INR). NOTE: Not eligible plant & machinery investment.",
        "ownership_form": "String: Gender-neutral ownership form (PROPRIETARY, PARTNERSHIP_SAME_HOUSEHOLD, PARTNERSHIP_OTHER_HOUSEHOLDS, SHG, SOCIETY_TRUST_ASSOCIATION, COOPERATIVE, OTHER)",
        "nic_section": "String: NIC 2008 1-character Section code (A-U)",
        "b2i227": "String: Whether registered under any Act/Authority (1=Yes, 2=No)",
        "b2i222": "String: Computer use during last 365 days (1=Yes, 2=No)",
        "b2i223": "String: Internet use during last 365 days (1=Yes, 2=No)",
        "establishment_key": "String: 11-character composite survey key (fsu+segno+sss+estno) preserving leading zeros",
        "cluster_id": "Integer: Assigned unsupervised cluster identifier",
        "cluster_name": "String: Qualitative archetype name",
        "model_version": "String: K-Prototypes model run identifier",
        "algorithm_used": "String: Clustering algorithm used (K-Prototypes)",
    }
    semantic_disclaimers: List[str] = [
        "Current-owner tenure does NOT represent overall enterprise age.",
        "Total fixed asset market value does NOT substitute for eligible plant & machinery investment.",
        "Receipts component sum is NOT audited turnover.",
        "Gross value added does NOT indicate net enterprise profit or owner personal income.",
        "Ownership form is strictly gender-neutral and does NOT establish proprietor gender or social category.",
        "b2i222 and b2i223 reflect computer and internet use and do NOT indicate accounting practices or statutory registration.",
        "b2i227 indicates whether registered under any act/authority and does NOT substitute for specific statutory registrations like Udyam or GST.",
        "Cluster label provides peer context only; it NEVER establishes legal scheme qualification.",
    ]
