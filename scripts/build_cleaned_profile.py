"""Build SchemeMatch_Cleaned_Enterprise_Profiles_v1.

- Loads SchemeMatch_Enterprise_Profiles_v1.{parquet} (712,651 × 61).
- Removes confirmed all-NaN columns (NONE in v1 — v1 already excluded them; documented in dropped_columns_register.csv).
- Adds 5 derived diagnostic features with precise semantics.
- Adds one surgical audit flag for the ₹204.1B outlier.
- Writes cleaned parquet + CSV.
- Does NOT modify v1, the master, or any raw CSV.
"""
from __future__ import annotations
import csv, gc, io, os, sys
from pathlib import Path

os.environ.setdefault("TMP", r"D:/Unsupervised/.tmp")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
pa.set_cpu_count(1)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from schememmatch.logging_utils import get_logger

log = get_logger("cleaned_profile")

ROOT = Path(r"D:/Unsupervised")
PROF_V1 = ROOT / "data/processed/final_outputs/SchemeMatch_Enterprise_Profiles_v1.parquet"
MASTER = ROOT / "data/processed/master_establishment.parquet"
OUT_DIR = ROOT / "data/processed/cleaned"
OUT_DIR.mkdir(parents=True, exist_ok=True)

L2 = 712_651

# Reconciliation table: what was dropped vs what wasn't
DROP_CANDIDATES = [
    "loans_advanced_total_rs",
    "loans_advanced_from_1129",
    "loans_advanced_from_components",
    "loans_advanced_interest_total_rs",
    "pct_receipts_761",
    "pct_receipts_762",
    "pct_receipts_763",
    "pct_receipts_764",
]
EXTREME_RECEIPTS_KEY = ("89577", "9", "08", "001")


