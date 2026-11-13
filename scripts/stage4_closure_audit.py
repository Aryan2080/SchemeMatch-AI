"""Stage 4 final closure audit (read-only).

Checks:
  1. Reconcile profile schema (61 cols) + manifest rows
  2. Reconcile matrix schema (87 cols) + continuous/binary split
  3. Clarify 68 categorical one-hot vs 8 structural binary/ownership
  4. Manifest coverage vs schemas (148 rows)
  5. CSV ↔ Parquet row count + column name consistency
  6. Entity Key row-order alignment
  7. Canonical master SHA
  8. Raw CSV SHA against Stage 3 baseline

Writes only to:
  reports/preprocessing/stage4_closure_audit.csv  (summary table)
Does NOT modify any approved output.
"""
from __future__ import annotations
import csv, hashlib, io, json, os, sys
from pathlib import Path

os.environ.setdefault("TMP", r"D:/Unsupervised/.tmp")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
pa.set_cpu_count(1)

ROOT = Path(r"D:/Unsupervised")
FO = ROOT / "data/processed/final_outputs"
PROF_P = FO / "SchemeMatch_Enterprise_Profiles_v1.parquet"
PROF_C = FO / "SchemeMatch_Enterprise_Profiles_v1.csv"
MAT_P = FO / "SchemeMatch_Clustering_Matrix_v1.parquet"
MAT_C = FO / "SchemeMatch_Clustering_Matrix_v1.csv"
KEY_C = FO / "SchemeMatch_Entity_Key_v1.csv"
MFEST = FO / "feature_manifest_v1.csv"
CANON = ROOT / "data/processed/master_establishment.parquet"
BASELINE = ROOT / "reports/validation/raw_csv_sha256_baseline.csv"
RAW = ROOT / "CSV_ASUSE2025/CSV_ASUSE2025"

L2_ROW_COUNT = 712_651


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while c := f.read(8 * 1024 * 1024):
            h.update(c)
    return h.hexdigest()


audit = []

# ---- 1. Profile schema reconciliation ----
prof_schema = pq.read_schema(PROF_P)
prof_md = pq.read_metadata(PROF_P)
audit.append({"check": "profile_rows", "actual": prof_md.num_rows, "expected": 712651,
               "verdict": "PASS" if prof_md.num_rows == 712651 else "FAIL"})
audit.append({"check": "profile_cols", "actual": prof_md.num_columns, "expected": 61,
               "verdict": "PASS" if prof_md.num_columns == 61 else "FAIL"})

# Bucket counts in Enterprise Profiles
prof_cols = list(prof_schema.names)
print(f"\nEnterprise Profiles ({len(prof_cols)} cols) composition:")
def prof_bucket(n: str) -> str:
    if n in ("fsu", "segno", "sss", "estno"):          return "composite_key"
    if n == "survey_weight_mlt":                         return "metadata_weight"
    if n == "ownership_form":                           return "structural"
    if n == "is_exporter":                              return "structural"
    if n.startswith("years_") or n.startswith("year_"):  return "structural"
    if n in ("establishment_type", "non_profit_status",
              "account_type", "location_of_establishment",
              "years_of_operation_band", "nature_of_operation"): return "labelled_categorical"
    if n in ("mixed_activity", "audited_books_maintained",
              "uses_computer", "uses_internet",
              "has_any_registration"):                  return "yesno_boolean"
    if n in ("count_other_economic_activities",
              "months_operated_last_365_days",
              "hours_operated_per_day"):                return "operational_numeric"
    if n.startswith("nic_"):                            return "nic_representation"
    if n.endswith("_rs"):                               return "monetary_raw_rs"
    if n in ("employment_headcount", "loans_distinct_source_count"):
        return "numeric_count"
    if n in ("loans_collateral_free_or_subsidized_any",
              "is_non_market_establishment"):           return "derived_boolean"
    if n.startswith("activity_"):                       return "activity_flag_or_group"
    return "UNCLASSIFIED"

from collections import Counter
prof_bc = Counter(prof_bucket(n) for n in prof_cols)
for k, v in sorted(prof_bc.items(), key=lambda kv: -kv[1]):
    print(f"  {k:28s} {v:>3d}")
print(f"  TOTAL                        {sum(prof_bc.values()):>3d}")

