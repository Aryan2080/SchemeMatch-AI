# Stage 4B Phase 1 — Categorical Feature Audit

**Status: audit complete; no model fitting performed.**

## Scope and isolation

Population: `population_scope == GENERAL_CORE3 AND core6_eligible == True`. The authoritative split manifest reconciled to 661,883 target records: 463,255 Discovery, 99,255 Validation, and 99,373 Holdout. Only Discovery and Validation feature fields were parsed. Holdout was counted from manifest metadata only; no Holdout feature field was parsed, retained, summarized, or materialized.

The canonical master SHA-256 was verified before any candidate feature access. To honor Holdout sealing across mixed-split Parquet row groups, candidate values were streamed from immutable raw L2 only after a row composite key matched the manifest's Discovery/Validation allowlist. For nonmatching rows, only the identifier prefix was parsed; for matching rows, only six approved source cells were retained. `b2i210`, sensitive fields, and other source values were not retained. `ownership_form` and `nic_section` were derived from approved fields using the verified ownership collapse and project NIC crosswalk. All five historical canonical artifact SHA prefixes and all 16 raw CSV hashes/sizes matched their saved baselines both before and after the audit. Stage 1A's master/manifest SHA values and Stage 1B's canonical master/manifest references matched. Full hashes are in `stage4b_integrity_before.json` and `stage4b_integrity_after.json`.

Audit percentages are unweighted sample percentages within each split. They are descriptive split summaries, not survey-weighted population estimates. `b2i210` was not included. Population scope was not derived from `b2i209`.

## Feature definitions and questionnaire references

| Feature | Source and exact meaning | ASUSE Volume II reference |
|---|---|---|
| `ownership_form` | Gender-neutral ownership form; raw codes 1/2/3 collapsed to PROPRIETARY; 4 same-household partnership; 5 other-household partnership; 6 SHG; 7 society/trust/association; 8 cooperative; 9 other. | ASUSE 2025 Volume II PDF p.17, Schedule ESU:2, item 204 code structures; gender-neutral collapse per verified SchemeMatch derivation / Vol I ownership codebook. |
| `nic_section` | NIC-2008 2-digit division mapped to its nominal A-U section using the project crosswalk. | ASUSE 2025 Volume II PDF p.18, Schedule ESU:3, item 202a (NIC-2008 2-digit code); NIC-2008 official division-to-section crosswalk in src/schememmatch/nic_sections.py. |
| `b2i209` | 1=NPI with major income from donations/grants; 2=NPI with major income from other sources (questionnaire: major receipts not from donations/grants); 3=not an NPI. | ASUSE 2025 Volume II PDF p.18, Schedule ESU:3, item 209; item 210 is a conditional follow-up and is not included. |
| `b2i227` | Whether registered under any act/authority: 1=yes; 2=no. | ASUSE 2025 Volume II PDF p.19, Schedule ESU:4, item 227. |
| `b2i222` | Used computer(s) during the last 365 days: 1=yes; 2=no. | ASUSE 2025 Volume II PDF p.19, Schedule ESU:4, item 222. |
| `b2i223` | Used internet during the last 365 days: 1=yes; 2=no. | ASUSE 2025 Volume II PDF p.19, Schedule ESU:4, item 223. |

For `b2i209`, the questionnaire says code 1 = NPI with major receipts from donations/grants, code 2 = NPI with major receipts not from donations/grants, code 3 = no NPI. Item 210 is the conditional NPISH-serving-households follow-up. The candidate specification no longer describes item 209 as market/non-market/NPISH. The distinct population-scope rule remains authoritative and is not inferred from this item.

## Category counts and percentages

The table includes all documented categories, including categories with zero observations. Percentages use the full split denominator; every feature had zero missing and zero invalid values in the audited splits.

