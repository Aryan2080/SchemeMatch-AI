import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models.user import User, UserRole
from app.models.profile import Establishment, EnterpriseProfileVersion
from app.schemas.member1 import (
    Member1ASUSECore6Features,
    Member1ASUSECategoricalFeatures,
    Member1ClusterMetadata,
    Member1ProfileIngestRequest,
    Member1ContractMetadata,
)
from app.services.member1_adapter import (
    Member1IntegrationAdapter,
    normalize_nic_section,
    normalize_ownership_form,
)
from app.rules.engine import SchemeEvaluator
from backend.tests.test_rule_engine import MockRule
from backend.tests.test_evaluator import MockScheme, MockVersion

@pytest.fixture
def db_session():
    """In-memory SQLite session isolated for integration testing."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()

    user = User(
        id=1,
        email="auditor@schemematch.gov.in",
        hashed_password="fakepasswordhash",
        full_name="Integration Auditor",
        role=UserRole.ADMIN,
    )
    session.add(user)
    session.commit()

    yield session
    session.close()


def test_member1_contract_metadata_v2():
    """Verifies Contract v2.0.0 metadata, field dictionaries, and disclaimers."""
    contract = Member1IntegrationAdapter.get_contract_metadata()
    assert contract.contract_version == "2.0.0"
    assert contract.asuse_dataset_version == "ASUSE-2025-V1-CANONICAL"
    
    # Correct ASUSE semantic descriptions
    assert "b2i227" in contract.field_data_dictionary
    assert "Act/Authority" in contract.field_data_dictionary["b2i227"]
    assert "b2i222" in contract.field_data_dictionary
    assert "Computer use" in contract.field_data_dictionary["b2i222"]
    assert "b2i223" in contract.field_data_dictionary
    assert "Internet use" in contract.field_data_dictionary["b2i223"]
    assert "establishment_key" in contract.field_data_dictionary
    assert "11-character" in contract.field_data_dictionary["establishment_key"]
    assert "K-Prototypes" in contract.field_data_dictionary["algorithm_used"]

    # Semantic disclaimers presence
    disclaimers = " ".join(contract.semantic_disclaimers)
    assert "not audited turnover" in disclaimers.lower()
    assert "gender-neutral" in disclaimers.lower()
    assert "computer and internet use" in disclaimers.lower()
    assert "never establishes legal scheme qualification" in disclaimers.lower()


def test_establishment_identifier_preservation(db_session):
    """
    CRITICAL RULE: Establishment key is an 11-character string.
    Leading zeros (e.g. '01234101001') MUST be preserved as string and NEVER cast to integer.
    """
    sample_key = "01234101001"
    request = Member1ProfileIngestRequest(
        establishment_key=sample_key,
        core6=Member1ASUSECore6Features(
            receipts_component_sum_rs=150000.0,
            employment_total_headcount=2,
            tenure_under_current_owner_at_location=2.5,
            opex_total_rs=80000.0,
            gross_value_added_market_rs=70000.0,
            fixed_assets_owned_market_value_rs=50000.0,
        ),
        categoricals=Member1ASUSECategoricalFeatures(
            ownership_form="PROPRIETARY",
            nic_section="C",
            b2i227="1",
            b2i222="2",
            b2i223="1",
        ),
        cluster=Member1ClusterMetadata(
            cluster_id=1,
            cluster_name="Cluster 1: Micro Workshops",
            algorithm_used="K-Prototypes",
            model_version="synthetic_kproto_k4_benchmark_v1",
        )
    )

    version, report = Member1IntegrationAdapter.ingest_member1_profile(db_session, request, user_id=1)
    
    # Verify establishment record
    est = db_session.query(Establishment).filter(Establishment.id == version.establishment_id).first()
    assert est is not None
    assert isinstance(est.establishment_key, str)
    assert est.establishment_key == sample_key
    assert est.establishment_key.startswith("0")
    assert len(est.establishment_key) == 11
    assert int(est.establishment_key) != sample_key  # Integer 1234101001 loses leading zero!


def test_asuse_feature_semantics(db_session):
    """
    Verifies that b2i227 (registration), b2i222 (computer use), and b2i223 (internet use)
    are mapped according to genuine ASUSE definitions and stored accurately.
    """
    request = Member1ProfileIngestRequest(
        establishment_key="09876543210",
        core6=Member1ASUSECore6Features(),
        categoricals=Member1ASUSECategoricalFeatures(
            ownership_form="PROPRIETARY",
            nic_section="C",
            b2i227="1", # Registered under any Act/Authority
            b2i222="2", # Did NOT use computer
            b2i223="1", # Used internet
        )
    )
    version, _ = Member1IntegrationAdapter.ingest_member1_profile(db_session, request, user_id=1)
    assert version.b2i227 == "1"
    assert version.b2i222 == "2"
    assert version.b2i223 == "1"


def test_ownership_category_compatibility():
    """
    AGENTS.md Rule 13: Gender-neutral ownership forms must be used.
    Gender-neutral inputs must be preserved; legacy gendered forms must collapse to PROPRIETARY.
    """
    # Canonical gender-neutral forms
    assert normalize_ownership_form("PROPRIETARY") == "PROPRIETARY"
    assert normalize_ownership_form("PARTNERSHIP_SAME_HOUSEHOLD") == "PARTNERSHIP_SAME_HOUSEHOLD"
    assert normalize_ownership_form("PARTNERSHIP_OTHER_HOUSEHOLDS") == "PARTNERSHIP_OTHER_HOUSEHOLDS"
    assert normalize_ownership_form("SHG") == "SHG"
    assert normalize_ownership_form("COOPERATIVE") == "COOPERATIVE"

    # Legacy gendered forms collapsed without inventing gender
    assert normalize_ownership_form("PROPRIETARY_MALE") == "PROPRIETARY"
    assert normalize_ownership_form("PROPRIETARY_FEMALE") == "PROPRIETARY"
    assert normalize_ownership_form("PROPRIETARY_TRANSGENDER") == "PROPRIETARY"
    assert normalize_ownership_form("proprietary-male") == "PROPRIETARY"


def test_nic_section_normalization():
    """
    Full NIC section strings (e.g., 'C — Manufacturing') or single letters
    must normalize to canonical section letters and their correct broad sectors.
    """
    # Standard single letters
    assert normalize_nic_section("C") == ("C", "MANUFACTURING")
    assert normalize_nic_section("c") == ("C", "MANUFACTURING")
    assert normalize_nic_section("G") == ("G", "TRADING")
    assert normalize_nic_section("I") == ("I", "SERVICES")

    # Full section strings with em dash or hyphen
    assert normalize_nic_section("C — Manufacturing") == ("C", "MANUFACTURING")
    assert normalize_nic_section("C - Manufacturing") == ("C", "MANUFACTURING")
    assert normalize_nic_section("G — Wholesale and retail trade") == ("G", "TRADING")
    assert normalize_nic_section("I — Accommodation and food service") == ("I", "SERVICES")
    assert normalize_nic_section("J - Information and Communication") == ("J", "SERVICES")

    # Word descriptions fallback
    assert normalize_nic_section("Manufacturing") == ("C", "MANUFACTURING")
    assert normalize_nic_section("Retail Trade") == ("G", "TRADING")

    # Missing / None / Unknown
    assert normalize_nic_section(None) == (None, "SERVICES")
    assert normalize_nic_section("UNKNOWN") == (None, "SERVICES")


def test_receipts_and_turnover_separation(db_session):
    """
    CRITICAL RULE: Operational receipts sum (receipts_component_sum_rs)
    must NEVER be substituted for annual legal turnover (annual_turnover_rs).
    """
    request = Member1ProfileIngestRequest(
        establishment_key="11223344556",
        core6=Member1ASUSECore6Features(
            receipts_component_sum_rs=950000.0,
            employment_total_headcount=5,
            fixed_assets_owned_market_value_rs=300000.0,
        ),
        categoricals=Member1ASUSECategoricalFeatures(
            ownership_form="PROPRIETARY",
            nic_section="C",
        )
    )
    version, _ = Member1IntegrationAdapter.ingest_member1_profile(db_session, request, user_id=1)
    
    # Receipts must be stored in receipts_component_sum_rs
    assert version.receipts_component_sum_rs == 950000.0
    # Annual legal turnover must remain None (requires applicant declaration, NOT imputed from survey)
    assert version.annual_turnover_rs is None
    # Plant & machinery investment must remain None (NOT imputed from fixed_assets)
    assert version.plant_machinery_investment_rs is None


def test_missing_value_handling(db_session):
    """
    AGENTS.md Rule 6: No automatic imputation.
    Missing fields in Member 1 request must remain None in profile version.
    """
    request = Member1ProfileIngestRequest(
        establishment_key="99887766554",
        core6=Member1ASUSECore6Features(
            receipts_component_sum_rs=None, # Missing survey receipts
            employment_total_headcount=None,
            opex_total_rs=None,
            gross_value_added_market_rs=None,
            fixed_assets_owned_market_value_rs=None,
        ),
        categoricals=Member1ASUSECategoricalFeatures(
            ownership_form=None,
            nic_section=None,
            b2i227=None,
            b2i222=None,
            b2i223=None,
        )
    )
    version, _ = Member1IntegrationAdapter.ingest_member1_profile(db_session, request, user_id=1)
    assert version.receipts_component_sum_rs is None
    assert version.employment_total_headcount is None
    assert version.opex_total_rs is None
    assert version.gross_value_added_market_rs is None
    assert version.fixed_assets_owned_market_value_rs is None
    assert version.ownership_form is None
    assert version.b2i227 is None
    assert version.b2i222 is None
    assert version.b2i223 is None


def test_kprototypes_metadata_compatibility(db_session):
    """
    Verifies that K-Prototypes clustering metadata (algorithm, model version)
    is recorded accurately in profile version and audit logs.
    """
    request = Member1ProfileIngestRequest(
        establishment_key="55443322110",
        core6=Member1ASUSECore6Features(receipts_component_sum_rs=200000.0),
        categoricals=Member1ASUSECategoricalFeatures(nic_section="C"),
        cluster=Member1ClusterMetadata(
            cluster_id=3,
            cluster_name="Cluster 3: Rural Agro-Processing Units",
            cluster_description="Agro-processing units with rural supply chains.",
            confidence_score=0.91,
            algorithm_used="K-Prototypes",
            model_version="synthetic_kproto_k4_benchmark_v1",
        )
    )
    version, report = Member1IntegrationAdapter.ingest_member1_profile(db_session, request, user_id=1)
    
    assert version.cluster_id == 3
    assert version.cluster_name == "Cluster 3: Rural Agro-Processing Units"
    assert version.cluster_algorithm == "K-Prototypes"
    assert version.cluster_model_version == "synthetic_kproto_k4_benchmark_v1"
    assert report["algorithm"] == "K-Prototypes"


def test_cluster_label_non_interference():
    """
    CRITICAL BUSINESS RULE: An enterprise's cluster label (e.g. Cluster 1 vs Cluster 4)
    must NEVER alter the legal eligibility outcome of statutory rules.
    """
    legal_rules = [
        MockRule("STATE_RULE", "establishment.state_code", "EQ", "PB", is_mandatory=True),
        MockRule("AGE_RULE", "applicant.age", "GTE", 18, is_mandatory=True),
    ]

    base_ctx = {
        "establishment": {"state_code": "PB"},
        "applicant": {"age": 30},
    }

    # Evaluate with Cluster A
    ctx_cluster_a = {**base_ctx, "cluster": {"cluster_id": 1, "cluster_name": "Cluster 1: Urban Light Engg"}}
    summary_a = SchemeEvaluator.evaluate_scheme(MockScheme(), MockVersion(), legal_rules, ctx_cluster_a)

    # Evaluate with Cluster B
    ctx_cluster_b = {**base_ctx, "cluster": {"cluster_id": 5, "cluster_name": "Cluster 5: Urban Street Vendors"}}
    summary_b = SchemeEvaluator.evaluate_scheme(MockScheme(), MockVersion(), legal_rules, ctx_cluster_b)

    # Both must resolve to the identical statutory eligibility status
    assert summary_a.status == summary_b.status
    assert summary_a.passed_count == summary_b.passed_count
    assert summary_a.failed_count == summary_b.failed_count
    assert summary_a.unknown_count == summary_b.unknown_count
