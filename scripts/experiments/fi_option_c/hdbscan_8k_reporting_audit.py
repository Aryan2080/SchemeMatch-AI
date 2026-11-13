"""FI Option C HDBSCAN 8,000-row reporting audit — read-only.

Runs in the MAIN project venv (no hdbscan import needed). Reads the saved
labels and metadata from the 8k experiment and recomputes metrics that were
flagged for review.

Parts:
  A — Correct subgroup evaluation metrics (recompute raw accuracy, baselines,
       Cramér's V, confusion matrix, subgroup recall from saved labels).
  B — 12-config pairwise stability (pairwise ARI, NMI, noise-Jaccard).
  C — Reassess the 140 noise observations on original-scale features.
  D — Clarify Option B comparison (ARI with and without noise).

All outputs under reports/experiments/fi_option_c_hdbscan_audit/.
Does NOT refit any model. Does NOT modify any accepted artefact.
"""
from __future__ import annotations
import csv, hashlib, io, json, os, sys
from itertools import combinations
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
from schememmatch.clustering import (
    adjusted_rand_index, normalized_mutual_info, cramers_v,
    majority_prediction_accuracy, balanced_accuracy, majority_class_baseline,
)

ROOT = Path(r"D:/Unsupervised")
MASTER = ROOT / "data/processed/master_establishment.parquet"
HDB = ROOT / "data/processed/experiments/fi_option_c_hdbscan"
LABELS_8K = HDB / "labels_hdbscan_8000.parquet"
OPTB_LABELS = ROOT / "data/processed/experiments/fi_option_b/labels_all_runs.parquet"

OUT = ROOT / "reports/experiments/fi_option_c_hdbscan_audit"
OUT.mkdir(parents=True, exist_ok=True)

MASTER_SHA = "6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4"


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


assert _sha256(MASTER) == MASTER_SHA
print(f"canonical master SHA verified ({MASTER_SHA[:16]}...)")

# -----------------------------------------------------------------------------
# Load saved 8k labels
# -----------------------------------------------------------------------------
df8 = pq.read_table(LABELS_8K).to_pandas()
assert len(df8) == 8_000
label_cols = sorted([c for c in df8.columns if c.startswith("label_")])
assert len(label_cols) == 12
# is_shg stored as string in parquet; normalise
df8["is_shg_bool"] = df8["is_shg"].astype(str).map({"True": True, "False": False}).astype(bool)
is_shg = df8["is_shg_bool"].to_numpy()
assert int(is_shg.sum()) == 7124
assert int((~is_shg).sum()) == 876
print(f"loaded 8k labels: 12 configs; SHG={int(is_shg.sum())} NKO={int((~is_shg).sum())}")

# -----------------------------------------------------------------------------
# PART A — Correct subgroup evaluation metrics
# -----------------------------------------------------------------------------
print("\n=== PART A — Subgroup evaluation (recomputed from saved labels) ===")

def _mk_predictor(labels: np.ndarray, truth: np.ndarray):
    """For each cluster id, majority-class label. truth is 0/1 int array."""
    predictor = {}
    for u in np.unique(labels):
        mask = labels == u
        if not mask.any(): continue
        n_pos = int((truth[mask] == 1).sum())
        n_neg = int((truth[mask] == 0).sum())
        maj = 1 if n_pos >= n_neg else 0
        predictor[int(u)] = maj
    return predictor


def _confusion(labels: np.ndarray, truth: np.ndarray, noise_policy: str):
    """Build predictions from labels. noise_policy: 'exclude_noise' or
    'majority_from_noise' (treat -1 as its own cluster; predict its majority
    class on the -1 subset) or 'predict_noise_as_majority_class' (noise rows
    predicted to the dataset's majority class)."""
    if noise_policy == "exclude_noise":
        valid = labels != -1
        l = labels[valid]; t = truth[valid]
        pred_map = _mk_predictor(l, t)
        pred = np.array([pred_map[int(u)] for u in l])
        return pred, t, valid
    elif noise_policy == "majority_from_noise":
        pred_map = _mk_predictor(labels, truth)  # treats -1 as its own cluster
        pred = np.array([pred_map[int(u)] for u in labels])
        return pred, truth, np.ones_like(labels, dtype=bool)
    elif noise_policy == "noise_predicted_as_dataset_majority":
        pred_map = _mk_predictor(labels[labels != -1], truth[labels != -1])
        data_maj = 1 if truth.sum() > (~truth).sum() else 0
        pred = np.array([pred_map[int(u)] if u != -1 else data_maj for u in labels])
        return pred, truth, np.ones_like(labels, dtype=bool)
    else:
        raise ValueError(noise_policy)