| Feature | Category | Discovery n (%) | Validation n (%) | Rare (<50 or <1%) |
|---|---|---:|---:|---|
| `ownership_form` | PROPRIETARY | 454,352 (98.078%) | 97,325 (98.056%) | no |
| `ownership_form` | PARTNERSHIP_SAME_HOUSEHOLD | 1,400 (0.302%) | 297 (0.299%) | yes |
| `ownership_form` | PARTNERSHIP_OTHER_HOUSEHOLDS | 2,905 (0.627%) | 631 (0.636%) | yes |
| `ownership_form` | SHG | 0 (0.000%) | 0 (0.000%) | no |
| `ownership_form` | SOCIETY_TRUST_ASSOCIATION | 4,118 (0.889%) | 882 (0.889%) | yes |
| `ownership_form` | COOPERATIVE | 469 (0.101%) | 118 (0.119%) | yes |
| `ownership_form` | OTHER | 11 (0.002%) | 2 (0.002%) | yes |
| `nic_section` | A — Agriculture, forestry and fishing | 26 (0.006%) | 6 (0.006%) | yes |
| `nic_section` | B — Mining and quarrying | 0 (0.000%) | 0 (0.000%) | no |
| `nic_section` | C — Manufacturing | 118,448 (25.569%) | 25,413 (25.604%) | no |
| `nic_section` | D — Electricity, gas, steam and air conditioning supply | 17 (0.004%) | 3 (0.003%) | yes |
| `nic_section` | E — Water supply; sewerage, waste management & remediation | 2,061 (0.445%) | 477 (0.481%) | yes |
| `nic_section` | F — Construction | 0 (0.000%) | 0 (0.000%) | no |
| `nic_section` | G — Wholesale and retail trade; repair of motor vehicles | 118,953 (25.678%) | 25,451 (25.642%) | no |
| `nic_section` | H — Transportation and storage | 43,497 (9.389%) | 9,378 (9.448%) | no |
| `nic_section` | I — Accommodation and food service activities | 41,260 (8.907%) | 8,996 (9.064%) | no |
| `nic_section` | J — Information and communication | 3,929 (0.848%) | 792 (0.798%) | yes |
| `nic_section` | K — Financial and insurance activities | 0 (0.000%) | 0 (0.000%) | no |
| `nic_section` | L — Real estate activities | 36,751 (7.933%) | 7,755 (7.813%) | no |
| `nic_section` | M — Professional, scientific and technical activities | 4,739 (1.023%) | 999 (1.006%) | no |
| `nic_section` | N — Administrative and support service activities | 17,417 (3.760%) | 3,706 (3.734%) | no |
| `nic_section` | O — Public administration and defence; compulsory social security | 0 (0.000%) | 0 (0.000%) | no |
| `nic_section` | P — Education | 18,868 (4.073%) | 4,074 (4.105%) | no |
| `nic_section` | Q — Human health and social work activities | 11,430 (2.467%) | 2,399 (2.417%) | no |
| `nic_section` | R — Arts, entertainment and recreation | 3,852 (0.832%) | 831 (0.837%) | yes |
| `nic_section` | S — Other service activities | 42,007 (9.068%) | 8,975 (9.042%) | no |
| `nic_section` | T — Activities of households as employers | 0 (0.000%) | 0 (0.000%) | no |
| `nic_section` | U — Activities of extraterritorial organizations and bodies | 0 (0.000%) | 0 (0.000%) | no |
| `b2i209` | 1 — NPI; major income from donations/grants | 0 (0.000%) | 0 (0.000%) | no |
| `b2i209` | 2 — NPI; major income from other sources | 1,210 (0.261%) | 250 (0.252%) | yes |
| `b2i209` | 3 — Not an NPI | 462,045 (99.739%) | 99,005 (99.748%) | no |
| `b2i227` | 1 — Yes | 189,436 (40.892%) | 40,906 (41.213%) | no |
| `b2i227` | 2 — No | 273,819 (59.108%) | 58,349 (58.787%) | no |
| `b2i222` | 1 — Yes | 35,026 (7.561%) | 7,689 (7.747%) | no |
| `b2i222` | 2 — No | 428,229 (92.439%) | 91,566 (92.253%) | no |
| `b2i223` | 1 — Yes | 220,511 (47.600%) | 47,382 (47.738%) | no |
| `b2i223` | 2 — No | 242,744 (52.400%) | 51,873 (52.262%) | no |

## Missingness, invalid values, and coverage impact

All six candidate items are nonconditional for the target establishments per the questionnaire references above. Structural non-applicability: 0 observed for each. Applicable-but-unanswered: 0 in Discovery and 0 in Validation for every candidate. Invalid codes: 0 for every candidate. Thus adding all six would lose 0 of 463,255 Discovery records and 0 of 99,255 Validation records through missingness or invalid codes. Holdout missingness and coverage impact remain unmeasured to preserve its sealed status.

The candidate cardinalities observed were: `ownership_form`: 6 Discovery / 6 Validation; `nic_section`: 15 Discovery / 15 Validation; `b2i209`: 2 Discovery / 2 Validation; `b2i227`: 2 Discovery / 2 Validation; `b2i222`: 2 Discovery / 2 Validation; `b2i223`: 2 Discovery / 2 Validation. `ownership_form` has seven documented levels, six observed (SHG is absent); `nic_section` has 21 documented sections, 15 observed. A zero-frequency category is not a missing value.

Rare-category rule: fewer than 50 records OR fewer than 1% of valid responses within a split. The smallest observed ownership category is `OTHER` (11 Discovery, 2 Validation). NIC sections A and D are also below 50 in both splits. `b2i209` code 2 is approximately 0.26%; code 1 has zero records in both audited splits. These are material sparsity considerations; no categories were collapsed.

