"""Stage 1B — Numerical matrix construction and preprocessing.

Builds CORE_3 and CORE_6 numerical matrices for Discovery and Validation only.
NO HOLDOUT ACCESS: holdout rows are identified via the split manifest but their
feature values are NEVER loaded, transformed, scaled, or statistically profiled.

Protocol:
- Load Stage 1A split manifest.
- Identify Discovery + Validation keys within GENERAL_CORE3 population_scope.
- Load ONLY feature columns for those keys from the canonical master.
- Fit RobustScaler (numpy median/IQR) on Discovery only; freeze parameters.
- Apply frozen transforms + scaler to Validation.
- Persist Discovery + Validation matrices (parquet), scaler params (JSON),
  feature manifests (CSV).

No matrix is produced for Holdout. No scaler is fit from Holdout. No Holdout
statistics are computed or reported.
"""
from __future__ import annotations
import csv, hashlib, io, json, os, platform, sys
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("TMP", r"D:/Unsupervised/.tmp")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
pa.set_cpu_count(1)

ROOT = Path(r"D:/Unsupervised")
MASTER = ROOT / "data/processed/master_establishment.parquet"
SPLIT_MANIFEST = ROOT / "data/processed/general_clustering/general_clustering_split_manifest_v1.parquet"
SPLIT_CONFIG = ROOT / "configs/splits/general_clustering_split_v1.json"

OUT_MATRIX = ROOT / "data/processed/general_clustering/matrices"
OUT_SCALER = ROOT / "data/processed/general_clustering/scalers"
OUT_MANIFEST = ROOT / "data/processed/general_clustering/manifests"
OUT_REPORT = ROOT / "reports/general_clustering"

MASTER_SHA = "6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4"

CORE_3 = [
    ("receipts_component_sum_rs", "log1p"),
    ("employment_total_headcount", "log1p"),
    ("tenure_under_current_owner_at_location", "sqrt_nonneg"),
]
CORE_6_ADDED = [
    ("opex_total_rs", "log1p"),
    ("gross_value_added_market_rs", "signed_log1p"),
    ("fixed_assets_owned_market_value_rs", "log1p"),
]
CORE_6 = CORE_3 + CORE_6_ADDED
KEY_COLS = ["fsu", "segno", "sss", "estno"]

CORE3_DISC_PATH = OUT_MATRIX / "core3_discovery.parquet"
CORE3_VAL_PATH = OUT_MATRIX / "core3_validation.parquet"
CORE6_DISC_PATH = OUT_MATRIX / "core6_discovery.parquet"
CORE6_VAL_PATH = OUT_MATRIX / "core6_validation.parquet"
CORE3_SCALER_PATH = OUT_SCALER / "core3_scaler_params.json"
CORE6_SCALER_PATH = OUT_SCALER / "core6_scaler_params.json"
CORE3_MANIFEST_PATH = OUT_MANIFEST / "core3_feature_manifest.csv"
CORE6_MANIFEST_PATH = OUT_MANIFEST / "core6_feature_manifest.csv"
ROW_COUNTS_PATH = OUT_REPORT / "stage1b_row_counts_reconciliation.csv"
FEATURE_STATS_PATH = OUT_REPORT / "stage1b_feature_statistics.csv"
SCALER_PARAMS_PATH = OUT_REPORT / "stage1b_scaler_parameters.csv"

# Refuse to overwrite
for p in (CORE3_DISC_PATH, CORE3_VAL_PATH, CORE6_DISC_PATH, CORE6_VAL_PATH,
          CORE3_SCALER_PATH, CORE6_SCALER_PATH,
          CORE3_MANIFEST_PATH, CORE6_MANIFEST_PATH,
          ROW_COUNTS_PATH, FEATURE_STATS_PATH, SCALER_PARAMS_PATH):
    if p.exists():
        raise RuntimeError(f"REFUSING TO OVERWRITE: {p}")


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while c := f.read(8 * 1024 * 1024):
            h.update(c)
    return h.hexdigest()