def _metrics(labels: np.ndarray, truth: np.ndarray):
    """Returns dict under three noise policies."""
    out = {}
    truth_int = truth.astype(int)
    out["n_total"] = int(len(labels))
    out["n_noise"] = int((labels == -1).sum())
    out["n_valid"] = int((labels != -1).sum())
    out["n_shg"] = int(truth_int.sum())
    out["n_nko"] = int(len(truth_int) - truth_int.sum())
    out["baseline_majority_class_frac"] = float(max(truth_int.mean(), 1 - truth_int.mean()))
    # Balanced accuracy of a constant-majority classifier = 0.5
    out["balanced_accuracy_baseline_majority_only"] = 0.5
    # Cramér's V on full (treating noise as a separate cluster)
    out["cramers_v_noise_as_own_cluster"] = round(float(cramers_v(labels, truth_int)), 6)
    out["cramers_v_noise_excluded"] = round(float(cramers_v(labels[labels != -1], truth_int[labels != -1])), 6)

    for policy in ("exclude_noise", "majority_from_noise", "noise_predicted_as_dataset_majority"):
        pred, t, valid = _confusion(labels, truth_int, policy)
        n_pred = len(pred)
        acc = float((pred == t).mean()) if n_pred else float("nan")
        # Balanced accuracy = mean of per-class recall
        recalls = []
        for cls in (0, 1):
            cm = t == cls
            if cm.any():
                recalls.append(float((pred[cm] == cls).mean()))
        bacc = float(np.mean(recalls)) if recalls else float("nan")
        # Confusion matrix: rows = true (NKO=0, SHG=1), cols = predicted (NKO=0, SHG=1)
        tp_shg = int(((pred == 1) & (t == 1)).sum())
        fp_shg = int(((pred == 1) & (t == 0)).sum())
        tn_shg = int(((pred == 0) & (t == 0)).sum())
        fn_shg = int(((pred == 0) & (t == 1)).sum())
        out[f"{policy}__n_predicted"] = n_pred
        out[f"{policy}__raw_accuracy"] = round(acc, 6)
        out[f"{policy}__balanced_accuracy"] = round(bacc, 6)
        out[f"{policy}__recall_shg"] = round(float(tp_shg / max(t.sum(), 1)), 6)
        out[f"{policy}__recall_nko"] = round(float(tn_shg / max((t == 0).sum(), 1)), 6)
        out[f"{policy}__tp_shg"] = tp_shg
        out[f"{policy}__fp_shg"] = fp_shg
        out[f"{policy}__tn_shg_eq_nko"] = tn_shg
        out[f"{policy}__fn_shg"] = fn_shg
    return out


rows_a = []
for col in label_cols:
    cfg_id = col.replace("label_", "")
    labs = df8[col].to_numpy()
    m = _metrics(labs, is_shg)
    m["config_id"] = cfg_id
    rows_a.append(m)

# Order columns for CSV readability
cols_order = ["config_id", "n_total", "n_noise", "n_valid", "n_shg", "n_nko",
              "baseline_majority_class_frac", "balanced_accuracy_baseline_majority_only",
              "cramers_v_noise_as_own_cluster", "cramers_v_noise_excluded",
              "exclude_noise__n_predicted", "exclude_noise__raw_accuracy",
              "exclude_noise__balanced_accuracy",
              "exclude_noise__recall_shg", "exclude_noise__recall_nko",
              "exclude_noise__tp_shg", "exclude_noise__fp_shg",
              "exclude_noise__tn_shg_eq_nko", "exclude_noise__fn_shg",
              "majority_from_noise__raw_accuracy",
              "majority_from_noise__balanced_accuracy",
              "majority_from_noise__recall_shg", "majority_from_noise__recall_nko",
              "majority_from_noise__tp_shg", "majority_from_noise__fp_shg",
              "majority_from_noise__tn_shg_eq_nko", "majority_from_noise__fn_shg",
              "noise_predicted_as_dataset_majority__raw_accuracy",
              "noise_predicted_as_dataset_majority__balanced_accuracy",
              "noise_predicted_as_dataset_majority__recall_shg",
              "noise_predicted_as_dataset_majority__recall_nko",
              "noise_predicted_as_dataset_majority__tp_shg",
              "noise_predicted_as_dataset_majority__fp_shg",
              "noise_predicted_as_dataset_majority__tn_shg_eq_nko",
              "noise_predicted_as_dataset_majority__fn_shg"]

