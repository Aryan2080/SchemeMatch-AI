"""Stage 2 — Stability per k (pairwise ARI / NMI across 5 seeds).

Reads label parquets from disk one column pair at a time so peak memory stays low.
Writes `reports/general_clustering/baselines/stage2_stability_per_k.csv`.
"""
from __future__ import annotations

import gc
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

from schememmatch.clustering import adjusted_rand_index, normalized_mutual_info  # noqa: E402

LABELS_DIR = ROOT / "data" / "processed" / "general_clustering" / "baselines" / "stage2"
REPORTS_DIR = ROOT / "reports" / "general_clustering" / "baselines"
SEEDS = [20_261_109, 20_261_110, 20_261_111, 20_261_112, 20_261_113]
K_VALUES = [2, 3, 4, 5, 6, 8, 10]
TRACKS = ["core3", "core6"]


def main() -> int:
    rows: list[dict] = []
    for tr in TRACKS:
        path = LABELS_DIR / f"{tr}_discovery_labels.parquet"
        print(f"[stability] loading {path.name}", flush=True)
        df = pd.read_parquet(path)
        for k in K_VALUES:
            cols = [f"k{k}_seed{s}" for s in SEEDS]
            present = [c for c in cols if c in df.columns]
            if len(present) < 2:
                continue
            aris: list[float] = []
            nmis: list[float] = []
            for i in range(len(present)):
                for j in range(i + 1, len(present)):
                    a = df[present[i]].to_numpy()
                    b = df[present[j]].to_numpy()
                    aris.append(adjusted_rand_index(a, b))
                    nmis.append(normalized_mutual_info(a, b))
                    del a, b
                    gc.collect()
            rows.append({
                "track": tr,
                "k": k,
                "n_seed_pairs": len(aris),
                "mean_pairwise_ari": float(np.mean(aris)) if aris else float("nan"),
                "min_pairwise_ari": float(np.min(aris)) if aris else float("nan"),
                "max_pairwise_ari": float(np.max(aris)) if aris else float("nan"),
                "std_pairwise_ari": float(np.std(aris, ddof=1)) if len(aris) > 1 else float("nan"),
                "mean_pairwise_nmi": float(np.mean(nmis)) if nmis else float("nan"),
            })
            print(f"[stability] {tr} k={k} ARI_mean={np.mean(aris):.4f}", flush=True)
        del df
        gc.collect()

    out = REPORTS_DIR / "stage2_stability_per_k.csv"
    pd.DataFrame(rows).sort_values(["track", "k"]).to_csv(out, index=False)
    print(f"[stability] wrote {out}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