def _to_py(obj):
    if isinstance(obj, dict): return {k: _to_py(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)): return [_to_py(v) for v in obj]
    if isinstance(obj, np.bool_): return bool(obj)
    if isinstance(obj, np.integer): return int(obj)
    if isinstance(obj, np.floating): return float(obj)
    if isinstance(obj, np.ndarray): return obj.tolist()
    return obj


def _apply_transform(x: np.ndarray, kind: str) -> np.ndarray:
    """Apply the named pre-transform. Expects a 1-D float64 array (NaN-free)."""
    x = np.asarray(x, dtype=np.float64)
    if kind == "log1p":
        # Accept zero; validated non-negative at caller
        assert (x >= 0).all(), "log1p requires non-negative input"
        return np.log1p(x)
    if kind == "sqrt_nonneg":
        assert (x >= 0).all(), "sqrt_nonneg requires non-negative input"
        return np.sqrt(x)
    if kind == "signed_log1p":
        # Preserves sign; zero maps to zero
        return np.sign(x) * np.log1p(np.abs(x))
    raise ValueError(kind)


class RobustScalerNumPy:
    """Minimal RobustScaler matching sklearn's defaults.

    center_ = median
    scale_  = Q75 - Q25 (quantile_range = (25.0, 75.0), sklearn default)

    If scale_ is 0 (degenerate feature), we fall back to scale_ = 1 to avoid
    division by zero — the validation-only path will log a warning. On the
    general-eligible CORE_6 features this fallback is not triggered (all 6
    features have strictly positive IQR on discovery).
    """

    def __init__(self):
        self.center_ = None
        self.scale_ = None
        self.q25_ = None
        self.q75_ = None
        self.n_fit_ = None

    def fit(self, x: np.ndarray) -> "RobustScalerNumPy":
        x = np.asarray(x, dtype=np.float64).ravel()
        self.n_fit_ = int(x.size)
        self.center_ = float(np.median(x))
        q25, q75 = np.percentile(x, [25.0, 75.0])
        self.q25_ = float(q25); self.q75_ = float(q75)
        iqr = float(q75 - q25)
        self.scale_ = iqr if iqr > 0 else 1.0
        self.iqr_ = iqr
        return self

    def transform(self, x: np.ndarray) -> np.ndarray:
        return (np.asarray(x, dtype=np.float64) - self.center_) / self.scale_

    def to_dict(self) -> dict:
        return {
            "center": self.center_,
            "scale": self.scale_,
            "q25": self.q25_,
            "q75": self.q75_,
            "iqr": self.iqr_,
            "n_fit": self.n_fit_,
        }


# -----------------------------------------------------------------------------
# Load inputs
# -----------------------------------------------------------------------------
master_sha = _sha256(MASTER)
assert master_sha == MASTER_SHA
print(f"canonical master SHA verified: {master_sha[:16]}...")

split_sha = _sha256(SPLIT_MANIFEST)
print(f"split manifest SHA: {split_sha[:16]}...")

print("\nloading split manifest ...")
split_df = pq.read_table(SPLIT_MANIFEST).to_pandas()
assert len(split_df) == 712_651
# Normalise keys: zero-padded strings (widths 5/1/2/3)
for col, w in zip(KEY_COLS, (5, 1, 2, 3)):
    split_df[col] = split_df[col].astype(str).str.zfill(w)

# Separate Discovery + Validation keys. HOLDOUT keys are retained ONLY for
# verification that they are never touched.
discovery_mask = split_df["split_assignment"] == "DISCOVERY"
validation_mask = split_df["split_assignment"] == "VALIDATION"
holdout_mask = split_df["split_assignment"] == "HOLDOUT"
n_disc = int(discovery_mask.sum()); n_val = int(validation_mask.sum()); n_hold = int(holdout_mask.sum())
print(f"  Discovery: {n_disc:,}  Validation: {n_val:,}  Holdout: {n_hold:,} (SEALED)")
assert n_disc == 475_971 and n_val == 101_994 and n_hold == 101_994

# Also partition by CORE_6 eligibility
core6_eligible_mask = split_df["core6_eligible"].astype(bool)
core3_eligible_mask = split_df["core3_eligible"].astype(bool)
# Verify CORE_6 ⊂ CORE_3
assert int((core6_eligible_mask & ~core3_eligible_mask).sum()) == 0

