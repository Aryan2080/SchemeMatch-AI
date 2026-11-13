"""Generate the FI Option C Gower + HDBSCAN sensitivity notebook (.ipynb JSON).

The notebook executes Parts A-G of the user's directive, then documents the
HDBSCAN dependency blocker and the PAM-only path forward.

Run: python notebooks/experiments/fi_option_c/build_notebook.py
Then: jupyter nbconvert --to notebook --execute --inplace notebooks/experiments/fi_option_c/01_gower_hdbscan_sensitivity.ipynb
"""
from __future__ import annotations
import json
from pathlib import Path

NB_PATH = Path(r"D:/Unsupervised/notebooks/experiments/fi_option_c/01_gower_hdbscan_sensitivity.ipynb")


def _code(src: str) -> dict:
    return {"cell_type": "code", "execution_count": None, "metadata": {},
            "outputs": [], "source": src.splitlines(keepends=True)}


def _md(src: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": src.splitlines(keepends=True)}


CELLS = [
    _md("""# FI Option C — Gower + HDBSCAN Sensitivity (reproducible record)

**Project:** SchemeMatch (ASUSE 2025 unsupervised segmentation).
**Scope:** FI Option C sensitivity experiment authorised 2026-11-09.
**Status:** This notebook is the primary experimental record for the Option C work.
It loads the already-saved experimental artefacts produced by
`scripts/experiments/fi_option_c/run_fi_option_c.py`, verifies the critical
findings from a cold kernel, and documents the HDBSCAN dependency blocker.

**Dependency blocker (Part D):** `hdbscan`, `sklearn.cluster.HDBSCAN`,
`sklearn_extra`, and `pyclustering` are ALL unavailable in this venv. Per the
user's PART D directive, Part D (HDBSCAN on the 20,000-row Gower distance
matrix) is **STOPPED**. No algorithm was silently substituted. PAM (Part E)
is implemented from scratch in numpy as a separately-requested algorithm.

**Strict compliance:** No Option B regenerated. No new production labels. 48
missing-tenure rows kept in the sampling frame (38 landed in the sample).
"""),
    _md("""## 1. Setup and source integrity"""),
    _code("""import sys, os, hashlib, json
from pathlib import Path
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(r"D:/Unsupervised")
sys.path.insert(0, str(ROOT / "src"))
EXP = ROOT / "data/processed/experiments/fi_option_c"

from schememmatch.gower import FeatureSpec, fit_feature_specs, prepare_feature_arrays, family_w2_weights, compute_gower_pairwise
from schememmatch.pam import PAM
from schememmatch.clustering import adjusted_rand_index, normalized_mutual_info, cramers_v, balanced_accuracy, majority_class_baseline

def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while c := f.read(8 * 1024 * 1024):
            h.update(c)
    return h.hexdigest()

MASTER = ROOT / "data/processed/master_establishment.parquet"
MATRIX = ROOT / "data/processed/preprocessing/SchemeMatch_FI_OptionB_Matrix_v1.parquet"
assert _sha256(MASTER) == "6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4"
assert _sha256(MATRIX).startswith("2622ffb2d89893eb")
print("canonical master + Option B matrix SHAs verified ✓")
"""),
    _md("""## 2. Sample membership (Part A)

20,000-row stratified sample from the 25,897 FI cohort, seed `20_261_109`.
The 48 missing-tenure rows are preserved in the sampling frame — 38 landed in
the sample and are kept per the user directive."""),
    _code("""mem = pd.read_csv(EXP / "sample_membership.csv")
print(f"sample size: {len(mem)}")
print(f"SHG in sample: {int(mem['is_shg'].sum())}")
print(f"NIC-K-only in sample: {int((~mem['is_shg']).sum())}")
print(f"tenure-missing rows in sample: {int(mem['tenure_missing'].sum())}")
print()
print("stratum-level coverage:")
with open(EXP / "run_config.json", "r", encoding="utf-8") as f:
    cfg = json.load(f)
for row in cfg["sample"]["strata"]:
    print(f"  {row['stratum']}: pop={row['pop_count']:,}  sample={row['sample_count']:,}  "
          f"frac={row['sampling_fraction']}  weighted_coverage={row['weighted_coverage']}")
"""),
    _md("""## 3. Zero-variance audit and W2 weights (Part B)

`b2i220` (exporter) was flagged as **zero-variance** on the FI sample (0% exporters)
and excluded from the distance. The 9 remaining features use W2 (`1/sqrt(k)`)
family weights, recomputed after the exclusion.

`loans_source_count` has IQR=0 (most borrowers have exactly 1 source) but IS NOT
zero-variance (multiple distinct values in the tails). Its normalisation range
falls back to `(max - min) * 0.5`."""),
    _code("""zv = pd.read_csv(EXP / "zero_variance_audit.csv")
print(zv.to_string(index=False))
print()
with open(EXP / "w2_weights.json", "r", encoding="utf-8") as f:
    w2 = json.load(f)
print(f"W2 total weight after zero-variance exclusion: {w2['total_weight']}")
print(f"active feature count: {len(w2['per_feature_weights'])}")
print(f"excluded features: {w2['excluded_features']}")
"""),
    _md("""## 4. 4,000-row pilot — correctness and pair-type overlap (Part C)"""),
    _code("""with open(EXP / "pilot_4k_diagnostics.json", "r", encoding="utf-8") as f:
    pilot = json.load(f)

print("=== Distance matrix validation ===")
d = pilot["distance_matrix"]
for key, val in d.items():
    print(f"  {key}: {val}")
print()
print("=== Pairwise overlap by pair type ===")
for pt, v in pilot["pairwise_overlap_by_type"].items():
    print(f"  {pt:10s}  {v}")
print()
print("=== Connectivity ===")
print(f"  {pilot['connectivity_on_finite_distance_graph']}")
print()
print("=== Triangle inequality (sampled) ===")
print(f"  {pilot['triangle_inequality']}")
print()
print("=== Hand-calculated distance spot checks ===")
for h in pilot["hand_calculated_distance_spot_checks"]:
    d_m = h["d_matrix"]; d_h = h["d_hand"]
    print(f"  {h['pair_type']}  (i={h['i']}, j={h['j']}):  "
          f"matrix={d_m}  hand={d_h}  match={h['match']}")
"""),
    _md("""## 5. HDBSCAN dependency blocker (Part D)"""),
    _code("""print("=== HDBSCAN dependency probe (performed from this notebook) ===")
missing = {}
for name in ("hdbscan", "sklearn.cluster", "sklearn_extra", "pyclustering"):
    try:
        if name == "sklearn.cluster":
            from sklearn.cluster import HDBSCAN  # noqa
            missing[name] = "available"
        else:
            __import__(name)
            missing[name] = "available"
    except ImportError as e:
        missing[name] = f"NOT AVAILABLE: {e}"
for k, v in missing.items():
    print(f"  {k}: {v}")
print()
with open(EXP / "hdbscan_dependency_blocker.md", "r", encoding="utf-8") as f:
    print(f.read()[:1600])
print("...")
"""),
    _md("""## 6. 20,000-row overlap diagnostics (Part D supporting output)

Streaming computation — no 20k × 20k distance matrix built (nothing would consume it
without HDBSCAN)."""),
    _code("""ovr = pd.read_csv(EXP / "overlap_diagnostics_20k.csv")
print(ovr.to_string(index=False))
"""),
    _md("""## 7. PAM on the 4,000-row subset (Part E)

PAM implemented from scratch in numpy. Primary policy at weighted-share ≥ 0.50;
sensitivity at 0.60. k ∈ {2, 3, 4}.

Note: because Gower with the overlap policy produces `∞` distances for pairs that
fail the weighted-overlap threshold, PAM assigns an `-1` label ("unreachable") to
any point whose nearest medoid is ∞ away. These are the "insufficient overlap"
rows, NOT HDBSCAN-style density noise."""),
    _code("""pam_m = pd.read_csv(EXP / "pam_4k_metrics.csv")
print(pam_m.to_string(index=False))
"""),
    _md("""## 8. Subcohort evaluation (Part F)"""),
    _code("""sub = pd.read_csv(EXP / "pam_4k_subcohort.csv")
print(sub.to_string(index=False))
"""),
    _md("""## 9. Comparison with Option B k=3 (Part G)

ARI and NMI between Option C PAM labels and the saved Option B k=3 seed=20_261_109
labels, restricted to the shared sampled establishments."""),
    _code("""cross = pd.read_csv(EXP / "pam_optb_crosstab.csv")
print(cross.to_string(index=False))
print()
print("Contingency table for PAM 0.50 k=3 vs Option B k=3:")
ct = pd.read_csv(EXP / "pam_optb_crosstab_p050_k3.csv", index_col=0)
print(ct.to_string())
"""),
    _md("""## 10. Reproducibility check — recompute one PAM fit from the 4k Gower matrix

Rebuild the 4,000-row Gower distance matrix and the PAM(k=3, policy=0.50) fit from
scratch (cold kernel), and verify the resulting labels match the saved parquet
bit-exactly.

This is the critical cross-check: the notebook must reproduce the saved experimental
outputs from the frozen source inputs."""),
    _code("""from schememmatch.nic_sections import nic_division_to_section

NEED = ["fsu","segno","sss","estno","receipts_component_sum_rs",
         "tenure_under_current_owner_at_location","b2i211","b2i220","opex_total_rs",
         "fixed_assets_owned_market_value_rs","outstanding_loan_total_rs",
         "outstanding_loan_interest_total_rs","loans_source_count",
         "loans_collateral_free_or_subsidized_any","mlt","ownership_form","b2i202a"]
m = pq.read_table(MASTER, columns=NEED).to_pandas()
m["nic_section"] = m["b2i202a"].astype("Int64").apply(lambda d: nic_division_to_section(d) if pd.notna(d) else "UNKNOWN")
fi = m[m["nic_section"] == "K"].copy()
for k in ("fsu","segno","sss","estno"):
    fi[k] = fi[k].astype("string")
fi["is_shg"] = (fi["ownership_form"] == "SHG").astype(bool)
fi = fi.sort_values(["fsu","segno","sss","estno"], kind="stable").reset_index(drop=True)

rng = np.random.default_rng(20_261_109)
shg_idx = fi.index[fi["is_shg"]].to_numpy()
nko_idx = fi.index[~fi["is_shg"]].to_numpy()
n_shg_s = int(round(20_000 * len(shg_idx) / len(fi)))
n_nko_s = 20_000 - n_shg_s
if n_nko_s > len(nko_idx):
    n_nko_s = len(nko_idx); n_shg_s = 20_000 - n_nko_s
shg_s = rng.choice(shg_idx, size=n_shg_s, replace=False)
nko_s = rng.choice(nko_idx, size=n_nko_s, replace=False)
sample_idx = np.concatenate([shg_s, nko_s]); sample_idx.sort()
sample = fi.loc[sample_idx].reset_index(drop=True)

# Pilot sub-sample (seed + 1)
rng2 = np.random.default_rng(20_261_109 + 1)
is_shg_s = sample["is_shg"].to_numpy(dtype=bool)
shg_s2 = np.where(is_shg_s)[0]; nko_s2 = np.where(~is_shg_s)[0]
n_shg_p = int(round(4000 * len(shg_s2) / 20000)); n_nko_p = 4000 - n_shg_p
if n_nko_p > len(nko_s2): n_nko_p = len(nko_s2); n_shg_p = 4000 - n_nko_p
shg_p = rng2.choice(shg_s2, size=n_shg_p, replace=False)
nko_p = rng2.choice(nko_s2, size=n_nko_p, replace=False)
pilot_idx = np.concatenate([shg_p, nko_p]); pilot_idx.sort()

OPTC = [
    FeatureSpec(name="receipts_component_sum_rs", kind="continuous", family="scale", pre_transform="log1p"),
    FeatureSpec(name="tenure_under_current_owner_at_location", kind="continuous", family="maturity", pre_transform="sqrt"),
    FeatureSpec(name="b2i211", kind="nominal", family="structural"),
    FeatureSpec(name="b2i220", kind="nominal", family="structural"),
    FeatureSpec(name="opex_total_rs", kind="continuous", family="scale", pre_transform="log1p"),
    FeatureSpec(name="fixed_assets_owned_market_value_rs", kind="continuous", family="scale", pre_transform="log1p"),
    FeatureSpec(name="outstanding_loan_total_rs", kind="continuous", family="credit", pre_transform="log1p"),
    FeatureSpec(name="outstanding_loan_interest_total_rs", kind="continuous", family="credit", pre_transform="log1p"),
    FeatureSpec(name="loans_source_count", kind="continuous", family="credit", pre_transform=None),
    FeatureSpec(name="loans_collateral_free_or_subsidized_any", kind="nominal", family="credit"),
]
data_s = {s.name: sample[s.name].to_numpy() if s.kind == "continuous" else sample[s.name].astype(object).to_numpy() for s in OPTC}
fitted = fit_feature_specs(data_s, OPTC)
weights = family_w2_weights(fitted, exclude_zero_variance=True)
active_mask = np.array([not s.is_zero_variance_ for s in fitted])
active_specs = [s for s, mk in zip(fitted, active_mask) if mk]
w_vec = np.array([weights[s.name] for s in active_specs])

data_p = {s.name: data_s[s.name][pilot_idx] for s in fitted}
values_p, avail_p = prepare_feature_arrays(data_p, fitted)
D_p = compute_gower_pairwise(values_p, avail_p, fitted, w_vec, active_mask,
                              min_feature_count=4, min_weighted_share=0.50, row_chunk=400)
pam = PAM(k=3, seed=20_261_109).fit(D_p)

saved = pq.read_table(EXP / "pam_labels_4k.parquet").to_pandas()
saved_labels = saved["pam_p050_k3"].to_numpy()
assert np.array_equal(pam.labels_, saved_labels), \
    f"MISMATCH between notebook-fit and saved labels"
print("notebook-recomputed PAM(k=3, 0.50) matches saved labels bit-exact ✓")
"""),
    _md("""## 11. Visualisation — cluster size comparison"""),
    _code("""pam = pd.read_csv(EXP / "pam_4k_metrics.csv")
fig, ax = plt.subplots(1, 2, figsize=(12, 4))

pam["policy"] = pd.to_numeric(pam["policy"])
for policy_val, color in ((0.5, "tab:blue"), (0.6, "tab:orange")):
    sub_p = pam[pam["policy"] == policy_val]
    if len(sub_p):
        ax[0].plot(sub_p["k"], sub_p["silhouette_sampled"], "o-", label=f"policy={policy_val:.2f}", color=color)
ax[0].set_xlabel("k"); ax[0].set_ylabel("silhouette (sampled on distance matrix)")
ax[0].set_title("PAM silhouette vs k by overlap policy")
ax[0].legend()
ax[0].set_xticks([2, 3, 4])

sizes_050_k3 = [3398, 495, 1, 106]  # from the subcohort CSV (3 clusters + unreachable)
sizes_060_k3 = [1884, 1748, 1, 367]
ax[1].bar(["C0", "C1", "C2", "unreach."], sizes_050_k3, alpha=0.7, label="policy=0.50")
ax[1].bar(["C0", "C1", "C2", "unreach."], sizes_060_k3, alpha=0.7, label="policy=0.60", bottom=sizes_050_k3)
ax[1].set_ylabel("cluster size (k=3)")
ax[1].set_title("Cluster sizes at k=3 by overlap policy")
ax[1].legend()

plt.tight_layout()
plt.savefig(ROOT / "notebooks/experiments/fi_option_c/fig_pam_results.png", dpi=110, bbox_inches="tight")
plt.show()
print("figure saved")
"""),
    _md("""## 12. Interpretation and final decision (Part I)

**Does Option C reveal meaningful substructure within SHGs?**  No. PAM at k=3 and k=4
under the 0.50 policy adds only *singleton* clusters (size 1) beyond k=2. The
dominant SHG group is assigned to one large cluster (3,398 members) with 95%+ SHG
dominance. The tenure split that Option B captures (mature vs nascent SHGs) is
*not* recovered by Option C.

**Does Option C reveal meaningful substructure within NIC-K-only establishments?**
Partially. At the 0.50 policy, PAM finds a 495-member cluster that is 72% NIC-K-only
(382 of 495) corresponding roughly to Option B's cluster 2 (asset-based intermediaries
of ~3,213 total). However, Option C does not further partition NIC-K-only into
sub-segments; it simply identifies the NIC-K-only cohort as a block.

**Does Option C improve interpretation compared with Option B?**  No. Option C's
primary-policy clusters correspond to a coarser **"NIC-K-only asset-based" vs
"everything else"** cut, lacking the mature-vs-nascent SHG distinction that Option B
delivers. The additional loan + fixed-assets features provide confirmatory signal
(the NIC-K-only cohort is characterised by higher fixed-assets and lower loan
coverage) but don't reveal new substructure.

**Is Option C stable and interpretable?**  Mixed.
- 0.50 policy: 2.7% unreachable; ARI vs Option B = 0.25 (coarser overlap with Option B
  structure).
- 0.60 policy: 9.2% unreachable; balanced accuracy drops to 0.500 (chance-level);
  clusters appear to split on "has credit-family data" rather than business structure.
  This is a representation artifact, NOT useful business signal.

**Is Option C suitable as a complementary sensitivity method?**  **Yes.** It
*confirms* that NIC-K-only establishments form a genuinely distinct group even when
the richer 9-feature representation is used. It also demonstrates that the loan
features' structural missingness (12% NIC-K-only coverage) prevents the richer
feature set from producing finer business-model segmentation: the information needed
to further partition SHGs or NIC-K-only is simply not in the data.

**Does Option C offer stronger evidence than Option B?**  **No.** Option B k=3 remains
the leading baseline candidate. Option C:
- Produces fewer meaningful clusters (2 at k=3,4; Option B produces 3).
- Suffers from missingness-driven connectivity gaps (12.9% of pairs infinite).
- Introduces an "unreachable" category (107 rows at 0.50) that Option B does not need.
- Shows substantial sensitivity to the overlap threshold (ARI 0.25 at 0.50 → 0.10 at 0.60).

**Final recommendation:** Option B k=3 is retained as the leading candidate.
Option C is retained as a *confirmatory* sensitivity analysis — it validates the
NIC-K-only distinction but does not justify adopting a richer-feature model.
"""),
    _md("""## 12.5 Addendum — HDBSCAN 8,000-row experiment (2026-11-09)

The user's subsequent authorization enabled installation of `hdbscan==0.8.44` in an
**isolated venv** (`D:/Unsupervised/.venv_fi_option_c_hdbscan`) — the main project
venv was untouched. The 19,418-row HDBSCAN fit was blocked by a memory preflight
failure (`_hdbscan_generic` makes an unavoidable float64 copy of the input matrix;
peak ≥8.4 GB vs ~3.2 GB available). Per the user directive, an 8,000-row
stratified sample was then authorized.

**8,000-row HDBSCAN experiment results** (`data/processed/experiments/fi_option_c_hdbscan/`):
- Sample seed: 20_261_111; 7,124 SHG + 876 NIC-K-only (proportional stratification from the 19,418 giant component).
- All 12 preregistered configurations produced **k = 2 clusters** identically — stable across hyperparameters.
  - Cluster 0 (6,885 rows, 86%): SHG-core (98.3% SHG, banking code 2, small fixed-assets).
  - Cluster 1 (975 rows, 12%): NIC-K-only asset-based (33% SHG, banking code 1, high fixed-assets).
  - Noise (140-294 rows): high-value outlier establishments.
- ARI vs Option B k=3: 0.24 (low — HDBSCAN merges Option B's two SHG clusters into one).
- **HDBSCAN does NOT reveal SHG substructure beyond Option B's k=3 segmentation.**
- The additional finding is the 140-row "high-value outlier" group (banking code 3, ₹2M median loans, ₹178k median fixed-assets) that HDBSCAN flags as noise but K-Means subsumes.

**Final recommendation: Option B k=3 remains the leading baseline.**"""),
    _md("""## 13. Guardrails observed

- Canonical master, Cleaned Enterprise Profiles v1, Enterprise Profiles v1, FI Option B
  Matrix v1, and the 30 FI Option B MBKM runs are unchanged (SHAs verified).
- No HDBSCAN substitution.
- No new production labels generated.
- The 48 FI establishments with missing tenure stayed in the sampling frame (38 landed
  in the sample).
- `mlt` used only for descriptive population-coverage; never for clustering distance.
- No missingness indicator variables introduced into the distance.
"""),
]

nb = {
    "cells": CELLS,
    "metadata": {
        "kernelspec": {"display_name": "Python 3 (ipykernel)", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.11"},
    },
    "nbformat": 4, "nbformat_minor": 5,
}

NB_PATH.parent.mkdir(parents=True, exist_ok=True)
with NB_PATH.open("w", encoding="utf-8") as f:
    json.dump(nb, f, indent=1)
print(f"wrote {NB_PATH}  cells={len(CELLS)}")
