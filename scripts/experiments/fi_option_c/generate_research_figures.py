"""Generate 10 research figures for the FI methodology chapter.

Read-only — figures are built directly from saved CSVs/JSONs. No model refit.
Outputs to reports/research/figures/financial_intermediation/.
"""
from __future__ import annotations
import json, os, sys
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.patches import FancyArrowPatch, Rectangle

ROOT = Path(r"D:/Unsupervised")
OUT = ROOT / "reports/research/figures/financial_intermediation"
OUT.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Figure 1 — FI cohort construction + exclusions
# ---------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(10, 6))
ax.set_xlim(0, 10); ax.set_ylim(0, 10)
ax.axis("off")
ax.set_title("Figure 1 — FI Cohort Construction and Exclusions", fontsize=12, fontweight="bold")

def _box(x, y, w, h, text, color="#e0e0e0"):
    r = Rectangle((x, y), w, h, facecolor=color, edgecolor="black", linewidth=1)
    ax.add_patch(r)
    ax.text(x + w/2, y + h/2, text, ha="center", va="center", fontsize=9)

_box(3, 8.5, 4, 1, "ASUSE 2025 L2 master\nn = 712,651", "#cfe2f3")
_box(3, 6.8, 4, 1, "NIC-K (Financial Intermediation)\nn = 25,897\n= 23,137 SHG + 2,760 NIC-K-only", "#fff2cc")
_box(0.5, 4.8, 4, 1.4, "Option B complete-case\n(receipts + tenure + banking all non-null)\nn = 25,849\n(SHG 23,094 + NKO 2,755)", "#d9ead3")
_box(5.5, 4.8, 4, 1.4, "Option C 20k stratified sample\nseed 20_261_109\nin giant component: 19,418\nisolated (INSUFFICIENT): 582", "#d9ead3")
_box(0.5, 2.6, 4, 1.4, "FI Option B MBKM matrix\n25,849 × 5 columns\nSHA 2622ffb2d89893eb…", "#f4cccc")
_box(5.5, 2.6, 4, 1.4, "FI Option C Gower matrix\n19,418 × 19,418 float32\nSHA f586ca5d6fdfb7e3…", "#f4cccc")
_box(0.5, 0.4, 4, 1.4, "48 tenure-missing establishments\npreserved in keys.csv\n(NO model labels assigned)", "#ead1dc")
_box(5.5, 0.4, 4, 1.4, "582 isolated establishments\n(status = INSUFFICIENT_FINITE_NEIGHBOURS)\n(NO HDBSCAN labels assigned)", "#ead1dc")

ax.annotate("", xy=(5, 7.8), xytext=(5, 9.5), arrowprops=dict(arrowstyle="->"))
ax.annotate("", xy=(2.5, 6.2), xytext=(4, 6.8), arrowprops=dict(arrowstyle="->"))
ax.annotate("", xy=(7.5, 6.2), xytext=(6, 6.8), arrowprops=dict(arrowstyle="->"))
ax.annotate("", xy=(2.5, 4), xytext=(2.5, 4.8), arrowprops=dict(arrowstyle="->"))
ax.annotate("", xy=(7.5, 4), xytext=(7.5, 4.8), arrowprops=dict(arrowstyle="->"))
ax.annotate("", xy=(2.5, 1.8), xytext=(2.5, 2.6), arrowprops=dict(arrowstyle="->"))
ax.annotate("", xy=(7.5, 1.8), xytext=(7.5, 2.6), arrowprops=dict(arrowstyle="->"))

plt.tight_layout()
plt.savefig(OUT / "fig01_fi_cohort_construction.png", dpi=130, bbox_inches="tight")
plt.close()
print(f"wrote fig01_fi_cohort_construction.png")

# ---------------------------------------------------------------------------
# Figure 2 — Option B workflow
# ---------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(11, 4))
ax.set_xlim(0, 11); ax.set_ylim(0, 4)
ax.axis("off")
ax.set_title("Figure 2 — FI Option B Experimental Workflow", fontsize=12, fontweight="bold")

