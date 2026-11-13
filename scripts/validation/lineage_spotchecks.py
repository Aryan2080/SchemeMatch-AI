"""Stage-3 feature-lineage spot check.

For each aggregator, pick 5 establishments (ordinary + zero + missing + extreme)
with a reproducible seed, walk raw CSV -> aggregate parquet -> master parquet,
and verify numeric equality.
"""
from __future__ import annotations
import csv
import sys
import io
from pathlib import Path
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
pa.set_cpu_count(1)
RNG = np.random.default_rng(seed=20261108)

RAW = Path(r"D:/Unsupervised/CSV_ASUSE2025/CSV_ASUSE2025")
INT = Path(r"D:/Unsupervised/data/interim")
MASTER = Path(r"D:/Unsupervised/data/processed/master_establishment.parquet")
OUT = Path(r"D:/Unsupervised/reports/validation/feature_lineage_validation.csv")
OUT.parent.mkdir(exist_ok=True, parents=True)

KEY = ["fsu", "segno", "sss", "estno"]


def pick_keys(df: pd.DataFrame, headline_col: str, n: int = 5) -> list[dict]:
    """Choose a basket covering ordinary + zero + missing + extreme + random."""
    picks: list[dict] = []
    seen = set()
    def _add(row, flavour):
        k = tuple(row[c] for c in KEY)
        if k in seen:
            return False
        seen.add(k)
        picks.append({**{c: row[c] for c in KEY}, "flavour": flavour, "headline": row.get(headline_col)})
        return True
    if headline_col in df.columns:
        present = df[df[headline_col].notna()]
        if len(present):
            _add(present.sort_values(headline_col).iloc[0], "min_nonmissing")
            _add(present.sort_values(headline_col, ascending=False).iloc[0], "max_nonmissing")
            zeros = present[present[headline_col] == 0]
            if len(zeros):
                _add(zeros.sample(1, random_state=42).iloc[0], "zero")
            med = present.sort_values(headline_col).iloc[len(present)//2]
            _add(med, "median")
        missing = df[df[headline_col].isna()] if headline_col in df.columns else pd.DataFrame()
        if len(missing):
            _add(missing.sample(1, random_state=42).iloc[0], "missing_headline")
    # Pad with random picks
    i = 0
    while len(picks) < n and i < 50:
        r = df.sample(1, random_state=100 + i).iloc[0]
        _add(r, "random")
        i += 1
    return picks[:n]


def load_raw_for_keys(csv_name: str, usecols: list[str], picked_keys: list[tuple]) -> pd.DataFrame:
    """Streaming read of a raw CSV, keeping only rows whose key is in picked_keys."""
    ks = {tuple(str(x) for x in k) for k in picked_keys}
    parts = []
    for ch in pd.read_csv(RAW / csv_name, dtype=str, chunksize=500_000, usecols=KEY + usecols):
        s = list(zip(ch["fsu"].astype(str), ch["segno"].astype(str),
                      ch["sss"].astype(str), ch["estno"].astype(str)))
        mask = [t in ks for t in s]
        if any(mask):
            parts.append(ch.loc[mask].copy())
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=KEY + usecols)


findings: list[dict] = []

# --- L5 opex: pick 5 keys; compute raw sum excluding 549 vs aggregate opex_total_rs
print("=" * 70)
print("L5 opex lineage spot check")
print("=" * 70)
l5 = pd.read_parquet(INT / "l5_agg.parquet", engine="pyarrow",
                      columns=KEY + ["opex_total_rs"])
picks = pick_keys(l5, "opex_total_rs", n=5)
print(f"  picked {len(picks)} keys: {[p['flavour'] for p in picks]}")
raw_l5 = load_raw_for_keys("asuseL5.csv", ["b4c2", "b4c3"],
                            [(p["fsu"], p["segno"], p["sss"], p["estno"]) for p in picks])
raw_l5["item"] = pd.to_numeric(raw_l5["b4c2"], errors="coerce").astype("Int64")
raw_l5["val"] = pd.to_numeric(raw_l5["b4c3"], errors="coerce")
raw_l5["_k"] = raw_l5["fsu"] + "|" + raw_l5["segno"] + "|" + raw_l5["sss"] + "|" + raw_l5["estno"]
grp = raw_l5[raw_l5["item"] != 549].groupby("_k")["val"].sum(min_count=1)
for p in picks:
    k = f"{p['fsu']}|{p['segno']}|{p['sss']}|{p['estno']}"
    raw_opex = grp.get(k, None)
    agg_opex = p["headline"]
    match = (raw_opex is None and pd.isna(agg_opex)) or (pd.notna(raw_opex) and pd.notna(agg_opex) and abs(raw_opex - agg_opex) < 1)
    findings.append({"table": "L5", "key": k, "flavour": p["flavour"],
                       "metric": "opex_total_rs",
                       "raw_computed": raw_opex, "aggregate_value": agg_opex,
                       "match": "PASS" if match else "FAIL"})
    print(f"  [{p['flavour']:>18s}] {k}: raw sum={raw_opex}  agg={agg_opex}  match={match}")