with (OUT / "A_subgroup_metrics.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=cols_order)
    w.writeheader()
    for r in rows_a: w.writerow({k: r.get(k, "") for k in cols_order})
print(f"wrote {OUT / 'A_subgroup_metrics.csv'}")

# Print summary for mcs100_ms10_eom
sample = next(r for r in rows_a if r["config_id"] == "mcs100_ms10_eom")
print(f"\n  Example: mcs100_ms10_eom")
print(f"    baseline (majority-class frac): {sample['baseline_majority_class_frac']}")
print(f"    balanced-accuracy baseline (majority-only classifier): 0.5")
print(f"    policy 'exclude_noise': raw_acc={sample['exclude_noise__raw_accuracy']}  "
      f"bacc={sample['exclude_noise__balanced_accuracy']}  "
      f"recall_shg={sample['exclude_noise__recall_shg']}  recall_nko={sample['exclude_noise__recall_nko']}")
print(f"    policy 'majority_from_noise': raw_acc={sample['majority_from_noise__raw_accuracy']}  "
      f"bacc={sample['majority_from_noise__balanced_accuracy']}")
print(f"    policy 'noise_predicted_as_dataset_majority': raw_acc={sample['noise_predicted_as_dataset_majority__raw_accuracy']}  "
      f"bacc={sample['noise_predicted_as_dataset_majority__balanced_accuracy']}")
print(f"    Cramér's V (noise as own cluster): {sample['cramers_v_noise_as_own_cluster']}")
print(f"    Cramér's V (noise excluded): {sample['cramers_v_noise_excluded']}")

# Methodology JSON
method_doc = {
    "majority_class_prediction_procedure": (
        "For each unique cluster label (optionally including -1), compute the "
        "majority class (SHG=1 vs NKO=0) on the rows assigned to that cluster. "
        "Every row then gets the predicted class of its cluster. "
        "Noise handling varies by policy:"
    ),
    "policies": {
        "exclude_noise": (
            "Drop noise rows entirely before computing majority maps and accuracy. "
            "n_predicted < 8000 (= n_valid). Reported balanced_accuracy ignores noise."
        ),
        "majority_from_noise": (
            "Treat noise (-1) as its own 'cluster' and assign all noise rows "
            "its majority class. All 8000 rows are predicted."
        ),
        "noise_predicted_as_dataset_majority": (
            "Build majority maps from non-noise rows only, then assign noise rows "
            "to the DATASET's majority class (SHG). All 8000 rows are predicted."
        ),
    },
    "notes": [
        "Raw accuracy inflated by class imbalance (SHG = 89.05%). Balanced accuracy is a more honest view.",
        "Baseline for majority-only classifier: raw_acc = 0.8905; balanced_acc = 0.5 (by definition).",
        "Cramér's V is symmetric; range [0, 1]; measures association on the contingency table.",
    ],
}
with (OUT / "A_methodology.json").open("w", encoding="utf-8") as f:
    json.dump(method_doc, f, indent=2)
print(f"wrote {OUT / 'A_methodology.json'}")

# -----------------------------------------------------------------------------
# PART B — 12-config pairwise stability
# -----------------------------------------------------------------------------
print("\n=== PART B — 12-config pairwise stability (no refit) ===")

label_arrs = {c.replace("label_", ""): df8[c].to_numpy() for c in label_cols}
cfg_names = list(label_arrs.keys())
pairwise_rows = []
for a, b in combinations(cfg_names, 2):
    la = label_arrs[a]; lb = label_arrs[b]
    # Agreement on full 8000 (noise == -1 treated as its own category)
    ari_all = adjusted_rand_index(la, lb)
    nmi_all = normalized_mutual_info(la, lb)
    # Agreement on non-noise rows (both must be non-noise)
    non_noise = (la != -1) & (lb != -1)
    if non_noise.sum() > 10:
        ari_valid = adjusted_rand_index(la[non_noise], lb[non_noise])
        nmi_valid = normalized_mutual_info(la[non_noise], lb[non_noise])
    else:
        ari_valid = nmi_valid = float("nan")
    # Noise membership Jaccard
    noise_a = la == -1; noise_b = lb == -1
    inter = int((noise_a & noise_b).sum())
    union = int((noise_a | noise_b).sum())
    jacc = inter / union if union > 0 else 1.0
    # Exact overlap: pct of rows with identical label (including noise)
    pct_exact_same = float((la == lb).mean())
    pairwise_rows.append({
        "config_a": a, "config_b": b,
        "ari_full": round(float(ari_all), 6),
        "nmi_full": round(float(nmi_all), 6),
        "ari_non_noise_only": round(float(ari_valid), 6),
        "nmi_non_noise_only": round(float(nmi_valid), 6),
        "noise_jaccard": round(float(jacc), 6),
        "noise_intersection": inter,
        "noise_union": union,
        "pct_rows_identical_label": round(100 * pct_exact_same, 4),
    })
with (OUT / "B_pairwise_stability.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(pairwise_rows[0].keys()))
    w.writeheader()
    for r in pairwise_rows: w.writerow(r)
print(f"wrote {OUT / 'B_pairwise_stability.csv'}  rows={len(pairwise_rows)}")

# Groupings:
# - within min_samples=10 (6 configs)
# - within min_samples=30 (6 configs)
# - across min_samples (cross-group)
# - eom vs leaf (within same mcs, ms)

def _pair_class(a: str, b: str) -> str:
    def _parse(s):
        parts = s.split("_")
        return {"mcs": int(parts[0][3:]), "ms": int(parts[1][2:]), "method": parts[2]}
    pa_ = _parse(a); pb_ = _parse(b)
    if pa_["ms"] == pb_["ms"]:
        if pa_["mcs"] == pb_["mcs"]:
            return "same_mcs_same_ms_diff_method" if pa_["method"] != pb_["method"] else "identical"
        else:
            return "diff_mcs_same_ms"
    else:
        return "diff_ms"

pairwise_rows_classified = []
for r in pairwise_rows:
    r2 = dict(r); r2["pair_class"] = _pair_class(r["config_a"], r["config_b"])
    pairwise_rows_classified.append(r2)

# Summary by pair_class
by_class = {}
for r in pairwise_rows_classified:
    k = r["pair_class"]
    by_class.setdefault(k, []).append(r)
summary_class = []
for k, rows in by_class.items():
    aris_full = [r["ari_full"] for r in rows]
    aris_nn = [r["ari_non_noise_only"] for r in rows if np.isfinite(r["ari_non_noise_only"])]
    jaccs = [r["noise_jaccard"] for r in rows]
    exact = [r["pct_rows_identical_label"] for r in rows]
    summary_class.append({
        "pair_class": k, "n_pairs": len(rows),
        "ari_full_mean": round(float(np.mean(aris_full)), 6),
        "ari_full_min": round(float(np.min(aris_full)), 6),
        "ari_full_max": round(float(np.max(aris_full)), 6),
        "ari_non_noise_mean": round(float(np.mean(aris_nn)), 6) if aris_nn else "",
        "noise_jaccard_mean": round(float(np.mean(jaccs)), 6),
        "noise_jaccard_min": round(float(np.min(jaccs)), 6),
        "pct_rows_identical_mean": round(float(np.mean(exact)), 4),
        "pct_rows_identical_min": round(float(np.min(exact)), 4),
    })
with (OUT / "B_pairwise_stability_by_class.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(summary_class[0].keys()))
    w.writeheader()
    for r in summary_class: w.writerow(r)
print(f"wrote {OUT / 'B_pairwise_stability_by_class.csv'}")
for r in summary_class:
    print(f"  {r['pair_class']:40s} n={r['n_pairs']:>2d}  ari_full_mean={r['ari_full_mean']:.4f}  "
          f"noise_jaccard_mean={r['noise_jaccard_mean']:.4f}  pct_identical_mean={r['pct_rows_identical_mean']}%")

# -----------------------------------------------------------------------------
# PART C — Reassess the 140 noise observations
# -----------------------------------------------------------------------------
print("\n=== PART C — Reassess noise observations (-1) ===")
# Join labels to master to get original-scale features
NEED_C = ["fsu", "segno", "sss", "estno",
          "receipts_component_sum_rs", "tenure_under_current_owner_at_location",
          "b2i211", "b2i220", "opex_total_rs",
          "fixed_assets_owned_market_value_rs",
          "outstanding_loan_total_rs", "outstanding_loan_interest_total_rs",
          "loans_source_count", "loans_collateral_free_or_subsidized_any", "mlt"]
m = pq.read_table(MASTER, columns=NEED_C).to_pandas()
for c, width in (("fsu", 5), ("segno", 1), ("sss", 2), ("estno", 3)):
    m[c] = m[c].astype(str).str.zfill(width)

df8c = df8.copy()
for c, width in (("fsu", 5), ("segno", 1), ("sss", 2), ("estno", 3)):
    df8c[c] = df8c[c].astype(str).str.zfill(width)
join8 = df8c.merge(m, on=["fsu", "segno", "sss", "estno"], how="left")
assert len(join8) == 8000

# For each config, distribution over noise rows
rows_c = []
for col in label_cols:
    cfg = col.replace("label_", "")
    labs = df8c[col].to_numpy()
    for lab_name, mask in (
        ("noise_-1", labs == -1),
        ("cluster_0", labs == 0),
        ("cluster_1", labs == 1),
    ):
        n = int(mask.sum())
        if n == 0: continue
        sub = join8.loc[mask]
        shg_in = is_shg[mask]
        r = pd.to_numeric(sub["receipts_component_sum_rs"], errors="coerce").dropna()
        t = pd.to_numeric(sub["tenure_under_current_owner_at_location"], errors="coerce").dropna()
        ln = pd.to_numeric(sub["outstanding_loan_total_rs"], errors="coerce").dropna()
        li = pd.to_numeric(sub["outstanding_loan_interest_total_rs"], errors="coerce").dropna()
        fa = pd.to_numeric(sub["fixed_assets_owned_market_value_rs"], errors="coerce").dropna()
        op = pd.to_numeric(sub["opex_total_rs"], errors="coerce").dropna()
        lsc = pd.to_numeric(sub["loans_source_count"], errors="coerce").dropna()
        # Feature availability on OPT C's 9 active features (b2i220 excluded)
        features_available = {
            "receipts_cov": round(100 * r.size / n, 2),
            "tenure_cov": round(100 * t.size / n, 2),
            "b2i211_cov": round(100 * sub["b2i211"].notna().sum() / n, 2),
            "opex_cov": round(100 * op.size / n, 2),
            "fixed_assets_cov": round(100 * fa.size / n, 2),
            "loan_cov": round(100 * ln.size / n, 2),
            "loan_interest_cov": round(100 * li.size / n, 2),
            "source_count_cov": round(100 * lsc.size / n, 2),
            "collateral_free_cov": round(100 * sub["loans_collateral_free_or_subsidized_any"].notna().sum() / n, 2),
        }
        rows_c.append({
            "config_id": cfg, "label": lab_name, "n": n,
            "pct_shg": round(100.0 * shg_in.mean(), 4),
            "receipts_median_rs": round(float(r.median()) if len(r) else float("nan"), 2),
            "receipts_p25_rs": round(float(r.quantile(0.25)) if len(r) else float("nan"), 2),
            "receipts_p75_rs": round(float(r.quantile(0.75)) if len(r) else float("nan"), 2),
            "receipts_max_rs": round(float(r.max()) if len(r) else float("nan"), 2),
            "tenure_median_yr": round(float(t.median()) if len(t) else float("nan"), 2),
            "loan_median_rs": round(float(ln.median()) if len(ln) else float("nan"), 2),
            "loan_max_rs": round(float(ln.max()) if len(ln) else float("nan"), 2),
            "loan_cov_pct": features_available["loan_cov"],
            "fixed_assets_median_rs": round(float(fa.median()) if len(fa) else float("nan"), 2),
            "fixed_assets_max_rs": round(float(fa.max()) if len(fa) else float("nan"), 2),
            "fixed_assets_cov_pct": features_available["fixed_assets_cov"],
            "opex_median_rs": round(float(op.median()) if len(op) else float("nan"), 2),
            "b2i211_code_1_pct": round(100 * (sub["b2i211"].astype(str) == "1").mean(), 2),
            "b2i211_code_2_pct": round(100 * (sub["b2i211"].astype(str) == "2").mean(), 2),
            "b2i211_code_3_pct": round(100 * (sub["b2i211"].astype(str) == "3").mean(), 2),
            "receipts_cov_pct": features_available["receipts_cov"],
            "tenure_cov_pct": features_available["tenure_cov"],
            "opex_cov_pct": features_available["opex_cov"],
        })
with (OUT / "C_noise_reassessment.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows_c[0].keys()))
    w.writeheader()
    for r in rows_c: w.writerow(r)
print(f"wrote {OUT / 'C_noise_reassessment.csv'}  rows={len(rows_c)}")

# Does "high-value noise" wording hold?
# Compare noise vs cluster 0 and cluster 1 medians
sample_cfg = "mcs100_ms10_eom"
noise_rec = next(r for r in rows_c if r["config_id"] == sample_cfg and r["label"] == "noise_-1")
c0_rec = next(r for r in rows_c if r["config_id"] == sample_cfg and r["label"] == "cluster_0")
c1_rec = next(r for r in rows_c if r["config_id"] == sample_cfg and r["label"] == "cluster_1")
high_value_evidence = {
    "config_reference": sample_cfg,
    "noise_receipts_median_rs": noise_rec["receipts_median_rs"],
    "cluster_0_receipts_median_rs": c0_rec["receipts_median_rs"],
    "cluster_1_receipts_median_rs": c1_rec["receipts_median_rs"],
    "noise_loan_median_rs": noise_rec["loan_median_rs"],
    "noise_fixed_assets_median_rs": noise_rec["fixed_assets_median_rs"],
    "noise_banking_code_3_pct": noise_rec["b2i211_code_3_pct"],
    "noise_shg_pct": noise_rec["pct_shg"],
    "wording_high_value_noise_justified": bool(
        noise_rec["receipts_median_rs"] > c0_rec["receipts_median_rs"] * 2
        and noise_rec["loan_median_rs"] > 5 * max(c0_rec["loan_median_rs"], 1)
        and noise_rec["fixed_assets_median_rs"] > c1_rec["fixed_assets_median_rs"]
    ),
    "clarification": "These are HDBSCAN noise observations (label=-1), NOT a discovered density cluster. They lie in a sparse region of mutual-reachability space where no density mode forms.",
}
with (OUT / "C_noise_wording_justification.json").open("w", encoding="utf-8") as f:
    json.dump(_to_py(high_value_evidence), f, indent=2)
print(f"wrote {OUT / 'C_noise_wording_justification.json'}")
print(f"  'high-value noise' wording justified: {high_value_evidence['wording_high_value_noise_justified']}")

# -----------------------------------------------------------------------------
# PART D — Clarify Option B comparison
# -----------------------------------------------------------------------------
print("\n=== PART D — Option B comparison clarification ===")
optb = pq.read_table(OPTB_LABELS).to_pandas()
for c, width in (("fsu", 5), ("segno", 1), ("sss", 2), ("estno", 3)):
    optb[c] = optb[c].astype(str).str.zfill(width)

joinopb = df8c.merge(optb[["fsu", "segno", "sss", "estno", "label_k3_s20261109"]],
                      on=["fsu", "segno", "sss", "estno"], how="left")
in_optb = joinopb["label_k3_s20261109"].notna().to_numpy()
n_shared = int(in_optb.sum())
n_missing = 8_000 - n_shared
print(f"  8k sample rows also in Option B complete-case: {n_shared}")
print(f"  8k sample rows NOT in Option B complete-case:   {n_missing}")
print(f"  (expected: a few dozen — the 48 Option B excluded rows are mostly from the same fi_option_c sampling frame)")

# For each config, compute ARI/NMI under three noise-handling policies
rows_d = []
for col in label_cols:
    cfg = col.replace("label_", "")
    hdb_labs = df8c[col].to_numpy()
    ob_labs = joinopb["label_k3_s20261109"].to_numpy()
    for policy in ("all_shared_noise_as_own_cluster", "exclude_noise", "exclude_missing_optb_too"):
        if policy == "all_shared_noise_as_own_cluster":
            m = in_optb  # drop only Option-B-missing rows; keep HDBSCAN noise as -1
            if m.sum() < 10: continue
            ari = adjusted_rand_index(hdb_labs[m], ob_labs[m].astype(int))
            nmi = normalized_mutual_info(hdb_labs[m], ob_labs[m].astype(int))
            n_used = int(m.sum())
        elif policy == "exclude_noise":
            m = in_optb & (hdb_labs != -1)
            if m.sum() < 10: continue
            ari = adjusted_rand_index(hdb_labs[m], ob_labs[m].astype(int))
            nmi = normalized_mutual_info(hdb_labs[m], ob_labs[m].astype(int))
            n_used = int(m.sum())
        elif policy == "exclude_missing_optb_too":
            # This is identical to all_shared_noise_as_own_cluster since the missing is only from OptB side.
            m = in_optb
            ari = adjusted_rand_index(hdb_labs[m], ob_labs[m].astype(int))
            nmi = normalized_mutual_info(hdb_labs[m], ob_labs[m].astype(int))
            n_used = int(m.sum())
        rows_d.append({
            "config_id": cfg, "noise_policy": policy,
            "n_used": n_used,
            "ari_vs_optb_k3": round(float(ari), 6),
            "nmi_vs_optb_k3": round(float(nmi), 6),
        })
with (OUT / "D_optb_comparison.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows_d[0].keys()))
    w.writeheader()
    for r in rows_d: w.writerow(r)
print(f"wrote {OUT / 'D_optb_comparison.csv'}  rows={len(rows_d)}")

# Summary stats for the compare table
compare_doc = {
    "n_8k_sample": 8_000,
    "n_shared_with_option_b_complete_case": n_shared,
    "n_missing_from_option_b": n_missing,
    "explanation_of_144_absent": (
        "Option B's complete-case cohort has 25,849 rows (excludes 48 FI rows with "
        "missing tenure). Of the 8,000 rows in this HDBSCAN sample, all were drawn "
        "from the 19,418 giant component of the 20,000 Option C sample — and the "
        "20k sample already excluded the same 48 tenure-missing rows. Any gap "
        "between 8,000 and the shared count arises because some of the 48 missing-"
        "tenure rows landed in BOTH the 20k sample AND the giant component (via "
        "finite distance paths)."
        " Actual observed gap this pass: "
        f"{n_missing}."
    ),
    "noise_handling_policies": {
        "all_shared_noise_as_own_cluster": (
            "All Option-B-covered rows included; HDBSCAN noise (-1) is kept as a "
            "separate 'cluster' in the contingency table. ARI penalises the noise "
            "rows as 'disagreeing' with Option B k=3 for ~2-4% of rows."
        ),
        "exclude_noise": (
            "Drop HDBSCAN noise rows entirely; ARI/NMI computed only on non-noise "
            "rows that are also in Option B. This is the cleaner comparison of the "
            "two cluster taxonomies."
        ),
        "exclude_missing_optb_too": (
            "Equivalent to all_shared_noise_as_own_cluster because Option B is the "
            "only side with potential NaN labels."
        ),
    },
}
with (OUT / "D_optb_comparison_summary.json").open("w", encoding="utf-8") as f:
    json.dump(_to_py(compare_doc), f, indent=2)
print(f"wrote {OUT / 'D_optb_comparison_summary.json'}")

for r in rows_d[:6]:
    print(f"  {r['config_id']:25s} {r['noise_policy']:40s} n={r['n_used']:>5d}  "
          f"ari={r['ari_vs_optb_k3']:.4f}  nmi={r['nmi_vs_optb_k3']:.4f}")

# Final SHA recheck
assert _sha256(MASTER) == MASTER_SHA, "canonical master SHA changed!"
print(f"\ncanonical master SHA unchanged: {MASTER_SHA[:16]}... ✓")
print("\nDONE — reporting audit complete. No models fit. No labels regenerated.")
