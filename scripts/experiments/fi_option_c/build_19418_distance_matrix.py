"""Build the 19,418-row Gower distance matrix on the giant finite-distance component.

Runs in the isolated .venv_fi_option_c_hdbscan environment.

Per user's PART C:
- Uses Policy A (standard observed-range normalization).
- W2 total weight: 5.7321.
- Overlap policy: min_feature_count ≥ 4 AND weighted_share ≥ 0.50.
- Builds matrix for the 19,418 connected-component rows ONLY.
- Preserves all 20,000 in metadata; 582 isolated → INSUFFICIENT_FINITE_NEIGHBOURS.
- float32 storage; saved to D: as .npy for memory-mapping into HDBSCAN.

Outputs under data/processed/experiments/fi_option_c_hdbscan/:
- matrix_distance_19418.npy       — float32 (shape 19418 × 19418)
- matrix_manifest.json             — SHA, dimensions, min/max, build time
- membership_ledger_20000.csv      — all 20,000 rows with giant-component flag
- connected_component_map.csv      — row index ↔ sample index ↔ keys
"""
from __future__ import annotations
import csv, hashlib, io, json, os, sys, time
from pathlib import Path
import platform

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
from schememmatch.gower import (
    FeatureSpec, fit_feature_specs, prepare_feature_arrays,
    family_w2_weights, compute_gower_pairwise,
    NORMALIZATION_POLICY_A,
)

import importlib.metadata as im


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


ROOT = Path(r"D:/Unsupervised")
MASTER = ROOT / "data/processed/master_establishment.parquet"
OUT = ROOT / "data/processed/experiments/fi_option_c_hdbscan"
OUT.mkdir(parents=True, exist_ok=True)

SEED = 20_261_109
MASTER_SHA = "6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4"

MATRIX_PATH = OUT / "matrix_distance_19418.npy"
MANIFEST_PATH = OUT / "matrix_manifest.json"
LEDGER_PATH = OUT / "membership_ledger_20000.csv"
CC_MAP_PATH = OUT / "connected_component_map.csv"

for p in (MATRIX_PATH, MANIFEST_PATH, LEDGER_PATH, CC_MAP_PATH):
    if p.exists():
        raise RuntimeError(f"REFUSING TO OVERWRITE: {p}")

# -----------------------------------------------------------------------------
# Resource preflight
# -----------------------------------------------------------------------------
print("=== Resource preflight ===")
try:
    import psutil
    mem = psutil.virtual_memory()
    print(f"  total RAM:    {mem.total / 1024**3:.2f} GB")
    print(f"  available:    {mem.available / 1024**3:.2f} GB")
    print(f"  RAM used %:   {mem.percent:.1f}")
    free_ram_gb = mem.available / 1024**3
except ImportError:
    free_ram_gb = None
    print("  psutil not available; proceeding without live memory telemetry")

n_rows = 19_418
float32_size_gb = (n_rows * n_rows * 4) / 1024**3
print(f"  matrix size (float32): {float32_size_gb:.2f} GB")
# Free space on D:
import shutil
d_free_gb = shutil.disk_usage("D:").free / 1024**3
print(f"  D: free disk:   {d_free_gb:.2f} GB")
assert d_free_gb > float32_size_gb * 3, f"insufficient disk on D:"

# -----------------------------------------------------------------------------
# Rebuild the 20k sample and giant-component mask
# -----------------------------------------------------------------------------
KEY_COLS = ["fsu", "segno", "sss", "estno"]
OPTC_FEATURES = {
    "receipts_component_sum_rs": ("continuous", "scale", "log1p"),
    "tenure_under_current_owner_at_location": ("continuous", "maturity", "sqrt"),
    "b2i211": ("nominal", "structural", None),
    "b2i220": ("nominal", "structural", None),
    "opex_total_rs": ("continuous", "scale", "log1p"),
    "fixed_assets_owned_market_value_rs": ("continuous", "scale", "log1p"),
    "outstanding_loan_total_rs": ("continuous", "credit", "log1p"),
    "outstanding_loan_interest_total_rs": ("continuous", "credit", "log1p"),
    "loans_source_count": ("continuous", "credit", None),
    "loans_collateral_free_or_subsidized_any": ("nominal", "credit", None),
}
NEED = KEY_COLS + list(OPTC_FEATURES.keys()) + ["mlt", "ownership_form", "b2i202a"]
NEED = list(dict.fromkeys(NEED))

