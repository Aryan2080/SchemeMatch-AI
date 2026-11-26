"""Isolated P2-BENCH worker entry point; requires explicit --execute."""
from __future__ import annotations

import argparse
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
import sys
import traceback

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

from schememmatch.p2_bench import execute_worker  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Single P2-BENCH Discovery worker")
    parser.add_argument("--execute", action="store_true", required=True)
    parser.add_argument("--config", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--staging-dir", required=True)
    parser.add_argument("--sample-anchor-receipt-sha256", required=True)
    parser.add_argument("--source-identity-path", required=True)
    parser.add_argument("--sample-source", choices=("in_memory", "artifact"), required=True)
    parser.add_argument("--expected-sample-positions-sha256", required=True)
    parser.add_argument("--operator-approval-path", required=True)
    args = parser.parse_args(argv)
    staging = Path(args.staging_dir)
    staging.mkdir(parents=True, exist_ok=True)
    with (staging / "worker_stdout.log").open("w", encoding="utf-8") as stdout, (staging / "worker_stderr.log").open("w", encoding="utf-8") as stderr:
        with redirect_stdout(stdout), redirect_stderr(stderr):
            try:
                execute_worker(
                    args.config, args.run_id, staging,
                    sample_anchor_receipt_sha256=args.sample_anchor_receipt_sha256,
                    source_identity_path=args.source_identity_path,
                    sample_source=args.sample_source,
                    expected_sample_positions_sha256=args.expected_sample_positions_sha256,
                    operator_approval_path=args.operator_approval_path,
                )
                return 0
            except BaseException:
                traceback.print_exc(file=stderr)
                return 1


if __name__ == "__main__":
    raise SystemExit(main())