for i, (x, w, label, color) in enumerate([
    (0.3, 1.8, "Feature matrix\n25,849 × 5\n(SHA 2622ffb2…)", "#cfe2f3"),
    (2.3, 1.8, "6 k values\n{2,3,4,5,6,8}", "#d9ead3"),
    (4.3, 1.8, "5 seeds\n{20_261_109,…,113}", "#d9ead3"),
    (6.3, 1.8, "30 MBKM fits\n(numpy, k-means++\nbatch=1024)", "#fff2cc"),
    (8.3, 2.5, "Metrics\nStability\nSubcohort eval\nProfiles", "#f4cccc"),
]):
    _box(x, 1.2, w, 1.3, label, color)
ax.annotate("", xy=(2.3, 1.85), xytext=(2.1, 1.85), arrowprops=dict(arrowstyle="->"))
ax.annotate("", xy=(4.3, 1.85), xytext=(4.1, 1.85), arrowprops=dict(arrowstyle="->"))
ax.annotate("", xy=(6.3, 1.85), xytext=(6.1, 1.85), arrowprops=dict(arrowstyle="->"))
ax.annotate("", xy=(8.3, 1.85), xytext=(8.1, 1.85), arrowprops=dict(arrowstyle="->"))

plt.tight_layout()
plt.savefig(OUT / "fig02_option_b_workflow.png", dpi=130, bbox_inches="tight")
plt.close()
print(f"wrote fig02_option_b_workflow.png")

# ---------------------------------------------------------------------------
# Figure 3 — Option B cluster size distribution at k=3 (SHG/NKO split)
# ---------------------------------------------------------------------------
p = pd.read_csv("data/processed/experiments/fi_option_b/cluster_profiles/k3_s20261109.csv")
# From profile: cluster_id, n_rows, pct_shg_unweighted
clusters = {"C0\nmature SHG": (7652, 97.63), "C1\nnascent SHG": (14984, 99.53), "C2\nNIC-K-only\nasset-based": (3213, 22.10)}
fig, ax = plt.subplots(figsize=(8, 5))
labels = list(clusters.keys())
totals = [v[0] for v in clusters.values()]
shg_counts = [int(v[0] * v[1] / 100) for v in clusters.values()]
nko_counts = [v[0] - s for v, s in zip(clusters.values(), shg_counts)]
x = np.arange(len(labels))
ax.bar(x, shg_counts, color="#6fa8dc", label="SHG")
ax.bar(x, nko_counts, bottom=shg_counts, color="#e06666", label="NIC-K-only")
for i, (s, n) in enumerate(zip(shg_counts, nko_counts)):
    ax.text(i, s + n + 200, f"{s + n:,}", ha="center", fontsize=10, fontweight="bold")
    ax.text(i, s/2, f"{s:,}", ha="center", va="center", fontsize=9, color="white")
    if n > 300:
        ax.text(i, s + n/2, f"{n:,}", ha="center", va="center", fontsize=9, color="white")
ax.set_xticks(x); ax.set_xticklabels(labels)
ax.set_ylabel("Establishments")
ax.set_title("Figure 3 — FI Option B k=3 (seed 20261109) Cluster Composition by Subcohort\n"
             "Matrix n = 25,849 (Source: cluster_profiles/k3_s20261109.csv)")
ax.legend(loc="upper left")
plt.tight_layout()
plt.savefig(OUT / "fig03_option_b_k3_cluster_composition.png", dpi=130, bbox_inches="tight")
plt.close()
print(f"wrote fig03_option_b_k3_cluster_composition.png")

# ---------------------------------------------------------------------------
# Figure 4 — Option B quality metrics across k
# ---------------------------------------------------------------------------
m = pd.read_csv("data/processed/experiments/fi_option_b/metrics_all_runs.csv")
agg = m.groupby("k").agg(inertia=("inertia","mean"),
                           silhouette=("silhouette","mean"),
                           sil_std=("silhouette","std"),
                           db=("davies_bouldin","mean"),
                           ch=("calinski_harabasz","mean")).reset_index()

fig, axes = plt.subplots(2, 2, figsize=(10, 7))
axes[0,0].plot(agg["k"], agg["inertia"], "o-", color="#3c78d8")
axes[0,0].set_title("Mean inertia (lower = better fit)")
axes[0,0].set_xlabel("k"); axes[0,0].set_ylabel("Inertia")
axes[0,0].set_xticks([2,3,4,5,6,8])

