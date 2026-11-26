# SchemeMatch IEEE Report — Completion and Quality Review

**Date:** 2026-11-18. **Deliverable:** `SchemeMatch_IEEE_Final_Report.pdf` (9 pages, IEEE conference two-column).

## 1. Build

| Check | Result |
|---|---|
| Template | `IEEEtran.cls` V1.8b (2015/08/26), `\documentclass[conference]` — bundled in this folder because the build machine had no TeX Live copy |
| Bibliography style | `IEEEtran-doi.bst` (IEEEtran.bst v1.14 with IEEE Reference Guide adjustments) — bundled |
| Build sequence | `pdflatex → bibtex → pdflatex → pdflatex` |
| LaTeX errors | 0 |
| Overfull boxes | 0 (final build) |
| Undefined references / citations | 0 |
| BibTeX warnings | 0 |
| Citations ↔ bibliography | 28 entries, all cited; no cited key missing |
| Pages | 9 |

To rebuild: open a terminal in this folder and run `pdflatex SchemeMatch_IEEE_Final_Report && bibtex SchemeMatch_IEEE_Final_Report && pdflatex SchemeMatch_IEEE_Final_Report && pdflatex SchemeMatch_IEEE_Final_Report`.

## 2. Visual inspection (every page rendered and reviewed)

- Two-column layout on all pages. Title block, abstract and index terms match the MandiCluster reference style.
- Fig. 1 (architecture, TikZ, full width): earlier overlaps (lane title on a node, adapter on top of the client node) were fixed by re-layout; the final render is clean.
- Figs. 2–5 (matplotlib vector PDFs): titles, legends and value labels checked for clipping and collisions after one fix round.
- Fig. 6 (screenshots): readable at full zoom; small at 100% print size because of the two-panel layout.
- Tables I–IV fit their columns. Long identifiers in Table II wrap at underscores.
- Equations (1)–(6) are numbered sequentially and all are referenced or defined in the surrounding text.
- Section cross-references (V, VII, VIII, X) were checked against the final numbering.

## 3. Content requirements (master prompt + correction prompt)

| Requirement | Status |
|---|---|
| One unified paper; no member-wise sections, role tables or "Member 1/2 did…" wording | Met. The only "Member 1" strings left are code identifiers (`/member1/ingest`), which are cited as code. |
| No Author Contributions section | Met (removed as required by the correction prompt) |
| Sections I–XII + Acknowledgment + References | Met |
| `backend/` inspected (code, docs, DB, tests, frontend) | Met: see `report_evidence_audit.md` |
| Clustering ≠ eligibility stated throughout | Met: Introduction, Section VII-D, Section X, Conclusion, Fig. 1 caption |
| No convergence claims for capped runs | Met: MBKM "patience-terminated"; PSO/GA searches "stopped at budget"; K-Prototypes "not converged" |
| No Holdout claims; no Holdout access | Met |
| Software tests vs data checks vs model metrics vs integration separated | Met: Section IX subsections A–D vs E vs F–G |
| No fabricated values; placeholders where unverifiable | Met: 3 `VERIFY` placeholders (co-author, supervisor ×2) |
| No invented references/DOIs | Met: DOIs omitted entirely. Web sources cited only where seen via search; FastAPI/React URLs labelled as taken from the project README |
| Real screenshots, no fabricated dashboards | Met: screenshots of the actual client built from repository source; caption states the data shown is bundled sample data |
| Existing artifacts not modified; nothing staged/committed | Met: output written only to the new `reports/final_ieee_report/` folder |

## 4. Honest-status checks (does the paper overstate completion?)

- The abstract states the main limitations: tests fail as shipped, the UI uses bundled data, there is no ML→app hand-off, no Holdout evaluation, and the pilot did not converge.
- "Eligible" is described as a preliminary screen over 1–5 encoded rules, not a legal determination.
- Project-reported test counts (69/69, 32/32) are labelled as not re-run.
- Optimization gains are reported with their size: silhouette gains are modest and the main benefit is stability.

## 5. Items the authors should still do before submission

1. Replace the three `VERIFY FROM PROJECT RECORDS` placeholders (co-author names, supervisor name and title).
2. Confirm the first author's name and department.
3. Decide whether to fix the backend issues found (test syntax error, client–API binding, contract semantics). If they are fixed, update Sections VIII-D, IX-F/G and X accordingly.
4. If the target venue requires DOIs, add them from the publishers' pages; none were added here to avoid unverified identifiers.

## 6. Not produced

- **DOCX version:** not produced. Converting this IEEEtran/TikZ source to Word would lose the two-column template, equation numbering and the vector architecture figure, which the brief says must not be compromised. The editable source is the `.tex` file.