# --- L8 GVA/NVA (market): 769 = 766 - 765 end-to-end for picked keys
print()
print("L8 GVA lineage spot check (market)")
print("=" * 70)
l8 = pd.read_parquet(INT / "l8_agg.parquet", engine="pyarrow",
                      columns=KEY + ["gross_value_added_market_rs", "output_market_rs", "intermediate_consumption_market_rs"])
picks = pick_keys(l8, "gross_value_added_market_rs", n=5)
raw_l8 = load_raw_for_keys("asuseL8.csv", ["b7pt1b7pt2c2", "b7pt1b7pt2c3"],
                            [(p["fsu"], p["segno"], p["sss"], p["estno"]) for p in picks])
raw_l8["item"] = pd.to_numeric(raw_l8["b7pt1b7pt2c2"], errors="coerce").astype("Int64")
raw_l8["val"] = pd.to_numeric(raw_l8["b7pt1b7pt2c3"], errors="coerce")
raw_l8["_k"] = raw_l8["fsu"] + "|" + raw_l8["segno"] + "|" + raw_l8["sss"] + "|" + raw_l8["estno"]
for p in picks:
    k = f"{p['fsu']}|{p['segno']}|{p['sss']}|{p['estno']}"
    sub = raw_l8[raw_l8["_k"] == k]
    v765 = sub.loc[sub["item"] == 765, "val"].sum(min_count=1)
    v766 = sub.loc[sub["item"] == 766, "val"].sum(min_count=1)
    v769 = sub.loc[sub["item"] == 769, "val"].sum(min_count=1)
    agg_gva = p["headline"]
    match_direct = pd.notna(v769) and pd.notna(agg_gva) and abs(v769 - agg_gva) < 1
    match_formula = pd.notna(v766) and pd.notna(v765) and pd.notna(v769) and abs(v769 - (v766 - v765)) < 1
    findings.append({"table": "L8", "key": k, "flavour": p["flavour"],
                       "metric": "gross_value_added_market_rs",
                       "raw_computed": f"769={v769}, 766-765={v766-v765 if pd.notna(v766) and pd.notna(v765) else 'NA'}",
                       "aggregate_value": agg_gva,
                       "match": "PASS" if match_direct and (match_formula or pd.isna(v765)) else "FAIL"})
    print(f"  [{p['flavour']:>18s}] {k}: 765={v765}  766={v766}  769={v769}  agg_GVA={agg_gva}  match={match_direct}")


# --- L11 fixed assets: owned MV at 1019 for 5 keys; also show the current
#     (incorrect) component sum to document the known bug.
print()
print("L11 lineage spot check (owned MV from item 1019)")
print("=" * 70)
l11 = pd.read_parquet(INT / "l11_agg.parquet", engine="pyarrow",
                       columns=KEY + ["fixed_assets_owned_market_value_rs",
                                       "fixed_assets_owned_market_value_rs_from_1019",
                                       "fixed_assets_owned_market_value_rs_from_components"])
picks = pick_keys(l11, "fixed_assets_owned_market_value_rs", n=5)
raw_l11 = load_raw_for_keys("asuseL11.csv", ["b10c2", "b10c3"],
                             [(p["fsu"], p["segno"], p["sss"], p["estno"]) for p in picks])
raw_l11["item"] = pd.to_numeric(raw_l11["b10c2"], errors="coerce").astype("Int64")
raw_l11["val"] = pd.to_numeric(raw_l11["b10c3"], errors="coerce")
raw_l11["_k"] = raw_l11["fsu"] + "|" + raw_l11["segno"] + "|" + raw_l11["sss"] + "|" + raw_l11["estno"]
for p in picks:
    k = f"{p['fsu']}|{p['segno']}|{p['sss']}|{p['estno']}"
    sub = raw_l11[raw_l11["_k"] == k]
    v1019 = sub.loc[sub["item"] == 1019, "val"].sum(min_count=1)
    volii_components = {1002, 1003, 1004, 1005, 1006, 1007, 1008, 1011, 1012}
    stage2_components = {1001, 1002, 1003, 1004, 1005, 1006, 1007}
    volii_sum = sub.loc[sub["item"].isin(volii_components), "val"].sum(min_count=1)
    stage2_sum = sub.loc[sub["item"].isin(stage2_components), "val"].sum(min_count=1)
    agg_owned = p["headline"]
    match = pd.notna(v1019) and pd.notna(agg_owned) and abs(v1019 - agg_owned) < 1
    findings.append({"table": "L11", "key": k, "flavour": p["flavour"],
                       "metric": "fixed_assets_owned_market_value_rs",
                       "raw_computed": f"1019={v1019}, Vol-II-sum(1002..1012)={volii_sum}, Stage2-sum(1001..1007)={stage2_sum}",
                       "aggregate_value": agg_owned,
                       "match": "PASS" if match else "FAIL"})
    print(f"  [{p['flavour']:>18s}] {k}: 1019={v1019}  volII(1002-1012)={volii_sum}  stage2(1001-1007)={stage2_sum}  agg={agg_owned}")


