# Claude Code Skills — Usage Policy and Governance Record

**Project:** SchemeMatch — Beneficiary Clustering for Scheme Matching
**Policy date:** 2026-11-08
**Operator:** arayanbanda@gmail.com (via Claude Code, model: claude-opus-4-7)

This document is the authoritative governance record for the 13 third-party Claude Code skills installed into this project. It supplements, and must be read alongside, `claude_skills_installation.md` (installation record) and `../../CLAUDE.md` (permanent project rules).

---

## 1. Source provenance

| Field | Value |
|---|---|
| Source repository URL | https://github.com/aj-geddes/useful-ai-prompts |
| Branch | `main` |
| Full 40-character commit SHA at install | `3f5182cfd739fc113f4af5244a1cf342ad7f7911` |
| Short SHA | `3f5182c` |
| Commit subject | `fix: add skills/ to .prettierignore to fix CI formatting check` |
| Clone method | `git clone --depth 1` |
| Clone timestamp (local) | 2026-11-08 |
| Temporary clone location | `D:\temp\useful-ai-prompts` |
| Update policy | **Pinned to this commit.** Do not auto-update from `main`. Any upgrade is a reviewed operation: new commit SHA documented, new SKILL.md hashes computed, governance re-applied, and this file updated. |

---

## 2. Skill inventory with source and destination paths