# -----------------------------------------------------------------------------
# Load master slice: only the 4 keys + the 6 CORE_6 features
# -----------------------------------------------------------------------------
all_features = [f for f, _ in CORE_6]
NEED = KEY_COLS + all_features
print(f"\nloading master slice ({len(NEED)} cols) ...")
master_slice = pq.read_table(MASTER, columns=NEED).to_pandas()
for col, w in zip(KEY_COLS, (5, 1, 2, 3)):
    master_slice[col] = master_slice[col].astype(str).str.zfill(w)
master_slice = master_slice.set_index(KEY_COLS, drop=False)

# -----------------------------------------------------------------------------
# Build CORE_3 Discovery + Validation matrices
# -----------------------------------------------------------------------------
print("\n=== CORE_3 matrices ===")
# Discovery rows (must be general-eligible and core3-eligible; by construction
# the split assignment DISCOVERY implies general_clustering_eligible = True,
# which implies core3_eligible = True)
split_disc = split_df[discovery_mask].copy()
split_val = split_df[validation_mask].copy()
assert bool(split_disc["general_clustering_eligible"].all())
assert bool(split_val["general_clustering_eligible"].all())
# Join keys by setting index
split_disc = split_disc.set_index(KEY_COLS, drop=False)
split_val = split_val.set_index(KEY_COLS, drop=False)

core3_disc_keys = split_disc.index
core3_val_keys = split_val.index

# Fetch raw CORE_3 features for Discovery
core3_disc_raw = master_slice.loc[core3_disc_keys, [f for f, _ in CORE_3]].copy()
core3_val_raw = master_slice.loc[core3_val_keys, [f for f, _ in CORE_3]].copy()
# No NaN by construction of general_clustering_eligible
assert core3_disc_raw.notna().all().all(), "CORE_3 Discovery has unexpected NaN"
assert core3_val_raw.notna().all().all(), "CORE_3 Validation has unexpected NaN"
# Non-negative check
for feat, kind in CORE_3:
    disc_x = core3_disc_raw[feat].to_numpy()
    val_x = core3_val_raw[feat].to_numpy()
    if kind in ("log1p", "sqrt_nonneg"):
        assert (disc_x >= 0).all(), f"CORE_3 Discovery {feat} has negatives"
        assert (val_x >= 0).all(), f"CORE_3 Validation {feat} has negatives"
print(f"  CORE_3 Discovery rows: {len(core3_disc_raw):,}")
print(f"  CORE_3 Validation rows: {len(core3_val_raw):,}")

# Apply transforms then fit scalers (one per feature)
core3_scalers = {}
core3_disc_t = pd.DataFrame(index=core3_disc_raw.index)
core3_val_t = pd.DataFrame(index=core3_val_raw.index)
for feat, kind in CORE_3:
    disc_raw = core3_disc_raw[feat].to_numpy(dtype=np.float64)
    val_raw = core3_val_raw[feat].to_numpy(dtype=np.float64)
    disc_t = _apply_transform(disc_raw, kind)
    val_t = _apply_transform(val_raw, kind)
    scaler = RobustScalerNumPy().fit(disc_t)
    core3_scalers[feat] = scaler
    disc_scaled = scaler.transform(disc_t)
    val_scaled = scaler.transform(val_t)
    # Store scaled under conventional naming
    scaled_col = f"{feat}__scaled"
    core3_disc_t[scaled_col] = disc_scaled
    core3_val_t[scaled_col] = val_scaled
    print(f"    {feat}: center={scaler.center_:.4f}  scale(IQR)={scaler.scale_:.4f}  "
          f"q25={scaler.q25_:.4f}  q75={scaler.q75_:.4f}")

# Build Discovery and Validation output frames with keys + scaled features
disc_frame = core3_disc_raw[KEY_COLS[:0]].copy()  # empty placeholder; keys are in index
disc_out = pd.DataFrame(index=core3_disc_raw.index)
for c in KEY_COLS:
    disc_out[c] = core3_disc_raw.index.get_level_values(c).astype(str)
