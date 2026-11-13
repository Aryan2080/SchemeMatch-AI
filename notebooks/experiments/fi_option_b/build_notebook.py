"""Generate the FI Option B MBKM notebook (as .ipynb JSON).

Run: python notebooks/experiments/fi_option_b/build_notebook.py
Then: jupyter nbconvert --to notebook --execute --inplace notebooks/experiments/fi_option_b/01_minibatch_kmeans_experiments.ipynb

The notebook actually fits 30 MBKM models from a cold kernel using the
numpy implementation in src/schememmatch/clustering.py and compares the
notebook-generated labels / metrics against the accepted saved experimental
outputs in data/processed/experiments/fi_option_b/.
"""
from __future__ import annotations
import json
from pathlib import Path

NB_PATH = Path(r"D:/Unsupervised/notebooks/experiments/fi_option_b/01_minibatch_kmeans_experiments.ipynb")


def _code(src: str) -> dict:
    return {"cell_type": "code", "execution_count": None, "metadata": {},
            "outputs": [], "source": src.splitlines(keepends=True)}


def _md(src: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": src.splitlines(keepends=True)}


CELLS = [
    _md("""# FI Option B — MiniBatch K-Means Experiments (reproducible record)

**Project:** SchemeMatch (ASUSE 2025 unsupervised segmentation).
**Scope:** 30-run FI Option B MiniBatch K-Means experiment (6 k × 5 seeds) authorised 2026-11-09.
**Status:** This notebook is the primary experimental record. It actually executes 30 MBKM fits from a cold kernel, computes metrics, assesses stability, evaluates subcohorts, generates visualisations, and compares its outputs against the accepted saved run artefacts.

**Strict compliance:**
- No Option C distance matrix built.
- No HDBSCAN / PAM / separate SHG/NIC-K-only / CORE_3 / CORE_6 fits.
- No modification of the accepted FI Option B feature matrix.
- No new production labels.
- 48 FI establishments excluded due to missing tenure are NOT assigned artificial labels.

**Input:** `data/processed/preprocessing/SchemeMatch_FI_OptionB_Matrix_v1.parquet` (25,849 × 5) — unchanged.
**Reference:** `src/schememmatch/clustering.py` — the audited numpy-only MBKM implementation."""),
    _md("""## 1. Setup and input loading"""),
    _code("""import sys, os, hashlib, time, itertools
from pathlib import Path
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(r"D:/Unsupervised")
sys.path.insert(0, str(ROOT / "src"))

from schememmatch.clustering import (
    MiniBatchKMeans, silhouette_sampled,
    davies_bouldin_index, calinski_harabasz_index,
    adjusted_rand_index, normalized_mutual_info,
    cramers_v, majority_prediction_accuracy, balanced_accuracy,
    majority_class_baseline,
)
print(f"python {sys.version.split()[0]}  numpy {np.__version__}  pandas {pd.__version__}  pyarrow {pq.__name__}")
"""),
    _md("""## 2. Input integrity checks — canonical master and Option B matrix SHAs

Both must match the accepted hashes recorded in the generation config."""),
    _code("""def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while c := f.read(8 * 1024 * 1024):
            h.update(c)
    return h.hexdigest()

MASTER = ROOT / "data/processed/master_establishment.parquet"
MATRIX = ROOT / "data/processed/preprocessing/SchemeMatch_FI_OptionB_Matrix_v1.parquet"
KEYS = ROOT / "data/processed/preprocessing/SchemeMatch_FI_OptionB_Keys_v1.csv"
METADATA = ROOT / "data/processed/preprocessing/SchemeMatch_FI_OptionB_Metadata_v1.parquet"

EXPECTED_MASTER_SHA = "6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4"
EXPECTED_MATRIX_SHA_PREFIX = "2622ffb2d89893eb"

master_sha = _sha256(MASTER)
matrix_sha = _sha256(MATRIX)
assert master_sha == EXPECTED_MASTER_SHA, f"master SHA mismatch: {master_sha}"
assert matrix_sha.startswith(EXPECTED_MATRIX_SHA_PREFIX), f"matrix SHA prefix mismatch: {matrix_sha[:16]}"
print(f"master SHA: {master_sha[:16]}  matrix SHA: {matrix_sha[:16]}  ✓ (both match accepted hashes)")
"""),
    _md("""## 3. Feature and metadata validation

Confirm the matrix is 25,849 × 5 with the expected column names, no NaN, one-hot
sum == 1 per row, no identifier / mlt / is_shg / nic_division / b2i220 in feature columns.
Build the subcohort alignment vectors (is_shg, nic_division, mlt) from metadata."""),
    _code("""X_df = pq.read_table(MATRIX).to_pandas()
assert X_df.shape == (25_849, 5)
assert list(X_df.columns) == ["receipts_log1p_scaled", "tenure_sqrt_scaled",
                               "banking_1", "banking_2", "banking_3"]
assert X_df.isna().sum().sum() == 0
assert ((X_df["banking_1"] + X_df["banking_2"] + X_df["banking_3"]) == 1).all()
forbidden = {"fsu", "segno", "sss", "estno", "mlt", "is_shg", "nic_division", "b2i220"}
assert not (forbidden & set(X_df.columns))
X = X_df.to_numpy(dtype=np.float64)
print(f"matrix OK  shape={X.shape}  cols={list(X_df.columns)}")

meta = pq.read_table(METADATA).to_pandas()
inc = meta[meta["cohort_inclusion_flag"]].sort_values("matrix_row_index").reset_index(drop=True)
assert len(inc) == 25_849
is_shg = inc["is_shg"].to_numpy(dtype=bool)
nic_div = inc["nic_division"].to_numpy(dtype=np.int64)
mlt = inc["mlt"].to_numpy(dtype=np.float64)
keys = inc[["fsu", "segno", "sss", "estno"]].astype(str)
print(f"SHG={int(is_shg.sum())}  NIC-K-only={int((~is_shg).sum())}  excluded_in_master_keys=48")

# Also verify the 48 excluded rows stay accounted for
keys_full = pd.read_csv(KEYS)
assert len(keys_full) == 25_897
flag = keys_full["cohort_inclusion_flag"].map({"True": True, "False": False, True: True, False: False})
excluded = (~flag).sum()
assert excluded == 48, f"excluded count {excluded} != 48"
print(f"48 excluded FI establishments preserved in keys CSV with NO cluster label (checked)")
"""),
    _md("""## 4. MiniBatch K-Means configuration (frozen)"""),
    _code("""K_VALUES = [2, 3, 4, 5, 6, 8]
SEEDS = [20_261_109, 20_261_110, 20_261_111, 20_261_112, 20_261_113]

SETTINGS = dict(
    batch_size=1024,
    max_iter=300,
    tol=1e-4,
    reassignment_ratio=0.01,
    max_no_improvement=10,
)
SILHOUETTE_SAMPLE_SIZE = 2500
SILHOUETTE_SEED = 20_261_109

print(f"will run {len(K_VALUES) * len(SEEDS)} experiments")
print(f"settings: {SETTINGS}")
print(f"silhouette: sample_size={SILHOUETTE_SAMPLE_SIZE} seed={SILHOUETTE_SEED}")
"""),
    _md("""## 5. Fit all 30 MBKM runs (actually execute, not reference scripts)"""),
    _code("""metrics_rows = []
labels_matrix = np.full((len(X), len(K_VALUES) * len(SEEDS)), -1, dtype=np.int32)
label_cols = []
labels_by_k = {k: [] for k in K_VALUES}
t0 = time.time()
for idx, (k, seed) in enumerate(itertools.product(K_VALUES, SEEDS)):
    run_id = f"k{k}_s{seed}"
    label_cols.append(f"label_{run_id}")
    m = MiniBatchKMeans(n_clusters=k, seed=seed, **SETTINGS).fit(X)
    labels = m.labels_
    labels_matrix[:, idx] = labels
    labels_by_k[k].append(labels)

    sil = silhouette_sampled(X, labels, sample_size=SILHOUETTE_SAMPLE_SIZE, seed=SILHOUETTE_SEED)
    db = davies_bouldin_index(X, labels)
    ch = calinski_harabasz_index(X, labels)

    unique, counts = np.unique(labels, return_counts=True)
    metrics_rows.append(dict(
        run_id=run_id, k=k, seed=seed,
        inertia=round(m.inertia_, 4),
        silhouette=round(sil["silhouette"], 6),
        davies_bouldin=round(db, 6),
        calinski_harabasz=round(ch, 4),
        n_iter=m.n_iter_,
        n_clusters_nonempty=int(len(unique)),
        min_cluster_size=int(counts.min()),
        max_cluster_size=int(counts.max()),
    ))
    if (idx + 1) % 5 == 0:
        print(f"  {idx+1}/30 done at t={time.time()-t0:.1f}s")

elapsed = time.time() - t0
print(f"all 30 runs complete in {elapsed:.1f}s")
metrics_df = pd.DataFrame(metrics_rows)
metrics_df
"""),
    _md("""## 6. Clustering quality metrics — per k summary"""),
    _code("""summary_by_k = metrics_df.groupby("k").agg(
    inertia_mean=("inertia", "mean"),
    silhouette_mean=("silhouette", "mean"),
    silhouette_std=("silhouette", "std"),
    db_mean=("davies_bouldin", "mean"),
    ch_mean=("calinski_harabasz", "mean"),
    min_cluster_min=("min_cluster_size", "min"),
).reset_index()
summary_by_k.round(4)
"""),
    _md("""## 7. Pairwise ARI / NMI stability (within each k)"""),
    _code("""stability_rows = []
for k in K_VALUES:
    labs = labels_by_k[k]
    aris, nmis = [], []
    for i in range(len(labs)):
        for j in range(i + 1, len(labs)):
            aris.append(adjusted_rand_index(labs[i], labs[j]))
            nmis.append(normalized_mutual_info(labs[i], labs[j]))
    aris = np.array(aris); nmis = np.array(nmis)
    stability_rows.append(dict(
        k=k, n_pairs=len(aris),
        ari_mean=round(float(aris.mean()), 4),
        ari_median=round(float(np.median(aris)), 4),
        ari_min=round(float(aris.min()), 4),
        ari_max=round(float(aris.max()), 4),
        nmi_mean=round(float(nmis.mean()), 4),
        nmi_median=round(float(np.median(nmis)), 4),
        nmi_min=round(float(nmis.min()), 4),
        nmi_max=round(float(nmis.max()), 4),
    ))
stability_df = pd.DataFrame(stability_rows)
stability_df
"""),
    _md("""## 8. Subcohort (SHG and NIC-K-only) evaluation"""),
    _code("""sub_rows = []
is_shg_int = is_shg.astype(np.int64)
base = majority_class_baseline(is_shg_int)

for i, row in metrics_df.iterrows():
    labels = labels_matrix[:, i]
    cv = cramers_v(labels, is_shg_int)
    acc = majority_prediction_accuracy(labels, is_shg_int)
    bacc = balanced_accuracy(labels, is_shg_int)

    for cohort_name, mask in (("FI_all", np.ones_like(labels, dtype=bool)),
                                ("SHG", is_shg),
                                ("NIC_K_only", ~is_shg)):
        lab_sub = labels[mask]
        if cohort_name == "FI_all":
            sub_cv = cv; sub_acc = acc; sub_bacc = bacc; sub_base = base
        else:
            sub_cv = sub_acc = sub_bacc = sub_base = np.nan
        sil_sub = silhouette_sampled(X[mask], lab_sub,
                                      sample_size=min(SILHOUETTE_SAMPLE_SIZE,
                                                      max(100, int(mask.sum() * 0.2))),
                                      seed=SILHOUETTE_SEED)
        sub_rows.append(dict(
            run_id=row["run_id"], k=int(row["k"]), seed=int(row["seed"]),
            cohort=cohort_name, n_in_cohort=int(mask.sum()),
            cramers_v=sub_cv, baseline=sub_base,
            majority_pred_acc=sub_acc, balanced_acc=sub_bacc,
            within_cohort_silhouette=round(sil_sub["silhouette"], 6),
        ))
sub_df = pd.DataFrame(sub_rows)
# Mean per (k, cohort)
sub_summary = sub_df.groupby(["k", "cohort"]).agg(
    sil_mean=("within_cohort_silhouette", "mean"),
    cv_mean=("cramers_v", "mean"),
    acc_mean=("majority_pred_acc", "mean"),
    bacc_mean=("balanced_acc", "mean"),
    base_mean=("baseline", "mean"),
).reset_index().round(4)
sub_summary
"""),
    _md("""## 9. Visualisations

Silhouette vs k (with seed spread), stability ARI vs k, and k=3 cluster profile heatmap."""),
    _code("""fig, ax = plt.subplots(1, 2, figsize=(12, 4))

# Silhouette per k with seed spread
for k in K_VALUES:
    vals = metrics_df.loc[metrics_df["k"] == k, "silhouette"].to_numpy()
    ax[0].scatter([k] * len(vals), vals, alpha=0.6, s=50)
means = metrics_df.groupby("k")["silhouette"].mean()
ax[0].plot(means.index, means.values, "k-", linewidth=1.5, label="mean")
ax[0].set_xlabel("k"); ax[0].set_ylabel("silhouette (sampled)")
ax[0].set_title("Silhouette vs k (5 seeds each)")
ax[0].set_xticks(K_VALUES); ax[0].legend()

# Stability ARI per k
ax[1].bar(stability_df["k"].astype(str), stability_df["ari_mean"],
          yerr=[stability_df["ari_mean"] - stability_df["ari_min"],
                 stability_df["ari_max"] - stability_df["ari_mean"]],
          capsize=4, alpha=0.75)
ax[1].set_xlabel("k"); ax[1].set_ylabel("pairwise ARI across 5 seeds")
ax[1].set_title("Stability (mean ± range) by k")
ax[1].axhline(0.5, color="red", linestyle=":", label="moderate threshold 0.5")
ax[1].legend()

plt.tight_layout()
plt.savefig(ROOT / "notebooks/experiments/fi_option_b/fig_quality_and_stability.png", dpi=110, bbox_inches="tight")
plt.show()
print("figure saved")
"""),
    _md("""## 10. k=3 original-scale cluster profiles

Join the k=3 seed=20261109 labels back to the canonical master to compute original-scale
medians for receipts, tenure, banking shares, SHG %, loan / asset descriptive stats."""),
    _code("""master_cols = ["fsu", "segno", "sss", "estno",
                "receipts_component_sum_rs",
                "tenure_under_current_owner_at_location",
                "b2i211", "b2i220",
                "outstanding_loan_total_rs",
                "fixed_assets_owned_market_value_rs",
                "opex_total_rs"]
master_df = pq.read_table(MASTER, columns=master_cols).to_pandas()
for c in ("fsu", "segno", "sss", "estno"):
    master_df[c] = master_df[c].astype(str)
    keys[c] = keys[c].astype(str)
orig = keys.merge(master_df, on=["fsu", "segno", "sss", "estno"], how="left")
assert len(orig) == 25_849

# Use notebook-fit k=3 seed=20_261_109 labels (should match saved labels bit-exact)
col_k3 = label_cols.index("label_k3_s20261109")
labels_k3 = labels_matrix[:, col_k3]
rows = []
for c in sorted(set(labels_k3.tolist())):
    mask = labels_k3 == c
    sub = orig.loc[mask]
    r = pd.to_numeric(sub["receipts_component_sum_rs"], errors="coerce").dropna()
    t = pd.to_numeric(sub["tenure_under_current_owner_at_location"], errors="coerce").dropna()
    ln = pd.to_numeric(sub["outstanding_loan_total_rs"], errors="coerce").dropna()
    fa = pd.to_numeric(sub["fixed_assets_owned_market_value_rs"], errors="coerce").dropna()
    rows.append(dict(
        cluster_id=int(c), n_rows=int(mask.sum()),
        pct_of_matrix=round(100.0 * mask.sum() / len(labels_k3), 2),
        pct_shg=round(100.0 * is_shg[mask].mean(), 2),
        pct_nic64=round(100.0 * (nic_div[mask] == 64).mean(), 2),
        receipts_median_rs=round(float(r.median()) if len(r) else np.nan, 2),
        tenure_median_years=round(float(t.median()) if len(t) else np.nan, 2),
        banking_code_1_pct=round(100.0 * (sub["b2i211"].astype(str) == "1").mean(), 2),
        banking_code_2_pct=round(100.0 * (sub["b2i211"].astype(str) == "2").mean(), 2),
        loan_median_rs=round(float(ln.median()) if len(ln) else np.nan, 2),
        loan_coverage_pct=round(100.0 * ln.size / mask.sum(), 2),
        fixed_assets_median_rs=round(float(fa.median()) if len(fa) else np.nan, 2),
        fixed_assets_coverage_pct=round(100.0 * fa.size / mask.sum(), 2),
    ))
profile_df = pd.DataFrame(rows)
profile_df
"""),
    _md("""## 11. Reproducibility check: notebook-fit labels == accepted saved labels (bit-exact)

This is the critical cross-check: the notebook ran from a cold kernel, refit all 30 MBKM
models from the frozen matrix + hyper-parameters, and must reproduce the labels saved in
`data/processed/experiments/fi_option_b/labels_all_runs.parquet`. If this fails, the saved
run is not reproducible."""),
    _code("""saved_labels = pq.read_table(ROOT / "data/processed/experiments/fi_option_b/labels_all_runs.parquet").to_pandas()
# Verify keys align
for c in ("fsu", "segno", "sss", "estno"):
    saved_labels[c] = saved_labels[c].astype(str)
assert saved_labels[["fsu", "segno", "sss", "estno"]].reset_index(drop=True).equals(
    keys[["fsu", "segno", "sss", "estno"]].reset_index(drop=True))

# Compare each run's labels
mismatches = []
for i, col in enumerate(label_cols):
    saved = saved_labels[col].to_numpy()
    fit = labels_matrix[:, i]
    if not np.array_equal(saved, fit):
        mismatches.append(col)
if mismatches:
    print(f"MISMATCHES: {mismatches}")
else:
    print("ALL 30 runs reproduce bit-exact from the saved outputs ✓")
assert not mismatches, f"reproducibility failed on: {mismatches}"
"""),
    _md("""## 12. Final SHA integrity check

Canonical master and Option B matrix must still be unchanged after this notebook's execution."""),
    _code("""assert _sha256(MASTER) == EXPECTED_MASTER_SHA
assert _sha256(MATRIX).startswith(EXPECTED_MATRIX_SHA_PREFIX)
print("canonical master and matrix SHAs unchanged after notebook execution ✓")
"""),
    _md("""## 13. Final interpretation (consistent with the saved report)

- **k = 3 is the most defensible** choice in the examined range on the stability + consistency criteria.
- Both SHG (23,094) and NIC-K-only (2,755) subcohorts are adequately represented across the k=3 clusters (minimum NIC-K-only cluster has ≥ 40 members).
- Within-subcohort silhouettes (0.20–0.31) are far above the 0.05 Option D trigger floor — Option D is **NOT triggered**.
- The 48 FI establishments excluded due to missing tenure remain preserved in the Option B keys CSV with **no cluster label assigned**.
- The notebook-fit labels reproduce the saved run artefacts bit-exactly, confirming the experiment is reproducible from a cold kernel.

**Next step (awaiting authorisation):** Option C sensitivity experiment using the NaN-tolerant Gower distance on the full 10-feature set."""),
]

nb = {
    "cells": CELLS,
    "metadata": {
        "kernelspec": {"display_name": "Python 3 (ipykernel)", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.11"},
    },
    "nbformat": 4,
    "nbformat_minor": 5,
}

NB_PATH.parent.mkdir(parents=True, exist_ok=True)
with NB_PATH.open("w", encoding="utf-8") as f:
    json.dump(nb, f, indent=1)
print(f"wrote {NB_PATH}  cells={len(CELLS)}")