Source root: `D:\temp\useful-ai-prompts\skills\`
Destination root: `D:\Unsupervised\.claude\skills\`

| # | Skill directory | Source path | Installed path |
|---:|---|---|---|
| 1 | exploratory-data-analysis | `skills/exploratory-data-analysis/` | `D:\Unsupervised\.claude\skills\exploratory-data-analysis\` |
| 2 | data-cleaning-pipeline | `skills/data-cleaning-pipeline/` | `D:\Unsupervised\.claude\skills\data-cleaning-pipeline\` |
| 3 | statistical-hypothesis-testing | `skills/statistical-hypothesis-testing/` | `D:\Unsupervised\.claude\skills\statistical-hypothesis-testing\` |
| 4 | correlation-analysis | `skills/correlation-analysis/` | `D:\Unsupervised\.claude\skills\correlation-analysis\` |
| 5 | feature-engineering | `skills/feature-engineering/` | `D:\Unsupervised\.claude\skills\feature-engineering\` |
| 6 | data-visualization | `skills/data-visualization/` | `D:\Unsupervised\.claude\skills\data-visualization\` |
| 7 | anomaly-detection | `skills/anomaly-detection/` | `D:\Unsupervised\.claude\skills\anomaly-detection\` |
| 8 | clustering-analysis | `skills/clustering-analysis/` | `D:\Unsupervised\.claude\skills\clustering-analysis\` |
| 9 | dimensionality-reduction | `skills/dimensionality-reduction/` | `D:\Unsupervised\.claude\skills\dimensionality-reduction\` |
| 10 | ml-model-training | `skills/ml-model-training/` | `D:\Unsupervised\.claude\skills\ml-model-training\` |
| 11 | model-hyperparameter-tuning | `skills/model-hyperparameter-tuning/` | `D:\Unsupervised\.claude\skills\model-hyperparameter-tuning\` |
| 12 | ml-pipeline-automation | `skills/ml-pipeline-automation/` | `D:\Unsupervised\.claude\skills\ml-pipeline-automation\` |
| 13 | ml-model-explanation | `skills/ml-model-explanation/` | `D:\Unsupervised\.claude\skills\ml-model-explanation\` |

---

## 3. Invocation configuration

Three groups, per approved policy:

### Group A — Automatic invocation allowed (3 skills)

Claude may auto-invoke these when relevant to the active task. Files were **not modified**; original SHA256 preserved.

| Skill | Scope restriction |
|---|---|
| exploratory-data-analysis | Profiling, summaries, distribution checks only — no cleaning or imputation. |
| data-visualization | Plot generation only; figures go to `reports/figures/`. |
| anomaly-detection | **Identification, flagging, and investigation only.** Must never automatically delete, cap, clip, winsorize, or replace flagged observations. |

### Group B — Manual invocation only (6 skills)

User-initiated invocation only. `disable-model-invocation: true` added to the YAML frontmatter of each SKILL.md.

- data-cleaning-pipeline
- statistical-hypothesis-testing
- correlation-analysis
- feature-engineering
- clustering-analysis
- dimensionality-reduction

### Group C — Manual invocation only, deferred for future stages (4 skills)

User-initiated invocation only, and off-scope for the current data-preparation phase. `disable-model-invocation: true` added to the YAML frontmatter of each SKILL.md.

- ml-model-training
- model-hyperparameter-tuning
- ml-pipeline-automation
- ml-model-explanation

---

## 4. SKILL.md modification record (original vs. modified hashes)

**Change applied to Groups B + C (10 files):** inserted a single line `disable-model-invocation: true` as the last key inside the existing YAML frontmatter block, immediately after the `description:` line and before the closing `---`. No other content was altered. Original skill instructions, headings, code blocks, and supporting files are untouched.

SHA256 (full) of each SKILL.md before and after the governance edit:

| Skill | Group | Original SHA256 (upstream) | Installed SHA256 (post-edit) | Modified? |
|---|:---:|---|---|:---:|
| exploratory-data-analysis | A | `1affa3dcaf8ec502cf40fe64f04ee235950e39b5679286b98301afb9b84422bc` | `1affa3dcaf8ec502cf40fe64f04ee235950e39b5679286b98301afb9b84422bc` | No |
| data-visualization | A | `7e8977c15e210f621da46618dfb70f7390d6aad34d2bb3c86ca4b8836518fae7` | `7e8977c15e210f621da46618dfb70f7390d6aad34d2bb3c86ca4b8836518fae7` | No |
| anomaly-detection | A | `44d273680d16c1158f0a0c4f2836df537805f5226811d24d640bf5b89000b37b` | `44d273680d16c1158f0a0c4f2836df537805f5226811d24d640bf5b89000b37b` | No |
| data-cleaning-pipeline | B | `64beee40a3c93923cb86fc3e7041386ba33eb53dd8ceb1451d5aae019efd0209` | `1a7bdb8a9733252035aa494672a4e009175f1d106d5e8e52539546e7dde39494` | Yes |
| statistical-hypothesis-testing | B | `eae77da3df7b0dfa8196b4c58cca752b157ba67dbf68f69b0a2cbba24bcf8227` | `a18941aa9ee7b5191e41e042ca53d01abccad3e8ea5d6593b10efe749c290f26` | Yes |
| correlation-analysis | B | `7e820f0987b471a087f6367964ac030c9ccc2890098571066120f7c382c6df56` | `0db3ded8507c6be1af346c5b7a770174de08e1e8e85a7aad1d21c6d2e744df46` | Yes |
| feature-engineering | B | `7aa1f562f0eccba23ebef7b603def64678be31e21b47206d34c6dc96c2a729ff` | `53e0dd0f6a6e27251b40ff977e2578102fba723aeab670d2fc303b8115ab1c6d` | Yes |
| clustering-analysis | B | `1f168d26a6ee0d97d2a4d39053669f9b5659849a0c105c76344c6a5e39f69fc2` | `f5863bd0fbdde6194f256737b6f47d82f2d1e2a1afde54d292934eb93428c1f1` | Yes |
| dimensionality-reduction | B | `3d2785d5db8b8fac0d8d2b9f3985c6350f8b9019dd01a31d51410e0ce4388ef8` | `84147b859e5ba26fda1a95f9b9c1c0737d09982b17eba2c951f97c6739e18cb0` | Yes |
| ml-model-training | C | `9c131dd96674279ccfc7ec1fa5779ca923c0550ca051bb020d095aba3076a716` | `9b1200fde5281951b663a5c4a56f31777c37b57e279f464e0d17a46bba0ce3f1` | Yes |
| model-hyperparameter-tuning | C | `9c37734664b386b25a26b5ceec399ce8519d745c422ccf7a0c20e6ae34cbb504` | `99a4c2470743650f3af0bc66e9ecc249bcb74eba0aa19c5d30a6a8d71f5f722d` | Yes |
| ml-pipeline-automation | C | `564e8a7fab6031598ee1b65271c2c9699094e1523f68276a4c5a556f03b1dd03` | `b96e71a69428a342e9f9c12114e13bf04359aff74619e1006ba7b6833591d279` | Yes |
| ml-model-explanation | C | `9f20ebb231306abc1b1b89663a312f020a4ddb02273b7d03e7eab37a9cfcbb79` | `aefdaa84f9110499817ae76ffb6e388dafe3964da44558410ffe47dbcccf5175` | Yes |

The hash change on the 10 modified files reflects exactly one added frontmatter line and nothing else. Supporting files (`scripts/scaffold-analysis.sh`, `templates/notebook-template.py`) were not touched; their contents remain identical to upstream for every skill.

---

## 5. Third-party skill security re-check

Second-pass static scan across all 13 installed SKILL.md files and their bundled scripts/templates. Grep patterns and results:

| Check | Pattern searched | Matches |
|---|---|:---:|
| Custom tool permissions in frontmatter | `^allowed-tools:`, `^tools:`, `^permissions:` | 0 |
| Dynamic shell execution / command injection | `` `!command` ``, ``` ` ! ``` prefix, `$(…)`, `<(…)` | 0 |
| Network / download instructions | `curl`, `wget`, `/dev/tcp`, `base64 -d` | 0 |
| Package installation | `pip install`, `conda install`, `npm install`, `npx `, `chmod +x` | 0 |
| Shell spawn primitives | `bash -c`, `sh -c`, `eval `, `exec ` | 0 |
| References from SKILL.md to bundled scripts/templates | `scripts/`, `templates/`, `scaffold-analysis`, `notebook-template` | 0 |