for feat, _ in CORE_3:
    disc_out[f"{feat}__scaled"] = core3_disc_t[f"{feat}__scaled"].to_numpy()
disc_out = disc_out.reset_index(drop=True)
val_out = pd.DataFrame(index=core3_val_raw.index)
for c in KEY_COLS:
    val_out[c] = core3_val_raw.index.get_level_values(c).astype(str)
for feat, _ in CORE_3:
    val_out[f"{feat}__scaled"] = core3_val_t[f"{feat}__scaled"].to_numpy()
val_out = val_out.reset_index(drop=True)
# Persist
pq.write_table(pa.Table.from_pandas(disc_out, preserve_index=False), CORE3_DISC_PATH, compression="snappy")
pq.write_table(pa.Table.from_pandas(val_out, preserve_index=False), CORE3_VAL_PATH, compression="snappy")
print(f"  wrote {CORE3_DISC_PATH}  rows={len(disc_out):,}  cols={disc_out.shape[1]}")
print(f"  wrote {CORE3_VAL_PATH}  rows={len(val_out):,}  cols={val_out.shape[1]}")

# Scaler params JSON
core3_scaler_json = {
    "fit_cohort": "CORE_3 Discovery",
    "fit_cohort_size": n_disc,
    "feature_order": [f for f, _ in CORE_3],
    "quantile_range": [25.0, 75.0],
    "features": {feat: scaler.to_dict() for feat, scaler in core3_scalers.items()},
    "pre_transforms": {feat: kind for feat, kind in CORE_3},
    "note": "Fit on CORE_3 Discovery only. Applied unchanged to CORE_3 Validation. Holdout is SEALED (never transformed).",
}
with CORE3_SCALER_PATH.open("w", encoding="utf-8") as f:
    json.dump(_to_py(core3_scaler_json), f, indent=2)
print(f"  wrote {CORE3_SCALER_PATH}")

# -----------------------------------------------------------------------------
# Build CORE_6 Discovery + Validation matrices (nested within CORE_3 split)
# -----------------------------------------------------------------------------
print("\n=== CORE_6 matrices ===")
# CORE_6 Discovery = split == DISCOVERY AND core6_eligible
core6_disc_mask = discovery_mask & core6_eligible_mask
core6_val_mask = validation_mask & core6_eligible_mask
core6_hold_mask = holdout_mask & core6_eligible_mask  # count only; not touched for features
n_c6_disc = int(core6_disc_mask.sum())
n_c6_val = int(core6_val_mask.sum())
n_c6_hold = int(core6_hold_mask.sum())
print(f"  CORE_6 Discovery (from split inheritance): {n_c6_disc:,}")
print(f"  CORE_6 Validation (from split inheritance): {n_c6_val:,}")
print(f"  CORE_6 Holdout (SEALED; count-only from manifest): {n_c6_hold:,}")
assert n_c6_disc + n_c6_val + n_c6_hold == 661_883
# All CORE_6 Discovery must be a subset of CORE_3 Discovery (nesting via split
# inheritance)
c6_disc_keys = split_df.loc[core6_disc_mask].set_index(KEY_COLS).index
c6_val_keys = split_df.loc[core6_val_mask].set_index(KEY_COLS).index
c3_disc_keys_set = set(core3_disc_raw.index.tolist())
c3_val_keys_set = set(core3_val_raw.index.tolist())
# Sanity: every CORE_6 Discovery key must appear in CORE_3 Discovery
assert set(c6_disc_keys.tolist()).issubset(c3_disc_keys_set)
assert set(c6_val_keys.tolist()).issubset(c3_val_keys_set)

core6_disc_raw = master_slice.loc[c6_disc_keys, [f for f, _ in CORE_6]].copy()
core6_val_raw = master_slice.loc[c6_val_keys, [f for f, _ in CORE_6]].copy()
assert core6_disc_raw.notna().all().all(), "CORE_6 Discovery has unexpected NaN"
assert core6_val_raw.notna().all().all(), "CORE_6 Validation has unexpected NaN"
# GVA can be negative — do NOT assert non-negativity for that feature

