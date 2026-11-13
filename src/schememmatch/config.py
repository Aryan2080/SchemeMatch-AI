"""Project-wide configuration: paths, keys, dtypes, sensitive attributes.

All paths are absolute and pinned to the D: drive.
Importing this module has no side effects.
"""
from __future__ import annotations

from pathlib import Path
from typing import Final

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

PROJECT_ROOT: Final[Path] = Path(r"D:/Unsupervised")
RAW_DIR: Final[Path] = PROJECT_ROOT / "CSV_ASUSE2025" / "CSV_ASUSE2025"

DATA_DIR: Final[Path] = PROJECT_ROOT / "data"
INTERIM_DIR: Final[Path] = DATA_DIR / "interim"
PROCESSED_DIR: Final[Path] = DATA_DIR / "processed"
EXTERNAL_DIR: Final[Path] = DATA_DIR / "external"

REPORTS_DIR: Final[Path] = PROJECT_ROOT / "reports"
AUDIT_DIR: Final[Path] = REPORTS_DIR / "audit"
EDA_DIR: Final[Path] = REPORTS_DIR / "eda"
FIGURES_DIR: Final[Path] = REPORTS_DIR / "figures"

LOGS_DIR: Final[Path] = PROJECT_ROOT / "logs"

LAYOUT_XLSX: Final[Path] = PROJECT_ROOT / "txt2csv_asuse_2025" / "NSS_ASUSE_2025_Layout_mult_post.xlsx"
VOL_II_PDF: Final[Path] = PROJECT_ROOT / "ASUSE_2025_Vol_II.pdf"
README_DOCX: Final[Path] = PROJECT_ROOT / "README_ASUSE_2025.docx"


# ---------------------------------------------------------------------------
# Target tables
# ---------------------------------------------------------------------------

#: Tables that feed SchemeMatch (Stage-2 approved scope, 2026-11-08).
TARGET_TABLES: Final[dict[str, str]] = {
    "asuseL2":  "Establishment profile (base, 1 row per establishment)",
    "asuseL3":  "Block 3 part 2/3 — reference period (1:1 with L2)",
    "asuseL5":  "Block 4 — other expenses (multi-row)",
    "asuseL6":  "Block 5 — receipts (multi-row; L1 svc=3 orphans dropped by inner-join)",
    "asuseL7":  "Block 6 — other receipts (multi-row; NOT export-specific)",
    "asuseL8":  "Block 7 — GVA / NVA calculation (multi-row; data-confirmed, previously mislabelled inventories)",
    "asuseL9":  "Block 8 — employment headcount (multi-row; items 781-793)",
    "asuseL10": "Block 9 — compensation to workers (multi-row; HWE sub-population, 27.6% coverage)",
    "asuseL11": "Block 10 — fixed assets (multi-row; column semantics per Vol II, see decision D1)",
    "asuseL12": "Block 11 + 11.1 — loans outstanding + advanced (multi-row; see decision D2)",
    "asuseL15": "Block 13 — ICT use (1:1, 45.2% coverage; items 1325/1326 excluded per D9)",
}

#: Tables deferred to a later pass (D5).
DEFERRED_TABLES: Final[dict[str, str]] = {
    "asuseL4":  "Block 3 — main commodities purchased (needs item-code sample)",
    "asuseL14": "Likely Block 7 duplicate or Block 12 inventories (needs item-code sample)",
}

#: Audit-only / out-of-scope tables (D6).
AUDIT_ONLY_TABLES: Final[dict[str, str]] = {
    "asuseL1":  "Block 1 — survey administration (frame diagnostics only)",
    "asuseL13": "Block 11.1 — loans advanced (niche sub-population, in L12 already)",
    "asuseL16": "Block 16 — investigator remarks (free text)",
}


# ---------------------------------------------------------------------------
# Keys & special columns
# ---------------------------------------------------------------------------

#: Composite establishment identifier. Must be preserved as strings
#: (leading zeros matter — Rule 4).
COMPOSITE_KEY: Final[tuple[str, ...]] = ("fsu", "segno", "sss", "estno")

#: Survey multiplier (Rule 7 — preserve for weighted analysis, never as a feature).
WEIGHT_COL: Final[str] = "mlt"

#: Administrative / identifier columns in L2. None of these may enter the
#: clustering feature matrix (Rule 5).
L2_IDENTIFIER_COLS: Final[tuple[str, ...]] = (
    "fsu", "sch", "sec", "nssreg", "dist", "strm", "sstrm",
    "subrnd", "sro", "segno", "sss", "estno", "level",
)

#: Sensitive attribute columns — held out of the INITIAL clustering feature
#: set (Rule 6). Derived from the Feature Dictionary after resolving the
#: real variable descriptions:
#:   - b2i207 = "social group of owner/major partner" (item 207)
#:   - b2i204 = "type of ownership" — standard ASUSE codes split proprietary
#:     establishments into male- and female-run; this column therefore
#:     encodes gender implicitly and must be treated as sensitive at least
#:     until Vol II code verification.
SENSITIVE_CANDIDATES: Final[tuple[str, ...]] = (
    "b2i207",  # Social group of owner / major partner
    "b2i204",  # Ownership type — carries implicit gender in NSS schema
)

#: Columns where a missing value must NEVER be coerced to zero (Rules 2, 3).
#: Populated downstream as features are engineered.
NO_SILENT_ZERO_FILL: Final[set[str]] = set()


# ---------------------------------------------------------------------------
# I/O defaults
# ---------------------------------------------------------------------------

#: Default chunk size for streaming large CSVs (rows).
DEFAULT_CHUNK_SIZE: Final[int] = 200_000

#: Random seed used anywhere a seed is required (sampling for previews, etc.).
RANDOM_SEED: Final[int] = 20251107


def ensure_directories() -> None:
    """Create all project directories if they are missing. Idempotent."""
    for d in (DATA_DIR, INTERIM_DIR, PROCESSED_DIR, EXTERNAL_DIR,
              REPORTS_DIR, AUDIT_DIR, EDA_DIR, FIGURES_DIR, LOGS_DIR):
        d.mkdir(parents=True, exist_ok=True)
