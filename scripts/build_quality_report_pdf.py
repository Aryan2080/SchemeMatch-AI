"""Generate SchemeMatch Data Quality Report v1 (PDF).

Uses matplotlib PdfPages (no extra deps) to assemble a multi-page PDF with
tables and charts. Thirteen sections per authorization §5.
"""
from __future__ import annotations
import io, json, os, sys
from pathlib import Path

os.environ.setdefault("TMP", r"D:/Unsupervised/.tmp")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

ROOT = Path(r"D:/Unsupervised")
PDF_OUT = ROOT / "reports/final_outputs/SchemeMatch_Data_Quality_Report_v1.pdf"
PDF_OUT.parent.mkdir(parents=True, exist_ok=True)

NUM_CSV = ROOT / "reports/feature_selection/numerical_quality.csv"
CAT_CSV = ROOT / "reports/feature_selection/categorical_quality.csv"
INV_CSV = ROOT / "reports/feature_selection/feature_inventory.csv"
MFEST   = ROOT / "data/processed/final_outputs/feature_manifest_v1.csv"
SCALER  = ROOT / "data/processed/final_outputs/scaler_params.json"
RUN     = ROOT / "data/processed/final_outputs/run_summary.json"


def page_text(pdf, title: str, body_lines: list[str], footer: str = ""):
    fig = plt.figure(figsize=(8.27, 11.69))
    fig.suptitle(title, fontsize=14, fontweight="bold", y=0.96)
    text = "\n".join(body_lines)
    plt.figtext(0.08, 0.90, text, fontsize=9, va="top", family="monospace", wrap=True)
    if footer:
        plt.figtext(0.08, 0.04, footer, fontsize=8, va="bottom", color="gray")
    plt.axis("off")
    pdf.savefig(fig); plt.close(fig)


def page_table(pdf, title: str, df: pd.DataFrame, max_rows: int = 40):
    fig, ax = plt.subplots(figsize=(11, 8.5))
    ax.axis("off")
    ax.set_title(title, fontsize=12, fontweight="bold", loc="left")
    if len(df) > max_rows:
        df = df.head(max_rows)
    cell_text = df.astype(str).values
    tbl = ax.table(cellText=cell_text, colLabels=list(df.columns),
                     cellLoc="left", loc="center")
    tbl.auto_set_font_size(False); tbl.set_fontsize(7)
    tbl.scale(1, 1.2)
    for i, col in enumerate(df.columns):
        tbl.auto_set_column_width(i)
    pdf.savefig(fig); plt.close(fig)


def page_bar(pdf, title: str, labels, values, xlabel="", ylabel="count"):
    fig, ax = plt.subplots(figsize=(11, 7))
    ax.bar(range(len(labels)), values, color="#3b7cb7")
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=45, ha="right", fontsize=8)
    ax.set_title(title, fontsize=12, fontweight="bold", loc="left")
    ax.set_xlabel(xlabel); ax.set_ylabel(ylabel)
    ax.grid(True, axis="y", alpha=0.3)
    plt.tight_layout()
    pdf.savefig(fig); plt.close(fig)


def page_hist(pdf, title: str, values, bins=50, xlabel="", log_scale=False):
    fig, ax = plt.subplots(figsize=(11, 7))
    ax.hist(values, bins=bins, color="#3b7cb7", edgecolor="white")
    if log_scale:
        ax.set_yscale("log")
    ax.set_title(title, fontsize=12, fontweight="bold", loc="left")
    ax.set_xlabel(xlabel); ax.set_ylabel("count (log)" if log_scale else "count")
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    pdf.savefig(fig); plt.close(fig)


# Load artefacts
num_q = pd.read_csv(NUM_CSV)
cat_q = pd.read_csv(CAT_CSV)
inv = pd.read_csv(INV_CSV)
manifest = pd.read_csv(MFEST)
scaler = json.loads(SCALER.read_text()) if SCALER.exists() else {}
run = json.loads(RUN.read_text()) if RUN.exists() else {}

