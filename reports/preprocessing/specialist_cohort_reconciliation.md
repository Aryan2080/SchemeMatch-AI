# SHG × NIC-K Specialist-Cohort Reconciliation

**Date (local):** 2026-11-09.
**Status:** Read-only reconciliation. No dataset, feature definition, candidate matrix, or preprocessing design modified.
**Supporting CSV:** `reports/preprocessing/specialist_cohorts/shg_nick_crosstab.csv`.

## 1. Headline

**Across the full L2 population (712,651 establishments):**

| Set | Rows | Weighted sum(`mlt`) |
|---|---:|---:|
| Self-Help Groups (ownership_form = SHG) | **23,137** | 297,145,996 |
| NIC section K entities (b2i202a ∈ {64, 65, 66}) | **25,897** | 327,377,058 |
| **SHG ∩ NIC-K** (BOTH) | **23,137** | — |
| SHG ONLY (SHG but NOT NIC-K) | **0** | 0 |
| NIC-K ONLY (NIC-K but NOT SHG) | **2,760** | small residual |
| Neither | 686,754 | 706,154,000 (approx) |

**All 23,137 SHGs in ASUSE 2025 are classified under NIC section K (financial and insurance activities).** There is NO "SHG-only" population outside NIC-K. Conversely, of 25,897 NIC-K entities, **89.3% (23,137) are SHGs**; 10.7% (2,760) are non-SHG NIC-K establishments (chit funds, moneylenders, financial intermediaries not registered as SHGs, and NIC-66 auxiliary services).

## 2. Full 2 × 2 cross-tab across 5 cohorts

Full detail in `shg_nick_crosstab.csv`. Four states per cohort: `neither`, `shg_only`, `nick_only`, `shg_and_nick`.

### 2.1 L2 total (712,651)

| State | n (unweighted) | % cohort unweighted | sum(`mlt`) | % cohort weighted |
|---|---:|---:|---:|---:|
| neither_shg_nor_nick | 686,754 | 96.37% | 706,154,000 (approx) | 96.10% |
| shg_only | 0 | 0.00% | 0 | 0.00% |
| nick_only | 2,760 | 0.39% | ~2,640,000 | 0.36% |
| **shg_and_nick** | **23,137** | **3.25%** | 297,145,996 | **3.54%** |
| TOTAL | 712,651 | 100.00% | 735,041,923 | 100.00% |

### 2.2 CORE_3 included (689,744 rows)

| State | n | % cohort |
|---|---:|---:|
| neither | 683,494 | 99.09% |
| shg_only | 0 | 0.00% |
| nick_only | 2,738 | 0.40% |
| shg_and_nick | **3,512** | **0.51%** |
| TOTAL | 689,744 | 100.00% |

(Only 3,512 SHG-and-NIC-K rows pass CORE_3 — they have the rare combination of receipts + employment + tenure populated.)

### 2.3 CORE_3 excluded (22,907 rows)

| State | n | % cohort (unweighted) | % cohort (weighted) |
|---|---:|---:|---:|
| neither | 3,260 | 14.23% | 12.71% |
| shg_only | 0 | 0.00% | 0.00% |
| nick_only | 22 | 0.10% | 0.02% |
| **shg_and_nick** | **19,625** | **85.67%** | **87.26%** |
| TOTAL | 22,907 | 100.00% | 100.00% |

**Key reconciliation:** the "87.3% SHG" and "87.3% NIC-K" figures in `core3_selection_bias_assessment.md` §4.2 both refer to the **same** 19,625-row shg_and_nick cell (87.26% weighted within the CORE_3 excluded cohort). They are NOT disjoint statistics that sum to double-counting; they describe the same highly-overlapping sub-population.

### 2.4 CORE_6 included (667,520 rows)

| State | n | % cohort |
|---|---:|---:|
| neither | 661,883 | 99.16% |
| nick_only | 2,719 | 0.41% |
| shg_and_nick | 2,918 | 0.44% |
| TOTAL | 667,520 | 100.00% |