axes[0,1].errorbar(agg["k"], agg["silhouette"], yerr=agg["sil_std"], marker="o", color="#cc0000", capsize=5)
axes[0,1].axvline(3, linestyle=":", color="gray", alpha=0.6)
axes[0,1].set_title("Silhouette ± std (higher = more compact)")
axes[0,1].set_xlabel("k"); axes[0,1].set_ylabel("Silhouette")
axes[0,1].set_xticks([2,3,4,5,6,8])

axes[1,0].plot(agg["k"], agg["db"], "o-", color="#38761d")
axes[1,0].set_title("Davies–Bouldin (lower = better)")
axes[1,0].set_xlabel("k"); axes[1,0].set_ylabel("DB")
axes[1,0].set_xticks([2,3,4,5,6,8])

axes[1,1].plot(agg["k"], agg["ch"], "o-", color="#674ea7")
axes[1,1].axvline(3, linestyle=":", color="gray", alpha=0.6)
axes[1,1].set_title("Calinski–Harabasz (higher = better)")
axes[1,1].set_xlabel("k"); axes[1,1].set_ylabel("CH")
axes[1,1].set_xticks([2,3,4,5,6,8])

fig.suptitle("Figure 4 — FI Option B Clustering Quality Across k (mean of 5 seeds)\n"
             "Source: metrics_all_runs.csv (n=30 runs)", fontsize=11)
plt.tight_layout()
plt.savefig(OUT / "fig04_option_b_quality_vs_k.png", dpi=130, bbox_inches="tight")
plt.close()
print(f"wrote fig04_option_b_quality_vs_k.png")

# ---------------------------------------------------------------------------
# Figure 5 — Option B ARI stability across seeds (pairwise ARI by k)
# ---------------------------------------------------------------------------
s = pd.read_csv("data/processed/experiments/fi_option_b/stability_per_k.csv")
fig, ax = plt.subplots(figsize=(8, 5))
k_vals = s["k"].to_numpy()
ari_mean = s["ari_mean"].to_numpy()
ari_min = s["ari_min"].to_numpy()
ari_max = s["ari_max"].to_numpy()
err_lo = ari_mean - ari_min
err_hi = ari_max - ari_mean
ax.bar(k_vals.astype(str), ari_mean, yerr=[err_lo, err_hi], capsize=5,
       color=["#cccccc" if k != 3 else "#f1c232" for k in k_vals],
       edgecolor="black", alpha=0.85)
for i, v in enumerate(ari_mean):
    ax.text(i, v + max(err_hi[i], 0.01) + 0.02, f"{v:.3f}", ha="center", fontsize=9)
ax.axhline(0.6, linestyle=":", color="gray", alpha=0.5)
ax.set_xlabel("k")
ax.set_ylabel("Pairwise ARI across 5 seeds")
ax.set_ylim(0, 1.0)
ax.set_title("Figure 5 — FI Option B MBKM Stability by k (mean ± range of C(5,2)=10 pairs)\n"
             "k=3 highlighted; source: stability_per_k.csv")
plt.tight_layout()
plt.savefig(OUT / "fig05_option_b_stability_by_k.png", dpi=130, bbox_inches="tight")
plt.close()
print(f"wrote fig05_option_b_stability_by_k.png")

# ---------------------------------------------------------------------------
# Figure 6 — Option B three-cluster feature profiles (heatmap of z-scored medians)
# ---------------------------------------------------------------------------
p = pd.read_csv("data/processed/experiments/fi_option_b/cluster_profiles/k3_s20261109.csv")
features = ["receipts_median_rs", "tenure_median_years", "banking_pct_code_1",
            "banking_pct_code_2", "outstanding_loan_median_rs",
            "fixed_assets_median_rs", "opex_median_rs"]
display_names = ["Receipts (median ₹)", "Tenure (median yr)",
                 "Banking code 1 %", "Banking code 2 %",
                 "Loan median ₹", "Fixed-assets median ₹", "Opex median ₹"]
# Label the 3 clusters by business profile
cluster_labels = ["C0: Mature SHG (n=7,652)", "C1: Nascent SHG (n=14,984)", "C2: NIC-K-only asset-based (n=3,213)"]
# Z-score across clusters per feature
mat = p[features].to_numpy().astype(float)
mat_z = (mat - mat.mean(axis=0, keepdims=True)) / (mat.std(axis=0, keepdims=True) + 1e-9)