# ---- 2. Matrix schema reconciliation ----
mat_schema = pq.read_schema(MAT_P)
mat_md = pq.read_metadata(MAT_P)
audit.append({"check": "matrix_rows", "actual": mat_md.num_rows, "expected": 712651,
               "verdict": "PASS" if mat_md.num_rows == 712651 else "FAIL"})
audit.append({"check": "matrix_cols", "actual": mat_md.num_columns, "expected": 87,
               "verdict": "PASS" if mat_md.num_columns == 87 else "FAIL"})

mat_cols = list(mat_schema.names)
scaled = [n for n in mat_cols if n.endswith("_scaled")]
binaries = [n for n in mat_cols if not n.endswith("_scaled")]
print(f"\nClustering Matrix ({len(mat_cols)} cols) composition:")
print(f"  continuous (scaled):             {len(scaled):>3d}")
print(f"  binary/one-hot (0/1 Int8):       {len(binaries):>3d}")

def mat_bucket(n: str) -> str:
    if n in ("fsu", "segno", "sss", "estno"):           return "IDENTIFIER (SHOULD NOT BE)"
    if n == "is_exporter":                              return "structural_binary"
    if n.startswith("ownership_"):                      return "structural_ownership_onehot"
    if n.startswith("nic_section_"):                    return "nic_section_onehot"
    if n.endswith("_scaled"):                           return "continuous_numerical_scaled"
    # Conditional categorical: b2i210, b2i212, b2i228-233
    prefix = n.split("_")[0]
    if prefix in ("b2i210","b2i212","b2i228","b2i229","b2i230","b2i231","b2i232","b2i233"):
        return "conditional_categorical_onehot"
    # Core categorical: b2i201, 209, 211, 213, 216, 219, 222, 223, 227
    if prefix in ("b2i201","b2i209","b2i211","b2i213","b2i216","b2i219","b2i222","b2i223","b2i227"):
        return "core_categorical_onehot"
    return "UNCLASSIFIED"

mat_bc = Counter(mat_bucket(n) for n in mat_cols)
print("\nClustering Matrix detailed buckets:")
for k, v in sorted(mat_bc.items(), key=lambda kv: -kv[1]):
    print(f"  {k:36s} {v:>3d}")
print(f"  TOTAL                                {sum(mat_bc.values()):>3d}")

# The 8 "structural binary/ownership" per the authorization:
struct_8 = mat_bc.get("structural_binary", 0) + mat_bc.get("structural_ownership_onehot", 0)
cat_onehot_68 = (mat_bc.get("core_categorical_onehot", 0)
                 + mat_bc.get("conditional_categorical_onehot", 0)
                 + mat_bc.get("nic_section_onehot", 0))
print(f"\nStructural binary/ownership subtotal (expected 8): {struct_8}")
print(f"Categorical one-hot subtotal (expected 68):        {cat_onehot_68}")
audit.append({"check": "matrix_structural_binary+ownership", "actual": struct_8,
               "expected": 8,
               "verdict": "PASS" if struct_8 == 8 else "REVIEW"})
audit.append({"check": "matrix_categorical_onehot_total", "actual": cat_onehot_68,
               "expected": 68,
               "verdict": "PASS" if cat_onehot_68 == 68 else "REVIEW"})

# ---- 3. Feature manifest coverage ----
manifest = pd.read_csv(MFEST)
m_prof = set(manifest[manifest["output"] == "enterprise_profiles"]["column"])
m_mat = set(manifest[manifest["output"] == "clustering_matrix"]["column"])
prof_set = set(prof_cols); mat_set = set(mat_cols)
print(f"\nmanifest rows: {len(manifest)}")
print(f"  enterprise_profiles rows:  {len(m_prof)}   schema cols: {len(prof_set)}  "
       f"equal={m_prof == prof_set}")
print(f"  clustering_matrix rows:    {len(m_mat)}   schema cols: {len(mat_set)}  "
       f"equal={m_mat == mat_set}")
audit.append({"check": "manifest_total_rows", "actual": len(manifest), "expected": 148,
               "verdict": "PASS" if len(manifest) == 148 else "REVIEW"})
audit.append({"check": "manifest_profile_coverage", "actual": "equal" if m_prof == prof_set else "MISMATCH",
               "expected": "equal",
               "verdict": "PASS" if m_prof == prof_set else "FAIL"})