**Interpretation:**

- No skill requests expanded Claude tool permissions. The `allowed-tools` frontmatter key is absent, so no additional tool grants are implicit.
- No skill contains the `!`-prefix command-injection patterns documented in Claude Code's slash-command and hook formats.
- No skill issues network, download, package-install, or chmod instructions.
- The two bundled files (`scripts/scaffold-analysis.sh`, `templates/notebook-template.py`) are **not referenced** by any SKILL.md body. They are dormant placeholders — safe to leave in place and safe to ignore. Policy: do not execute them. If future housekeeping removes them, no skill will break.

Per-file content review in §6 of `claude_skills_installation.md` found no executable risk; this re-check confirms that finding and adds the frontmatter/reference-scan results.

**Additional controls now in effect:**

- No additional Claude-tool permissions were granted as part of installation or governance.
- The skills operate under the user's existing tool allowlist; they inherit nothing extra from the skill files themselves.

---

## 6. Compatibility conflicts with SchemeMatch rules

Still active. See §6 of `claude_skills_installation.md` for the full list. The manual-invocation-only policy for Groups B and C, and the scope restrictions on Group A, are the mitigation. CLAUDE.md records the rules the skills must defer to.

---

## 7. Policy on upgrades

The installed skills are **pinned to commit `3f5182cfd739fc113f4af5244a1cf342ad7f7911`**.

Explicit user action is required to upgrade. Upgrade workflow (for the future):

1. Fetch the new commit into a fresh temp clone (do not reuse the pinned temp directory).
2. Diff upstream SKILL.md against the pinned SKILL.md for each of the 13 skills.
3. Re-run the §5 security sweep on the new files.
4. Re-run the §6 compatibility review.
5. Overwrite installed SKILL.md files with the new upstream content.
6. Re-apply the `disable-model-invocation: true` frontmatter line to the 10 governed files.
7. Record the new 40-character commit SHA and new SHA256 hashes in this document.
8. Append an entry to `claude_skills_installation.md` describing the upgrade.

Do not `git pull` the temp repository or re-copy from a floating branch without executing the full workflow above.

---

## 8. SchemeMatch-side preservation check

| Item | Result |
|---|---|
| `CSV_ASUSE2025/` raw data | Untouched; file count, sizes, and timestamps unchanged. |
| `reports/audit/` pre-existing SchemeMatch artefacts (column_inventory, key_integrity, b2i215_investigation, etc.) | Preserved. Only two new files added: `claude_skills_installation.md` and this document. |
| `ASUSE_2025_Vol_II.pdf`, `README_ASUSE_2025.docx`, NSS layout workbook | Untouched. |
| Any existing CLAUDE.md | None existed; new file created at the project root. |

No SchemeMatch dataset, notebook, module, or existing audit report was modified during this installation or governance pass.

---

## 9. Reproducibility note

A session re-reading this file can reconstruct the installed state exactly:

- Clone `https://github.com/aj-geddes/useful-ai-prompts` at commit `3f5182cfd739fc113f4af5244a1cf342ad7f7911`.
- Copy the 13 named skill directories listed in §2 into `D:\Unsupervised\.claude\skills\`.
- Verify the original SHA256 column in §4 matches the fresh copy.
- Apply the single-line frontmatter edit described in §4 to the 10 Group B + C files.
- Verify the modified SHA256 column in §4 matches.

Hashes and the pinned commit are the ground truth; this document is the audit trail.
