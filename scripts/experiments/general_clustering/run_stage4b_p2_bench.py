"""Parent CLI for the serial, explicitly gated P2-BENCH runner."""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

from schememmatch.p2_bench import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main())