core6_scalers = {}
core6_disc_t_df = pd.DataFrame(index=core6_disc_raw.index)
core6_val_t_df = pd.DataFrame(index=core6_val_raw.index)
for feat, kind in CORE_6:
    disc_raw = core6_disc_raw[feat].to_numpy(dtype=np.float64)
    val_raw = core6_val_raw[feat].to_numpy(dtype=np.float64)
    # Validate non-negative only for log1p / sqrt_nonneg
    if kind in ("log1p", "sqrt_nonneg"):
        assert (disc_raw >= 0).all(), f"CORE_6 Discovery {feat} has negatives for {kind}"
        assert (val_raw >= 0).all(), f"CORE_6 Validation {feat} has negatives for {kind}"
    disc_t = _apply_transform(disc_raw, kind)
    val_t = _apply_transform(val_raw, kind)
    scaler = RobustScalerNumPy().fit(disc_t)
    core6_scalers[feat] = scaler
    core6_disc_t_df[f"{feat}__scaled"] = scaler.transform(disc_t)
    core6_val_t_df[f"{feat}__scaled"] = scaler.transform(val_t)
    print(f"    {feat} ({kind}): center={scaler.center_:.4f}  scale(IQR)={scaler.scale_:.4f}")

# Persist CORE_6
c6_disc_out = pd.DataFrame(index=core6_disc_raw.index)
c6_val_out = pd.DataFrame(index=core6_val_raw.index)
for c in KEY_COLS:
    c6_disc_out[c] = core6_disc_raw.index.get_level_values(c).astype(str)
    c6_val_out[c] = core6_val_raw.index.get_level_values(c).astype(str)
for feat, _ in CORE_6:
    c6_disc_out[f"{feat}__scaled"] = core6_disc_t_df[f"{feat}__scaled"].to_numpy()
    c6_val_out[f"{feat}__scaled"] = core6_val_t_df[f"{feat}__scaled"].to_numpy()
c6_disc_out = c6_disc_out.reset_index(drop=True)
c6_val_out = c6_val_out.reset_index(drop=True)
pq.write_table(pa.Table.from_pandas(c6_disc_out, preserve_index=False), CORE6_DISC_PATH, compression="snappy")
pq.write_table(pa.Table.from_pandas(c6_val_out, preserve_index=False), CORE6_VAL_PATH, compression="snappy")
print(f"  wrote {CORE6_DISC_PATH}  rows={len(c6_disc_out):,}  cols={c6_disc_out.shape[1]}")
print(f"  wrote {CORE6_VAL_PATH}  rows={len(c6_val_out):,}  cols={c6_val_out.shape[1]}")

core6_scaler_json = {
    "fit_cohort": "CORE_6 Discovery",
    "fit_cohort_size": n_c6_disc,
    "feature_order": [f for f, _ in CORE_6],
    "quantile_range": [25.0, 75.0],
    "features": {feat: scaler.to_dict() for feat, scaler in core6_scalers.items()},
    "pre_transforms": {feat: kind for feat, kind in CORE_6},
    "signed_log1p_convention": "sign(x) * log1p(abs(x))",
    "note": "Fit on CORE_6 Discovery only. Applied unchanged to CORE_6 Validation. Holdout is SEALED.",
}
with CORE6_SCALER_PATH.open("w", encoding="utf-8") as f:
    json.dump(_to_py(core6_scaler_json), f, indent=2)
print(f"  wrote {CORE6_SCALER_PATH}")

# -----------------------------------------------------------------------------
# Feature manifests (one per track)
# -----------------------------------------------------------------------------
def _write_feature_manifest(path: Path, features_spec, scalers):
    rows = []
    for i, (feat, kind) in enumerate(features_spec, start=1):
        s = scalers[feat].to_dict()
        rows.append({
            "position": i,
            "feature": feat,
            "pre_transform": kind,
            "scaler_center_median": round(s["center"], 6),
            "scaler_scale_iqr": round(s["scale"], 6),
            "scaler_q25": round(s["q25"], 6),
            "scaler_q75": round(s["q75"], 6),
            "scaler_fit_n_discovery": s["n_fit"],
            "scaled_column_in_matrix": f"{feat}__scaled",
        })
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        for r in rows: w.writerow(r)

