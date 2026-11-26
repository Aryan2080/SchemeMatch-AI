import os
import json
import pytest
import pandas as pd
import numpy as np
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

from app.main import app
from app.database import Base, get_db
from app.models.user import User, UserRole
from app.models.profile import Establishment, EnterpriseProfileVersion, LocationType
from app.models.scheme import Scheme
from app.models.rule import EligibilityRule, RuleOperator
from app.rules.engine import SchemeEvaluator
from backend.tests.test_rule_engine import MockRule
from backend.tests.test_evaluator import MockScheme, MockVersion

# Import the ingestion pipeline
from scripts.ingest_ml_clusters_to_backend import (
    ingest_ml_clusters,
    resolve_establishment_key,
    load_input_data,
)


@pytest.fixture
def temp_db(tmp_path):
    """Creates an isolated temporary SQLite database for batch ingest testing."""
    db_file = tmp_path / "test_pipeline.db"
    db_url = f"sqlite:///{db_file}"
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = Session()

    # Pre-seed admin and test user
    admin_user = User(
        id=1,
        email="admin@schemematch.gov.in",
        hashed_password="fakepasswordhash",
        full_name="System Admin",
        role=UserRole.ADMIN,
    )
    session.add(admin_user)
    session.commit()

    yield session, db_url

    session.close()
    engine.dispose()


@pytest.fixture
def api_client(temp_db):
    """TestClient wired to the temporary test database."""
    session, _ = temp_db

    def override_get_db():
        try:
            yield session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    # Also override auth dependency to return admin user
    from app.api.deps import get_current_active_user
    admin = session.query(User).filter(User.id == 1).first()
    app.dependency_overrides[get_current_active_user] = lambda: admin

    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()


@pytest.fixture
def sample_synthetic_cluster_data(tmp_path):
    """Generates synthetic K-Prototypes cluster assignment Parquet and CSV files."""
    records = [
        {
            "establishment_key": "01001101001",  # Leading zero preservation test
            "receipts_component_sum_rs": 450000.0,
            "employment_total_headcount": 4,
            "tenure_under_current_owner_at_location": 2.0,
            "opex_total_rs": 280000.0,
            "gross_value_added_market_rs": 170000.0,
            "fixed_assets_owned_market_value_rs": 650000.0,
            "ownership_form": "PROPRIETARY",
            "nic_section": "C — Manufacturing",
            "b2i227": "1",  # Registered
            "b2i222": "2",  # No computer
            "b2i223": "2",  # No internet
            "cluster_label": 0,
        },
        {
            "establishment_key": "02002102001",  # Leading zero preservation test
            "receipts_component_sum_rs": 3800000.0,
            "employment_total_headcount": 8,
            "tenure_under_current_owner_at_location": 5.0,
            "opex_total_rs": 2900000.0,
            "gross_value_added_market_rs": 900000.0,
            "fixed_assets_owned_market_value_rs": 2200000.0,
            "ownership_form": "PARTNERSHIP_SAME_HOUSEHOLD",
            "nic_section": "C",
            "b2i227": "1",
            "b2i222": "1",  # Uses computer
            "b2i223": "1",  # Uses internet
            "cluster_label": 1,
        },
        {
            "establishment_key": "03003103001",
            "receipts_component_sum_rs": None,  # Missing value test
            "employment_total_headcount": 2,
            "tenure_under_current_owner_at_location": 1.5,
            "opex_total_rs": 95000.0,
            "gross_value_added_market_rs": None,
            "fixed_assets_owned_market_value_rs": 15000.0,
            "ownership_form": "PROPRIETARY_FEMALE",  # Legacy gendered collapse test
            "nic_section": "G — Wholesale and Retail",
            "b2i227": "2",
            "b2i222": "2",
            "b2i223": "2",
            "cluster_label": 2,
        },
    ]
    df = pd.DataFrame(records)

    csv_path = tmp_path / "synthetic_clusters.csv"
    df.to_csv(csv_path, index=False)

    parquet_path = tmp_path / "synthetic_clusters.parquet"
    df.to_parquet(parquet_path, index=False)

    metadata_path = tmp_path / "model_metadata.json"
    meta = {
        "algorithm": "K-Prototypes",
        "experiment_id": "synthetic_bench_kproto_k4_v1",
        "run_id": "synthetic_kproto_k4_benchmark_v1",
        "dataset_id": "SYNTHETIC_ASUSE_TEST_V1",
        "n_clusters": 3,
        "cluster_counts": {"0": 1, "1": 1, "2": 1},
    }
    with open(metadata_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)

    return csv_path, parquet_path, metadata_path


# ==============================================================================
# TESTS
# ==============================================================================

