#!/usr/bin/env python3
"""
Batch Ingestion Pipeline: Member 1 ML Clusters -> Member 2 Backend Database.

Connects unsupervised K-Prototypes clustering assignments and ASUSE 2025 features
to the FastAPI/SQLAlchemy application database conforming strictly to Contract v2.0.0.

Guarantees:
- Preserves 11-character establishment_key, strictly retaining leading zeros.
- Enforces semantic safety: receipts_component_sum_rs is never mapped to legal turnover.
- Preserves gender-neutral ownership_form per AGENTS.md Rule 13.
- Normalizes NIC section strings (e.g. 'C — Manufacturing') to canonical 1-letter codes.
- Distinguishes synthetic benchmark models from real survey-derived models.
- Avoids duplicate establishments during repeated imports.
- Cluster membership never determines statutory scheme eligibility.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

# Ensure backend and root paths are available in sys.path
SCRIPT_DIR = Path(__file__).resolve().parent
ROOT_DIR = SCRIPT_DIR.parent
BACKEND_DIR = ROOT_DIR / "backend" / "backend"

for p in [str(ROOT_DIR), str(BACKEND_DIR), str(ROOT_DIR / "backend")]:
    if p not in sys.path:
        sys.path.insert(0, p)

import pandas as pd
import numpy as np

# SQLAlchemy & App imports
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

try:
    from app.config import settings
    from app.database import Base, get_db
    from app.models.profile import Establishment, EnterpriseProfileVersion
    from app.models.user import User, UserRole
    from app.schemas.member1 import (
        Member1ASUSECore6Features,
        Member1ASUSECategoricalFeatures,
        Member1ClusterMetadata,
        Member1ProfileIngestRequest,
    )
    from app.services.member1_adapter import Member1IntegrationAdapter
except ImportError as e:
    raise ImportError(
        f"Failed to import backend modules: {e}. "
        f"Ensure PYTHONPATH includes '{BACKEND_DIR}'."
    )


def resolve_establishment_key(raw_val: Any) -> Optional[str]:
    """
    Resolves and preserves an 11-character establishment key string.
    Never casts to int in a way that destroys leading zeros.
    """
    if pd.isna(raw_val) or raw_val is None:
        return None
    s = str(raw_val).strip()
    if not s or s.lower() in ("nan", "none", "null"):
        return None
    # If purely numeric and length < 11, zero-pad to restore lost leading zeros from CSV
    if s.isdigit() and len(s) < 11:
        s = s.zfill(11)
    return s


def sanitize_value(val: Any) -> Any:
    """Converts NaN/pd.NA/None to Python None, numeric scalars to float/int."""
    if pd.isna(val) or val is None:
        return None
    if isinstance(val, (np.floating, float)):
        return float(val) if not np.isnan(val) else None
    if isinstance(val, (np.integer, int)):
        return int(val)
    if isinstance(val, str):
        cleaned = val.strip()
        return cleaned if cleaned else None
    return val


def load_input_data(input_path: Union[str, Path]) -> pd.DataFrame:
    """Loads Parquet or CSV into a DataFrame preserving string keys."""
    p = Path(input_path)
    if not p.exists():
        raise FileNotFoundError(f"Input cluster file not found: {p}")

    if p.suffix.lower() == ".parquet":
        df = pd.read_parquet(p)
    elif p.suffix.lower() in (".csv", ".txt"):
        # Explicitly pass dtype=str for key columns to prevent integer truncation
        df = pd.read_csv(p, dtype={"establishment_key": str, "fsu_segno_sss_estno": str, "b2i227": str, "b2i222": str, "b2i223": str})
    else:
        raise ValueError(f"Unsupported file format: {p.suffix}. Expected .parquet or .csv")

    return df


def load_model_metadata(metadata_path: Optional[Union[str, Path, dict]]) -> Dict[str, Any]:
    """Loads model metadata from JSON or returns empty dict."""
    if metadata_path is None:
        return {}
    if isinstance(metadata_path, dict):
        return metadata_path
    p = Path(metadata_path)
    if not p.exists():
        return {}
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)


def ingest_ml_clusters(
    input_source: Union[str, Path, pd.DataFrame],
    metadata_source: Optional[Union[str, Path, dict]] = None,
    db: Optional[Session] = None,
    db_url: Optional[str] = None,
    user_id: int = 1,
    update_existing: bool = True,
    dry_run: bool = False,
    model_version_override: Optional[str] = None,
    algorithm_override: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Ingests K-Prototypes clustering assignments into backend database.

    Args:
        input_source: File path (CSV/Parquet) or pre-loaded DataFrame.
        metadata_source: Optional model metadata JSON path or dict.
        db: Active SQLAlchemy Session (optional; creates one if None).
        db_url: Database URL to connect to if db is not provided.
        user_id: Ingesting user ID (default 1).
        update_existing: If True, updates existing establishment profile versions on re-run.
        dry_run: If True, validates rows without database commit.
        model_version_override: Explicit model version identifier.
        algorithm_override: Explicit clustering algorithm name.

    Returns:
        Structured ingestion summary dictionary.
    """
    start_time = time.time()

    # 1. Load DataFrame
    if isinstance(input_source, pd.DataFrame):
        df = input_source.copy()
    else:
        df = load_input_data(input_source)

    # 2. Load Metadata
    metadata = load_model_metadata(metadata_source)
    algorithm = algorithm_override or metadata.get("algorithm") or "K-Prototypes"
    
    # Strictly resolve model version; never falsely claim real P2-PILOT on synthetic data
    model_ver = model_version_override or metadata.get("run_id") or metadata.get("experiment_id") or "synthetic_kproto_k4_benchmark_v1"

    # Identify column mappings
    cols = {c.lower(): c for c in df.columns}
    
    key_col = cols.get("establishment_key") or cols.get("fsu_segno_sss_estno") or cols.get("asuse_establishment_id")
    cluster_col = cols.get("cluster_id") or cols.get("cluster_label") or cols.get("cluster") or cols.get("cluster_assignment")

    if not key_col:
        raise ValueError(f"Input dataset missing establishment identifier column. Available columns: {list(df.columns)}")
    if not cluster_col:
        raise ValueError(f"Input dataset missing cluster label column. Available columns: {list(df.columns)}")

    # 3. Setup Database Session
    close_db_at_end = False
    if db is None:
        target_url = db_url or os.getenv("DATABASE_URL", str(settings.DATABASE_URL))
        # Ensure SQLite path is absolute if using default relative path
        if target_url.startswith("sqlite:///./"):
            rel_file = target_url.replace("sqlite:///./", "")
            target_url = f"sqlite:///{BACKEND_DIR / rel_file}"
        
        connect_args = {"check_same_thread": False} if target_url.startswith("sqlite") else {}
        engine = create_engine(target_url, connect_args=connect_args)
        Base.metadata.create_all(bind=engine)
        SessionMaker = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        db = SessionMaker()
        close_db_at_end = True

    # Ensure target user exists for foreign key constraints
    ingest_user = db.query(User).filter(User.id == user_id).first()
    if not ingest_user and not dry_run:
        # Create system ingest user if missing
        ingest_user = User(
            id=user_id,
            email=f"system_ingest_{user_id}@schemematch.local",
            hashed_password="system_ingest_no_login",
            full_name="System Batch Ingest",
            role=UserRole.ADMIN,
        )
        db.add(ingest_user)
        db.commit()

    # 4. Process Rows
    total_rows = len(df)
    successful_count = 0
    created_count = 0
    updated_count = 0
    failed_count = 0
    errors: List[Dict[str, Any]] = []
    cluster_distribution: Dict[int, int] = {}

    try:
        for idx, row in df.iterrows():
            raw_key = row[key_col]
            est_key = resolve_establishment_key(raw_key)

            if not est_key or len(est_key) != 11:
                failed_count += 1
                errors.append({
                    "row_index": int(idx),
                    "establishment_key": raw_key,
                    "error": f"Invalid establishment_key: '{raw_key}' (must be 11-character string preserving leading zeros)."
                })
                continue

            raw_cluster = row[cluster_col]
            try:
                cluster_id_val = int(raw_cluster)
            except (ValueError, TypeError):
                failed_count += 1
                errors.append({
                    "row_index": int(idx),
                    "establishment_key": est_key,
                    "error": f"Invalid cluster ID: '{raw_cluster}' (must be integer)."
                })
                continue

            cluster_distribution[cluster_id_val] = cluster_distribution.get(cluster_id_val, 0) + 1

            # Build & Validate Features and Request Payload
            try:
                # Build CORE6 Features
                core6 = Member1ASUSECore6Features(
                    receipts_component_sum_rs=sanitize_value(row.get(cols.get("receipts_component_sum_rs"))),
                    employment_total_headcount=sanitize_value(row.get(cols.get("employment_total_headcount"))),
                    tenure_under_current_owner_at_location=sanitize_value(row.get(cols.get("tenure_under_current_owner_at_location"))),
                    opex_total_rs=sanitize_value(row.get(cols.get("opex_total_rs"))),
                    gross_value_added_market_rs=sanitize_value(row.get(cols.get("gross_value_added_market_rs"))),
                    fixed_assets_owned_market_value_rs=sanitize_value(row.get(cols.get("fixed_assets_owned_market_value_rs"))),
                )

                # Build Categoricals (validates b2i227, b2i222, b2i223 strictly as binary survey codes '1'/'2')
                categoricals = Member1ASUSECategoricalFeatures(
                    ownership_form=sanitize_value(row.get(cols.get("ownership_form"))),
                    nic_section=sanitize_value(row.get(cols.get("nic_section"))),
                    b2i227=sanitize_value(row.get(cols.get("b2i227"))),
                    b2i222=sanitize_value(row.get(cols.get("b2i222"))),
                    b2i223=sanitize_value(row.get(cols.get("b2i223"))),
                )

                # Build Cluster Metadata (DO NOT invent fake qualitative descriptions)
                cluster_name_val = sanitize_value(row.get(cols.get("cluster_name"))) or f"Cluster {cluster_id_val}"
                cluster_desc_val = sanitize_value(row.get(cols.get("cluster_description")))
                confidence_val = sanitize_value(row.get(cols.get("cluster_confidence"))) or sanitize_value(row.get(cols.get("confidence_score")))

                cluster_meta = Member1ClusterMetadata(
                    cluster_id=cluster_id_val,
                    cluster_name=cluster_name_val,
                    cluster_description=cluster_desc_val,
                    confidence_score=confidence_val,
                    model_version=model_ver,
                    algorithm_used=algorithm,
                )

                request = Member1ProfileIngestRequest(
                    establishment_key=est_key,
                    core6=core6,
                    categoricals=categoricals,
                    cluster=cluster_meta,
                )
            except Exception as ve:
                failed_count += 1
                errors.append({
                    "row_index": int(idx),
                    "establishment_key": est_key,
                    "error": f"Contract validation failed: {ve}"
                })
                continue

            if dry_run:
                successful_count += 1
                continue

            # Ingest via Adapter
            try:
                version, report = Member1IntegrationAdapter.ingest_member1_profile(
                    db=db,
                    request=request,
                    user_id=user_id,
                    update_if_exists=update_existing,
                )
                successful_count += 1
                if report.get("operation") == "UPDATED":
                    updated_count += 1
                else:
                    created_count += 1
            except Exception as ie:
                db.rollback()
                failed_count += 1
                errors.append({
                    "row_index": int(idx),
                    "establishment_key": est_key,
                    "error": f"Adapter ingestion failed: {ie}"
                })

    finally:
        if close_db_at_end:
            db.close()

    elapsed = round(time.time() - start_time, 3)

    summary = {
        "status": "COMPLETED" if failed_count == 0 else "COMPLETED_WITH_ERRORS",
        "dry_run": dry_run,
        "model_version": model_ver,
        "clustering_algorithm": algorithm,
        "total_records_processed": total_rows,
        "successful_ingestions": successful_count,
        "records_created": created_count,
        "records_updated": updated_count,
        "failed_records": failed_count,
        "cluster_distribution": cluster_distribution,
        "error_count": len(errors),
        "errors": errors[:50],  # Truncate error list if massive
        "elapsed_seconds": elapsed,
    }
    return summary


