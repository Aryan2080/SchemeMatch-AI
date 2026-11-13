"""SchemeMatch final-output preprocessing pipeline.

Reads the canonical Stage 2.2 master and produces 4 deterministic outputs
under `data/processed/final_outputs/`:

  - SchemeMatch_Enterprise_Profiles_v1.{csv,parquet}  (human-readable)
  - SchemeMatch_Clustering_Matrix_v1.{csv,parquet}    (encoded + scaled)
  - SchemeMatch_Entity_Key_v1.csv                      (row_id -> composite key)
  - feature_manifest_v1.csv                             (per-feature lineage)

The canonical master is NEVER modified. No auto-imputation. NaN preserved.

Scaling policy
--------------
- Continuous numerical features: fit RobustScaler on NON-NULL values (median/IQR),
  apply as (x - median) / IQR, NaN propagates. RobustScaler chosen over
  StandardScaler because post-log1p distributions still have heavy right tails.
- Binary and multi-hot indicators: kept at {0, 1, NaN}; NO scaling.
- Fitted scaler parameters (median, IQR per column) are persisted in
  `data/processed/final_outputs/scaler_params.json` for reproducibility.

Sector representation (per authorization §3.B)
---------------------------------------------
- Chosen primary: NIC-2008 alphabetical section (one-hot A-U, 21 cols).
- Activity groups (5) and raw activity flags (14) are kept in the Enterprise
  Profiles for interpretability but OMITTED from the Clustering Matrix to
  avoid triple-counting the sector dimension.

Tenure (per §3.A)
-----------------
- Clustering matrix uses `tenure_sqrt` (gentler shape); raw tenure (years) is
  retained in Enterprise Profiles for interpretability.
"""
from __future__ import annotations
import io, json, os, sys, time
from pathlib import Path

_D_TMP = Path(r"D:/Unsupervised/.tmp")
_D_TMP.mkdir(parents=True, exist_ok=True)
for v in ("TMP", "TEMP", "TMPDIR"):
    os.environ[v] = str(_D_TMP)
os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
pa.set_cpu_count(1)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from schememmatch import labels as L
from schememmatch.logging_utils import get_logger
from schememmatch.nic_sections import NIC_SECTION_LABEL

log = get_logger("final_pipeline")

ROOT = Path(r"D:/Unsupervised")
MASTER = ROOT / "data/processed/master_establishment.parquet"
GEN_MATRIX = ROOT / "data/processed/feature_selection/candidate_matrix_general.parquet"
OUT_DIR = ROOT / "data/processed/final_outputs"
OUT_DIR.mkdir(parents=True, exist_ok=True)

KEY = ["fsu", "segno", "sss", "estno"]
L2_ROW_COUNT = 712_651
RANDOM_SEED = 20261109