def test_importer_valid_import_csv(temp_db, sample_synthetic_cluster_data):
    """Tests valid CSV import and verifies establishment key leading zero preservation."""
    session, db_url = temp_db
    csv_path, _, metadata_path = sample_synthetic_cluster_data

    summary = ingest_ml_clusters(
        input_source=csv_path,
        metadata_source=metadata_path,
        db=session,
        update_existing=True,
    )

    assert summary["status"] == "COMPLETED"
    assert summary["total_records_processed"] == 3
    assert summary["successful_ingestions"] == 3
    assert summary["failed_records"] == 0
    assert summary["model_version"] == "synthetic_kproto_k4_benchmark_v1"
    assert summary["clustering_algorithm"] == "K-Prototypes"

    # Verify database persistence
    est1 = session.query(Establishment).filter(Establishment.establishment_key == "01001101001").first()
    assert est1 is not None
    assert est1.establishment_key == "01001101001"
    assert est1.establishment_key.startswith("0")

    prof1 = session.query(EnterpriseProfileVersion).filter(EnterpriseProfileVersion.establishment_id == est1.id).first()
    assert prof1 is not None
    assert prof1.cluster_id == 0
    assert prof1.cluster_algorithm == "K-Prototypes"
    assert prof1.cluster_model_version == "synthetic_kproto_k4_benchmark_v1"
    assert prof1.broad_sector == "MANUFACTURING"
    assert prof1.nic_section == "C"


def test_importer_valid_import_parquet(temp_db, sample_synthetic_cluster_data):
    """Tests valid Parquet import."""
    session, _ = temp_db
    _, parquet_path, metadata_path = sample_synthetic_cluster_data

    summary = ingest_ml_clusters(
        input_source=parquet_path,
        metadata_source=metadata_path,
        db=session,
        update_existing=True,
    )

    assert summary["status"] == "COMPLETED"
    assert summary["successful_ingestions"] == 3


def test_missing_required_columns(temp_db, tmp_path):
    """Tests that missing required columns raise an informative error."""
    session, _ = temp_db
    bad_df = pd.DataFrame({"some_feature": [1, 2, 3]})
    bad_csv = tmp_path / "bad.csv"
    bad_df.to_csv(bad_csv, index=False)

    with pytest.raises(ValueError, match="missing establishment identifier column"):
        ingest_ml_clusters(input_source=bad_csv, db=session)


def test_invalid_establishment_keys(temp_db, tmp_path):
    """Tests that keys shorter or longer than 11 non-numeric chars are rejected."""
    session, _ = temp_db
    df = pd.DataFrame([
        {"establishment_key": "SHORT", "cluster_label": 1},
        {"establishment_key": "123456789012345", "cluster_label": 1},
        {"establishment_key": None, "cluster_label": 1},
    ])
    csv_file = tmp_path / "invalid_keys.csv"
    df.to_csv(csv_file, index=False)

    summary = ingest_ml_clusters(input_source=csv_file, db=session)
    assert summary["failed_records"] == 3
    assert summary["successful_ingestions"] == 0
    assert len(summary["errors"]) == 3


def test_repeated_imports_avoid_duplicate_establishments(temp_db, sample_synthetic_cluster_data):
    """
    CRITICAL REQUIREMENT: Repeated imports must not create duplicate establishments.
    With update_existing=True, it updates in-place.
    """
    session, _ = temp_db
    csv_path, _, metadata_path = sample_synthetic_cluster_data

    # First import
    summary1 = ingest_ml_clusters(input_source=csv_path, metadata_source=metadata_path, db=session, update_existing=True)
    assert summary1["records_created"] == 3
    assert session.query(Establishment).count() == 3
    assert session.query(EnterpriseProfileVersion).count() == 3

    # Second import of same file
    summary2 = ingest_ml_clusters(input_source=csv_path, metadata_source=metadata_path, db=session, update_existing=True)
    assert summary2["records_updated"] == 3
    assert summary2["records_created"] == 0

    # Establishment count remains strictly 3 (NO DUPLICATE ESTABLISHMENTS!)
    assert session.query(Establishment).count() == 3
    # Version count remains 3 because update_existing updated in place
    assert session.query(EnterpriseProfileVersion).count() == 3


def test_missing_feature_values_preserved(temp_db, sample_synthetic_cluster_data):
    """
    AGENTS.md Rule 6: Missing survey values must NOT be imputed or fabricated.
    """
    session, _ = temp_db
    csv_path, _, metadata_path = sample_synthetic_cluster_data
    ingest_ml_clusters(input_source=csv_path, metadata_source=metadata_path, db=session)

    # Establishment 3 had None receipts and GVA
    est3 = session.query(Establishment).filter(Establishment.establishment_key == "03003103001").first()
    prof3 = session.query(EnterpriseProfileVersion).filter(EnterpriseProfileVersion.establishment_id == est3.id).first()

    assert prof3.receipts_component_sum_rs is None
    assert prof3.gross_value_added_market_rs is None
    assert prof3.annual_turnover_rs is None  # Strictly not fabricated