print("\nloading master cols ...")
m = pq.read_table(MASTER, columns=NEED).to_pandas()
assert len(m) == 712_651
assert _sha256(MASTER) == MASTER_SHA
m["nic_section"] = m["b2i202a"].astype("Int64").apply(
    lambda d: nic_division_to_section(d) if pd.notna(d) else "UNKNOWN")
fi = m[m["nic_section"] == "K"].copy()
for k in KEY_COLS: fi[k] = fi[k].astype("string")
fi["is_shg"] = (fi["ownership_form"] == "SHG").astype(bool)
fi = fi.sort_values(KEY_COLS, kind="stable").reset_index(drop=True)
assert len(fi) == 25_897

rng = np.random.default_rng(SEED)
shg_idx = fi.index[fi["is_shg"]].to_numpy()
nko_idx = fi.index[~fi["is_shg"]].to_numpy()
n_shg_s = int(round(20_000 * len(shg_idx) / len(fi)))
n_nko_s = 20_000 - n_shg_s
if n_nko_s > len(nko_idx): n_nko_s = len(nko_idx); n_shg_s = 20_000 - n_nko_s
shg_s = rng.choice(shg_idx, size=n_shg_s, replace=False)
nko_s = rng.choice(nko_idx, size=n_nko_s, replace=False)
sample_idx = np.concatenate([shg_s, nko_s]); sample_idx.sort()
sample = fi.loc[sample_idx].reset_index(drop=True)
is_shg_arr = sample["is_shg"].to_numpy(dtype=bool)
mlt_arr = pd.to_numeric(sample["mlt"], errors="coerce").to_numpy(dtype=np.float64)
nic_div_arr = pd.to_numeric(sample["b2i202a"], errors="coerce").astype("Int64").to_numpy()
keys = sample[KEY_COLS].astype(str).reset_index(drop=True)
print(f"20k sample ready: SHG={int(is_shg_arr.sum())} NIC-K-only={int((~is_shg_arr).sum())}")

# Build feature arrays
specs = [FeatureSpec(name=n, kind=k, family=f, pre_transform=pt)
         for n, (k, f, pt) in OPTC_FEATURES.items()]
feature_data = {s.name: (sample[s.name].to_numpy() if s.kind == "continuous"
                           else sample[s.name].astype(object).to_numpy()) for s in specs}
fitted = fit_feature_specs(feature_data, specs, normalization_policy=NORMALIZATION_POLICY_A)
weights_dict = family_w2_weights(fitted, exclude_zero_variance=True)
total_w = sum(weights_dict.values())
active_mask = np.array([not s.is_zero_variance_ for s in fitted])
active_specs = [s for s, m in zip(fitted, active_mask) if m]
w_vec = np.array([weights_dict[s.name] for s in active_specs], dtype=np.float32)
print(f"Policy A W2 total: {total_w:.6f} (expected 5.7321)")
assert abs(total_w - (np.sqrt(3) + 1 + 1 + 2)) < 1e-6

values_20k, avail_20k = prepare_feature_arrays(feature_data, fitted)
avail_active_20k = avail_20k[:, active_mask]
N_20k = 20_000

# -----------------------------------------------------------------------------
# Run union-find to identify giant component (same algorithm as audit)
# -----------------------------------------------------------------------------
print("\n=== Union-find pass to identify giant component (Policy 0.50) ===")
class UF:
    def __init__(self, n):
        self.parent = np.arange(n, dtype=np.int32)
    def find(self, x):
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]; x = self.parent[x]
        return x
    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb: self.parent[ra] = rb

