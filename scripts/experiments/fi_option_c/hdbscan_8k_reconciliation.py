"""Final numerical reconciliation of the FI Option C HDBSCAN 8k audit.

Resolves the discrepancy flagged by the user between the confusion matrix
in the report text (TP=6768, FP=117, TN=649, FN=326) and the subcohort
noise counts (SHG=27, NKO=113 at mcs100_ms10_eom).

Read-only. No refit. No label regeneration.

ROOT CAUSE: the saved A_subgroup_metrics.csv has TP=6771, FP=114, TN=649,
FN=326 — which is consistent with the subcohort noise counts. The hand-typed
values in the report text (6768/117) were transcription errors.

This script re-derives all metrics from the saved labels under a single
explicit evaluation population and three noise treatments, writing:

- reconciliation_final.csv       — 12 configs × 3 noise policies (36 rows)
- reconciliation_summary.json    — root-cause note + sample config full detail
- noise_support_check.csv        — per-config SHG/NKO counts in noise vs clusters
"""
from __future__ import annotations
import csv, hashlib, io, json, os, sys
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
from schememmatch.clustering import cramers_v

ROOT = Path(r"D:/Unsupervised")
MASTER = ROOT / "data/processed/master_establishment.parquet"
LABELS_8K = ROOT / "data/processed/experiments/fi_option_c_hdbscan/labels_hdbscan_8000.parquet"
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

df8 = pq.read_table(LABELS_8K).to_pandas()
# Direct bool cast — guaranteed since parquet stored is_shg as bool
is_shg = df8["is_shg"].to_numpy(dtype=bool)
is_shg_int = is_shg.astype(np.int64)
print(f"loaded 8k labels. is_shg: True={int(is_shg.sum())} False={int((~is_shg).sum())}")
assert int(is_shg.sum()) == 7124
assert int((~is_shg).sum()) == 876

label_cols = sorted([c for c in df8.columns if c.startswith("label_")])
assert len(label_cols) == 12

# -----------------------------------------------------------------------------
# For each config, per-cluster SHG/NKO counts (ground truth)
# -----------------------------------------------------------------------------
print("\n=== Per-config SHG/NKO counts by cluster (ground truth from saved labels) ===")
support_rows = []
for col in label_cols:
    cfg_id = col.replace("label_", "")
    labs = df8[col].to_numpy()
    for u in sorted(set(labs.tolist())):
        mask = labs == u
        shg = int((mask & is_shg).sum())
        nko = int((mask & ~is_shg).sum())
        support_rows.append({
            "config_id": cfg_id, "cluster_id": int(u),
            "n_rows": int(mask.sum()),
            "n_shg": shg, "n_nko": nko,
            "pct_shg": round(100 * shg / max(mask.sum(), 1), 4),
        })