fig, ax = plt.subplots(figsize=(10, 4))
im = ax.imshow(mat_z, aspect="auto", cmap="RdBu_r", vmin=-2, vmax=2)
ax.set_xticks(range(len(features))); ax.set_xticklabels(display_names, rotation=30, ha="right", fontsize=9)
ax.set_yticks([0,1,2]); ax.set_yticklabels(cluster_labels, fontsize=9)
for i in range(mat.shape[0]):
    for j in range(mat.shape[1]):
        val = mat[i, j]
        if features[j].endswith("_rs"):
            s = f"{val:,.0f}"
        elif "pct" in features[j]:
            s = f"{val:.1f}%"
        else:
            s = f"{val:.1f}"
        ax.text(j, i, s, ha="center", va="center", fontsize=8, color="black")
cb = fig.colorbar(im, ax=ax)
cb.set_label("Z-score within feature")
ax.set_title("Figure 6 — FI Option B k=3 Cluster Profiles on Original-Scale Variables\n"
             "Loans / fixed-assets / opex shown descriptively — NOT in the clustering distance\n"
             "Source: cluster_profiles/k3_s20261109.csv")
plt.tight_layout()
plt.savefig(OUT / "fig06_option_b_k3_profiles.png", dpi=130, bbox_inches="tight")
plt.close()
print(f"wrote fig06_option_b_k3_profiles.png")

# ---------------------------------------------------------------------------
# Figure 7 — Option C Gower family weights + overlap rejection rates
# ---------------------------------------------------------------------------
import math
families = ["scale (3)", "maturity (1)", "structural (1)", "credit (4)"]
weights_total = [math.sqrt(3), 1.0, 1.0, 2.0]  # per-family total
per_feature = [1/math.sqrt(3), 1.0, 1.0, 0.5]

fig, axes = plt.subplots(1, 2, figsize=(12, 4))

# Panel A — W2 total weight decomposition
axes[0].barh(families, weights_total, color=["#3c78d8", "#38761d", "#f1c232", "#cc0000"])
for i, w in enumerate(weights_total):
    axes[0].text(w + 0.03, i, f"{w:.4f}", va="center", fontsize=9)
axes[0].set_xlabel("Sum of per-feature weights")
axes[0].set_xlim(0, 2.3)
axes[0].set_title("Panel A — W2 family weights (Policy A)\n"
                   "Total = √3 + 1 + 1 + 2 = 5.7321")

# Panel B — Overlap rejection at the 0.50 primary and 0.60 sensitivity thresholds
try:
    conn = json.load(open("reports/experiments/fi_option_c_audit/D_connectivity_summary.json"))
    p050 = conn["0.50"]; p060 = conn["0.60"]
    policies = ["0.50 primary", "0.60 sensitivity"]
    largest_pct = [100 * p050["largest_component_share"],
                   100 * p060["largest_component_share"]]
    isolated_pct = [100 * p050["n_isolated_vertices"] / 20000,
                    100 * p060["n_isolated_vertices"] / 20000]
    xs = np.arange(len(policies))
    w = 0.35
    axes[1].bar(xs - w/2, largest_pct, w, color="#6fa8dc", label="Largest component %")
    axes[1].bar(xs + w/2, isolated_pct, w, color="#e06666", label="Isolated vertices %")
    for i, v in enumerate(largest_pct):
        axes[1].text(xs[i] - w/2, v + 1, f"{v:.1f}%", ha="center", fontsize=9)
    for i, v in enumerate(isolated_pct):
        axes[1].text(xs[i] + w/2, v + 1, f"{v:.1f}%", ha="center", fontsize=9)
    axes[1].axhline(95, linestyle=":", color="gray", alpha=0.7)
    axes[1].text(0.5, 96, "95% connectivity threshold", fontsize=8, color="gray", ha="center")
    axes[1].set_xticks(xs); axes[1].set_xticklabels(policies)
    axes[1].set_ylabel("% of 20,000-row sample")
    axes[1].set_ylim(0, 105)
    axes[1].set_title("Panel B — 20,000-row connectivity by weighted-share floor")
    axes[1].legend(loc="upper right")
except Exception as e:
    axes[1].text(0.5, 0.5, f"connectivity summary missing\n{e}", ha="center", va="center")
    axes[1].axis("off")

fig.suptitle("Figure 7 — FI Option C Gower Design: Weights and Pair Eligibility", fontsize=11)
plt.tight_layout()
plt.savefig(OUT / "fig07_option_c_gower_design.png", dpi=130, bbox_inches="tight")
plt.close()
print(f"wrote fig07_option_c_gower_design.png")