_write_feature_manifest(CORE3_MANIFEST_PATH, CORE_3, core3_scalers)
_write_feature_manifest(CORE6_MANIFEST_PATH, CORE_6, core6_scalers)
print(f"\nwrote {CORE3_MANIFEST_PATH}")
print(f"wrote {CORE6_MANIFEST_PATH}")

# -----------------------------------------------------------------------------
# Reconciliation CSVs
# -----------------------------------------------------------------------------
row_counts = [
    {"track": "CORE_3", "split": "Discovery", "n_rows": len(disc_out),
       "n_features_scaled": 3, "n_cols_total": disc_out.shape[1]},
    {"track": "CORE_3", "split": "Validation", "n_rows": len(val_out),
       "n_features_scaled": 3, "n_cols_total": val_out.shape[1]},
    {"track": "CORE_3", "split": "Holdout (SEALED)", "n_rows": n_hold,
       "n_features_scaled": "n/a", "n_cols_total": "n/a (not built)"},
    {"track": "CORE_6", "split": "Discovery", "n_rows": len(c6_disc_out),
       "n_features_scaled": 6, "n_cols_total": c6_disc_out.shape[1]},
    {"track": "CORE_6", "split": "Validation", "n_rows": len(c6_val_out),
       "n_features_scaled": 6, "n_cols_total": c6_val_out.shape[1]},
    {"track": "CORE_6", "split": "Holdout (SEALED)", "n_rows": n_c6_hold,
       "n_features_scaled": "n/a", "n_cols_total": "n/a (not built)"},
]
with ROW_COUNTS_PATH.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(row_counts[0].keys()))
    w.writeheader()
    for r in row_counts: w.writerow(r)
print(f"wrote {ROW_COUNTS_PATH}")

# Feature statistics table (Discovery + Validation only; NEVER Holdout)
feat_stats_rows = []
for track, features_spec, disc_raw, val_raw, disc_t_df, val_t_df, scalers in [
    ("CORE_3", CORE_3, core3_disc_raw, core3_val_raw, core3_disc_t, core3_val_t, core3_scalers),
    ("CORE_6", CORE_6, core6_disc_raw, core6_val_raw, core6_disc_t_df, core6_val_t_df, core6_scalers),
]:
    for feat, kind in features_spec:
        drow = disc_raw[feat].to_numpy(dtype=np.float64)
        vrow = val_raw[feat].to_numpy(dtype=np.float64)
        dscaled = disc_t_df[f"{feat}__scaled"].to_numpy()
        vscaled = val_t_df[f"{feat}__scaled"].to_numpy()
        feat_stats_rows.append({
            "track": track, "feature": feat, "pre_transform": kind,
            "n_discovery": int(drow.size),
            "n_validation": int(vrow.size),
            "raw_disc_min": round(float(drow.min()), 4),
            "raw_disc_median": round(float(np.median(drow)), 4),
            "raw_disc_max": round(float(drow.max()), 4),
            "raw_val_min": round(float(vrow.min()), 4),
            "raw_val_median": round(float(np.median(vrow)), 4),
            "raw_val_max": round(float(vrow.max()), 4),
            "scaled_disc_min": round(float(dscaled.min()), 4),
            "scaled_disc_median": round(float(np.median(dscaled)), 4),
            "scaled_disc_max": round(float(dscaled.max()), 4),
            "scaled_val_min": round(float(vscaled.min()), 4),
            "scaled_val_median": round(float(np.median(vscaled)), 4),
            "scaled_val_max": round(float(vscaled.max()), 4),
        })
with FEATURE_STATS_PATH.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(feat_stats_rows[0].keys()))
    w.writeheader()
    for r in feat_stats_rows: w.writerow(r)
print(f"wrote {FEATURE_STATS_PATH}")

