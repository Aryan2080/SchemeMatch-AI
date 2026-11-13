"""SHG x NIC-K reconciliation + specialist-cohort feature coverage probes.

Read-only; writes reports/preprocessing/specialist_cohorts/.

Produces:
  - shg_nick_crosstab.csv           (2x2 cross-tab across 5 cohorts, unweighted + weighted)
  - shg_feature_coverage.csv         (per-feature non-null count for the SHG cohort)
  - nic_k_feature_coverage.csv       (per-feature non-null count for the NIC-K cohort)
  - nic_k_subsector_counts.csv       (NIC-K split by 2-digit division)
"""
from __future__ import annotations
import csv, io, os, sys
from pathlib import Path

os.environ.setdefault("TMP", r"D:/Unsupervised/.tmp")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
pa.set_cpu_count(1)

ROOT = Path(r"D:/Unsupervised")
MASTER = ROOT / "data/processed/master_establishment.parquet"
OUT = ROOT / "reports/preprocessing/specialist_cohorts"
OUT.mkdir(parents=True, exist_ok=True)
L2 = 712_651

sys.path.insert(0, str(ROOT / "src"))
from schememmatch.nic_sections import nic_division_to_section

CORE_3 = ["receipts_component_sum_rs", "employment_total_headcount",
            "tenure_under_current_owner_at_location"]
CORE_6 = CORE_3 + ["opex_total_rs", "gross_value_added_market_rs",
                     "fixed_assets_owned_market_value_rs"]

print("loading master cols ...")
NEED = (CORE_6 + ["fsu", "segno", "sss", "estno", "mlt",
                     "ownership_form", "b2i202a", "b2i202b",
                     "b2i209", "b2i213", "b2i211",
                     "outstanding_loan_total_rs",
                     "outstanding_loan_interest_total_rs",
                     "loans_source_count",
                     "loans_collateral_free_or_subsidized_any",
                     "l6_record_count", "l11_record_count", "l15_record_present",
                     "b2i217", "b2i218", "b2i208", "b2i219",
                     "b2i222", "b2i223", "b2i227", "b2i220"])
m = pq.read_table(MASTER, columns=NEED).to_pandas()
assert len(m) == L2

is_shg = (m["ownership_form"] == "SHG")
nic = m["b2i202a"].astype("Int64")
nic_section = nic.apply(lambda d: nic_division_to_section(d) if pd.notna(d) else "UNKNOWN")
is_nick = (nic_section == "K")
mlt = pd.to_numeric(m["mlt"], errors="coerce").astype("Float64")
inc3 = m[CORE_3].notna().all(axis=1)
inc6 = m[CORE_6].notna().all(axis=1)

cohorts = {
    "L2 total":          pd.Series(True, index=m.index),
    "CORE_3 included":   inc3,
    "CORE_3 excluded":   ~inc3,
    "CORE_6 included":   inc6,
    "CORE_6 excluded":   ~inc6,
}
# 2x2: (SHG, NIC-K) -> {False/True} x {False/True}
STATES = [("neither_shg_nor_nick", False, False),
             ("shg_only",            True,  False),
             ("nick_only",            False, True),
             ("shg_and_nick",         True,  True)]

print("\n=== 2x2 SHG × NIC-K cross-tab (unweighted) ===")
rows = []
for cohort_name, mask in cohorts.items():
    total_rows = int(mask.sum())
    total_mlt = float(mlt[mask].sum())
    for label, shg_flag, nick_flag in STATES:
        cell = mask & (is_shg == shg_flag) & (is_nick == nick_flag)
        n = int(cell.sum())
        pct_u = 100.0 * n / total_rows if total_rows else 0.0
        mlt_sum = float(mlt[cell].sum())
        pct_w = 100.0 * mlt_sum / total_mlt if total_mlt else 0.0
        rows.append({"cohort": cohort_name, "state": label,
                      "n_rows": n, "pct_within_cohort_unweighted": round(pct_u, 4),
                      "mlt_sum": mlt_sum,
                      "pct_within_cohort_weighted": round(pct_w, 4)})
    # Totals per cohort for reconciliation
    rows.append({"cohort": cohort_name, "state": "TOTAL",
                  "n_rows": total_rows,
                  "pct_within_cohort_unweighted": 100.0,
                  "mlt_sum": total_mlt,
                  "pct_within_cohort_weighted": 100.0})

# Display pretty
for r in rows:
    print(f"  {r['cohort']:20s} | {r['state']:25s} | n={r['n_rows']:>8,}  "
          f"({r['pct_within_cohort_unweighted']:>6.2f}% unweighted, "
          f"{r['pct_within_cohort_weighted']:>6.2f}% weighted)")