with (OUT / "noise_support_check.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(support_rows[0].keys()))
    w.writeheader()
    for r in support_rows: w.writerow(r)
print(f"wrote {OUT / 'noise_support_check.csv'}  ({len(support_rows)} rows)")

# Example mcs100_ms10_eom
example = [r for r in support_rows if r["config_id"] == "mcs100_ms10_eom"]
for r in example:
    print(f"  {r['config_id']}  cluster_id={r['cluster_id']}: "
          f"n={r['n_rows']}  SHG={r['n_shg']}  NKO={r['n_nko']}")

# -----------------------------------------------------------------------------
# Single explicit evaluation population with three noise treatments
# -----------------------------------------------------------------------------
def _majority_per_cluster(labs: np.ndarray, truth: np.ndarray) -> dict:
    """truth is 0/1 int. Returns {cluster_id: 0 or 1 majority}."""
    out = {}
    for u in sorted(set(labs.tolist())):
        mask = labs == u
        if not mask.any(): continue
        n_pos = int((truth[mask] == 1).sum())
        n_neg = int((truth[mask] == 0).sum())
        out[int(u)] = 1 if n_pos >= n_neg else 0
    return out


def _metrics_for_policy(labs: np.ndarray, truth: np.ndarray, policy: str) -> dict:
    """truth is 0/1 int. Returns metrics dict."""
    if policy == "exclude_noise":
        mask = labs != -1
        l_eval = labs[mask]
        t_eval = truth[mask]
        pred_map = _majority_per_cluster(l_eval, t_eval)
        pred = np.array([pred_map[int(u)] for u in l_eval])
        eval_pop = int(mask.sum())
    elif policy == "noise_as_own_cluster":
        pred_map = _majority_per_cluster(labs, truth)
        pred = np.array([pred_map[int(u)] for u in labs])
        t_eval = truth
        eval_pop = int(len(labs))
    elif policy == "majority_from_noise_only":
        # Build predictor from non-noise only; noise rows predicted as the
        # noise subset's own majority class.
        mask = labs != -1
        pred_map = _majority_per_cluster(labs[mask], truth[mask])
        if (~mask).any():
            noise_truth = truth[~mask]
            noise_maj = 1 if int((noise_truth == 1).sum()) >= int((noise_truth == 0).sum()) else 0
        else:
            noise_maj = 1
        pred = np.array([pred_map[int(u)] if u != -1 else noise_maj for u in labs])
        t_eval = truth
        eval_pop = int(len(labs))
    else:
        raise ValueError(policy)

    tp = int(((pred == 1) & (t_eval == 1)).sum())
    fp = int(((pred == 1) & (t_eval == 0)).sum())
    tn = int(((pred == 0) & (t_eval == 0)).sum())
    fn = int(((pred == 0) & (t_eval == 1)).sum())
    assert tp + fp + tn + fn == eval_pop, f"confusion-matrix sum mismatch under {policy}"

    n_shg = tp + fn
    n_nko = fp + tn
    raw_acc = (tp + tn) / eval_pop if eval_pop > 0 else float("nan")
    baseline_frac = max(n_shg, n_nko) / eval_pop if eval_pop > 0 else float("nan")
    shg_recall = tp / n_shg if n_shg > 0 else float("nan")
    nko_recall = tn / n_nko if n_nko > 0 else float("nan")
    bacc = (shg_recall + nko_recall) / 2 if (np.isfinite(shg_recall) and np.isfinite(nko_recall)) else float("nan")
    bacc_baseline = 0.5
    cv = float(cramers_v(labs if policy != "exclude_noise" else labs[mask],
                             truth if policy != "exclude_noise" else truth[mask]))

    return dict(
        policy=policy, evaluated_population=eval_pop,
        n_shg=n_shg, n_nko=n_nko,
        tp=tp, fp=fp, tn=tn, fn=fn,
        raw_accuracy=round(raw_acc, 6),
        raw_baseline_majority_only=round(baseline_frac, 6),
        balanced_accuracy=round(bacc, 6),
        balanced_accuracy_baseline=bacc_baseline,
        shg_recall=round(shg_recall, 6),
        nko_recall=round(nko_recall, 6),
        cramers_v=round(cv, 6),
    )


print("\n=== Three noise treatments, per config ===")
recon_rows = []
for col in label_cols:
    cfg_id = col.replace("label_", "")
    labs = df8[col].to_numpy()
    for policy in ("exclude_noise", "noise_as_own_cluster", "majority_from_noise_only"):
        d = _metrics_for_policy(labs, is_shg_int, policy)
        d["config_id"] = cfg_id
        recon_rows.append(d)

cols_order = ["config_id", "policy", "evaluated_population",
              "n_shg", "n_nko", "tp", "fp", "tn", "fn",
              "raw_accuracy", "raw_baseline_majority_only",
              "balanced_accuracy", "balanced_accuracy_baseline",
              "shg_recall", "nko_recall", "cramers_v"]
with (OUT / "reconciliation_final.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=cols_order)
    w.writeheader()
    for r in recon_rows: w.writerow({k: r.get(k, "") for k in cols_order})
print(f"wrote {OUT / 'reconciliation_final.csv'}  ({len(recon_rows)} rows)")

# Print mcs100_ms10_eom under each policy
print("\n  Example: mcs100_ms10_eom")
for r in recon_rows:
    if r["config_id"] == "mcs100_ms10_eom":
        print(f"    policy={r['policy']:30s}  n={r['evaluated_population']}  "
              f"SHG={r['n_shg']}  NKO={r['n_nko']}  "
              f"TP/FP/TN/FN={r['tp']}/{r['fp']}/{r['tn']}/{r['fn']}  "
              f"raw={r['raw_accuracy']:.4f}  bacc={r['balanced_accuracy']:.4f}  "
              f"CramV={r['cramers_v']:.4f}")

# -----------------------------------------------------------------------------
# Root cause reconciliation
# -----------------------------------------------------------------------------
root_cause = {
    "user_quoted_confusion_from_report_text": {
        "TP": 6768, "FP": 117, "TN": 649, "FN": 326,
        "implied_shg_support": 7094,
        "implied_nko_support": 766,
    },
    "actual_values_from_saved_A_subgroup_metrics_csv": {
        "TP": 6771, "FP": 114, "TN": 649, "FN": 326,
        "shg_support": 7097,
        "nko_support": 763,
    },
    "subcohort_noise_counts_from_hdbscan_8000_subcohort_csv": {
        "noise_shg": 27, "noise_nko": 113,
        "non_noise_shg": 7097, "non_noise_nko": 763,
    },
    "root_cause": (
        "The saved A_subgroup_metrics.csv has the CORRECT confusion matrix "
        "(TP=6771, FP=114, TN=649, FN=326), which is consistent with the "
        "hdbscan_8000_subcohort.csv noise counts (SHG non-noise = 7097, "
        "NKO non-noise = 763). The values quoted in the user's review "
        "(TP=6768, FP=117) came from the Addendum.A table text in "
        "fi_option_c_clustering_results.md, where the three cells were "
        "HAND-TYPED INCORRECTLY. This is a reporting transcription error, "
        "NOT a data discrepancy. No label, no metric, and no saved CSV is "
        "affected."
    ),
    "fix": "Correct the Addendum.A table in the clustering results report.",
    "no_data_discrepancy": True,
    "three_row_difference_explained": (
        "The user calculated: 7094 (confusion) vs 7097 (subcohort) = 3-row "
        "SHG mismatch. This arises only because the report hand-typed the "
        "confusion-matrix cells as TP=6768/FP=117 instead of the actual "
        "TP=6771/FP=114. The 3-row 'difference' = (6771 - 6768) = 3 for TP, "
        "and (117 - 114) = 3 for FP. Both offsets are typos, not data."
    ),
}
with (OUT / "reconciliation_summary.json").open("w", encoding="utf-8") as f:
    json.dump(_to_py(root_cause), f, indent=2)
print(f"wrote {OUT / 'reconciliation_summary.json'}")

print(f"\nROOT CAUSE: {root_cause['root_cause'][:200]}...")

# SHA re-check
assert _sha256(MASTER) == MASTER_SHA, "canonical master changed!"
print(f"\ncanonical master SHA unchanged: {MASTER_SHA[:16]}... ✓")
print("\nDONE — reconciliation complete.")