# ---------------------------------------------------------------------------
# Enterprise Profiles v1
# ---------------------------------------------------------------------------
def build_enterprise_profiles() -> pd.DataFrame:
    log.info("Building Enterprise Profiles v1 ...")
    needed = KEY + [
        "mlt",
        "ownership_form", "is_exporter", "tenure_under_current_owner_at_location",
        "b2i201", "b2i209", "b2i211", "b2i212", "b2i213", "b2i214", "b2i216",
        "b2i219", "b2i222", "b2i223", "b2i227",
        "b2i208", "b2i215", "b2i217", "b2i218", "b2i202a", "b2i202b",
        # Numerical monetary / count (raw, not scaled)
        "opex_total_rs", "receipts_component_sum_rs",
        "gross_value_added_market_rs", "employment_total_headcount",
        "fixed_assets_owned_market_value_rs",
        "fixed_assets_hired_market_value_rs",
        "fixed_assets_net_additions_owned_rs",
        "compensation_total_rs", "outstanding_loan_total_rs",
        "taxes_on_production_rs", "net_value_added_non_market_rs",
        "fixed_assets_land_net_additions_rs",
        "loans_source_count",
        "loans_collateral_free_or_subsidized_any",
    ] + [f"b2pt1i{i}" for i in range(251, 265)]

    m = pq.read_table(MASTER, columns=needed).to_pandas()
    prof = pd.DataFrame(index=m.index)
    # Composite identifier columns kept for traceability
    for k in KEY:
        prof[k] = m[k].astype("string")
    prof["survey_weight_mlt"] = m["mlt"].astype("Int64")

    # Structural labels
    prof["ownership_form"] = m["ownership_form"].map(L.OWNERSHIP_FORM_LABELS)
    prof["is_exporter"] = m["is_exporter"].astype("boolean")

    # Tenure (raw years; preserve NaN)
    prof["years_under_current_owner_at_location"] = m[
        "tenure_under_current_owner_at_location"].astype("Float64")
    prof["year_of_initial_operation_current_owner"] = m["b2i215"].astype("Int64")

    # Labelled Vol II categoricals
    prof["establishment_type"] = L.apply_label_map(m["b2i213"].astype("Int64"), L.B2I213)
    prof["non_profit_status"] = L.apply_label_map(m["b2i209"].astype("Int64"), L.B2I209)
    prof["account_type"] = L.apply_label_map(m["b2i211"].astype("Int64"), L.B2I211)
    prof["location_of_establishment"] = L.apply_label_map(m["b2i212"].astype("Int64"), L.B2I212)
    prof["years_of_operation_band"] = L.apply_label_map(m["b2i214"].astype("Int64"), L.B2I214)
    prof["nature_of_operation"] = L.apply_label_map(m["b2i216"].astype("Int64"), L.B2I216)

    # Yes/No booleans
    def _yn(code_series):
        v = code_series.astype("Int64")
        out = pd.Series(pd.NA, index=v.index, dtype="boolean")
        out[v == 1] = True
        out[v == 2] = False
        return out
    prof["mixed_activity"] = _yn(m["b2i201"])
    prof["audited_books_maintained"] = _yn(m["b2i219"])
    prof["uses_computer"] = _yn(m["b2i222"])
    prof["uses_internet"] = _yn(m["b2i223"])
    prof["has_any_registration"] = _yn(m["b2i227"])

    # Operational
    prof["count_other_economic_activities"] = m["b2i208"].astype("Int64")
    prof["months_operated_last_365_days"] = m["b2i217"].astype("Int64")
    prof["hours_operated_per_day"] = m["b2i218"].astype("Int64")

    # NIC section (letter + readable label)
    from schememmatch.nic_sections import nic_division_to_section
    nic_div = m["b2i202a"].astype("Int64")
    prof["nic_2digit_division"] = nic_div
    sec = nic_div.map(lambda d: nic_division_to_section(d) if pd.notna(d) else pd.NA)
    prof["nic_section_letter"] = sec.astype("string")
    prof["nic_section_name"] = sec.map(
        lambda s: NIC_SECTION_LABEL.get(s, pd.NA) if pd.notna(s) else pd.NA
    ).astype("string")
    prof["nic_5digit_major_activity"] = m["b2i202b"].astype("Int64")

    # Monetary values (raw rupees; NaN preserved)
    prof["operating_expenses_rs"] = m["opex_total_rs"].astype("Float64")
    prof["receipts_total_rs"] = m["receipts_component_sum_rs"].astype("Float64")
    prof["gross_value_added_rs"] = m["gross_value_added_market_rs"].astype("Float64")
    prof["taxes_on_production_rs"] = m["taxes_on_production_rs"].astype("Float64")
    prof["net_value_added_non_market_rs"] = m["net_value_added_non_market_rs"].astype("Float64")
    prof["employment_headcount"] = m["employment_total_headcount"].astype("Float64")
    prof["compensation_total_rs"] = m["compensation_total_rs"].astype("Float64")
    prof["fixed_assets_owned_market_value_rs"] = m["fixed_assets_owned_market_value_rs"].astype("Float64")
    prof["fixed_assets_hired_market_value_rs"] = m["fixed_assets_hired_market_value_rs"].astype("Float64")
    prof["fixed_assets_net_additions_owned_rs"] = m["fixed_assets_net_additions_owned_rs"].astype("Float64")
    prof["fixed_assets_land_net_additions_rs"] = m["fixed_assets_land_net_additions_rs"].astype("Float64")
    prof["outstanding_loan_total_rs"] = m["outstanding_loan_total_rs"].astype("Float64")

    # Loans flags
    prof["loans_distinct_source_count"] = m["loans_source_count"].astype("Float64")
    cf = m["loans_collateral_free_or_subsidized_any"].astype("boolean")
    prof["loans_collateral_free_or_subsidized_any"] = cf

    # Non-market indicator (composite from master columns already in canonical)
    nm_flag = (m["b2i209"].astype("Int64") == 1) | (m["b2i202b"].astype("Int64") == 70100)
    prof["is_non_market_establishment"] = nm_flag.astype("boolean")

    # Activity flags & multi-hot groups (preserve for interpretability)
    from schememmatch.activity_groups import ACTIVITY_FLAGS, ACTIVITY_GROUPS
    for f, descr in ACTIVITY_FLAGS.items():
        v = m[f].astype("Int64")
        prof[f"activity_{f.replace('b2pt1', '')}"] = _yn(v)
    for grp_name, flags in ACTIVITY_GROUPS.items():
        any_yes = pd.Series(False, index=m.index)
        any_valid = pd.Series(False, index=m.index)
        for f in flags:
            v = m[f].astype("Int64")
            any_yes |= (v == 1).fillna(False)
            any_valid |= v.notna()
        combined = pd.Series(pd.NA, index=m.index, dtype="boolean")
        combined[any_valid & any_yes] = True
        combined[any_valid & ~any_yes] = False
        prof[grp_name] = combined

    assert len(prof) == L2_ROW_COUNT
    return prof