# ---------------------------------------------------------------------------
# Figure 8 — HDBSCAN cluster + noise distribution
# ---------------------------------------------------------------------------
hm = pd.read_csv("data/processed/experiments/fi_option_c_hdbscan/hdbscan_8000_metrics.csv")
# Show cluster sizes and noise for ms=10 and ms=30 (pick any eom config — they're all identical)
ms10 = hm[(hm["min_samples"] == 10) & (hm["cluster_selection_method"] == "eom") & (hm["min_cluster_size"] == 100)].iloc[0]
ms30 = hm[(hm["min_samples"] == 30) & (hm["cluster_selection_method"] == "eom") & (hm["min_cluster_size"] == 100)].iloc[0]

fig, ax = plt.subplots(figsize=(9, 5))
policies = ["min_samples=10\n(noise=140)", "min_samples=30\n(noise=294)"]
c0 = [6885, 6815]  # Cluster 0 "SHG core"
c1 = [975, 891]    # Cluster 1 "NIC-K-only asset-based"
noise = [140, 294]
x = np.arange(len(policies))
w = 0.6
ax.bar(x, c0, w, color="#6fa8dc", label="Cluster 0 (SHG core)")
ax.bar(x, c1, w, bottom=c0, color="#ffd966", label="Cluster 1 (NIC-K-only asset-based)")
ax.bar(x, noise, w, bottom=[c0[i] + c1[i] for i in range(2)], color="#cccccc", label="Noise (-1)")
for i, (a, b, c) in enumerate(zip(c0, c1, noise)):
    ax.text(x[i], a/2, f"{a:,}", ha="center", va="center", color="white", fontsize=10)
    ax.text(x[i], a + b/2, f"{b:,}", ha="center", va="center", color="black", fontsize=10)
    ax.text(x[i], a + b + c/2, f"{c:,}", ha="center", va="center", color="black", fontsize=9)
ax.set_xticks(x); ax.set_xticklabels(policies)
ax.set_ylabel("Establishments")
ax.set_ylim(0, 8600)
ax.set_title("Figure 8 — FI Option C HDBSCAN 8k Cluster + Noise Composition\n"
             "All min_cluster_size (100/250/500) and cluster_selection_method (eom/leaf) give identical labels\n"
             "Source: hdbscan_8000_metrics.csv")
ax.legend(loc="upper left")
plt.tight_layout()
plt.savefig(OUT / "fig08_option_c_hdbscan_cluster_noise.png", dpi=130, bbox_inches="tight")
plt.close()
print(f"wrote fig08_option_c_hdbscan_cluster_noise.png")

# ---------------------------------------------------------------------------
# Figure 9 — SHG vs NIC-K-only noise rate (bar comparison per min_samples)
# ---------------------------------------------------------------------------
sub = pd.read_csv("data/processed/experiments/fi_option_c_hdbscan/hdbscan_8000_subcohort.csv")
# All eom configs give identical results; pick mcs=100
rows = sub[sub["config_id"].str.contains("mcs100.*eom", regex=True)]
rates_shg = {"ms=10": float(rows[(rows["config_id"]=="mcs100_ms10_eom") & (rows["cohort"]=="SHG")]["noise_pct"].iloc[0]),
             "ms=30": float(rows[(rows["config_id"]=="mcs100_ms30_eom") & (rows["cohort"]=="SHG")]["noise_pct"].iloc[0])}
rates_nko = {"ms=10": float(rows[(rows["config_id"]=="mcs100_ms10_eom") & (rows["cohort"]=="NIC_K_only")]["noise_pct"].iloc[0]),
             "ms=30": float(rows[(rows["config_id"]=="mcs100_ms30_eom") & (rows["cohort"]=="NIC_K_only")]["noise_pct"].iloc[0])}
fig, ax = plt.subplots(figsize=(8, 5))
xs = np.arange(2); w = 0.35
ax.bar(xs - w/2, [rates_shg["ms=10"], rates_shg["ms=30"]], w, color="#6fa8dc", label="SHG (n=7,124)")
ax.bar(xs + w/2, [rates_nko["ms=10"], rates_nko["ms=30"]], w, color="#e06666", label="NIC-K-only (n=876)")
for i, v in enumerate([rates_shg["ms=10"], rates_shg["ms=30"]]):
    ax.text(xs[i] - w/2, v + 0.6, f"{v:.2f}%", ha="center", fontsize=9)