def test_receipts_never_derived_to_turnover(temp_db, sample_synthetic_cluster_data):
    """
    CRITICAL RULE: Operational receipts sum (receipts_component_sum_rs)
    must NEVER be copied into statutory annual legal turnover (annual_turnover_rs).
    """
    session, _ = temp_db
    csv_path, _, metadata_path = sample_synthetic_cluster_data
    ingest_ml_clusters(input_source=csv_path, metadata_source=metadata_path, db=session)

    est1 = session.query(Establishment).filter(Establishment.establishment_key == "01001101001").first()
    prof1 = session.query(EnterpriseProfileVersion).filter(EnterpriseProfileVersion.establishment_id == est1.id).first()

    assert prof1.receipts_component_sum_rs == 450000.0
    assert prof1.annual_turnover_rs is None  # Must remain None!


def test_backend_api_retrieval(api_client, temp_db, sample_synthetic_cluster_data):
    """
    Demonstrates end-to-end integration:
    Import -> Database -> Backend FastAPI endpoint retrieval via HTTP.
    """
    session, _ = temp_db
    csv_path, _, metadata_path = sample_synthetic_cluster_data
    ingest_ml_clusters(input_source=csv_path, metadata_source=metadata_path, db=session)

    # 1. Query establishment by key
    resp = api_client.get("/api/profiles/by-key/01001101001")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["establishment_key"] == "01001101001"
    assert data["enterprise_name"] == "ASUSE Enterprise 01001101001"

    # 2. Query active profile version by key
    resp_prof = api_client.get("/api/profiles/by-key/01001101001/active-profile")
    assert resp_prof.status_code == 200, resp_prof.text
    pdata = resp_prof.json()
    assert pdata["cluster_id"] == 0
    assert pdata["cluster_algorithm"] == "K-Prototypes"
    assert pdata["cluster_model_version"] == "synthetic_kproto_k4_benchmark_v1"
    assert pdata["receipts_component_sum_rs"] == 450000.0
    assert pdata["annual_turnover_rs"] is None  # Verified untouched


def test_cluster_label_has_no_impact_on_eligibility(temp_db, sample_synthetic_cluster_data):
    """
    MANDATORY NON-INTERFERENCE GUARANTEE:
    Cluster membership must never determine statutory scheme eligibility.
    """
    rules = [
        MockRule("STATE_RULE", "establishment.state_code", "EQ", "PB", is_mandatory=True),
        MockRule("TURNOVER_RULE", "profile.annual_turnover_rs", "LTE", 10000000.0, is_mandatory=True),
    ]

    base_ctx = {
        "establishment": {"state_code": "PB"},
        "applicant": {"age": 35},
        "profile": {"annual_turnover_rs": 500000.0},
    }

    # Evaluate identical profile assigned to Cluster 0 vs Cluster 2
    res_c0 = SchemeEvaluator.evaluate_scheme(MockScheme(), MockVersion(), rules, {**base_ctx, "cluster": {"cluster_id": 0}})
    res_c2 = SchemeEvaluator.evaluate_scheme(MockScheme(), MockVersion(), rules, {**base_ctx, "cluster": {"cluster_id": 2}})

    assert res_c0.status == res_c2.status
    assert res_c0.passed_count == res_c2.passed_count
    assert res_c0.failed_count == res_c2.failed_count