with (OUT / "shg_nick_crosstab.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    for r in rows: w.writerow(r)
print(f"\nwrote {OUT/'shg_nick_crosstab.csv'}")

# ---------------------------------------------------------------------------
# SHG feature coverage
# ---------------------------------------------------------------------------
print("\n=== SHG specialist feature coverage ===")
shg_df = m[is_shg]
print(f"SHG establishments (unweighted): {len(shg_df):,}")
print(f"SHG weighted sum(mlt):           {mlt[is_shg].sum():,.0f}")
shg_rows = []
features_to_check = [
    "receipts_component_sum_rs",
    "opex_total_rs",
    "gross_value_added_market_rs",
    "employment_total_headcount",
    "fixed_assets_owned_market_value_rs",
    "tenure_under_current_owner_at_location",
    "outstanding_loan_total_rs",
    "outstanding_loan_interest_total_rs",
    "loans_source_count",
    "loans_collateral_free_or_subsidized_any",
    "l15_record_present",
    "b2i211",  # banking access
    "b2i213",  # establishment type
    "b2i217", "b2i218", "b2i208", "b2i220", "b2i222", "b2i223", "b2i227",
]
for f in features_to_check:
    n_nn = int(shg_df[f].notna().sum())
    pct = 100.0 * n_nn / len(shg_df) if len(shg_df) else 0.0
    shg_rows.append({"feature": f, "n_shg_non_null": n_nn,
                       "pct_shg_non_null": round(pct, 3),
                       "n_shg_null": len(shg_df) - n_nn,
                       "suitable_signal": pct > 20})
with (OUT / "shg_feature_coverage.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(shg_rows[0].keys()))
    w.writeheader()
    for r in shg_rows: w.writerow(r)
print(f"wrote {OUT/'shg_feature_coverage.csv'}")
for r in shg_rows:
    print(f"  {r['feature']:45s} non_null={r['n_shg_non_null']:>6,}  "
          f"({r['pct_shg_non_null']:>6}%) suitable={r['suitable_signal']}")

# ---------------------------------------------------------------------------
# NIC-K feature coverage + sub-sector split
# ---------------------------------------------------------------------------
print("\n=== NIC-K specialist feature coverage ===")
nick_df = m[is_nick]
print(f"NIC-K establishments (unweighted): {len(nick_df):,}")
print(f"NIC-K weighted sum(mlt):           {mlt[is_nick].sum():,.0f}")
nick_rows = []
for f in features_to_check:
    n_nn = int(nick_df[f].notna().sum())
    pct = 100.0 * n_nn / len(nick_df) if len(nick_df) else 0.0
    nick_rows.append({"feature": f, "n_nick_non_null": n_nn,
                        "pct_nick_non_null": round(pct, 3),
                        "n_nick_null": len(nick_df) - n_nn,
                        "suitable_signal": pct > 20})
with (OUT / "nic_k_feature_coverage.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(nick_rows[0].keys()))
    w.writeheader()
    for r in nick_rows: w.writerow(r)
print(f"wrote {OUT/'nic_k_feature_coverage.csv'}")

# NIC-K sub-sector breakdown (by 2-digit division within section K = 64, 65, 66)
nick_sub = nick_df["b2i202a"].value_counts().to_dict()
nick_sub_rows = []
# Vol II / NIC-2008 divisions in section K:
# 64 Financial service activities, except insurance and pension funding
# 65 Insurance, reinsurance and pension funding
# 66 Activities auxiliary to financial service and insurance activities
LABEL = {64: "64 — Financial service activities (excl. insurance & pension)",
         65: "65 — Insurance, reinsurance and pension funding",
         66: "66 — Activities auxiliary to financial service and insurance"}
for div, cnt in sorted(nick_sub.items()):
    nick_sub_rows.append({"nic_2digit_division": int(div),
                            "label": LABEL.get(int(div), f"{int(div)} — (outside Section K?)"),
                            "n_establishments": int(cnt),
                            "pct_of_nick_cohort": round(100.0*cnt/len(nick_df), 3),
                            "mlt_sum": float(mlt[nick_df.index[nick_df["b2i202a"] == div]].sum())})
with (OUT / "nic_k_subsector_counts.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(nick_sub_rows[0].keys()))
    w.writeheader()
    for r in nick_sub_rows: w.writerow(r)
print(f"wrote {OUT/'nic_k_subsector_counts.csv'}: {len(nick_sub_rows)} sub-sectors")
for r in nick_sub_rows:
    print(f"  {r['label']:65s} n={r['n_establishments']:>6,}  ({r['pct_of_nick_cohort']}%)")
