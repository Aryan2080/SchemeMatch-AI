# Claude Code Skills Installation Audit

**Project:** SchemeMatch — Beneficiary Clustering for Scheme Matching
**Installation date:** 2026-11-08
**Operator:** arayanbanda@gmail.com (via Claude Code, model: claude-opus-4-7)
**Target scope:** Project-level skills only (not global/user-level)

---

## 1. Source repository

| Field | Value |
|---|---|
| URL | https://github.com/aj-geddes/useful-ai-prompts |
| Branch | `main` |
| Commit (HEAD) | `3f5182c` — "fix: add skills/ to .prettierignore to fix CI formatting check" |
| Clone method | `git clone --depth 1` |
| Temporary location | `D:\temp\useful-ai-prompts` |
| Cloned on | 2026-11-08 |

The repository was cloned to a temporary directory **outside** the SchemeMatch project tree. Only the 13 selected skill subdirectories were copied into the project. The complete repository was **not** installed into `D:\Unsupervised\`.

---

## 2. Selected skills (13 total)

**Data Science & Analytics (9)**

1. exploratory-data-analysis
2. data-cleaning-pipeline
3. statistical-hypothesis-testing
4. correlation-analysis
5. feature-engineering
6. data-visualization
7. anomaly-detection
8. clustering-analysis
9. dimensionality-reduction

**Machine Learning & AI (4)**

10. ml-model-training
11. model-hyperparameter-tuning
12. ml-pipeline-automation
13. ml-model-explanation

---

## 3. Installation status

| # | Skill | Source path (in temp repo) | Installed path | SKILL.md | scripts/ | templates/ | Status |
|---:|---|---|---|---:|---:|---:|---|
| 1 | exploratory-data-analysis | `skills/exploratory-data-analysis/` | `D:\Unsupervised\.claude\skills\exploratory-data-analysis\` | 7168 B | 1 file | 1 file | Installed |
| 2 | data-cleaning-pipeline | `skills/data-cleaning-pipeline/` | `D:\Unsupervised\.claude\skills\data-cleaning-pipeline\` | 7363 B | 1 file | 1 file | Installed |
| 3 | statistical-hypothesis-testing | `skills/statistical-hypothesis-testing/` | `D:\Unsupervised\.claude\skills\statistical-hypothesis-testing\` | 7872 B | 1 file | 1 file | Installed |
| 4 | correlation-analysis | `skills/correlation-analysis/` | `D:\Unsupervised\.claude\skills\correlation-analysis\` | 7611 B | 1 file | 1 file | Installed |
| 5 | feature-engineering | `skills/feature-engineering/` | `D:\Unsupervised\.claude\skills\feature-engineering\` | 9361 B | 1 file | 1 file | Installed |
| 6 | data-visualization | `skills/data-visualization/` | `D:\Unsupervised\.claude\skills\data-visualization\` | 11511 B | 1 file | 1 file | Installed |
| 7 | anomaly-detection | `skills/anomaly-detection/` | `D:\Unsupervised\.claude\skills\anomaly-detection\` | 11196 B | 1 file | 1 file | Installed |
| 8 | clustering-analysis | `skills/clustering-analysis/` | `D:\Unsupervised\.claude\skills\clustering-analysis\` | 9155 B | 1 file | 1 file | Installed |
| 9 | dimensionality-reduction | `skills/dimensionality-reduction/` | `D:\Unsupervised\.claude\skills\dimensionality-reduction\` | 8624 B | 1 file | 1 file | Installed |
| 10 | ml-model-training | `skills/ml-model-training/` | `D:\Unsupervised\.claude\skills\ml-model-training\` | 8506 B | 1 file | 1 file | Installed |
| 11 | model-hyperparameter-tuning | `skills/model-hyperparameter-tuning/` | `D:\Unsupervised\.claude\skills\model-hyperparameter-tuning\` | 10328 B | 1 file | 1 file | Installed |
| 12 | ml-pipeline-automation | `skills/ml-pipeline-automation/` | `D:\Unsupervised\.claude\skills\ml-pipeline-automation\` | 13524 B | 1 file | 1 file | Installed |
| 13 | ml-model-explanation | `skills/ml-model-explanation/` | `D:\Unsupervised\.claude\skills\ml-model-explanation\` | 13243 B | 1 file | 1 file | Installed |

No existing skills were overwritten (destination directory did not exist before installation). No source skill content was modified during copy.

---

## 4. Supporting files

Every skill directory contains the same three-file layout:

- `SKILL.md` — skill definition with YAML frontmatter (`name`, `description`)
- `scripts/scaffold-analysis.sh` — identical across all 13 skills; 412 bytes
- `templates/notebook-template.py` — identical across all 13 skills; 381 bytes

**Hash verification:** MD5 of `scripts/scaffold-analysis.sh` is `259eaef5affe5bb5fe08533d7f4e1425` for every skill. MD5 of `templates/notebook-template.py` is `5b6edb828ce1f5b876c605ae0a809c4c` for every skill. Both are harmless stubs — neither is referenced by SKILL.md.

---

## 5. Security review

Static review of every SKILL.md and supporting file. Findings:

| Category | Result |
|---|---|
| Network calls (`requests`, `urllib`, `http`, sockets) | None |
| Subprocess / shell execution (`os.system`, `subprocess`, `eval`, `exec`) | None |
| Package installation commands (`pip install`, `conda install`) | None |
| File-system writes outside standard pandas `to_csv` / `savefig` to CWD | None |
| Credentials, tokens, API keys, URLs | None |
| Obfuscated or encoded payloads | None |
| External dependencies named in code | pandas, numpy, matplotlib, seaborn, scipy, scikit-learn, statsmodels, mlflow, optuna, torch, tensorflow, airflow, joblib — all mainstream, no known malicious variants |

**Notes:**

- `scripts/scaffold-analysis.sh` uses `set -euo pipefail` followed by a malformed Jekyll-style placeholder `${{1:?Usage: $0 <project_name>}}` that would cause a bash parse error. The script is non-functional as-is. Per the user's installation rules we do **not** execute these scripts; they remain in place as inert template artefacts.
- `ml-pipeline-automation/SKILL.md` references `/tmp/...` Unix paths in its illustrative code. Harmless because (a) this is Linux-style instructional text, not executed code, and (b) we do not run the sample code.
- `ml-model-training/SKILL.md` and `model-hyperparameter-tuning/SKILL.md` include illustrative `plt.savefig(...)` calls that would write PNGs to the current working directory **if executed**. They are not executed by skill discovery; they only run if a human copy-pastes the code.

**Verdict:** All 13 skills are safe to install as reference material. They introduce no executable risk to the SchemeMatch project.

---

## 6. SchemeMatch compatibility review

The installed skills are generic educational templates. Several of their default code patterns **conflict** with SchemeMatch's project-specific data-integrity rules. These must be overridden by project rules whenever a skill is invoked. Precedence: **SchemeMatch rules > generic skill code.**

### Conflicts flagged (must override skill defaults)

| Skill | Default pattern in skill | SchemeMatch rule it conflicts with | Required override |
|---|---|---|---|
| `data-cleaning-pipeline` | `SimpleImputer(strategy='median')`, `KNNImputer`, `df['category'].fillna(df['category'].mode()[0])` | Rules 2, 3 — do not auto-impute missing loans/assets as zero or any default; preserve NaN | Apply imputation only where justified, never on L11 (assets) or L12 (loans). Preserve NaN for skip-logic missings. |
| `data-cleaning-pipeline` | `df['customer_id'] = df['customer_id'].astype('int64')` | Rule 4 — preserve leading zeros in identifiers | Keep `fsu, segno, sss, estno, sch, strm, sstrm` as `string` dtype throughout. |
| `data-cleaning-pipeline` | IQR filter `df = df[(df[col] >= lower) & (df[col] <= upper)]`, `.clip(lower, upper)` | Rule 8 — do not delete genuine outliers without justification | Flag outliers, do not remove. Treat extreme values as potential high-interest enterprises. |
| `feature-engineering` | `LabelEncoder()`, `OrdinalEncoder()` on arbitrary categoricals | Rule 4, Rule 5 — never treat identifier/nominal codes as ordinal | Use `pd.get_dummies` or target-free hashing; never label-encode NIC codes, ownership codes, or composite-key fragments. |
| `feature-engineering` | `fillna(mean)`, `fillna(median)` | Rules 2, 3 | Do not auto-impute loan/asset nulls. |
| `feature-engineering` | `StandardScaler` demos applied broadly | Rule 7 (weights), Rule 6 (sensitive attrs) | Fit scalers only on retained clustering features, excluding `mlt`, social-group, and proprietor-gender columns. |
| `statistical-hypothesis-testing` | `stats.ttest_ind`, `chi2_contingency` on raw data | Rule 7 — preserve official multiplier `mlt` | Use weighted statistics (e.g. `statsmodels.stats.weightstats`) or document when unweighted stats are used and why. |
| `correlation-analysis` | `df.corr()` unweighted | Rule 7 | Report weighted and unweighted correlations side by side when `mlt` is relevant. |
| `anomaly-detection` | Isolation Forest / LOF / Z-score flagging | Rule 8 | Skill labels anomalies without removing them — compatible. Just do not auto-remove flagged rows. |
| `clustering-analysis` | k-means / DBSCAN / GMM pipelines | Rule 12 — do not begin clustering until data prep complete; Rule 6 — hold sensitive attrs out of initial features | Use as reference only. Do not invoke during Stage 1 (Data Audit → EDA → Cleaning → Preprocessing → FE → Integration → Validation). |
| `ml-model-training`, `model-hyperparameter-tuning` | Supervised classification / regression examples | SchemeMatch is unsupervised; Rule 12 | Reference only — not applicable at current stage. Useful later if we build a surrogate model to explain cluster membership. |
| `ml-pipeline-automation` | Airflow DAG, `/tmp` paths, MLflow deploy | Off-scope for current project phase | Reference only; do not install Airflow or adopt `/tmp` paths on this Windows project. |
| `ml-model-explanation` | SHAP/LIME/PDP on supervised models | Off-scope currently | Reference for post-clustering interpretability work. |

### Non-conflicting (usable with care)

- `exploratory-data-analysis` — matches our Stage-1 plan; use as a checklist.
- `data-visualization` — matplotlib/seaborn patterns, directly usable for `reports/figures/`.
- `dimensionality-reduction` — PCA / t-SNE / UMAP directly applicable to pre-clustering preprocessing. Skip its supervised `SelectKBest` sections.

### Rules the skills do **not** address — SchemeMatch must enforce externally

- Rule 1 (never modify raw CSVs) — no skill mentions read-only source policy.
- Rule 4 (leading zeros) — no skill mentions dtype preservation for codes.
- Rule 5 (identifiers excluded from features) — no skill discusses feature/identifier separation.
- Rule 6 (hold sensitive attributes out of clustering) — no skill mentions this.
- Rule 7 (survey multiplier `mlt`) — no skill mentions complex-survey weighting.
- Rule 11 (reproducibility, logging) — skills set `random_state=42` inconsistently.

---

## 7. Missing or rejected skills

**None.** All 13 requested skills were found in the source repository under `skills/<skill-name>/` with complete SKILL.md + scripts + templates. Nothing was rejected during installation.

---

## 8. How to invoke the installed skills

### Automatic discovery (project-level)

Claude Code auto-discovers project skills from `<project-root>/.claude/skills/<skill-name>/SKILL.md`. When a future task matches a skill's `description` field in the YAML frontmatter, Claude Code may list it as an available skill and invoke it via the Skill tool.

Because these skills are **project-scoped**, they are visible to Claude Code sessions whose working directory is `D:\Unsupervised` or below. They do not leak into other projects.

### Manual invocation

A user or Claude can explicitly invoke a skill by its frontmatter `name`:

```
/Exploratory Data Analysis
/Data Cleaning Pipeline
/Clustering Analysis
```

Or by directory slug:

```
/exploratory-data-analysis
/data-cleaning-pipeline
/clustering-analysis
```

The exact invocation format depends on Claude Code version; `/help` inside Claude Code lists the active syntax. If the installed skills do not show up in the session's skills listing, restart Claude Code or run `/doctor` to refresh skill discovery.

### Reading a skill without invoking

The SKILL.md files are plain Markdown and can be opened directly:

```
D:\Unsupervised\.claude\skills\<skill-name>\SKILL.md
```

---

## 9. Final validation checklist

| Check | Result |
|---|---|
| All 13 selected skill directories exist under `D:\Unsupervised\.claude\skills\` | Pass |
| Every directory has a non-empty `SKILL.md` | Pass |
| Every `SKILL.md` has valid YAML frontmatter with `name:` and `description:` | Pass |
| Every directory preserves original `scripts/` and `templates/` subfolders | Pass |
| No scripts were executed as part of installation | Pass |
| No packages were installed system-wide as part of installation | Pass |
| Complete source repository was **not** placed inside the SchemeMatch project | Pass |
| Pre-existing SchemeMatch files preserved; no datasets, notebooks, or ML code touched | Pass (none existed yet to disturb) |
| Audit report written to `D:\Unsupervised\reports\audit\claude_skills_installation.md` | Pass |

---

## 10. Governance addendum (2026-11-08)

User approved installation subject to usage controls. Changes applied **after** initial installation and recorded here for traceability:

- **Automatic invocation (3 skills, unmodified SKILL.md):** `exploratory-data-analysis`, `data-visualization`, `anomaly-detection`. The `anomaly-detection` skill is scope-restricted to identification/flagging only — no automatic deletion, capping, clipping, or imputation of flagged records.
- **Manual invocation only (6 skills, Group B):** `data-cleaning-pipeline`, `statistical-hypothesis-testing`, `correlation-analysis`, `feature-engineering`, `clustering-analysis`, `dimensionality-reduction`. Each SKILL.md's YAML frontmatter received a single added line: `disable-model-invocation: true`, placed after the `description:` line and before the closing `---`. Original skill instructions, headings, code blocks, and supporting files were not altered.
- **Manual invocation only, deferred (4 skills, Group C):** `ml-model-training`, `model-hyperparameter-tuning`, `ml-pipeline-automation`, `ml-model-explanation`. Same frontmatter modification as Group B.
- **Permanent project rules** added to `D:\Unsupervised\CLAUDE.md` (newly created; no prior file existed).
- **Governance record** written to `D:\Unsupervised\reports\audit\claude_skills_usage_policy.md` — contains the full 40-character commit SHA, original vs. modified SHA256 hashes for all 13 SKILL.md files, security re-check results, and upgrade policy.
- **Upgrade policy:** skills are pinned to commit `3f5182cfd739fc113f4af5244a1cf342ad7f7911`; they will not be auto-updated from the moving `main` branch.

Pre-existing SchemeMatch artefacts (CSV data, prior audit reports in `reports/audit/`) were preserved throughout. No SchemeMatch dataset, notebook, module, or existing audit file was modified during either the installation or the governance pass.

## 11. Next steps (awaiting user review)

Per user directive, work on the main SchemeMatch pipeline is **paused** until the governance configuration is reviewed. When approved, the next step is Stage 1 — Data Audit & EDA on `asuseL2.csv` — subject to the precedence rules in `CLAUDE.md`.

The temporary repository clone at `D:\temp\useful-ai-prompts\` can be deleted at the user's discretion; nothing in the installed skills references it.