# ---------------------------------------------------------------------------
# Clustering Matrix v1 (encoded + scaled; NaN preserved)
# ---------------------------------------------------------------------------
def build_clustering_matrix() -> tuple[pd.DataFrame, dict]:
    log.info("Building Clustering Matrix v1 ...")

    # Load the Phase 2 general matrix (already transformed via log1p / signed_log / sqrt etc.)
    gm = pq.read_table(GEN_MATRIX).to_pandas()
    assert len(gm) == L2_ROW_COUNT

    # Columns to EXCLUDE from clustering matrix (per authorization §3.E/B)
    EXCLUDE = set(KEY)  # composite key — never in model matrix
    EXCLUDE.add("tenure_years_raw")  # pick sqrt instead
    # Drop activity groups + raw flags; use NIC section as primary sector representation
    EXCLUDE.update({"activity_group_manufacturing", "activity_group_trade",
                     "activity_group_transport_logistics",
                     "activity_group_accommodation_food",
                     "activity_group_other_services"})
    EXCLUDE.update(c for c in gm.columns if c.startswith("activity_flag_"))

    model_cols = [c for c in gm.columns if c not in EXCLUDE]
    log.info("  model-feature candidate count (pre-scaling): %d", len(model_cols))

    # Partition into scale-worthy numeric vs 0/1 indicator
    NUMERIC_TO_SCALE = {
        "opex_total_rs_log1p",
        "receipts_component_sum_rs_log1p",
        "gross_value_added_market_rs_signedlog",
        "employment_total_headcount_log1p",
        "fixed_assets_owned_market_value_rs_log1p",
        "fixed_assets_hired_market_value_rs_log1p",
        "fixed_assets_net_additions_owned_rs_signedlog",
        "tenure_years_sqrt",
        "count_other_activities_log1p",
        "months_operated_raw",
        "hours_per_day_raw",
    }

    scaler_params: dict[str, dict] = {}
    out = pd.DataFrame(index=gm.index)
    for col in model_cols:
        series = gm[col]
        if col in NUMERIC_TO_SCALE:
            # Fit RobustScaler on NON-NULL values: (x - median) / IQR
            nn = series.dropna().astype("float64")
            median = float(np.median(nn))
            q25, q75 = np.percentile(nn, [25, 75])
            iqr = float(q75 - q25)
            if iqr == 0.0:
                iqr = 1.0  # degenerate (shouldn't happen for our features)
            scaler_params[col] = {"median": median, "iqr": iqr,
                                    "scaler": "RobustScaler"}
            out[col + "_scaled"] = (
                (series.astype("float64") - median) / iqr).astype("Float64")
        else:
            # Binary / one-hot / multi-hot: keep at 0/1 (NaN preserved via Int8)
            # Cast ints to Int8 (preserves NaN)
            v = series
            # Already Int8 in most cases; coerce otherwise
            if str(v.dtype).lower() not in ("int8", "int16"):
                v = v.astype("Int8")
            out[col] = v

    # Deterministic column order
    out = out[sorted(out.columns)]
    log.info("  clustering matrix shape: %d x %d", len(out), out.shape[1])
    return out, scaler_params