audit.append({"check": "manifest_matrix_coverage", "actual": "equal" if m_mat == mat_set else "MISMATCH",
               "expected": "equal",
               "verdict": "PASS" if m_mat == mat_set else "FAIL"})

# ---- 4. CSV ↔ Parquet reconciliation (header + row count) ----
# For memory safety, don't load full CSVs; just compare headers and count newlines.
def _header_of_csv(p: Path) -> list[str]:
    with p.open(encoding="utf-8") as f:
        return next(csv.reader(f))

def _line_count(p: Path) -> int:
    n = 0
    with p.open("rb") as f:
        while chunk := f.read(8 * 1024 * 1024):
            n += chunk.count(b"\n")
    return n

for parq, csv_ in [(PROF_P, PROF_C), (MAT_P, MAT_C)]:
    hdr = _header_of_csv(csv_)
    sch = pq.read_schema(parq).names
    hdr_eq = (hdr == list(sch))
    rows_csv = _line_count(csv_) - 1   # minus header
    rows_parq = pq.read_metadata(parq).num_rows
    rows_eq = rows_csv == rows_parq == 712651
    print(f"\n{csv_.name}: csv_rows={rows_csv:,}  parq_rows={rows_parq:,}  "
          f"headers_equal={hdr_eq}  rows_equal_712651={rows_eq}")
    audit.append({"check": f"{csv_.name}_rows==parquet", "actual": f"csv={rows_csv} parq={rows_parq}",
                   "expected": "712651", "verdict": "PASS" if rows_eq else "FAIL"})
    audit.append({"check": f"{csv_.name}_headers==parquet_schema", "actual": hdr_eq,
                   "expected": True, "verdict": "PASS" if hdr_eq else "FAIL"})

# ---- 5. Entity Key alignment ----
ek_hdr = _header_of_csv(KEY_C)
ek_rows = _line_count(KEY_C) - 1
print(f"\nEntity Key: header={ek_hdr}  rows={ek_rows:,}")
audit.append({"check": "entity_key_rows", "actual": ek_rows, "expected": 712651,
               "verdict": "PASS" if ek_rows == 712651 else "FAIL"})
audit.append({"check": "entity_key_header", "actual": ek_hdr,
               "expected": "['row_id','fsu','segno','sss','estno']",
               "verdict": "PASS" if ek_hdr == ["row_id","fsu","segno","sss","estno"] else "FAIL"})

# ---- 6. Canonical master SHA ----
csha = sha(CANON)
exp_csha = "6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4"
print(f"\ncanonical SHA: {csha}  matches_promoted: {csha == exp_csha}")
audit.append({"check": "canonical_master_sha", "actual": csha[:16]+"...",
               "expected": exp_csha[:16]+"...",
               "verdict": "PASS" if csha == exp_csha else "FAIL"})

# ---- 7. Raw CSV SHA against Stage 3 baseline ----
with BASELINE.open(encoding="utf-8") as f:
    baseline_rows = list(csv.DictReader(f))
mismatches = []
for r in baseline_rows:
    p = RAW / r["file"]
    actual = sha(p)
    if actual != r["sha256"]:
        mismatches.append((r["file"], r["sha256"][:16], actual[:16]))
print(f"\nraw CSV SHA match count: {len(baseline_rows) - len(mismatches)} / {len(baseline_rows)}")
if mismatches:
    for m in mismatches: print(f"  CHANGED: {m}")
audit.append({"check": "raw_csv_sha_vs_baseline", "actual": f"{len(baseline_rows) - len(mismatches)}/{len(baseline_rows)} match",
               "expected": f"{len(baseline_rows)}/{len(baseline_rows)}",
               "verdict": "PASS" if not mismatches else "FAIL"})

# Save audit CSV
out = ROOT / "reports/preprocessing/stage4_closure_audit.csv"
with out.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["check", "actual", "expected", "verdict"])
    w.writeheader()
    for r in audit: w.writerow(r)
print(f"\nwrote {out}: {len(audit)} checks")
pass_n = sum(1 for r in audit if r["verdict"] == "PASS")
print(f"verdict counts: PASS={pass_n} others={len(audit)-pass_n}")