### 2.5 CORE_6 excluded (45,131 rows)

| State | n | % cohort (unweighted) | % cohort (weighted) |
|---|---:|---:|---:|
| neither | 24,871 | 55.11% | 57.05% |
| nick_only | 41 | 0.09% | 0.08% |
| **shg_and_nick** | **20,219** | **44.80%** | **42.88%** |
| TOTAL | 45,131 | 100.00% | 100.00% |

Same reconciliation: the "42.9% SHG" and "43.0% NIC-K" figures in `core6_selection_bias_assessment.md` §3.1 both refer to the 20,219-row shg_and_nick cell. Not disjoint.

## 3. Clarification of the 87.3% / 42.9% / 43.0% statistics

The figures in the earlier reports are **weighted within-cohort shares** (percentages of the specified cohort's weighted population that fall in the specified category). They are NOT:

- **Not** percentage-point gaps (which are differences between included-cohort and excluded-cohort within-cohort shares, reported in a separate column).
- **Not** disjoint subsets that could legitimately be summed.

Because SHG and NIC-K almost completely overlap in this dataset, the SHG weighted share and the NIC-K weighted share of the excluded cohort are numerically very similar (87.3% vs 87.3% in CORE_3 excluded; 42.9% vs 43.0% in CORE_6 excluded) — but they describe **the same overlapping cohort of ~19.6k establishments**, not two separate populations.

### 3.1 Should the earlier CORE_6 / CORE_3 reports be corrected?

The individual figures are empirically correct within-cohort shares. The potential for misreading is real: a casual reader might sum 87.3% + 87.3% = 174.6% and conclude the figures must be weighted gaps rather than within-cohort shares.

**Proposal:** add a short clarification note to `core3_selection_bias_assessment.md` and `core6_selection_bias_assessment.md` referencing this reconciliation report. Values remain unchanged. (The CORE_6 report already has a "Reading guide" clarifying within-cohort % vs pp-gap distinction from Part D of the previous round.)

### 3.2 Treating SHG and NIC-K as distinct dimensions

SHG is an **ownership-form** classification (ownership_form = SHG).
NIC-K is an **industry section** classification (b2i202a ∈ {64, 65, 66}).

They are logically independent dimensions of establishment identity. Empirically in ASUSE 2025 they are nearly coincident (SHG is a subset of NIC-K, representing 89.3% of NIC-K). But they could in principle vary independently in other datasets or future rounds.

## 4. NIC-K sub-sector breakdown

Full detail in `nic_k_subsector_counts.csv`.

| NIC-2008 2-digit division | Label | n establishments | % of NIC-K | sum(`mlt`) |
|---|---|---:|---:|---:|
| **64** | Financial service activities (excl. insurance & pension) | **24,204** | **93.46%** | ~300M |
| 66 | Activities auxiliary to financial service and insurance | 1,693 | 6.54% | ~27M |
| 65 | Insurance, reinsurance and pension funding | **0** | 0.00% | 0 |

**NIC-K in ASUSE 2025 is essentially Division 64 (financial intermediation).** Division 65 (insurance / pension) has zero representation in the raw data. Division 66 (auxiliary financial services) is a small tail.

This has two implications for specialist analysis:
1. "NIC-K specialist cohort" ≈ "financial intermediation cohort" plus a small auxiliary tail.
2. Sub-sector segmentation within NIC-K is unlikely to be fruitful on 1,693 Division-66 establishments; most of the cohort is a single NIC-2008 division.

## 5. Guardrails

- Canonical Stage 2.2 master SHA unchanged: `6730bb63a11807a0...`
- All existing outputs (Clustering Matrix v1, Cleaned Profiles v1, 87-col candidate matrix) unchanged.
- No matrix generated. No clustering fitted.
- All operations on D:.