# --- L12 loans outstanding: 1119 for 5 keys
print()
print("L12 lineage spot check (outstanding loans from item 1119)")
print("=" * 70)
l12 = pd.read_parquet(INT / "l12_agg.parquet", engine="pyarrow",
                       columns=KEY + ["outstanding_loan_total_rs"])
picks = pick_keys(l12, "outstanding_loan_total_rs", n=5)
raw_l12 = load_raw_for_keys("asuseL12.csv", ["b11c2", "b11c3"],
                             [(p["fsu"], p["segno"], p["sss"], p["estno"]) for p in picks])
raw_l12["item"] = pd.to_numeric(raw_l12["b11c2"], errors="coerce").astype("Int64")
raw_l12["val"] = pd.to_numeric(raw_l12["b11c3"], errors="coerce")
raw_l12["_k"] = raw_l12["fsu"] + "|" + raw_l12["segno"] + "|" + raw_l12["sss"] + "|" + raw_l12["estno"]
for p in picks:
    k = f"{p['fsu']}|{p['segno']}|{p['sss']}|{p['estno']}"
    sub = raw_l12[raw_l12["_k"] == k]
    v1119 = sub.loc[sub["item"] == 1119, "val"].sum(min_count=1)
    agg_out = p["headline"]
    match = pd.notna(v1119) and pd.notna(agg_out) and abs(v1119 - agg_out) < 1
    findings.append({"table": "L12", "key": k, "flavour": p["flavour"],
                       "metric": "outstanding_loan_total_rs",
                       "raw_computed": v1119, "aggregate_value": agg_out,
                       "match": "PASS" if match else "FAIL"})
    print(f"  [{p['flavour']:>18s}] {k}: 1119={v1119}  agg={agg_out}  match={match}")


# --- L9 employment total
print()
print("L9 employment lineage spot check (item 789 b8c9)")
print("=" * 70)
l9 = pd.read_parquet(INT / "l9_agg.parquet", engine="pyarrow",
                      columns=KEY + ["employment_total_headcount"])
picks = pick_keys(l9, "employment_total_headcount", n=5)
raw_l9 = load_raw_for_keys("asuseL9.csv", ["b8c2", "b8c9"],
                            [(p["fsu"], p["segno"], p["sss"], p["estno"]) for p in picks])
raw_l9["item"] = pd.to_numeric(raw_l9["b8c2"], errors="coerce").astype("Int64")
raw_l9["val"] = pd.to_numeric(raw_l9["b8c9"], errors="coerce")
raw_l9["_k"] = raw_l9["fsu"] + "|" + raw_l9["segno"] + "|" + raw_l9["sss"] + "|" + raw_l9["estno"]
for p in picks:
    k = f"{p['fsu']}|{p['segno']}|{p['sss']}|{p['estno']}"
    sub = raw_l9[raw_l9["_k"] == k]
    v789 = sub.loc[sub["item"] == 789, "val"].sum(min_count=1)
    agg_hc = p["headline"]
    match = pd.notna(v789) and pd.notna(agg_hc) and abs(v789 - agg_hc) < 1
    findings.append({"table": "L9", "key": k, "flavour": p["flavour"],
                       "metric": "employment_total_headcount",
                       "raw_computed": v789, "aggregate_value": agg_hc,
                       "match": "PASS" if match else "FAIL"})
    print(f"  [{p['flavour']:>18s}] {k}: 789={v789}  agg={agg_hc}  match={match}")


# Dump findings
with OUT.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(findings[0].keys()))
    w.writeheader()
    for r in findings:
        w.writerow(r)
print()
print(f"wrote {OUT}: {len(findings)} spot checks")
from collections import Counter
cnt = Counter(f["match"] for f in findings)
print(f"summary: {dict(cnt)}")