def test_complete_path_all_core6_and_categoricals(api_client, temp_db, tmp_path):
    """
    REGRESSION TEST:
    Verifies the complete path:
    CSV -> Importer -> Adapter -> Database -> API Response.
    Includes all 6 numerical CORE6 features and all 3 categorical ASUSE features ('1'/'2').
    Guarantees no monetary numbers enter categorical fields and no categorical codes enter monetary fields.
    """
    session, _ = temp_db

    # Construct test record with all 6 CORE6 and all 3 categoricals
    record = {
        "establishment_key": "09988776655",
        "receipts_component_sum_rs": 750000.0,
        "employment_total_headcount": 5,
        "tenure_under_current_owner_at_location": 3.5,
        "opex_total_rs": 420000.0,
        "gross_value_added_market_rs": 330000.0,
        "fixed_assets_owned_market_value_rs": 850000.0,
        "ownership_form": "PROPRIETARY",
        "nic_section": "C",
        "b2i227": "1",  # Registered under any act (1=Yes)
        "b2i222": "2",  # Used computer (2=No)
        "b2i223": "1",  # Used internet (1=Yes)
        "cluster_label": 2,
    }

    df = pd.DataFrame([record])
    csv_file = tmp_path / "complete_path_test.csv"
    df.to_csv(csv_file, index=False)

    meta = {
        "run_id": "synthetic_kproto_k4_benchmark_v1",
        "algorithm": "K-Prototypes",
    }
    meta_file = tmp_path / "complete_path_meta.json"
    with open(meta_file, "w", encoding="utf-8") as f:
        json.dump(meta, f)

    # 1. Ingest via batch pipeline
    summary = ingest_ml_clusters(input_source=csv_file, metadata_source=meta_file, db=session)
    assert summary["successful_ingestions"] == 1
    assert summary["failed_records"] == 0

    # 2. Verify Database Persistence directly
    est = session.query(Establishment).filter(Establishment.establishment_key == "09988776655").first()
    assert est is not None
    assert est.establishment_key == "09988776655"

    prof = session.query(EnterpriseProfileVersion).filter(EnterpriseProfileVersion.establishment_id == est.id).first()
    assert prof is not None

    # Categorical verification in Database (must be exact source codes "1" and "2", NEVER monetary values)
    assert prof.b2i227 == "1"
    assert prof.b2i222 == "2"
    assert prof.b2i223 == "1"
    assert prof.ownership_form == "PROPRIETARY"
    assert prof.nic_section == "C"

    # CORE6 Numerical verification in Database
    assert prof.receipts_component_sum_rs == 750000.0
    assert prof.employment_total_headcount == 5
    assert prof.tenure_under_current_owner_at_location == 3.5
    assert prof.opex_total_rs == 420000.0
    assert prof.gross_value_added_market_rs == 330000.0
    assert prof.fixed_assets_owned_market_value_rs == 850000.0

    # Decoupled fields must remain None
    assert prof.annual_turnover_rs is None
    assert prof.term_loan_requested_rs is None

    # 3. Verify API Response via HTTP endpoint
    resp = api_client.get("/api/profiles/by-key/09988776655/active-profile")
    assert resp.status_code == 200, resp.text
    api_data = resp.json()

    # Exact field assertions on serialized API output
    assert api_data["b2i227"] == "1"
    assert api_data["b2i222"] == "2"
    assert api_data["b2i223"] == "1"
    assert api_data["receipts_component_sum_rs"] == 750000.0
    assert api_data["employment_total_headcount"] == 5
    assert api_data["tenure_under_current_owner_at_location"] == 3.5
    assert api_data["opex_total_rs"] == 420000.0
    assert api_data["gross_value_added_market_rs"] == 330000.0
    assert api_data["fixed_assets_owned_market_value_rs"] == 850000.0
    assert api_data["ownership_form"] == "PROPRIETARY"
    assert api_data["nic_section"] == "C"
    assert api_data["annual_turnover_rs"] is None
    assert api_data["term_loan_requested_rs"] is None


def test_monetary_values_strictly_rejected_for_categorical_fields(temp_db, tmp_path):
    """
    REGRESSION TEST:
    Proves that monetary values (e.g. 1250000.0, 450000.0, 280000.0) cannot enter
    categorical ASUSE survey fields (b2i227, b2i222, b2i223).
    """
    session, _ = temp_db

    # 1. Test CSV with monetary numbers placed in categorical columns
    corrupt_record = {
        "establishment_key": "01234567890",
        "receipts_component_sum_rs": 100000.0,
        "cluster_label": 1,
        "b2i227": 1250000.0,  # Corrupt: monetary value in registration code
        "b2i222": 450000.0,   # Corrupt: monetary value in computer use code
        "b2i223": 280000.0,   # Corrupt: monetary value in internet use code
    }

    df = pd.DataFrame([corrupt_record])
    csv_file = tmp_path / "corrupt_categorical.csv"
    df.to_csv(csv_file, index=False)

    summary = ingest_ml_clusters(input_source=csv_file, db=session)
    assert summary["failed_records"] == 1
    assert summary["successful_ingestions"] == 0
    assert "must be an ASUSE binary survey response" in summary["errors"][0]["error"]

    # Ensure nothing was committed to DB for this key
    est = session.query(Establishment).filter(Establishment.establishment_key == "01234567890").first()
    assert est is None

    # 2. Test direct Pydantic validation failure
    from app.schemas.member1 import Member1ASUSECategoricalFeatures
    from pydantic import ValidationError

    with pytest.raises(ValidationError) as exc_info:
        Member1ASUSECategoricalFeatures(b2i227="1250000.0")
    assert "must be an ASUSE binary survey response" in str(exc_info.value)

    with pytest.raises(ValidationError) as exc_info:
        Member1ASUSECategoricalFeatures(b2i222=450000.0)
    assert "must be an ASUSE binary survey response" in str(exc_info.value)

    with pytest.raises(ValidationError) as exc_info:
        Member1ASUSECategoricalFeatures(b2i223=280000)
    assert "must be an ASUSE binary survey response" in str(exc_info.value)

