# L2 EDA — Findings & interpretation

- Rows: **712,651**, Columns: **60**
- Memory footprint (in-memory): **~818 MB** (with safe string dtypes for identifiers)
- Column groups (from the EDA notebook): numerical=5, categorical=41, identifier=13, weight=1

## Integrity
- Full-row duplicates: **0**
- Composite-key duplicates on `(fsu, segno, sss, estno)`: **0**
- L2 is 1 row per establishment, confirmed.
- **Cross-table anomaly (see `reports/audit/key_integrity.md`):** the L6 receipts table contains 729,054 unique composite keys — 16,403 **more** than L2 has establishments. Widening the key with `sch` and `sec` does not change this. Join strategy and this orphan-key population must be re-examined before auxiliary-table aggregation.

## Missingness
- Columns with any missing values: **25 / 60**
- Missingness is overwhelmingly **structural** (questionnaire skip-logic). Examples: `b2i221` (export route) 99.97% missing because only exporters answer; `b2i210` (NPISH flag) 99.37% missing because it is asked only when `b2i209 = 1`.

Top 10 missing columns:

| column | % missing | n_missing |
|---|---:|---:|
| `b2i221` | 99.97 | 712,454 |
| `b2i243` | 99.64 | 710,101 |
| `b2c238` | 99.54 | 709,345 |
| `b2i210` | 99.37 | 708,193 |
| `b2i237` | 97.63 | 695,755 |
| `b2i241` | 96.91 | 690,619 |
| `b2i240` | 96.91 | 690,619 |
| `b2i203a` | 96.28 | 686,115 |
| `b2i203b` | 96.28 | 686,115 |
| `b2i226` | 92.08 | 656,207 |

**Rule 2 / Rule 3 reminder:** these NaNs must be preserved as-is. They encode *question not applicable*, not zero.

## Constant / near-constant columns
- `sch` (n_unique=1) — administrative; safe to drop in cleaning.
- `level` (n_unique=1) — administrative; safe to drop in cleaning.

## Numerical candidates — sanity
L2 carries only 5 numerical candidate variables; 4 of them are NIC code numbers (`b2i202a/b` and `b2i203a/b`), which are **categorical identifiers** disguised as integers and will be re-typed to `category` dtype in cleaning.

| column | min | median | max | skew | n_missing |
|---|---:|---:|---:|---:|---:|
| `b2i202a` | 1.0 | 49.0 | 96.0 | 0.02 | 0 |
| `b2i202b` | 1632.0 | 49219.0 | 96999.0 | 0.02 | 0 |
| `b2i203a` | 10.0 | 47.0 | 96.0 | -0.03 | 686115 |
| `b2i203b` | 10101.0 | 47737.0 | 96999.0 | -0.03 | 686115 |
| `b2i215` | 0.0 | 2018.0 | 2026.0 | -90.76 | 2135 |

`b2i215` (year of initial operation) has impossible values: min=0 and heavy negative skew (−90.8). 2,135 rows are NaN and additional zero-year rows exist. This column needs an explicit cleaning rule (set 0 → NaN; flag any year before 1900 or after the survey year as suspect).

## Feature-type observation
- Numerical signal in L2 is almost absent. Continuous clustering features must come from the auxiliary tables (L6 receipts, L9 employment headcounts, L11 fixed-asset values, L12 outstanding-loan values).
- L2 contributes **categorical profile features**: ownership type, premises/location, operation nature, hours/months operated, computer/internet use, registrations, services provided, export status, education level, and the NIC business-activity codes.

## Flags for the next stage
- Identifier columns held out of feature engineering per Rule 5: ['fsu', 'sch', 'sec', 'nssreg', 'dist', 'strm', 'sstrm', 'subrnd', 'sro', 'segno', 'sss', 'estno', 'level']
- Sensitive attributes held out of the initial clustering feature set per Rule 6: ['b2i207', 'b2i204']
  - `b2i207` = *social group of owner / major partner* (questionnaire item 207).
  - `b2i204` = *type of ownership* — standard NSS ownership codes split proprietary establishments into male-run and female-run categories, so this column encodes gender implicitly. Treated as sensitive pending Vol II code verification; if the codes allow it, a gender-free re-encoding (proprietary vs. partnership vs. SHG vs. coop vs. other) may be introduced as a sanitised feature.
- `mlt` retained as weight only (Rule 7).
- `b2i215` (year of initial operation) requires a cleaning rule for zero-year values.
- Only 5 numerical candidates in L2 — most are categorical codes disguised as integers (NIC codes). Continuous features must come from auxiliary tables (L6/L9/L11/L12).
- 25 of 60 columns carry missingness; most of it is structural (skip-logic). Cleaning must preserve NaNs and introduce explicit 'not applicable' indicator features where downstream models need them, rather than silent fills.
- Constant columns (`sch`, `level`) are administrative and will be dropped in cleaning.
- Follow-up required: Vol II code verification for `b2i204` ownership codes, and a dedicated cross-table key-integrity audit before auxiliary-table EDA.
