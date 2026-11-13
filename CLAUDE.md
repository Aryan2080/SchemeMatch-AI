# SchemeMatch — Project Instructions for Claude Code

This file sets permanent, binding project-level instructions. Any skill, prompt, or generic recommendation that contradicts the rules below is overridden by this file. These rules apply to every session working in `D:\Unsupervised\` or any subdirectory.

## Project summary

SchemeMatch is an **unsupervised** machine-learning project that discovers meaningful clusters of enterprise business profiles from **ASUSE 2025** survey microdata (Government of India). Clusters will later support a separate scheme-matching and eligibility-recommendation layer. The authoritative references for this project are:

- ASUSE 2025 README (`README_ASUSE_2025.docx`)
- ASUSE 2025 Volume II survey questionnaire (`ASUSE_2025_Vol_II.pdf`)
- Official NSS ASUSE 2025 variable layout workbook (`txt2csv_asuse_2025/NSS_ASUSE_2025_Layout_mult_post.xlsx`)
- The project's verified Feature Dictionary (when available)

## Data-integrity rules (non-negotiable)

1. **Official documentation and the verified Feature Dictionary take precedence** over any generic skill recommendation, sample code, or external tutorial. When a skill says one thing and ASUSE documentation says another, ASUSE wins.
2. **Preserve raw data.** The files under `CSV_ASUSE2025/` are read-only inputs. Never modify them. All derivatives go to `data/interim/` or `data/processed/`.
3. **Preserve original identifiers.** Composite establishment keys (`fsu`, `segno`, `sss`, `estno`) and admin codes (`sch`, `sec`, `nssreg`, `dist`, `strm`, `sstrm`, `subrnd`, `sro`) stay as the exact strings from the raw file.
4. **Never cast composite identifiers to integers.** Integer casting destroys leading zeros. IDs and admin codes are always loaded and stored as `string` dtype.
5. **Distinguish numeric measurements from numeric categorical codes.** A column like NIC code, ownership code, or enterprise type is a label, not a quantity. Never run arithmetic, scaling, correlation, or distance on a nominal code column. Numeric categorical codes are categoricals that happen to be written as digits.
6. **Never automatically impute missing values.** No `fillna(mean)`, no `fillna(median)`, no `fillna(mode)`, no `SimpleImputer`, no `KNNImputer`, no forward-fill as a default behavior. Every imputation must have a documented, variable-specific justification.
7. **Never replace missing loans or missing assets with zero.** A null value in L11 (fixed assets) or L12 (outstanding loans) means "not reported" or "skipped per survey logic," not "the establishment has zero." Treat these as NaN and preserve them.
8. **Never clip, winsorize, or delete unusual records as a default.** Outliers may be legitimate high-value establishments. Flag and investigate first; any removal requires written justification tied to a specific, documented data-quality defect.
9. **Preserve the survey multiplier (`mlt`) separately** from clustering input features. `mlt` is a weight; it is not a feature. Clustering distance computation must not see it.
10. **Use survey-weighted methods for population-level statistical claims.** When reporting population means, proportions, totals, or confidence intervals, use methods that respect the complex survey design (e.g. `statsmodels.stats.weightstats`, or an equivalent weighted estimator). Sample-level diagnostics may be unweighted; label them clearly.
11. **Do not assume multiplying any statistic by `mlt` makes it survey-design-correct.** Weighted means, variances, and standard errors each require their own formula. Scalar multiplication is not a substitute for a weighted estimator, and ignores clustering and stratification.
12. **Do not label-encode nominal categories.** `LabelEncoder`, `OrdinalEncoder`, and casting a category to its integer index all invent an ordering that does not exist. Use one-hot encoding, target-free hashing, or domain-informed grouping. Ordinal encoding is only acceptable for genuinely ordered categoricals (e.g. education bands) with a documented ordering.
13. **Use a gender-neutral `ownership_form` as the initial clustering feature candidate.** Proprietor gender and social group are sensitive attributes and are held out of the initial clustering feature set.
14. **Exclude sensitive variables from initial clustering features.** This includes proprietor gender, social group, religion, and any other attribute covered by the project's sensitive-attribute list. Fairness audits may examine clusters against these variables post-hoc, but they are not fitted on.
15. **No cleaning, final feature selection, encoding, scaling, aggregation, or clustering without stage-specific approval.** The project is executed stage by stage: Data Audit → EDA → Data Cleaning → Preprocessing → Feature Engineering → Dataset Integration → Final Validation → (Clustering, later). Each stage requires explicit user approval before starting.
16. **Every derived feature requires a documented source, formula, unit, and missingness policy.** The documentation lives in the Feature Dictionary. A feature that is not in the dictionary is not in the clustering input.
17. **Every processing step must be reproducible and validated.** Fix random seeds, log library versions, store intermediate outputs, and write validation reports. A notebook result that cannot be regenerated from source is not a result.

## Skill-usage policy

Thirteen third-party skills are installed under `.claude/skills/`. Three of them — `exploratory-data-analysis`, `data-visualization`, and `anomaly-detection` — may be invoked automatically by Claude when relevant. The remaining ten carry `disable-model-invocation: true` and may only be invoked explicitly by the user.

Scope restriction for the auto-invocable skills:

- `exploratory-data-analysis` — profiling, summaries, distribution checks only. No cleaning or imputation.
- `data-visualization` — plot generation only. Figures go to `reports/figures/`.
- `anomaly-detection` — **identification, flagging, and investigation only.** Never automatically delete, cap, clip, winsorize, or replace flagged observations. Anomaly labels are written to a diagnostic column; the underlying data is not modified.

The 13 generic skills are educational templates. Their sample code frequently uses defaults that conflict with the rules above (e.g. imputing with the mean, label-encoding categoricals, clipping outliers, ignoring survey weights). Whenever a skill is used, the rules in this file override the skill's default code, and the override must be documented in the notebook or script that invokes the skill.

Full provenance of the installed skills and the governance configuration live in:

- `reports/audit/claude_skills_installation.md` — installation record
- `reports/audit/claude_skills_usage_policy.md` — governance and invocation policy

## Project structure (target)

```
D:\Unsupervised\
├── CSV_ASUSE2025\           read-only raw data (never modified)
├── txt2csv_asuse_2025\      source converters and the official NSS layout workbook
├── data\                    (to be created) interim/processed derivatives
├── notebooks\               (to be created) stage-numbered Jupyter notebooks
├── src\schememmatch\        (to be created) reusable Python modules
├── reports\
│   ├── audit\               data-audit and governance reports
│   ├── eda\                 (to be created) EDA summaries
│   └── figures\             (to be created) saved plots
├── logs\                    (to be created) run logs
├── .claude\
│   └── skills\              project-level skills (13 installed)
└── CLAUDE.md                this file
```

## Session discipline

- Work incrementally. Propose, wait for approval, then implement.
- Confirm before any action that modifies, deletes, or renames data, notebooks, or audit reports.
- Never run sample/scaffold scripts bundled with third-party skills.
- Do not install additional Python packages without user approval.
- Do not grant additional Claude-tool permissions automatically.