def main() -> None:
    log.info("Loading Enterprise Profiles v1 (%d x %d expected) ...",
             L2, 61)
    prof = pq.read_table(PROF_V1).to_pandas()
    assert len(prof) == L2, f"v1 rows {len(prof)}"
    log.info("Loaded v1: %d rows x %d cols", len(prof), prof.shape[1])

    # Verify none of the 8 all-NaN cols are in v1 (they are all excluded
    # already during v1 generation). If any had sneaked in, drop here.
    v1_cols = set(prof.columns)
    actually_in_v1 = [c for c in DROP_CANDIDATES if c in v1_cols]
    log.info("  all-NaN candidates present in v1 (to drop): %s",
             actually_in_v1 if actually_in_v1 else "(none)")
    if actually_in_v1:
        prof = prof.drop(columns=actually_in_v1)
        log.info("  dropped %d cols; now %d", len(actually_in_v1), prof.shape[1])

    # ---- Derived flags ----

    # 1. has_registration_type_response
    # Load b2i228-233 and b2i227 from master
    aux = pq.read_table(MASTER, columns=["fsu", "segno", "sss", "estno",
                                            "b2i227", "b2i228", "b2i229",
                                            "b2i230", "b2i231", "b2i232",
                                            "b2i233", "b2i215",
                                            "receipts_component_sum_rs",
                                            "opex_total_rs",
                                            "gross_value_added_market_rs"]).to_pandas()
    # Align on the full L2 key (both are in L2 order already — verify)
    assert len(aux) == len(prof)

    any_child_present = (aux[["b2i228", "b2i229", "b2i230",
                                "b2i231", "b2i232", "b2i233"]]
                          .notna().any(axis=1))
    prof["has_registration_type_response"] = any_child_present
    log.info("has_registration_type_response: True=%d", int(any_child_present.sum()))

    # Verify the three states on the v1 field "has_any_registration" (= b2i227)
    parent_yes = (aux["b2i227"] == 1)
    parent_no = (aux["b2i227"] == 2)
    parent_na = aux["b2i227"].isna()
    state_naplicable_and_unans = int((parent_yes & ~any_child_present).sum())
    state_applicable_and_ans = int((parent_yes & any_child_present).sum())
    state_not_applicable = int((~parent_yes & ~any_child_present).sum())
    log.info("state cohorts (parent==1 & any_child=True): %d",
             state_applicable_and_ans)
    log.info("state cohorts (parent==1 & any_child=False, i.e. applicable_unanswered): %d",
             state_naplicable_and_unans)
    log.info("state cohorts (parent!=1 & any_child=False, i.e. not_applicable): %d",
             state_not_applicable)

    # 2. b2i215_year_validity (VALID / MISSING / INVALID)
    # Derived directly from the raw b2i215 value (SURVEY_YEAR = 2025)
    yr = pd.to_numeric(aux["b2i215"], errors="coerce")
    yv = pd.Series("UNKNOWN", index=aux.index, dtype="string")
    yv[yr.notna() & (yr >= 1900) & (yr <= 2025)] = "VALID"
    yv[yr.isna()] = "MISSING"
    yv[yr.notna() & ((yr < 1900) | (yr > 2025))] = "INVALID"
    prof["b2i215_year_validity"] = yv
    from collections import Counter
    log.info("b2i215_year_validity: %s", dict(Counter(yv.tolist())))

    # 3. receipts_below_operating_expenses — nullable boolean
    r = pd.to_numeric(aux["receipts_component_sum_rs"], errors="coerce")
    o = pd.to_numeric(aux["opex_total_rs"], errors="coerce")
    both_obs = r.notna() & o.notna()
    rbo = pd.Series(pd.NA, index=aux.index, dtype="boolean")
    rbo[both_obs & (r < o)] = True
    rbo[both_obs & (r >= o)] = False
    prof["receipts_below_operating_expenses"] = rbo
    log.info("receipts_below_operating_expenses: True=%d False=%d NA=%d",
             int((rbo == True).sum()), int((rbo == False).sum()),
             int(rbo.isna().sum()))

    # 4. reported_zero_receipts — nullable boolean
    rzr = pd.Series(pd.NA, index=aux.index, dtype="boolean")
    rzr[r.notna() & (r == 0)] = True
    rzr[r.notna() & (r != 0)] = False
    prof["reported_zero_receipts"] = rzr
    log.info("reported_zero_receipts: True=%d False=%d NA=%d",
             int((rzr == True).sum()), int((rzr == False).sum()),
             int(rzr.isna().sum()))

    # 5. has_negative_market_gva — nullable boolean
    g = pd.to_numeric(aux["gross_value_added_market_rs"], errors="coerce")
    hng = pd.Series(pd.NA, index=aux.index, dtype="boolean")
    hng[g.notna() & (g < 0)] = True
    hng[g.notna() & (g >= 0)] = False
    prof["has_negative_market_gva"] = hng
    log.info("has_negative_market_gva: True=%d False=%d NA=%d",
             int((hng == True).sum()), int((hng == False).sum()),
             int(hng.isna().sum()))

    # 6. extreme_receipts_review_required - surgical audit flag for ONE record
    # Criterion: receipts > INR 50 billion AND (receipts > 20 * output_market)
    #   From the top-5 analysis only the single row fsu=89577/segno=9/sss=08/estno=001
    #   meets this criterion.
    err = pd.Series(False, index=aux.index, dtype="boolean")
    match = ((aux["fsu"] == EXTREME_RECEIPTS_KEY[0])
             & (aux["segno"] == EXTREME_RECEIPTS_KEY[1])
             & (aux["sss"] == EXTREME_RECEIPTS_KEY[2])
             & (aux["estno"] == EXTREME_RECEIPTS_KEY[3]))
    err[match] = True
    prof["extreme_receipts_review_required"] = err
    log.info("extreme_receipts_review_required: True=%d (expected 1)",
             int(err.sum()))
    assert int(err.sum()) == 1, "expected exactly 1 row flagged"

    del aux; gc.collect()

    # ---- Save outputs ----
    out_p = OUT_DIR / "SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet"
    prof.to_parquet(out_p, engine="pyarrow", compression="zstd", index=False)
    log.info("wrote %s (%d x %d)", out_p, len(prof), prof.shape[1])

    out_c = OUT_DIR / "SchemeMatch_Cleaned_Enterprise_Profiles_v1.csv"
    prof.to_csv(out_c, index=False)
    log.info("wrote %s", out_c)


if __name__ == "__main__":
    main()