uf = UF(N_20k)
CHUNK = 1000
t0 = time.time()
for i0 in range(0, N_20k, CHUNK):
    i1 = min(i0 + CHUNK, N_20k)
    ai = avail_active_20k[i0:i1][:, None, :]
    for j0 in range(i0, N_20k, CHUNK):
        j1 = min(j0 + CHUNK, N_20k)
        aj = avail_active_20k[j0:j1][None, :, :]
        both = (ai.astype(np.int8) & aj.astype(np.int8))
        cnt = both.sum(axis=2).astype(np.int16)
        w_both = both.astype(np.float32) * w_vec
        wshare = w_both.sum(axis=2) / float(total_w)
        gi = np.arange(i0, i1)[:, None]
        gj = np.arange(j0, j1)[None, :]
        upper = (gi < gj)
        eligible = (cnt >= 4) & (wshare >= 0.50) & upper
        if eligible.any():
            ii, jj = np.where(eligible)
            for a, b in zip((i0 + ii).tolist(), (j0 + jj).tolist()):
                uf.union(a, b)
    if (i0 // CHUNK) % 5 == 0:
        print(f"  union-find streamed {i0}/{N_20k}  elapsed={time.time()-t0:.1f}s")

roots = np.array([uf.find(i) for i in range(N_20k)])
unique_roots, root_counts = np.unique(roots, return_counts=True)
largest_root = int(unique_roots[root_counts.argmax()])
in_giant = roots == largest_root
n_in_giant = int(in_giant.sum())
n_isolated = int((~in_giant).sum())
print(f"union-find done in {time.time()-t0:.1f}s")
print(f"  largest component: {n_in_giant}")
print(f"  isolated rows: {n_isolated}")
assert n_in_giant == 19_418, f"expected 19,418 in giant, got {n_in_giant}"
assert n_isolated == 582, f"expected 582 isolated, got {n_isolated}"

# Giant-component row indices (0-based within 20k sample)
giant_idx = np.where(in_giant)[0]  # length 19,418
# Build the connected-component map
cc_map_rows = []
for i_matrix, i_sample in enumerate(giant_idx.tolist()):
    cc_map_rows.append({
        "matrix_row_index": i_matrix,
        "sample_row_index": int(i_sample),
        "fsu": keys.iloc[i_sample]["fsu"],
        "segno": keys.iloc[i_sample]["segno"],
        "sss": keys.iloc[i_sample]["sss"],
        "estno": keys.iloc[i_sample]["estno"],
        "is_shg": bool(is_shg_arr[i_sample]),
        "nic_division": int(nic_div_arr[i_sample]) if nic_div_arr[i_sample] is not pd.NA else "",
    })
# Write CC map
with CC_MAP_PATH.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(cc_map_rows[0].keys()))
    w.writeheader()
    for r in cc_map_rows: w.writerow(r)
print(f"wrote {CC_MAP_PATH}  rows={len(cc_map_rows)}")

# -----------------------------------------------------------------------------
# Build the 19,418 × 19,418 distance matrix (blockwise, float32, direct to .npy)
# -----------------------------------------------------------------------------
print("\n=== Building 19,418 × 19,418 Gower distance matrix (Policy A, float32) ===")

# Giant-component sub-arrays
values_g = values_20k[giant_idx]
avail_g = avail_20k[giant_idx]
G = n_in_giant

# Allocate memory-mapped float32 array on D:
print(f"  allocating float32 ({G}×{G}, {G*G*4/1024**3:.2f} GB) ...")
D_mmap = np.memmap(MATRIX_PATH, dtype=np.float32, mode="w+", shape=(G, G))

# Use schememmatch.gower.compute_gower_pairwise, but blockwise into the mmap
# to keep peak memory reasonable. Reimplement loop here with direct mmap write.
v = values_g[:, active_mask]
a = avail_g[:, active_mask]
is_nominal = np.array([s.kind == "nominal" for s in active_specs], dtype=bool)
ranges = np.array([s.range_ if s.kind == "continuous" else 1.0
                    for s in active_specs], dtype=np.float64)
F = len(active_specs)