def main():
    parser = argparse.ArgumentParser(
        description="Ingest K-Prototypes clustering outputs and features into SchemeMatch backend."
    )
    parser.add_argument("--input", "-i", required=True, help="Path to input Parquet or CSV file.")
    parser.add_argument("--metadata", "-m", default=None, help="Path to model metadata JSON.")
    parser.add_argument("--db-url", default=None, help="Database URL (default: from settings or schemematch.db).")
    parser.add_argument("--user-id", type=int, default=1, help="Ingesting user ID.")
    parser.add_argument("--model-version", default=None, help="Override model version.")
    parser.add_argument("--algorithm", default=None, help="Override algorithm (default: K-Prototypes).")
    parser.add_argument("--no-update-existing", action="store_true", help="Always create new profile version instead of updating in-place.")
    parser.add_argument("--dry-run", action="store_true", help="Validate input without committing to database.")
    parser.add_argument("--output-summary", "-o", default=None, help="Write summary JSON to this path.")

    args = parser.parse_args()

    summary = ingest_ml_clusters(
        input_source=args.input,
        metadata_source=args.metadata,
        db_url=args.db_url,
        user_id=args.user_id,
        update_existing=not args.no_update_existing,
        dry_run=args.dry_run,
        model_version_override=args.model_version,
        algorithm_override=args.algorithm,
    )

    print("\n" + "=" * 60)
    print("SchemeMatch Batch Ingestion Summary")
    print("=" * 60)
    print(f"Status:               {summary['status']}")
    print(f"Dry Run:              {summary['dry_run']}")
    print(f"Model Version:        {summary['model_version']}")
    print(f"Algorithm:            {summary['clustering_algorithm']}")
    print(f"Total Processed:      {summary['total_records_processed']}")
    print(f"Successful:           {summary['successful_ingestions']} (Created: {summary['records_created']}, Updated: {summary['records_updated']})")
    print(f"Failed:               {summary['failed_records']}")
    print(f"Cluster Distribution: {summary['cluster_distribution']}")
    print(f"Elapsed Seconds:      {summary['elapsed_seconds']}s")
    print("=" * 60 + "\n")

    if summary["errors"]:
        print(f"Sample Errors ({len(summary['errors'])} total):")
        for err in summary["errors"][:5]:
            print(f"  - Row {err['row_index']}: {err['error']}")

    if args.output_summary:
        out_p = Path(args.output_summary)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        with open(out_p, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)
        print(f"Summary saved to: {out_p}")


if __name__ == "__main__":
    main()