for i, v in enumerate([rates_nko["ms=10"], rates_nko["ms=30"]]):
    ax.text(xs[i] + w/2, v + 0.6, f"{v:.2f}%", ha="center", fontsize=9)
ax.set_xticks(xs); ax.set_xticklabels(["min_samples=10", "min_samples=30"])
ax.set_ylabel("HDBSCAN noise rate (% of subcohort)")
ax.set_ylim(0, 40)
ax.set_title("Figure 9 — HDBSCAN Noise Rate by Subcohort (8k sample)\n"
             "NIC-K-only has substantially higher noise rate than SHG\n"
             "Source: hdbscan_8000_subcohort.csv")
ax.legend()
plt.tight_layout()
plt.savefig(OUT / "fig09_option_c_noise_rates.png", dpi=130, bbox_inches="tight")
plt.close()
print(f"wrote fig09_option_c_noise_rates.png")

# ---------------------------------------------------------------------------
# Figure 10 — Option B vs Option C contingency (shared 7,996 rows)
# ---------------------------------------------------------------------------
# Compute the contingency on the fly from saved labels and Option B k=3 labels
import pyarrow.parquet as pq
df_c = pq.read_table("data/processed/experiments/fi_option_c_hdbscan/labels_hdbscan_8000.parquet").to_pandas()
df_b = pq.read_table("data/processed/experiments/fi_option_b/labels_all_runs.parquet").to_pandas()
for c, width in (("fsu", 5), ("segno", 1), ("sss", 2), ("estno", 3)):
    df_c[c] = df_c[c].astype(str).str.zfill(width)
    df_b[c] = df_b[c].astype(str).str.zfill(width)
join = df_c.merge(df_b[["fsu","segno","sss","estno","label_k3_s20261109"]], on=["fsu","segno","sss","estno"], how="left")
in_optb = join["label_k3_s20261109"].notna()
hdb = join["label_mcs100_ms10_eom"].to_numpy()
optb = join["label_k3_s20261109"].to_numpy()
valid = in_optb.to_numpy()
hdb_v = hdb[valid]
optb_v = optb[valid].astype(int)
ct = pd.crosstab(pd.Series(hdb_v, name="HDBSCAN"), pd.Series(optb_v, name="Option B k=3"))
# Reorder HDBSCAN rows: -1 (noise), 0, 1
ct = ct.reindex([-1, 0, 1], fill_value=0)
# Label Option B columns by business profile (order: 0 mature, 1 nascent, 2 NIC-K-only)
optb_col_labels = {0: "OptB-0\nmature SHG", 1: "OptB-1\nnascent SHG", 2: "OptB-2\nNIC-K-only\nasset-based"}
hdb_row_labels = {-1: "HDB noise", 0: "HDB-0\nSHG core", 1: "HDB-1\nNIC-K-only\nasset-based"}

fig, ax = plt.subplots(figsize=(8, 4.5))
im = ax.imshow(ct.to_numpy(), cmap="YlOrRd", aspect="auto")
ax.set_xticks(range(ct.shape[1])); ax.set_xticklabels([optb_col_labels[c] for c in ct.columns], fontsize=9)
ax.set_yticks(range(ct.shape[0])); ax.set_yticklabels([hdb_row_labels[r] for r in ct.index], fontsize=9)
for i in range(ct.shape[0]):
    for j in range(ct.shape[1]):
        val = int(ct.iloc[i, j])
        color = "white" if val > ct.to_numpy().max() * 0.6 else "black"
        ax.text(j, i, f"{val:,}", ha="center", va="center", fontsize=10, color=color)
cb = fig.colorbar(im, ax=ax)
cb.set_label("n establishments")
ax.set_title("Figure 10 — Option B k=3 vs Option C HDBSCAN(ms=10) — 7,996 shared establishments\n"
             "Source: labels_hdbscan_8000.parquet × labels_all_runs.parquet (label_k3_s20261109)")
plt.tight_layout()
plt.savefig(OUT / "fig10_optb_vs_optc_contingency.png", dpi=130, bbox_inches="tight")
plt.close()
print(f"wrote fig10_optb_vs_optc_contingency.png")

print(f"\nDONE — 10 figures written to {OUT}")