with PdfPages(PDF_OUT) as pdf:
    # ---- Page 1 — Title + project overview
    page_text(pdf, "SchemeMatch — Data Quality Report (v1)", [
        "Project: SchemeMatch — unsupervised clustering of ASUSE 2025 establishment",
        "profiles to support scheme-matching and eligibility recommendation.",
        "",
        "Scope of this report (authorization §5, 13 sections):",
        "  1. Project and dataset overview",
        "  2. Data source and integration methodology",
        "  3. Establishment population and dimensions",
        "  4. Feature inventory and eligibility methodology",
        "  5. Missingness analysis",
        "  6. Numerical feature distributions",
        "  7. Categorical feature distributions",
        "  8. Feature-selection decisions",
        "  9. Transformation and encoding details",
        " 10. Scaling strategy",
        " 11. Feature-family weighting",
        " 12. Validation results and limitations",
        " 13. Final output dataset descriptions",
        "",
        f"Date (local): 2026-11-09",
        f"Random seed: {run.get('random_seed', 'n/a')}",
        f"Canonical source: data/processed/master_establishment.parquet",
        f"                  SHA-256: 6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4",
    ], footer="SchemeMatch final outputs v1")

    # ---- Page 2 — Source and integration methodology
    page_text(pdf, "2. Data source and integration methodology", [
        "ASUSE 2025 (Annual Survey of Unincorporated Sector Enterprises) — Government of India,",
        "NSS 82nd round. Raw CSVs under CSV_ASUSE2025/ (16 files, 1.78 GB total;",
        "SHA-256 baseline at reports/validation/raw_csv_sha256_baseline.csv). Raw files",
        "are read-only; integrity re-verified before the final run.",
        "",
        "Stage lineage:",
        "  Stage 2   Aggregate L5, L6, L7, L8, L9, L10, L11, L12, L15; join to L2 base",
        "            via composite key (fsu, segno, sss, estno). 712,651 rows x 199 cols.",
        "            L6 orphan rows (32,806) preserved separately.",
        "  Stage 2.1 L8 item 771 renamed to taxes_on_production_rs (per Vol II p.33).",
        "            L11 component set corrected to {1002..1012} (Vol II formula",
        "            1019 = sum(1002..1012) verified exact on 698,188 reporters).",
        "            fixed_assets_depreciation_rs removed (items 1011/1012 are CWIP",
        "            and land improvement, not depreciation).",
        "  Stage 2.2 Added fixed_assets_land_net_additions_rs (item 1001 b10c5, 6,140",
        "            reporters, 0.86% coverage). Promoted as canonical on 2026-11-09.",
        "  Stage 3   Structural integrity + correctness + CLAUDE.md rules + lineage",
        "            spot-checks (23 spot checks) + isolated reproducibility rebuild.",
        "  Stage 4   Feature inventory + quality analysis + feature selection (§5",
        "            decisions) + preprocessing design (log1p, signed_log1p, sqrt,",
        "            one-hot, NIC-2008 A-U, 14-to-5 activity groups).",
        "",
        "No raw CSV was ever modified; SHA baseline matches throughout.",
    ])

    # ---- Page 3 — Population + dimensions
    page_text(pdf, "3. Establishment population and dimensions", [
        "L2 establishment population:       712,651 (full population)",
        "Composite key (string dtype):      fsu(5) + segno(1) + sss(2) + estno(3)",
        "",
        "Canonical Stage 2.2 master:        712,651 x 200 columns",
        "Enterprise Profiles v1:            712,651 x 61 columns",
        "Clustering Matrix v1:              712,651 x 87 columns",
        "Entity Key v1:                     712,651 rows",
        "",
        "Source table rows aggregated into the master:",
        "  L2 base:      712,651 establishments",
        "  L3 1:1:       712,651",
        "  L5 opex:      694,236 (97.4%)",
        "  L6 receipts:  712,651 (100%; 32,806 orphan rows preserved separately)",
        "  L7 other:     111,442 (15.6%)",
        "  L8 GVA/NVA:   712,651 (100%; 708,177 market + 4,474 non-market)",
        "  L9 emp:       712,651 (100%)",
        "  L10 comp:     196,650 (27.6%)",
        "  L11 assets:   699,189 (98.1%)",
        "  L12 loans:    74,241  (10.4%)",
        "  L15 ICT:      321,855 (45.2%)",
    ])

    # ---- Page 4 — Feature inventory
    counts = inv["eligibility"].value_counts()
    page_bar(pdf, "4. Feature inventory — eligibility distribution (200 master columns)",
             counts.index.tolist(), counts.values.tolist(),
             xlabel="eligibility", ylabel="column count")

    # ---- Page 5 — Role distribution
    role_counts = inv["role"].value_counts().head(15)
    page_bar(pdf, "4. Feature inventory — role distribution (top 15 roles)",
             role_counts.index.tolist(), role_counts.values.tolist(),
             xlabel="role", ylabel="column count")

    # ---- Page 6 — Missingness overview
    top_missing = inv.sort_values("pct_missing", ascending=False).head(20)
    page_bar(pdf, "5. Missingness — top 20 features by %NaN",
             top_missing["column"].tolist(),
             top_missing["pct_missing"].astype(float).tolist(),
             xlabel="column", ylabel="% NaN")

    # ---- Page 7 — Missingness table detail
    miss_table = inv[["column", "source_layer", "pct_missing"]].sort_values(
        "pct_missing", ascending=False).head(25).reset_index(drop=True)
    page_table(pdf, "5. Missingness — top 25 features (detail)", miss_table, max_rows=25)

    # ---- Page 8 — Numerical distributions (headline table)
    key_nums = num_q[num_q["column"].isin([
        "opex_total_rs", "receipts_component_sum_rs",
        "gross_value_added_market_rs", "employment_total_headcount",
        "compensation_total_rs", "fixed_assets_owned_market_value_rs",
        "fixed_assets_hired_market_value_rs",
        "fixed_assets_net_additions_owned_rs",
        "outstanding_loan_total_rs", "tenure_under_current_owner_at_location",
    ])][["column", "pct_missing", "n_zero", "n_negative", "min",
          "median", "p95", "p99", "max", "skew"]].reset_index(drop=True)
    page_table(pdf, "6. Numerical distributions — headline (quantiles, skew, zeros, negatives)",
                key_nums)

    # ---- Page 9 — Numerical distributions (histogram of log1p(opex))
    try:
        import pyarrow.parquet as pq
        a = pq.read_table(
            r"D:/Unsupervised/data/processed/final_outputs/SchemeMatch_Clustering_Matrix_v1.parquet",
            columns=["opex_total_rs_log1p_scaled"]).column(0).to_pandas().dropna()
        page_hist(pdf, "6. Distribution of opex_total_rs_log1p_scaled (RobustScaler)",
                  a.values, bins=80,
                  xlabel="opex_total_rs_log1p_scaled (RobustScaler: (x - median)/IQR)")
    except Exception as e:
        page_text(pdf, "6. Distribution of opex_total_rs_log1p_scaled",
                   [f"(histogram skipped: {e})"])

    # ---- Page 10 — Categorical distributions
    cat_table = cat_q[["column", "n_unique", "pct_missing",
                        "rare_cats_below_1pct"]].sort_values(
                            "n_unique", ascending=False).head(25).reset_index(drop=True)
    page_table(pdf, "7. Categorical distributions — top 25 by cardinality", cat_table)

    # ---- Page 11 — Feature-selection decisions
    page_text(pdf, "8. Feature-selection decisions", [
        "General-population clustering matrix construction:",
        "",
        "CORE NUMERICAL (scaled via RobustScaler on NON-NULL population)",
        "  opex_total_rs                    -> log1p -> scaled",
        "  receipts_component_sum_rs        -> log1p -> scaled",
        "  gross_value_added_market_rs      -> signed_log1p -> scaled  (280 negatives preserved)",
        "  employment_total_headcount       -> log1p -> scaled",
        "  fixed_assets_owned_market_value_rs -> log1p -> scaled",
        "  tenure                           -> sqrt -> scaled  (raw omitted; §3.A)",
        "",
        "CONDITIONAL NUMERICAL (NaN preserved)",
        "  fixed_assets_hired_market_value_rs      -> log1p -> scaled",
        "  fixed_assets_net_additions_owned_rs     -> signed_log1p -> scaled",
        "",
        "OPERATIONAL NUMERICAL",
        "  b2i208 count_other_activities    -> log1p -> scaled",
        "  b2i217 months_operated           -> identity -> scaled",
        "  b2i218 hours_per_day             -> identity -> scaled",
        "",
        "SECTOR REPRESENTATION (one chosen, per §3.B)",
        "  NIC-2008 section (A-U one-hot)   -> 21 columns  [CHOSEN]",
        "  Activity groups (5 multi-hot)    -> EXCLUDED from clustering (kept in Profiles)",
        "  Raw activity flags (14)           -> EXCLUDED from clustering (kept in Profiles)",
        "",
        "STRUCTURAL + BINARY",
        "  ownership_form (7 one-hot)",
        "  is_exporter, is_hired_worker_establishment, audited_books,",
        "  has_any_registration, uses_computer (b2i222), uses_internet (b2i223)",
        "  Plus one-hot of b2i201, 209, 211, 213, 216, 219, 222, 223, 227,",
        "  b2i210 (NPISH conditional), b2i212 (location), b2i228-233 (registrations)",
        "",
        "EXCLUDED",
        "  Sensitive: b2i204, b2i205, b2i206, b2i207  (Rule 14; preserved in master only)",
        "  Identifiers: fsu, segno, sss, estno  (Entity Key file instead)",
        "  Survey weight mlt  (Rule 9; preserved in Profiles)",
        "  Audit columns, record-presence booleans, L12 Block 11.1 (empty)",
        "  Low-coverage specialist: compensation, outstanding loan, non-market NVA,",
        "    land net additions -> each in its own specialist matrix",
    ])

    # ---- Page 12 — Transformations
    page_text(pdf, "9. Transformation and encoding details", [
        "Transforms (preserve NaN):",
        "  log1p(x)             non-negative monetary & counts (asserts x >= 0)",
        "  sign(x)*log1p(|x|)   signed_log1p for columns with legitimate negatives",
        "  sqrt(x)              tenure (gentler than log on a bounded 0-125 domain)",
        "  identity             months, hours (already bounded discrete)",
        "",
        "Encodings:",
        "  One-hot              nominal categoricals (fixed category list; NaN -> all-zero;",
        "                       no synthetic _missing column by default)",
        "  Multi-hot            activity groups (5 derived from 14 raw flags)",
        "  Int8 {0,1,NA}        binary indicators; NA preserved",
        "  Alphabet A-U         NIC-2008 2-digit-division -> alphabetical-section crosswalk",
        "                       (official CSO NIC-2008 hierarchy)",
        "",
        "No label-encoding of nominal categories anywhere (Rule 12).",
        "No auto-imputation; no zero-fill of loans / assets / compensation NaN (Rules 6/7).",
    ])

    # ---- Page 13 — Scaling strategy
    page_text(pdf, "10. Scaling strategy", [
        "Chosen scaler for continuous numerical features: RobustScaler",
        "  Reason: post-log1p distributions still carry heavy right tails (skew 5 to 50).",
        "  StandardScaler would let a handful of large establishments compress the bulk",
        "  into a narrow range. RobustScaler (median, IQR) tolerates these without",
        "  clipping the raw outliers (which Rule 8 forbids).",
        "",
        "Fit protocol:",
        "  - median and IQR computed on the NON-NULL subset per column",
        "  - transform:  (x - median) / IQR, NaN propagates",
        "  - parameters persisted in scaler_params.json for reproducibility",
        "  - fit size per column = number of non-null rows (varies by applicability)",
        "",
        f"Number of scaled numeric columns: {len(scaler)}",
        "",
        "Non-scaled columns (kept at {0, 1, NaN}):",
        "  - All one-hot columns (NIC section, ownership_form, b2i2*)",
        "  - All binary indicators (is_exporter, b2i222, b2i223, b2i201, etc.)",
    ])

    # ---- Page 14 — Feature-family weighting
    page_text(pdf, "11. Feature-family weighting", [
        "The Clustering Matrix has 87 columns, partitioned into feature families:",
        "",
        "  Continuous numerical (scaled)           ~11 columns",
        "    (opex, receipts, GVA, employment, fixed_assets_owned/hired,",
        "     net_additions, tenure_sqrt, count_other_activities, months, hours)",
        "",
        "  Structural derived (one-hot / binary)   ~8 columns",
        "    (ownership_form, is_exporter)",
        "",
        "  Core categorical one-hots               ~21 columns",
        "    (b2i201/209/211/213/216/219/222/223/227)",
        "",
        "  Conditional categorical one-hots        ~26 columns",
        "    (b2i210, b2i212, b2i228-233)",
        "",
        "  NIC section one-hot                     ~21 columns",
        "",
        "Risk: one-hot families contain ~68 columns and continuous ~11 columns.",
        "At Euclidean distance with {0,1}-coded features, the one-hot block will",
        "dominate the distance metric by a factor of ~ sqrt(68/11) ~ 2.5x on",
        "equally-weighted inputs.",
        "",
        "Decision taken here:",
        "  - Numerical features are RobustScaler-scaled (median=0, IQR=1 scale).",
        "  - Binary indicators stay at 0/1.",
        "  - NO automatic family weighting applied at Phase 1.",
        "",
        "Recommendation to Stage 5:",
        "  - Consider down-weighting each one-hot block by 1/sqrt(k) where k is the",
        "    number of columns in the block (NIC section k=21, ownership_form k=7, etc.)",
        "  - Alternatively use a mixed-type distance (Gower) or K-prototypes that handle",
        "    categorical + numerical natively.",
    ])

    # ---- Page 15 — Validation results
    page_text(pdf, "12. Validation results and limitations", [
        "Automated tests at this final-output stage:  124 / 124 passing",
        "  Stage 2 contracts                              25 PASS",
        "  Stage 3 validation                             14 PASS",
        "  Stage 2.1 contracts                            16 PASS",
        "  Stage 2.2 contracts                            14 PASS",
        "  Stage 4 Phase 2 contracts                      31 PASS",
        "  Final-output contracts (this release)          24 PASS",
        "",
        "Canonical Stage 2.2 master SHA-256 unchanged throughout.",
        "All 16 raw ASUSE CSVs unchanged (baseline SHA re-verified at run time).",
        "",
        "Limitations still on file (documented in earlier reports):",
        "  - Conditional one-hot ambiguity on b2i228-233: 3,021 rows (0.42%)",
        "    indistinguishable between 'parent not applicable' and 'applicable",
        "    but unanswered'. Fix proposed for Stage 2.3 touch-up if Stage 5 is",
        "    sensitive to this cohort.",
        "  - Rule 2 historical immutability: no pre-Stage-2 SHA baseline exists,",
        "    so immutability is provable only going forward (since 2026-11-08).",
        "  - Education / training variables (b2i205/b2i206) are borderline-sensitive;",
        "    excluded from clustering, preserved in master for later fairness analysis.",
        "  - L12 Block 11.1 (loans advanced items 1121/1122/1129) is empty in the",
        "    raw source — loans_advanced_* features are all-NaN by design.",
        "",
        "CLUSTERING-MATRIX READINESS STATUS:",
        "  The matrix contains NaN by design (Rule 7 preservation). It is NOT",
        "  directly consumable by sklearn.cluster.KMeans or other algorithms that",
        "  require dense input. Stage 5 must either:",
        "    (a) filter rows per experiment to a cohort with complete observations",
        "        on the chosen subset of features, or",
        "    (b) use a distance metric that handles NaN (Gower), or",
        "    (c) use an NaN-tolerant clustering algorithm (HDBSCAN via custom metric).",
        "  No imputation was applied here.",
    ])

    # ---- Page 16 — Final output descriptions
    page_text(pdf, "13. Final output dataset descriptions", [
        "Produced under data/processed/final_outputs/:",
        "",
        "SchemeMatch_Enterprise_Profiles_v1  (CSV + Parquet)",
        "  712,651 rows x 61 columns.  Human-readable.",
        "  Composite key preserved for traceability.",
        "  Labelled Vol II categoricals (ownership, location, nature of operation, etc.).",
        "  Raw rupee monetary values (NaN preserved).",
        "  5 activity groups + 14 raw activity flags for interpretability.",
        "  NIC section letter + readable name.",
        "  Sensitive fields (b2i204, b2i205, b2i206, b2i207) excluded.",
        "",
        "SchemeMatch_Clustering_Matrix_v1   (CSV + Parquet)",
        "  712,651 rows x 87 columns.  Encoded + scaled.",
        "  No composite key; no mlt.",
        "  Numerical features scaled via RobustScaler (per column).",
        "  Binary / one-hot kept at {0, 1, NaN}.",
        "  NIC section as sector representation (no activity groups / raw flags).",
        "",
        "SchemeMatch_Entity_Key_v1          (CSV)",
        "  712,651 rows.  row_id, fsu, segno, sss, estno.",
        "  row_id is 0-based, sequential, matches the matrix row order exactly.",
        "",
        "feature_manifest_v1.csv",
        "  148 rows.  Per-column lineage: output, column, role, transform, scaler,",
        "  (median, iqr) where applicable.",
        "",
        "Also saved:",
        "  scaler_params.json    RobustScaler (median, IQR) per numeric column",
        "  run_summary.json      random_seed, canonical paths, elapsed time",
        "",
        "Specialist matrices (from Phase 2, kept side-by-side; NOT merged into final):",
        "  data/processed/feature_selection/candidate_matrix_hwe_compensation.parquet",
        "  data/processed/feature_selection/candidate_matrix_ict_detailed.parquet",
        "  data/processed/feature_selection/candidate_matrix_loans.parquet",
        "  data/processed/feature_selection/candidate_matrix_non_market.parquet",
    ])

    # ---- Last page — appendix: scaler params table
    if scaler:
        rows = [{"column": k, "median": round(v.get("median", 0), 3),
                  "iqr": round(v.get("iqr", 0), 3), "scaler": v.get("scaler", "")}
                for k, v in scaler.items()]
        tbl = pd.DataFrame(rows)
        page_table(pdf, "Appendix A — RobustScaler fitted parameters", tbl)

print(f"wrote {PDF_OUT}")
print(f"size: {PDF_OUT.stat().st_size:,} bytes")
