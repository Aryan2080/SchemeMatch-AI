"""Run after run_stage2_mbkm_baseline.py completes.

Chains: profiles+figures -> report writer.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

STEPS = [
    "scripts/experiments/general_clustering/build_stage2_profiles_and_figures.py",
    "scripts/experiments/general_clustering/write_stage2_report.py",
]


def main() -> int:
    for step in STEPS:
        print(f"[finalise] >>> {step}", flush=True)
        r = subprocess.run([sys.executable, str(ROOT / step)], cwd=ROOT)
        if r.returncode != 0:
            print(f"[finalise] FAIL at {step}", flush=True)
            return r.returncode
    print("[finalise] DONE", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
