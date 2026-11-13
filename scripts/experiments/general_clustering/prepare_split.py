"""Stage 1A — Scope-aware split preparation.

Deterministic 70/15/15 Discovery/Validation/Holdout split on the general-
clustering-eligible population (GENERAL_CORE3 scope ∩ CORE_3 complete-case),
stratified by population_scope × is_shg. CORE_6 inherits by composite-key
from CORE_3.

Preserves all 712,651 L2 rows in the manifest with separate scope and
eligibility fields. Specialists (FI, non-market) and residual
(OUT_OF_CLUSTER_SCOPE) rows receive `split_assignment = N/A_...` tags; they
are NOT given discovery/validation/holdout labels.

No matrix, no scaler, no model. Outputs only the manifest and reconciliation.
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
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))
from schememmatch.nic_sections import nic_division_to_section

ROOT = Path(r"D:/Unsupervised")
MASTER = ROOT / "data/processed/master_establishment.parquet"
OUT_DATA = ROOT / "data/processed/general_clustering"
OUT_REPORT = ROOT / "reports/general_clustering"
OUT_CONFIG = ROOT / "configs/splits"
for p in (OUT_DATA, OUT_REPORT, OUT_CONFIG):
    p.mkdir(parents=True, exist_ok=True)

MANIFEST_PATH = OUT_DATA / "general_clustering_split_manifest_v1.parquet"
CONFIG_PATH = OUT_CONFIG / "general_clustering_split_v1.json"
SCOPE_COUNTS_PATH = OUT_REPORT / "stage1a_scope_counts.csv"
SPLIT_COUNTS_PATH = OUT_REPORT / "stage1a_split_counts.csv"
ELIG_RECON_PATH = OUT_REPORT / "stage1a_eligibility_reconciliation.csv"

for p in (MANIFEST_PATH, CONFIG_PATH, SCOPE_COUNTS_PATH, SPLIT_COUNTS_PATH, ELIG_RECON_PATH):
    if p.exists():
        raise RuntimeError(f"REFUSING TO OVERWRITE: {p}")

SPLIT_SEED = 20_261_111
MASTER_SHA = "6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4"
DISCOVERY_FRAC = 0.70
VALIDATION_FRAC = 0.15
HOLDOUT_FRAC = 0.15
assert abs(DISCOVERY_FRAC + VALIDATION_FRAC + HOLDOUT_FRAC - 1.0) < 1e-9

CORE_3 = ["receipts_component_sum_rs", "employment_total_headcount",
           "tenure_under_current_owner_at_location"]
CORE_6_ADDED = ["opex_total_rs", "gross_value_added_market_rs",
                  "fixed_assets_owned_market_value_rs"]
CORE_6 = CORE_3 + CORE_6_ADDED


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


master_sha = _sha256(MASTER)
assert master_sha == MASTER_SHA
print(f"canonical master SHA verified: {master_sha[:16]}...")

# -----------------------------------------------------------------------------
# Load master slice
# -----------------------------------------------------------------------------
KEY_COLS = ["fsu", "segno", "sss", "estno"]
NEED = KEY_COLS + ["mlt", "ownership_form", "b2i202a"] + CORE_6
NEED = list(dict.fromkeys(NEED))
print(f"loading master slice ({len(NEED)} cols) ...")
m = pq.read_table(MASTER, columns=NEED).to_pandas()
assert len(m) == 712_651

# Build identity/scope columns
for k in KEY_COLS:
    m[k] = m[k].astype("string")
m["nic_section"] = m["b2i202a"].astype("Int64").apply(
    lambda d: nic_division_to_section(d) if pd.notna(d) else "UNKNOWN")
m["is_shg"] = (m["ownership_form"] == "SHG").astype(bool)
m["is_fi"] = (m["nic_section"] == "K").astype(bool)
# Vol II non-market indicator: canonical proxy is NaN on market GVA
m["is_non_market"] = m["gross_value_added_market_rs"].isna()

# Eligibility
m["core3_eligible"] = m[CORE_3].notna().all(axis=1)
m["core6_eligible"] = m[CORE_6].notna().all(axis=1)

# Sort deterministically by composite key for stable row ordering
m = m.sort_values(KEY_COLS, kind="stable").reset_index(drop=True)

# Scope partition (priority): FI > NON_MARKET > GENERAL_CORE3 > OUT_OF_CLUSTER_SCOPE
# GENERAL_CORE3 requires CORE_3-complete AND not FI AND not NM
# OUT_OF_CLUSTER_SCOPE = everything else (not FI, not NM, not CORE_3-complete)
scope = np.full(len(m), "", dtype=object)
scope[m["is_fi"].to_numpy()] = "FINANCIAL_INTERMEDIATION_SPECIALIST"
unassigned = scope == ""
scope[unassigned & m["is_non_market"].to_numpy()] = "NON_MARKET_SPECIALIST"
unassigned = scope == ""
scope[unassigned & m["core3_eligible"].to_numpy()] = "GENERAL_CORE3"
unassigned = scope == ""
scope[unassigned] = "OUT_OF_CLUSTER_SCOPE"
m["population_scope"] = scope
# Verify partition
assert (m["population_scope"] != "").all()
assert len(m["population_scope"].unique()) == 4

# -----------------------------------------------------------------------------
# PART 2 — Scope × eligibility reconciliation
# -----------------------------------------------------------------------------
print("\n=== Scope-level counts ===")
scope_counts_rows = []
for sc in ["FINANCIAL_INTERMEDIATION_SPECIALIST", "NON_MARKET_SPECIALIST",
           "GENERAL_CORE3", "OUT_OF_CLUSTER_SCOPE"]:
    mask = m["population_scope"] == sc
    row = {
        "population_scope": sc,
        "n_rows": int(mask.sum()),
        "pct_of_L2": round(100 * mask.sum() / len(m), 4),
        "n_shg": int((mask & m["is_shg"]).sum()),
        "n_non_shg": int((mask & ~m["is_shg"]).sum()),
        "n_core3_eligible": int((mask & m["core3_eligible"]).sum()),
        "n_core3_incomplete": int((mask & ~m["core3_eligible"]).sum()),
        "n_core6_eligible": int((mask & m["core6_eligible"]).sum()),
        "n_core6_incomplete": int((mask & ~m["core6_eligible"]).sum()),
    }
    scope_counts_rows.append(row)
    print(f"  {sc:40s} n={row['n_rows']:>7,}  (SHG={row['n_shg']}  "
          f"core3_elig={row['n_core3_eligible']:,}  core6_elig={row['n_core6_eligible']:,})")
# Final TOTAL row
scope_counts_rows.append({
    "population_scope": "TOTAL",
    "n_rows": int(len(m)), "pct_of_L2": 100.0,
    "n_shg": int(m["is_shg"].sum()),
    "n_non_shg": int((~m["is_shg"]).sum()),
    "n_core3_eligible": int(m["core3_eligible"].sum()),
    "n_core3_incomplete": int((~m["core3_eligible"]).sum()),
    "n_core6_eligible": int(m["core6_eligible"].sum()),
    "n_core6_incomplete": int((~m["core6_eligible"]).sum()),
})
with SCOPE_COUNTS_PATH.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(scope_counts_rows[0].keys()))
    w.writeheader()
    for r in scope_counts_rows: w.writerow(r)
print(f"wrote {SCOPE_COUNTS_PATH}")

# Exact verification against expected totals
assert int((m["population_scope"] == "FINANCIAL_INTERMEDIATION_SPECIALIST").sum()) == 25_897
assert int(m["core3_eligible"].sum()) == 689_744
assert int(m["core6_eligible"].sum()) == 667_520
# CORE_6 ⊂ CORE_3
assert int((m["core6_eligible"] & ~m["core3_eligible"]).sum()) == 0

# CORE_6 ∩ GENERAL_CORE3 scope
general_core3_scope = m["population_scope"] == "GENERAL_CORE3"
core6_in_general = int((m["core6_eligible"] & general_core3_scope).sum())
print(f"\n  CORE_6 complete-case ∩ GENERAL_CORE3 scope: {core6_in_general:,}")

# Specialist-but-CORE_3-incomplete
spec_fi_c3_incomplete = int((m["is_fi"] & ~m["core3_eligible"]).sum())
spec_nm_c3_incomplete = int((m["is_non_market"] & ~m["is_fi"] & ~m["core3_eligible"]).sum())
print(f"  FI specialists CORE_3-incomplete: {spec_fi_c3_incomplete:,}")
print(f"  Non-market specialists CORE_3-incomplete: {spec_nm_c3_incomplete:,}")
# Specialist-but-CORE_6-incomplete
spec_fi_c6_incomplete = int((m["is_fi"] & ~m["core6_eligible"]).sum())
spec_nm_c6_incomplete = int((m["is_non_market"] & ~m["is_fi"] & ~m["core6_eligible"]).sum())
print(f"  FI specialists CORE_6-incomplete: {spec_fi_c6_incomplete:,}")
print(f"  Non-market specialists CORE_6-incomplete: {spec_nm_c6_incomplete:,}")

# -----------------------------------------------------------------------------
# Eligibility reconciliation table (all intersections)
# -----------------------------------------------------------------------------
print("\n=== Eligibility reconciliation (all intersections) ===")
elig_rows = []
for sc in ["FINANCIAL_INTERMEDIATION_SPECIALIST", "NON_MARKET_SPECIALIST",
           "GENERAL_CORE3", "OUT_OF_CLUSTER_SCOPE"]:
    for shg_val in (True, False):
        for c3 in (True, False):
            for c6 in (True, False):
                mask = (
                    (m["population_scope"] == sc)
                    & (m["is_shg"] == shg_val)
                    & (m["core3_eligible"] == c3)
                    & (m["core6_eligible"] == c6)
                )
                n = int(mask.sum())
                if n == 0: continue
                elig_rows.append({
                    "population_scope": sc,
                    "is_shg": shg_val,
                    "core3_eligible": c3,
                    "core6_eligible": c6,
                    "n_rows": n,
                })
# Final TOTAL
total_rows = sum(r["n_rows"] for r in elig_rows)
elig_rows.append({"population_scope": "TOTAL", "is_shg": "", "core3_eligible": "",
                     "core6_eligible": "", "n_rows": total_rows})
assert total_rows == 712_651, f"eligibility rows sum {total_rows} != 712,651"
with ELIG_RECON_PATH.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(elig_rows[0].keys()))
    w.writeheader()
    for r in elig_rows: w.writerow(r)
print(f"wrote {ELIG_RECON_PATH}  ({len(elig_rows)} rows)")
for r in elig_rows[:10]:
    print(f"  {r}")

# -----------------------------------------------------------------------------
# General clustering eligibility flag
# -----------------------------------------------------------------------------
m["general_clustering_eligible"] = (
    (m["population_scope"] == "GENERAL_CORE3") & m["core3_eligible"]
)
n_general_eligible = int(m["general_clustering_eligible"].sum())
print(f"\ngeneral_clustering_eligible rows: {n_general_eligible:,}")

# -----------------------------------------------------------------------------
# Deterministic 70/15/15 split on general-clustering-eligible rows
# Stratification: population_scope × is_shg
# -----------------------------------------------------------------------------
print(f"\n=== Deterministic split (seed={SPLIT_SEED}) ===")
rng = np.random.default_rng(SPLIT_SEED)
# Split tag column
m["split_assignment"] = ""  # to be filled

# Specialists first
m.loc[m["is_fi"], "split_assignment"] = "N/A_SPECIALIST_FI"
m.loc[(m["population_scope"] == "NON_MARKET_SPECIALIST"), "split_assignment"] = "N/A_SPECIALIST_NON_MARKET"
m.loc[(m["population_scope"] == "OUT_OF_CLUSTER_SCOPE"), "split_assignment"] = "N/A_OUT_OF_CLUSTER_SCOPE"

# Stratified assignment for general-clustering-eligible
# Stratum = population_scope × is_shg (within general-eligible pool)
eligible_idx = m.index[m["general_clustering_eligible"]].to_numpy()
# Compute per-row seeded random in [0, 1) tied to composite key
# For reproducibility given seed + same composite-key ordering, use np.random with
# fixed seed and vectorised draws over the deterministic-sorted eligible rows.
strata_labels = (m.loc[eligible_idx, "population_scope"].astype(str)
                   + "__is_shg=" + m.loc[eligible_idx, "is_shg"].astype(str))

# Per-row allocation within each stratum — group the eligible rows by stratum
# then assign the first 70% to Discovery, next 15% to Validation, last 15% to Holdout
# using a per-stratum shuffle seeded by SPLIT_SEED.
print(f"  eligible pool: {len(eligible_idx):,}")
print(f"  strata within eligible pool:")

split_counts_rows = []
for stratum, group_idx in pd.Series(strata_labels.to_numpy(),
                                        index=eligible_idx).groupby(strata_labels.to_numpy()):
    group_arr = np.asarray(group_idx.index)
    n = len(group_arr)
    # Deterministic per-stratum shuffle (seed = SPLIT_SEED + hash of stratum name)
    # We derive a stratum-specific sub-seed to ensure determinism yet separation
    sub_seed = SPLIT_SEED + int(hashlib.sha256(stratum.encode("utf-8")).hexdigest()[:8], 16) % 10_000
    rng_stratum = np.random.default_rng(sub_seed)
    order = rng_stratum.permutation(n)
    shuffled = group_arr[order]
    n_disc = int(round(n * DISCOVERY_FRAC))
    n_val = int(round(n * VALIDATION_FRAC))
    n_hold = n - n_disc - n_val  # ensure exact sum
    disc_idx = shuffled[:n_disc]
    val_idx = shuffled[n_disc:n_disc + n_val]
    hold_idx = shuffled[n_disc + n_val:]
    assert len(disc_idx) + len(val_idx) + len(hold_idx) == n
    m.loc[disc_idx, "split_assignment"] = "DISCOVERY"
    m.loc[val_idx, "split_assignment"] = "VALIDATION"
    m.loc[hold_idx, "split_assignment"] = "HOLDOUT"
    split_counts_rows.append({
        "stratum": stratum,
        "sub_seed": int(sub_seed),
        "n_total": n,
        "n_discovery": len(disc_idx),
        "n_validation": len(val_idx),
        "n_holdout": len(hold_idx),
        "pct_discovery": round(100 * len(disc_idx) / n, 4),
        "pct_validation": round(100 * len(val_idx) / n, 4),
        "pct_holdout": round(100 * len(hold_idx) / n, 4),
    })
    print(f"    {stratum}: n={n:,}  disc={len(disc_idx):,}  val={len(val_idx):,}  hold={len(hold_idx):,}")

# cluster_assignment_status derived from scope + eligibility
status_map = {
    "FINANCIAL_INTERMEDIATION_SPECIALIST": "FI_SPECIALIST",
    "NON_MARKET_SPECIALIST": "NON_MARKET_SPECIALIST",
    "GENERAL_CORE3": "GENERAL_CLUSTERING_ELIGIBLE",
    "OUT_OF_CLUSTER_SCOPE": "OUT_OF_CLUSTER_SCOPE",
}
m["cluster_assignment_status"] = m["population_scope"].map(status_map)

# Verify every row has a split assignment
assert (m["split_assignment"] != "").all()

# Verify general-eligible rows are split into DISCOVERY/VALIDATION/HOLDOUT only
general_rows = m[m["general_clustering_eligible"]]
assert set(general_rows["split_assignment"].unique()) == {"DISCOVERY", "VALIDATION", "HOLDOUT"}
# Non-eligible rows get N/A_*
non_gen = m[~m["general_clustering_eligible"]]
assert all(str(v).startswith("N/A_") for v in non_gen["split_assignment"].unique())

# Split totals
n_disc_total = int((m["split_assignment"] == "DISCOVERY").sum())
n_val_total = int((m["split_assignment"] == "VALIDATION").sum())
n_hold_total = int((m["split_assignment"] == "HOLDOUT").sum())
print(f"\n  TOTAL eligible split: disc={n_disc_total:,}  val={n_val_total:,}  "
      f"hold={n_hold_total:,}  sum={n_disc_total+n_val_total+n_hold_total:,}")
assert n_disc_total + n_val_total + n_hold_total == n_general_eligible
# Overall fractions within expected tolerance
assert abs(n_disc_total/n_general_eligible - 0.70) < 0.001
assert abs(n_val_total/n_general_eligible - 0.15) < 0.001
assert abs(n_hold_total/n_general_eligible - 0.15) < 0.001

# Add TOTAL row to split_counts
split_counts_rows.append({
    "stratum": "TOTAL_ELIGIBLE", "sub_seed": "",
    "n_total": n_general_eligible,
    "n_discovery": n_disc_total, "n_validation": n_val_total, "n_holdout": n_hold_total,
    "pct_discovery": round(100 * n_disc_total / n_general_eligible, 4),
    "pct_validation": round(100 * n_val_total / n_general_eligible, 4),
    "pct_holdout": round(100 * n_hold_total / n_general_eligible, 4),
})
# And non-eligible categories
for cat in sorted(m[~m["general_clustering_eligible"]]["split_assignment"].unique()):
    cat_mask = m["split_assignment"] == cat
    split_counts_rows.append({
        "stratum": cat, "sub_seed": "",
        "n_total": int(cat_mask.sum()),
        "n_discovery": 0, "n_validation": 0, "n_holdout": 0,
        "pct_discovery": 0.0, "pct_validation": 0.0, "pct_holdout": 0.0,
    })

with SPLIT_COUNTS_PATH.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(split_counts_rows[0].keys()))
    w.writeheader()
    for r in split_counts_rows: w.writerow(r)
print(f"wrote {SPLIT_COUNTS_PATH}")

# -----------------------------------------------------------------------------
# Build manifest parquet
# -----------------------------------------------------------------------------
manifest_cols = KEY_COLS + ["population_scope", "is_shg", "is_fi", "is_non_market",
                             "core3_eligible", "core6_eligible",
                             "general_clustering_eligible", "cluster_assignment_status",
                             "split_assignment", "mlt"]
manifest = m[manifest_cols].copy()
# Cast mlt from source (may be object/Int64); keep as Float64
manifest["mlt"] = pd.to_numeric(manifest["mlt"], errors="coerce").astype("Float64")

# No duplicate keys
assert manifest[KEY_COLS].drop_duplicates().shape[0] == len(manifest)

# Write manifest
pq.write_table(pa.Table.from_pandas(manifest, preserve_index=False),
                MANIFEST_PATH, compression="snappy")
print(f"wrote {MANIFEST_PATH}  rows={len(manifest):,}  cols={manifest.shape[1]}")

# -----------------------------------------------------------------------------
# Write config JSON (records inputs, algorithm, versions, output hashes)
# -----------------------------------------------------------------------------
manifest_sha = _sha256(MANIFEST_PATH)
cfg = {
    "config_name": "general_clustering_split_v1",
    "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "authorized_scope": "Stage 1A — Scope-aware split preparation only",
    "source_canonical_master": {
        "path": str(MASTER.as_posix()),
        "sha256": master_sha,
        "rows": 712_651,
    },
    "split_specification": {
        "proportions": {"discovery": 0.70, "validation": 0.15, "holdout": 0.15},
        "seed": SPLIT_SEED,
        "stratification": "population_scope × is_shg (within general-clustering-eligible pool)",
        "allocation_method": (
            "Per-stratum deterministic shuffle using sub_seed = SPLIT_SEED + "
            "int(sha256(stratum)[:8], 16) % 10_000; then first 70% → Discovery, "
            "next 15% → Validation, last 15% → Holdout. Rounding: n_holdout = n - n_disc - n_val."
        ),
    },
    "feature_definitions": {
        "CORE_3": CORE_3,
        "CORE_6": CORE_6,
        "approved_transformations": {
            "receipts_component_sum_rs": "log1p",
            "employment_total_headcount": "log1p",
            "tenure_under_current_owner_at_location": "sqrt_nonneg",
            "opex_total_rs": "log1p",
            "gross_value_added_market_rs": "signed_log1p: sign(x) * log1p(abs(x))  (preserves negatives; zero → zero)",
            "fixed_assets_owned_market_value_rs": "log1p",
        },
    },
    "scope_priority_rule": [
        "FINANCIAL_INTERMEDIATION_SPECIALIST (nic_section == K)",
        "NON_MARKET_SPECIALIST (is_non_market AND NOT FI)",
        "GENERAL_CORE3 (NOT FI AND NOT NM AND core3_eligible)",
        "OUT_OF_CLUSTER_SCOPE (residual: NOT FI AND NOT NM AND NOT core3_eligible)",
    ],
    "non_market_definition": "gross_value_added_market_rs is NaN (Vol II canonical proxy)",
    "manifest_artefact": {
        "path": str(MANIFEST_PATH.as_posix()),
        "sha256": manifest_sha,
        "rows": int(len(manifest)),
        "cols": int(manifest.shape[1]),
        "fields": manifest_cols,
    },
    "counts": {
        "L2_total": 712_651,
        "fi_specialist": int((m["population_scope"] == "FINANCIAL_INTERMEDIATION_SPECIALIST").sum()),
        "non_market_specialist": int((m["population_scope"] == "NON_MARKET_SPECIALIST").sum()),
        "general_core3": int((m["population_scope"] == "GENERAL_CORE3").sum()),
        "out_of_cluster_scope": int((m["population_scope"] == "OUT_OF_CLUSTER_SCOPE").sum()),
        "core3_eligible_total": 689_744,
        "core3_incomplete_total": 22_907,
        "core6_eligible_total": 667_520,
        "core6_incomplete_total": 45_131,
        "general_clustering_eligible": n_general_eligible,
        "discovery": n_disc_total,
        "validation": n_val_total,
        "holdout": n_hold_total,
    },
    "python_runtime": {
        "python_version": sys.version.split()[0],
        "numpy_version": np.__version__,
        "pandas_version": pd.__version__,
        "pyarrow_version": pa.__version__,
        "platform": platform.platform(),
    },
    "reproducibility": {
        "deterministic": True,
        "guarantee": (
            "Rerunning this script with the same canonical master SHA and split seed "
            "will produce identical row-level assignments (sort by composite key + "
            "stratum-seeded shuffle)."
        ),
    },
    "guardrails": {
        "no_specialist_rows_get_general_split": True,
        "no_core3_incomplete_rows_get_general_split": True,
        "split_only_covers_general_clustering_eligible": True,
        "no_matrix_built": True,
        "no_scaler_fit": True,
    },
}
with CONFIG_PATH.open("w", encoding="utf-8") as f:
    json.dump(_to_py(cfg), f, indent=2)
print(f"wrote {CONFIG_PATH}")

# -----------------------------------------------------------------------------
# Reproducibility re-verify: compute a manifest content fingerprint
# -----------------------------------------------------------------------------
fingerprint = hashlib.sha256()
for col in manifest_cols:
    s = manifest[col].astype(str).to_numpy()
    fingerprint.update(col.encode("utf-8"))
    for v in s:
        fingerprint.update(v.encode("utf-8"))
fingerprint_hex = fingerprint.hexdigest()
print(f"content fingerprint (deterministic, column-order-sensitive): {fingerprint_hex[:16]}...")

# Final SHA check
assert _sha256(MASTER) == MASTER_SHA, "canonical master changed!"
print(f"\ncanonical master SHA unchanged ✓")
print(f"\nDONE — Stage 1A split manifest complete.")
print(f"  Discovery: {n_disc_total:,} ({100*n_disc_total/n_general_eligible:.3f}%)")
print(f"  Validation: {n_val_total:,} ({100*n_val_total/n_general_eligible:.3f}%)")
print(f"  Holdout: {n_hold_total:,} ({100*n_hold_total/n_general_eligible:.3f}%)")
print(f"  Specialists + out-of-scope (N/A_*): {len(m) - n_general_eligible:,}")
