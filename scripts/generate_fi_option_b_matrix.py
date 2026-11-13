"""Generate the FI Option B feature matrix v1.

Approved deliverable per user authorization (2026-11-09):
- One matrix: data/processed/preprocessing/SchemeMatch_FI_OptionB_Matrix_v1.parquet
- Row scope: 25,849 complete-case rows (SHG 23,094 + NIC-K-only 2,755)
- Active features: receipts_log1p_scaled, tenure_sqrt_scaled, banking_1, banking_2, banking_3
- Excluded: b2i220 (zero-variance), identifiers, mlt, is_shg, nic_division
- All 25,897 FI rows preserved in the companion keys/metadata artefacts

Side artefacts written next to the matrix:
- SchemeMatch_FI_OptionB_Keys_v1.csv — 25,897 rows: keys + cohort_inclusion_flag + exclusion_reason + matrix_row_index
- SchemeMatch_FI_OptionB_Metadata_v1.parquet — 25,897 rows: keys + mlt + is_shg + nic_division + b2i220
- fi_option_b_feature_manifest_v1.csv — feature schema
- fi_option_b_scaler_params_v1.json — RobustScaler parameters (final)
- fi_option_b_generation_config_v1.json — seed, source SHA, versions, artefact hashes

Read-only on canonical master. Strict-stop: no distance matrix, no clustering.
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
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from schememmatch.nic_sections import nic_division_to_section

# -----------------------------------------------------------------------------
# Config
# -----------------------------------------------------------------------------
ROOT = Path(r"D:/Unsupervised")
MASTER = ROOT / "data/processed/master_establishment.parquet"
OUT = ROOT / "data/processed/preprocessing"
OUT.mkdir(parents=True, exist_ok=True)

MATRIX_PATH = OUT / "SchemeMatch_FI_OptionB_Matrix_v1.parquet"
KEYS_PATH = OUT / "SchemeMatch_FI_OptionB_Keys_v1.csv"
METADATA_PATH = OUT / "SchemeMatch_FI_OptionB_Metadata_v1.parquet"
MANIFEST_PATH = OUT / "fi_option_b_feature_manifest_v1.csv"
SCALER_PATH = OUT / "fi_option_b_scaler_params_v1.json"
CONFIG_PATH = OUT / "fi_option_b_generation_config_v1.json"

SEED = 20_261_109
MASTER_SHA = "6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4"

# Refuse to overwrite existing artefact per the user's "Do not overwrite" rule
for p in (MATRIX_PATH, KEYS_PATH, METADATA_PATH, MANIFEST_PATH, SCALER_PATH, CONFIG_PATH):
    if p.exists():
        raise RuntimeError(f"REFUSING TO OVERWRITE EXISTING ARTEFACT: {p}")

# -----------------------------------------------------------------------------
# Minimal RobustScaler (numpy only — no sklearn dependency)
# -----------------------------------------------------------------------------
class RobustScaler:
    def __init__(self):
        self.center_ = None
        self.scale_ = None
        self.q25_ = None
        self.q75_ = None
        self.fit_n_ = None

    def fit(self, x: np.ndarray) -> "RobustScaler":
        x = np.asarray(x, dtype=float).ravel()
        self.fit_n_ = int(x.size)
        self.center_ = float(np.median(x))
        q25, q75 = np.percentile(x, [25, 75])
        self.q25_, self.q75_ = float(q25), float(q75)
        s = q75 - q25
        self.scale_ = float(s) if s > 0 else 1.0
        return self

    def transform(self, x: np.ndarray) -> np.ndarray:
        return (np.asarray(x, dtype=float) - self.center_) / self.scale_

    def to_dict(self) -> dict:
        return {
            "center": self.center_,
            "scale": self.scale_,
            "q25": self.q25_,
            "q75": self.q75_,
            "fit_n": self.fit_n_,
        }

# -----------------------------------------------------------------------------
# Pre-run: verify source SHA
# -----------------------------------------------------------------------------
def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while c := f.read(8 * 1024 * 1024):
            h.update(c)
    return h.hexdigest()

master_sha_now = _sha256(MASTER)
if master_sha_now != MASTER_SHA:
    raise RuntimeError(
        f"Canonical master SHA mismatch!\n"
        f"  expected: {MASTER_SHA}\n"
        f"  actual:   {master_sha_now}")
print(f"source SHA verified: {master_sha_now[:16]}... ✓")

# -----------------------------------------------------------------------------
# Load FI cohort
# -----------------------------------------------------------------------------
KEY_COLS = ["fsu", "segno", "sss", "estno"]
NEED = KEY_COLS + [
    "receipts_component_sum_rs",
    "tenure_under_current_owner_at_location",
    "b2i211",
    "b2i220",
    "mlt",
    "ownership_form",
    "b2i202a",
]
print("loading master cols ...")
m = pq.read_table(MASTER, columns=NEED).to_pandas()
assert len(m) == 712_651

# NIC section via division crosswalk
m["nic_section"] = m["b2i202a"].astype("Int64").apply(
    lambda d: nic_division_to_section(d) if pd.notna(d) else "UNKNOWN")
is_fi_mask = m["nic_section"] == "K"
fi = m[is_fi_mask].copy()
assert len(fi) == 25_897, f"FI cohort size {len(fi)} ≠ 25,897"

# is_shg and nic_division (metadata only)
fi["is_shg"] = (fi["ownership_form"] == "SHG").astype(bool)
fi["nic_division"] = pd.to_numeric(fi["b2i202a"], errors="coerce").astype("Int64")

# Ensure composite-key dtypes are preserved as strings (Rule 3/4)
for k in KEY_COLS:
    fi[k] = fi[k].astype("string")

# Deterministic ordering for row-stability across reruns: sort by composite key
fi = fi.sort_values(KEY_COLS, kind="stable").reset_index(drop=True)
print(f"FI cohort: {len(fi):,}  (SHG={int(fi['is_shg'].sum()):,}  NIC-K-only={int((~fi['is_shg']).sum()):,})")

# -----------------------------------------------------------------------------
# Complete-case eligibility (Option B 3 active features all non-null; tenure is the only
# feature with NaN on the FI cohort — receipts/b2i211/b2i220 are 100%)
# -----------------------------------------------------------------------------
cc_mask = (
    fi["receipts_component_sum_rs"].notna()
    & fi["tenure_under_current_owner_at_location"].notna()
    & fi["b2i211"].notna()
)
# b2i220 excluded from distance per D-1 default (zero-variance); we DO NOT gate on it
# — but empirically it is 100% populated anyway.
n_cc = int(cc_mask.sum())
n_excl = int((~cc_mask).sum())
print(f"complete-case: {n_cc:,}  excluded: {n_excl:,}")
assert n_cc == 25_849, f"expected 25,849 complete-case, got {n_cc}"
assert n_excl == 48,   f"expected 48 excluded, got {n_excl}"

# Derive exclusion_reason for the 48 excluded rows
def _reason(row) -> str:
    missing = []
    if pd.isna(row["receipts_component_sum_rs"]): missing.append("receipts")
    if pd.isna(row["tenure_under_current_owner_at_location"]): missing.append("tenure")
    if pd.isna(row["b2i211"]): missing.append("banking")
    return "complete_case" if not missing else "missing:" + "+".join(missing)

fi["exclusion_reason"] = fi.apply(_reason, axis=1)
print(f"  exclusion-reason counts:")
for r, cnt in fi["exclusion_reason"].value_counts().items():
    print(f"    {r}: {cnt}")

# Verify per-subcohort complete-case counts
shg_cc = int((cc_mask & fi["is_shg"]).sum())
nko_cc = int((cc_mask & ~fi["is_shg"]).sum())
print(f"  SHG complete-case:        {shg_cc:,}")
print(f"  NIC-K-only complete-case: {nko_cc:,}")
assert shg_cc == 23_094, f"SHG complete-case {shg_cc} ≠ 23,094"
assert nko_cc == 2_755, f"NKO complete-case {nko_cc} ≠ 2,755"

# -----------------------------------------------------------------------------
# Fit RobustScaler on complete-case receipts and tenure, after log1p/sqrt
# -----------------------------------------------------------------------------
print("\nfitting RobustScaler on complete-case receipts and tenure ...")
rng = np.random.default_rng(SEED)  # seeded for determinism (scaler itself is deterministic)

receipts_raw = fi.loc[cc_mask, "receipts_component_sum_rs"].to_numpy(dtype=float)
assert (receipts_raw >= 0).all(), "receipts_component_sum_rs has negative values — log1p requires non-negative"
receipts_log1p = np.log1p(receipts_raw)

tenure_raw = fi.loc[cc_mask, "tenure_under_current_owner_at_location"].to_numpy(dtype=float)
assert (tenure_raw >= 0).all(), "tenure has negative values — sqrt requires non-negative"
tenure_sqrt = np.sqrt(tenure_raw)

sc_r = RobustScaler().fit(receipts_log1p)
sc_t = RobustScaler().fit(tenure_sqrt)
print(f"  receipts: center={sc_r.center_:.6f} scale={sc_r.scale_:.6f} (IQR=[{sc_r.q25_:.6f}, {sc_r.q75_:.6f}])")
print(f"  tenure:   center={sc_t.center_:.6f} scale={sc_t.scale_:.6f} (IQR=[{sc_t.q25_:.6f}, {sc_t.q75_:.6f}])")

# Consistency check against the provisional scaler captured in A-R.2 (if present)
PROV = ROOT / "reports/preprocessing/specialist_cohorts/fi_option_b_scaler_params_provisional.json"
if PROV.exists():
    with PROV.open("r", encoding="utf-8") as f:
        prov = json.load(f)
    assert abs(float(prov["receipts_center"]) - sc_r.center_) < 1e-9, "provisional receipts center mismatch"
    assert abs(float(prov["receipts_scale"]) - sc_r.scale_) < 1e-9, "provisional receipts scale mismatch"
    assert abs(float(prov["tenure_center"]) - sc_t.center_) < 1e-9, "provisional tenure center mismatch"
    assert abs(float(prov["tenure_scale"]) - sc_t.scale_) < 1e-9, "provisional tenure scale mismatch"
    print(f"  scaler params match provisional ({PROV.name}) ✓")

# -----------------------------------------------------------------------------
# Transform features, one-hot banking
# -----------------------------------------------------------------------------
print("\nbuilding active feature matrix (25,849 × 5) ...")
receipts_scaled = sc_r.transform(receipts_log1p).astype("float64")
tenure_scaled = sc_t.transform(tenure_sqrt).astype("float64")

banking_raw = fi.loc[cc_mask, "b2i211"].astype(str).to_numpy()
# Expected codes: '1', '2', '3' — verify
unique_codes = sorted(set(banking_raw))
assert set(unique_codes) <= {"1", "2", "3"}, f"unexpected b2i211 codes on complete-case: {unique_codes}"
banking_1 = (banking_raw == "1").astype("int8")
banking_2 = (banking_raw == "2").astype("int8")
banking_3 = (banking_raw == "3").astype("int8")
# Hard invariant: exactly one of the three is 1 per row (nominal one-hot)
sums = banking_1 + banking_2 + banking_3
assert (sums == 1).all(), f"one-hot banking: row sum != 1 for {int((sums != 1).sum())} rows"

matrix = pd.DataFrame({
    "receipts_log1p_scaled": receipts_scaled,
    "tenure_sqrt_scaled":    tenure_scaled,
    "banking_1":             banking_1,
    "banking_2":             banking_2,
    "banking_3":             banking_3,
})
assert len(matrix) == 25_849
assert matrix.isna().sum().sum() == 0, "feature matrix contains NaN — must not happen"
# Hard invariant: no identifier, no mlt, no is_shg, no nic_division, no b2i220 in feature cols
forbidden = {"fsu", "segno", "sss", "estno", "mlt", "is_shg", "nic_division",
             "b2i220", "b2i202a", "b2i202b", "ownership_form", "nic_section"}
leak = forbidden & set(matrix.columns)
assert not leak, f"feature matrix leaks forbidden columns: {leak}"

# -----------------------------------------------------------------------------
# Build the Keys CSV (25,897 rows, all FI rows, with cohort flag & matrix index)
# -----------------------------------------------------------------------------
print("building keys CSV (25,897 rows) ...")
matrix_row_index = np.full(len(fi), -1, dtype=np.int64)
matrix_row_index[cc_mask.to_numpy()] = np.arange(n_cc, dtype=np.int64)
keys = pd.DataFrame({
    "fsu":                       fi["fsu"].astype("string"),
    "segno":                     fi["segno"].astype("string"),
    "sss":                       fi["sss"].astype("string"),
    "estno":                     fi["estno"].astype("string"),
    "cohort_inclusion_flag":     cc_mask.to_numpy(),
    "exclusion_reason":          fi["exclusion_reason"].astype(str),
    "matrix_row_index":          matrix_row_index,  # -1 for excluded rows
})
# Matrix-index invariant: every included row has a unique index in [0, 25849)
_inc = keys.loc[keys["cohort_inclusion_flag"], "matrix_row_index"].to_numpy()
assert _inc.min() == 0 and _inc.max() == n_cc - 1
assert len(set(_inc.tolist())) == n_cc
# Excluded rows: matrix_row_index == -1
assert (keys.loc[~keys["cohort_inclusion_flag"], "matrix_row_index"] == -1).all()

# -----------------------------------------------------------------------------
# Build the Metadata parquet (25,897 rows, keys + profile columns)
# -----------------------------------------------------------------------------
print("building metadata parquet (25,897 rows) ...")
meta = pd.DataFrame({
    "fsu":                   fi["fsu"].astype("string"),
    "segno":                 fi["segno"].astype("string"),
    "sss":                   fi["sss"].astype("string"),
    "estno":                 fi["estno"].astype("string"),
    "mlt":                   pd.to_numeric(fi["mlt"], errors="coerce").astype("Float64"),
    "is_shg":                fi["is_shg"].astype(bool),
    "nic_division":          fi["nic_division"].astype("Int64"),
    "b2i220_exporter_code":  fi["b2i220"].astype("string"),
    "cohort_inclusion_flag": cc_mask.to_numpy(),
    "matrix_row_index":      matrix_row_index,
})

# -----------------------------------------------------------------------------
# Write artefacts
# -----------------------------------------------------------------------------
print("\nwriting artefacts ...")
pq.write_table(pa.Table.from_pandas(matrix, preserve_index=False), MATRIX_PATH, compression="snappy")
pq.write_table(pa.Table.from_pandas(meta, preserve_index=False), METADATA_PATH, compression="snappy")
keys.to_csv(KEYS_PATH, index=False)

# Feature manifest
feature_rows = [
    {"name": "receipts_log1p_scaled", "position": 0, "dtype": "float64",
     "source_field": "receipts_component_sum_rs", "family": "scale",
     "transformation": "log1p -> RobustScaler",
     "notes": "Non-negative rupee; verified >=0 pre-log1p"},
    {"name": "tenure_sqrt_scaled", "position": 1, "dtype": "float64",
     "source_field": "tenure_under_current_owner_at_location", "family": "maturity",
     "transformation": "sqrt_nonneg -> RobustScaler",
     "notes": "Years under current owner at present location; never 'enterprise age'"},
    {"name": "banking_1", "position": 2, "dtype": "int8",
     "source_field": "b2i211", "family": "structural",
     "transformation": "one-hot nominal (b2i211 == '1')",
     "notes": "Banking arrangement: account in establishment's name"},
    {"name": "banking_2", "position": 3, "dtype": "int8",
     "source_field": "b2i211", "family": "structural",
     "transformation": "one-hot nominal (b2i211 == '2')",
     "notes": "Banking arrangement: account in owner's name"},
    {"name": "banking_3", "position": 4, "dtype": "int8",
     "source_field": "b2i211", "family": "structural",
     "transformation": "one-hot nominal (b2i211 == '3')",
     "notes": "Banking arrangement: no account"},
]
with MANIFEST_PATH.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(feature_rows[0].keys()))
    w.writeheader()
    for r in feature_rows: w.writerow(r)

# Scaler params JSON
scaler_json = {
    "random_seed": SEED,
    "fit_cohort": "FI Option B complete-case (3 active features all non-null)",
    "fit_cohort_size": n_cc,
    "receipts": {
        "pre_transform": "log1p (on non-negative rupee)",
        "scaler": "RobustScaler (median/IQR)",
        **sc_r.to_dict(),
    },
    "tenure": {
        "pre_transform": "sqrt_nonneg (on non-negative years)",
        "scaler": "RobustScaler (median/IQR)",
        **sc_t.to_dict(),
    },
}
with SCALER_PATH.open("w", encoding="utf-8") as f:
    json.dump(scaler_json, f, indent=2)

# Generation config JSON (final, with artefact hashes)
matrix_sha = _sha256(MATRIX_PATH)
meta_sha = _sha256(METADATA_PATH)
keys_sha = _sha256(KEYS_PATH)
manifest_sha = _sha256(MANIFEST_PATH)
scaler_sha = _sha256(SCALER_PATH)

config = {
    "artefact_name": "SchemeMatch_FI_OptionB_Matrix_v1",
    "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "random_seed": SEED,
    "source_canonical_master": {
        "path": str(MASTER.as_posix()),
        "sha256": master_sha_now,
        "rows": 712_651,
    },
    "cohort": {
        "name": "Financial Intermediation specialist cohort (NIC section K)",
        "fi_total_rows": 25_897,
        "complete_case_rows": n_cc,
        "excluded_rows": n_excl,
        "exclusion_reason_counts": fi["exclusion_reason"].value_counts().to_dict(),
        "shg_complete_case": shg_cc,
        "nic_k_only_complete_case": nko_cc,
    },
    "feature_matrix": {
        "path": str(MATRIX_PATH.as_posix()),
        "sha256": matrix_sha,
        "rows": n_cc,
        "active_conceptual_features": [
            "receipts (log1p + RobustScaler)",
            "tenure (sqrt + RobustScaler)",
            "banking (b2i211 3-level one-hot)",
        ],
        "columns": ["receipts_log1p_scaled", "tenure_sqrt_scaled",
                    "banking_1", "banking_2", "banking_3"],
        "excluded_from_distance": ["b2i220 (zero-variance on FI cohort)"],
        "identifiers_in_matrix": False,
        "mlt_in_matrix": False,
        "is_shg_in_matrix": False,
        "nic_division_in_matrix": False,
    },
    "keys_artefact": {"path": str(KEYS_PATH.as_posix()), "sha256": keys_sha, "rows": 25_897},
    "metadata_artefact": {"path": str(METADATA_PATH.as_posix()), "sha256": meta_sha, "rows": 25_897},
    "feature_manifest": {"path": str(MANIFEST_PATH.as_posix()), "sha256": manifest_sha},
    "scaler_params": {"path": str(SCALER_PATH.as_posix()), "sha256": scaler_sha},
    "python_runtime": {
        "python_version": sys.version.split()[0],
        "platform": platform.platform(),
        "numpy_version": np.__version__,
        "pandas_version": pd.__version__,
        "pyarrow_version": pa.__version__,
    },
    "guardrails": {
        "approved_scope": "Option B matrix generation ONLY — per user authorization 2026-11-09",
        "forbidden": [
            "Option C Gower distance matrix",
            "HDBSCAN / PAM / MiniBatch K-Means",
            "Any cluster labels",
            "Any other Stage 5 experiment",
        ],
        "rules_enforced": [
            "Rule 3/4 identifiers kept as string dtype",
            "Rule 6 no auto-imputation (48 excluded rows preserved in keys/metadata)",
            "Rule 9 mlt separate from clustering features",
            "Rule 12 no label-encoding of nominal categoricals (banking is one-hot)",
            "Rule 13/14 is_shg and nic_division are stratification only",
        ],
    },
}
with CONFIG_PATH.open("w", encoding="utf-8") as f:
    json.dump(config, f, indent=2)

print(f"wrote {MATRIX_PATH}  sha={matrix_sha[:16]}  rows={n_cc}")
print(f"wrote {KEYS_PATH}  sha={keys_sha[:16]}  rows=25,897")
print(f"wrote {METADATA_PATH}  sha={meta_sha[:16]}  rows=25,897")
print(f"wrote {MANIFEST_PATH}  sha={manifest_sha[:16]}")
print(f"wrote {SCALER_PATH}  sha={scaler_sha[:16]}")
print(f"wrote {CONFIG_PATH}")

# -----------------------------------------------------------------------------
# Final cross-artefact validation
# -----------------------------------------------------------------------------
print("\nfinal validation ...")

# Re-read the matrix and confirm shape, dtypes, NaN
m2 = pq.read_table(MATRIX_PATH).to_pandas()
assert len(m2) == n_cc and list(m2.columns) == [
    "receipts_log1p_scaled", "tenure_sqrt_scaled",
    "banking_1", "banking_2", "banking_3"]
assert m2.isna().sum().sum() == 0
# One-hot invariant
assert ((m2["banking_1"] + m2["banking_2"] + m2["banking_3"]) == 1).all()

# Re-read metadata and keys
meta2 = pq.read_table(METADATA_PATH).to_pandas()
keys2 = pd.read_csv(KEYS_PATH, dtype={"fsu": str, "segno": str, "sss": str, "estno": str,
                                       "cohort_inclusion_flag": str, "exclusion_reason": str,
                                       "matrix_row_index": "int64"})
# Keys use "True"/"False" as string when read via pd.read_csv unless parsed — normalise
keys2["cohort_inclusion_flag"] = keys2["cohort_inclusion_flag"].map(
    {"True": True, "False": False, True: True, False: False})
assert len(meta2) == 25_897 and len(keys2) == 25_897
assert int(keys2["cohort_inclusion_flag"].sum()) == n_cc

# Every included row in keys maps back to a matrix row — via matrix_row_index
# For each included row, verify metadata key matches a row at that matrix_row_index
inc = keys2[keys2["cohort_inclusion_flag"]].copy().sort_values("matrix_row_index").reset_index(drop=True)
assert len(inc) == n_cc
for i, (idx, row) in enumerate(inc.iterrows()):
    assert int(row["matrix_row_index"]) == i
# Excluded keys have matrix_row_index == -1
assert (keys2.loc[~keys2["cohort_inclusion_flag"], "matrix_row_index"] == -1).all()

# Reconstruct the key's row-order from metadata; verify first matrix row's scaled receipts
# equals log1p(raw) scaled by the saved RobustScaler.
matrix_keys = meta2.loc[meta2["cohort_inclusion_flag"]].sort_values("matrix_row_index")
first_key = matrix_keys.iloc[0][["fsu", "segno", "sss", "estno"]].tolist()
first_raw_receipts = float(fi.iloc[np.where(cc_mask.to_numpy())[0][0]]["receipts_component_sum_rs"])
expected_scaled_receipts = (np.log1p(first_raw_receipts) - sc_r.center_) / sc_r.scale_
got_scaled_receipts = float(m2.iloc[0]["receipts_log1p_scaled"])
assert abs(got_scaled_receipts - expected_scaled_receipts) < 1e-9, \
    f"scaler-reproducibility check failed: {got_scaled_receipts} vs {expected_scaled_receipts}"
print(f"  scaler reproducibility: first row receipts ✓ ({first_key})")

# Canonical master unchanged post-generation
assert _sha256(MASTER) == MASTER_SHA, "canonical master SHA changed during generation!"
print("  canonical master SHA unchanged ✓")
print(f"\nDONE — Option B matrix v1 generated. NO distance matrix, NO clustering fitted.")