# ---------------------------------------------------------------------------
# Entity key + manifest
# ---------------------------------------------------------------------------
def build_entity_key() -> pd.DataFrame:
    log.info("Building entity-key mapping ...")
    m = pq.read_table(MASTER, columns=KEY).to_pandas()
    ek = pd.DataFrame({
        "row_id": np.arange(L2_ROW_COUNT, dtype=np.int64),
        "fsu":    m["fsu"].astype("string"),
        "segno":  m["segno"].astype("string"),
        "sss":    m["sss"].astype("string"),
        "estno":  m["estno"].astype("string"),
    })
    return ek


def build_feature_manifest(profile_cols: list[str],
                             matrix_cols: list[str],
                             scaler_params: dict) -> pd.DataFrame:
    rows: list[dict] = []
    for c in profile_cols:
        rows.append({"output": "enterprise_profiles", "column": c,
                      "role": "human_readable", "transform": "label_or_raw",
                      "scaler": "none"})
    for c in matrix_cols:
        if c.endswith("_scaled"):
            raw = c[:-len("_scaled")]
            sp = scaler_params.get(raw, {})
            rows.append({"output": "clustering_matrix", "column": c,
                          "role": "numerical",
                          "transform": "log1p/signed_log1p/sqrt/identity",
                          "scaler": sp.get("scaler", ""),
                          "median": sp.get("median"),
                          "iqr": sp.get("iqr")})
        else:
            rows.append({"output": "clustering_matrix", "column": c,
                          "role": "binary_or_one_hot",
                          "transform": "identity",
                          "scaler": "none"})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------
def main() -> None:
    t0 = time.perf_counter()
    log.info("Final pipeline started.  Output dir: %s", OUT_DIR)

    # 1. Enterprise profiles
    prof = build_enterprise_profiles()
    pp = OUT_DIR / "SchemeMatch_Enterprise_Profiles_v1.parquet"
    prof.to_parquet(pp, engine="pyarrow", compression="zstd", index=False)
    log.info("wrote %s (%d x %d)", pp, len(prof), prof.shape[1])
    # CSV
    pc = OUT_DIR / "SchemeMatch_Enterprise_Profiles_v1.csv"
    prof.to_csv(pc, index=False)
    log.info("wrote %s", pc)

    # 2. Clustering matrix
    cm, scaler_params = build_clustering_matrix()
    cp = OUT_DIR / "SchemeMatch_Clustering_Matrix_v1.parquet"
    cm.to_parquet(cp, engine="pyarrow", compression="zstd", index=False)
    log.info("wrote %s (%d x %d)", cp, len(cm), cm.shape[1])
    cc = OUT_DIR / "SchemeMatch_Clustering_Matrix_v1.csv"
    cm.to_csv(cc, index=False)
    log.info("wrote %s", cc)

    # 3. Entity key
    ek = build_entity_key()
    kp = OUT_DIR / "SchemeMatch_Entity_Key_v1.csv"
    ek.to_csv(kp, index=False)
    log.info("wrote %s (%d rows)", kp, len(ek))

    # 4. Feature manifest + scaler params
    manifest = build_feature_manifest(list(prof.columns), list(cm.columns),
                                        scaler_params)
    mfp = OUT_DIR / "feature_manifest_v1.csv"
    manifest.to_csv(mfp, index=False)
    log.info("wrote %s (%d rows)", mfp, len(manifest))

    sp_path = OUT_DIR / "scaler_params.json"
    sp_path.write_text(json.dumps(scaler_params, indent=2), encoding="utf-8")
    log.info("wrote %s", sp_path)

    # 5. Record random seed and run summary
    summary = {
        "random_seed":                   RANDOM_SEED,
        "canonical_master_path":         str(MASTER),
        "general_candidate_matrix_path": str(GEN_MATRIX),
        "rows":                          L2_ROW_COUNT,
        "profile_cols":                  prof.shape[1],
        "matrix_cols":                   cm.shape[1],
        "elapsed_sec":                   round(time.perf_counter() - t0, 2),
    }
    (OUT_DIR / "run_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8")
    log.info("Final pipeline complete in %.1fs", summary["elapsed_sec"])


if __name__ == "__main__":
    main()