BLOCK = 500
total_w_f = float(total_w)
t0 = time.time()
n_block_rows = (G + BLOCK - 1) // BLOCK

for r0 in range(0, G, BLOCK):
    r1 = min(r0 + BLOCK, G)
    vi = v[r0:r1][:, None, :]
    ai = a[r0:r1][:, None, :]
    for c0 in range(0, G, BLOCK):
        c1 = min(c0 + BLOCK, G)
        vj = v[c0:c1][None, :, :]
        aj = a[c0:c1][None, :, :]
        both = ai & aj
        diff = np.abs(vi - vj)
        diss = np.where(
            is_nominal[None, None, :],
            (diff > 0.5).astype(np.float64),
            np.minimum(diff / ranges[None, None, :], 1.0),
        )
        diss = np.where(both, diss, 0.0)
        w_both = np.where(both, w_vec.astype(np.float64)[None, None, :], 0.0)
        num = (diss * w_both).sum(axis=2)
        denom = w_both.sum(axis=2)
        cnt = both.sum(axis=2)
        wshare = denom / total_w_f
        valid = (cnt >= 4) & (wshare >= 0.50)
        with np.errstate(divide="ignore", invalid="ignore"):
            dist = np.where(valid, num / np.where(denom > 0, denom, 1.0), np.inf)
        D_mmap[r0:r1, c0:c1] = dist.astype(np.float32)
        del vj, aj, both, diff, diss, w_both, num, denom, cnt, wshare, valid, dist
    del vi, ai
    done_rows = r1
    frac = done_rows / G
    if (r0 // BLOCK) % 5 == 0:
        elapsed = time.time() - t0
        est_total = elapsed / frac
        print(f"  row {done_rows}/{G} ({100*frac:.1f}%)  "
              f"elapsed={elapsed:.1f}s  est_total={est_total:.1f}s")

D_mmap.flush()
# Force zero-diagonal and symmetry via one final pass
print("  finalising diagonal + symmetry ...")
for i in range(G):
    D_mmap[i, i] = 0.0
# Symmetry check on a random sample (cannot afford full copy)
rng_check = np.random.default_rng(42)
sym_check_pairs = rng_check.integers(0, G, size=(10000, 2))
asym_violations = 0
for pi, pj in sym_check_pairs:
    if pi == pj: continue
    if not np.isclose(D_mmap[pi, pj], D_mmap[pj, pi], atol=1e-6):
        asym_violations += 1
print(f"  symmetry spot check: {asym_violations} violations in 10,000 random pairs")
assert asym_violations == 0, "symmetry violation detected"

build_time = time.time() - t0
print(f"matrix built in {build_time:.1f}s")

# -----------------------------------------------------------------------------
# Validate matrix properties
# -----------------------------------------------------------------------------
print("\n=== Matrix validation ===")
# Diagonal zero check
diag_max = float(np.abs(np.diagonal(D_mmap)).max())
print(f"  diagonal max |value|: {diag_max}")
assert diag_max == 0.0

# Finite range sample
sample_finite = []
sample_inf = 0
n_sample_cells = 500_000
rng_cells = np.random.default_rng(1)
for _ in range(n_sample_cells // 1000):
    ii = rng_cells.integers(0, G, size=1000)
    jj = rng_cells.integers(0, G, size=1000)
    vals = D_mmap[ii, jj]
    sample_finite.extend(vals[np.isfinite(vals)].tolist())
    sample_inf += int((~np.isfinite(vals)).sum())
sample_finite = np.array(sample_finite)
finite_min = float(sample_finite.min()) if len(sample_finite) else 0.0
finite_max = float(sample_finite.max()) if len(sample_finite) else 0.0
pct_inf_sample = 100.0 * sample_inf / n_sample_cells
print(f"  finite-value sample (n={len(sample_finite)}): min={finite_min}  max={finite_max}")
print(f"  inf cells sample pct: {pct_inf_sample:.4f}%")
assert finite_min >= 0.0, "negative finite distance"
assert finite_max <= 1.0 + 1e-6, "finite distance > 1"

# -----------------------------------------------------------------------------
# SHA + manifest
# -----------------------------------------------------------------------------
print("\ncomputing matrix SHA-256 (large file; ~1.5 GB) ...")
del D_mmap  # release mmap before SHA
t0 = time.time()
matrix_sha = _sha256(MATRIX_PATH)
print(f"  SHA256: {matrix_sha}")
print(f"  SHA computed in {time.time()-t0:.1f}s")

manifest = {
    "artefact_name": "matrix_distance_19418.npy",
    "shape": [G, G],
    "dtype": "float32",
    "normalization_policy": "A",
    "W2_total_weight": round(total_w, 6),
    "overlap_policy": {
        "min_feature_count": 4,
        "min_weighted_share": 0.50,
    },
    "excluded_features_from_distance": ["b2i220 (zero-variance on FI)"],
    "giant_component_size": G,
    "isolated_rows_excluded_from_matrix": n_isolated,
    "random_seed": SEED,
    "build_time_seconds": round(build_time, 2),
    "source_canonical_master_sha256": MASTER_SHA,
    "matrix_sha256": matrix_sha,
    "finite_range_sample": {"min": finite_min, "max": finite_max},
    "pct_infinite_sample": round(pct_inf_sample, 4),
    "diagonal_max_abs": diag_max,
    "symmetry_sample_violations": asym_violations,
    "python_environment": {
        "python_version": sys.version.split()[0],
        "venv": "D:/Unsupervised/.venv_fi_option_c_hdbscan",
        "numpy_version": im.version("numpy"),
        "scipy_version": im.version("scipy"),
        "hdbscan_version": im.version("hdbscan"),
        "platform": platform.platform(),
    },
    "guardrails": {
        "582_isolated_preserved_in_metadata_not_discarded": True,
        "policy_A_normalization": True,
        "no_mlt_in_distance": True,
        "no_missingness_indicators": True,
    },
}
with MANIFEST_PATH.open("w", encoding="utf-8") as f:
    json.dump(_to_py(manifest), f, indent=2)
print(f"wrote {MANIFEST_PATH}")

# -----------------------------------------------------------------------------
# Membership ledger (all 20,000 rows; isolated ones get INSUFFICIENT_FINITE_NEIGHBOURS)
# -----------------------------------------------------------------------------
print("\nbuilding membership ledger (20,000 rows) ...")
ledger_rows = []
for i_sample in range(N_20k):
    in_g = bool(in_giant[i_sample])
    # matrix row index: position in giant_idx if in_giant, else -1
    if in_g:
        mri = int(np.searchsorted(giant_idx, i_sample))
    else:
        mri = -1
    ledger_rows.append({
        "sample_row_index": i_sample,
        "fsu": keys.iloc[i_sample]["fsu"],
        "segno": keys.iloc[i_sample]["segno"],
        "sss": keys.iloc[i_sample]["sss"],
        "estno": keys.iloc[i_sample]["estno"],
        "is_shg": bool(is_shg_arr[i_sample]),
        "nic_division": int(nic_div_arr[i_sample]) if nic_div_arr[i_sample] is not pd.NA else "",
        "mlt": float(mlt_arr[i_sample]),
        "in_giant_component": in_g,
        "matrix_row_index": mri,
        "coverage_status": "IN_FITTING_MATRIX" if in_g else "INSUFFICIENT_FINITE_NEIGHBOURS",
    })
with LEDGER_PATH.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(ledger_rows[0].keys()))
    w.writeheader()
    for r in ledger_rows: w.writerow(r)
print(f"wrote {LEDGER_PATH}  rows=20,000")

# Final SHA re-check
assert _sha256(MASTER) == MASTER_SHA, "canonical master changed!"
print(f"\ncanonical master SHA unchanged: {MASTER_SHA[:16]}... ✓")
print(f"\nDONE — 19,418 × 19,418 Gower distance matrix built on D:.")
print(f"  path: {MATRIX_PATH}")
print(f"  SHA256: {matrix_sha[:16]}...")