## Redundancy and usefulness assessment

Redundancy was assessed with normalized mutual information (NMI) on pairwise complete nominal responses, separately by split. NMI >= 0.80 is a review flag, not an automatic exclusion rule.

| Candidate pair | Discovery NMI | Validation NMI | Redundancy flag |
|---|---:|---:|---|
| `ownership_form` × `nic_section` | 0.0174 | 0.0176 | no |
| `ownership_form` × `b2i209` | 0.1360 | 0.1314 | no |
| `ownership_form` × `b2i227` | 0.0245 | 0.0240 | no |
| `ownership_form` × `b2i222` | 0.0768 | 0.0782 | no |
| `ownership_form` × `b2i223` | 0.0087 | 0.0094 | no |
| `nic_section` × `b2i209` | 0.0043 | 0.0042 | no |
| `nic_section` × `b2i227` | 0.0751 | 0.0752 | no |
| `nic_section` × `b2i222` | 0.0501 | 0.0486 | no |
| `nic_section` × `b2i223` | 0.0239 | 0.0239 | no |
| `b2i209` × `b2i227` | 0.0035 | 0.0034 | no |
| `b2i209` × `b2i222` | 0.0093 | 0.0085 | no |
| `b2i209` × `b2i223` | 0.0002 | 0.0003 | no |
| `b2i227` × `b2i222` | 0.0711 | 0.0730 | no |
| `b2i227` × `b2i223` | 0.0684 | 0.0672 | no |
| `b2i222` × `b2i223` | 0.1194 | 0.1219 | no |

Maximum observed pairwise NMI was 0.1360 for `ownership_form` × `b2i209`; no pair crossed the 0.80 redundancy review threshold. Computer and internet use are conceptually related, but their NMI was low (see table), so neither is empirically redundant by this descriptive criterion.

## Phase 2 feature recommendations

These are feature-audit recommendations only; no Phase 2 model or matrix work is authorized here.

| Feature | Recommendation | Evidence / caveat |
|---|---|---|
| `ownership_form` | Retain as a nominal candidate. | Six of seven defined levels occur in target Discovery/Validation; proprietary is about 98.1%. Keep rare categories distinct unless a later domain-reviewed decision justifies grouping. |
| `nic_section` | Retain as a nominal candidate. | 15 of 21 sections occur. Broad industry coverage is useful, but several sections are very rare; do not treat numeric NIC codes as continuous. |
| `b2i209` | Exclude from the initial proposed fit set; retain for post-hoc description or a separately justified sensitivity. | Code 1 is absent; code 2 is only about 0.26%, versus about 99.74% code 3. It is not a population-scope field and must not be used to derive scope. |
| `b2i227` | Retain as a nominal candidate. | Registration yes/no is well represented in both splits (about 41/59); no missingness or invalid codes. |
| `b2i222` | Retain as a nominal candidate with imbalance noted. | Computer use yes is about 7.6% but has tens of thousands of observations; not redundant with internet use by NMI. |
| `b2i223` | Retain as a nominal candidate. | Internet use is near balanced (about 48/52); no missingness, invalid codes, or strong redundancy. |

Discovery and Validation category shares are closely aligned: the largest absolute category-share difference is 0.321 percentage points (`b2i227` yes). Review the exact split table above before any later fitting. No inference from cluster behavior is available because no cluster was fitted.

## Environment, integrity, and tests

- Python: 3.11.9, 64bit, executable `D:\Unsupervised\.venv_kprototypes\Scripts\python.exe`.
- Environment package versions: `numpy==1.26.4`, `pandas==2.2.3`, `pyarrow==17.0.0`, `scipy==1.15.3`, `scikit-learn==1.6.1`, `kmodes==0.12.2`, `pytest==8.3.3`, `pypdf==5.0.1`.
- `pip check`: passed; `KPrototypes` import and dependency imports verified without calling `fit`.
- Holdout feature values accessed/materialized: no. Category encoding for fitting, mixed-data matrix, gamma tuning, fitting, centroids, and labels: none.
- Integrity before and after is recorded in the adjacent JSON artifacts. All canonical and raw CSV comparisons passed.
- Semantic regression tests: **3 passed** in their own subprocess. Categorical audit contract tests: **6 passed** in a separate subprocess. Logs: `pytest_semantic.log` and `pytest_audit_contract.log`.

## Verdict

**READY for Stage 4B Phase 2 review** (Phase 1 prerequisites complete). Phase 2 execution, including any mixed-data representation or K-Prototypes fitting, still requires separate authorization. The Holdout remains sealed.