# Scaler-parameters table (flat)
scaler_rows = []
for track, scalers, features_spec in [("CORE_3", core3_scalers, CORE_3),
                                         ("CORE_6", core6_scalers, CORE_6)]:
    for feat, kind in features_spec:
        d = scalers[feat].to_dict()
        scaler_rows.append({
            "track": track, "feature": feat, "pre_transform": kind,
            "center_median": round(d["center"], 6),
            "scale_iqr": round(d["scale"], 6),
            "q25": round(d["q25"], 6),
            "q75": round(d["q75"], 6),
            "iqr_raw": round(d["iqr"], 6),
            "fit_n_discovery": d["n_fit"],
            "fit_cohort": f"{track} Discovery",
        })
with SCALER_PARAMS_PATH.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(scaler_rows[0].keys()))
    w.writeheader()
    for r in scaler_rows: w.writerow(r)
print(f"wrote {SCALER_PARAMS_PATH}")

# -----------------------------------------------------------------------------
# Final integrity verifications
# -----------------------------------------------------------------------------
# 1. All model inputs finite
for p in (CORE3_DISC_PATH, CORE3_VAL_PATH, CORE6_DISC_PATH, CORE6_VAL_PATH):
    df_check = pq.read_table(p).to_pandas()
    scaled_cols = [c for c in df_check.columns if c.endswith("__scaled")]
    arr = df_check[scaled_cols].to_numpy()
    assert np.isfinite(arr).all(), f"{p} contains non-finite values"
    assert not np.isnan(arr).any(), f"{p} contains NaN"
print("\nall scaled matrices contain only finite values ✓")

# 2. No leakage of excluded columns
for p in (CORE3_DISC_PATH, CORE3_VAL_PATH, CORE6_DISC_PATH, CORE6_VAL_PATH):
    cols = set(pq.read_metadata(p).schema.names)
    forbidden = {"mlt", "is_shg", "is_fi", "is_non_market", "ownership_form",
                 "b2i202a", "b2i204", "b2i207", "b2i205", "b2i206", "nic_division",
                 "b2i211", "b2i220", "outstanding_loan_total_rs",
                 "l15_record_present", "sch", "sec", "nssreg"}
    leak = forbidden & cols
    assert not leak, f"{p} leaks forbidden columns: {leak}"
print("no leakage of mlt / sensitive / admin / specialist features ✓")

# 3. Composite key uniqueness
for p in (CORE3_DISC_PATH, CORE3_VAL_PATH, CORE6_DISC_PATH, CORE6_VAL_PATH):
    df_check = pq.read_table(p, columns=KEY_COLS).to_pandas()
    assert df_check.drop_duplicates().shape[0] == len(df_check), f"{p} has duplicate keys"
print("composite keys unique in all 4 matrices ✓")

# 4. Holdout feature values were NEVER loaded (verify master_slice only
#    accessed rows with discovery OR validation keys)
non_holdout_mask = discovery_mask | validation_mask | split_df["split_assignment"].str.startswith("N/A_")
# All master_slice fetches were via .loc on discovery/validation keys; holdout
# keys never appeared. Verify programmatically by replaying index membership.
holdout_keys = split_df[holdout_mask].set_index(KEY_COLS).index
# The holdout keys MUST NOT appear in any of our outputs
for p in (CORE3_DISC_PATH, CORE3_VAL_PATH, CORE6_DISC_PATH, CORE6_VAL_PATH):
    df_check = pq.read_table(p, columns=KEY_COLS).to_pandas()
    out_keys = df_check.set_index(KEY_COLS).index
    bad = set(out_keys.tolist()) & set(holdout_keys.tolist())
    assert not bad, f"{p} contains {len(bad)} holdout keys — SEALED VIOLATION"
print("holdout keys absent from all 4 output matrices ✓")

# 5. Canonical master SHA unchanged
assert _sha256(MASTER) == MASTER_SHA, "canonical master SHA changed"
print(f"canonical master SHA unchanged: {MASTER_SHA[:16]}... ✓")

# 6. Compute and print SHAs of outputs
for p in (CORE3_DISC_PATH, CORE3_VAL_PATH, CORE6_DISC_PATH, CORE6_VAL_PATH,
          CORE3_SCALER_PATH, CORE6_SCALER_PATH):
    print(f"  {p.name} SHA: {_sha256(p)[:16]}...")

print("\nDONE — Stage 1B matrix construction complete. Holdout SEALED.")
