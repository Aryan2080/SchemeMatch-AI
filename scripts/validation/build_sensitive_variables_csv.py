"""Build reports/validation/sensitive_variables_reconciliation.csv.

Reconciles the Stage 1, Stage 2 L2 audit, and Vol II sources to produce the
evidence-based sensitive-variable list required by the Stage 3 authorization.
"""
from __future__ import annotations
import csv
from pathlib import Path

OUT = Path(r"D:/Unsupervised/reports/validation/sensitive_variables_reconciliation.csv")
OUT.parent.mkdir(exist_ok=True, parents=True)

rows = [
    {
        "variable": "b2i204",
        "vol_ii_page": 18,
        "vol_ii_label": "type of ownership (code)",
        "codes_include_gender": "YES - proprietary(male)=1, proprietary(female)=2, proprietary(transgender)=3, partnership same household=4, partnership other households=5, SHG=6, society/trust=7, cooperative=8, others=9",
        "stage1_classification": "sensitive (ownership code with embedded gender for codes 1/2/3)",
        "stage2_classification": "sensitive (confirmed)",
        "rule14_match": "YES - gender is explicitly named in Rule 14",
        "rule13_match": "YES - Rule 13 mandates a gender-neutral ownership_form derived from this",
        "stage2_handling": "derived ownership_form collapses codes 1/2/3 into a single PROPRIETARY bucket; raw b2i204 kept in master as int64 for traceability",
        "stage3_verdict": "PASS - correctly handled; raw column kept for lineage, derived feature is gender-neutral",
        "stage4_clustering_candidate": "NO (raw b2i204); ownership_form is the gender-neutral derived substitute",
    },
    {
        "variable": "b2i205",
        "vol_ii_page": 18,
        "vol_ii_label": "highest level of general education of the proprietor / major partner",
        "codes_include_gender": "no",
        "stage1_classification": "not listed in Stage 1 sensitive set",
        "stage2_classification": "flagged by Stage 2 L2 audit as sensitive-adjacent",
        "rule14_match": "not literal; education is not named in Rule 14 (gender, social group, religion)",
        "rule13_match": "no",
        "stage2_handling": "raw column kept; no derived feature uses it",
        "stage3_verdict": "PASS WITH LIMITATIONS - borderline; education can correlate with social class in the Indian context. Not covered by Rule 14's literal wording; recommend user decision on whether to classify as sensitive before Stage 4.",
        "stage4_clustering_candidate": "user decision (not Rule-14 blocked, but potentially sensitive)",
    },
    {
        "variable": "b2i206",
        "vol_ii_page": 18,
        "vol_ii_label": "whether successfully completed any technical/professional/vocational courses (yes-1, no-2)",
        "codes_include_gender": "no",
        "stage1_classification": "not listed",
        "stage2_classification": "flagged by Stage 2 L2 audit as sensitive-adjacent",
        "rule14_match": "not literal; vocational training is not named",
        "rule13_match": "no",
        "stage2_handling": "raw column kept; no derived feature uses it",
        "stage3_verdict": "PASS WITH LIMITATIONS - same borderline status as b2i205 (education adjacent). User decision recommended.",
        "stage4_clustering_candidate": "user decision",
    },
    {
        "variable": "b2i207",
        "vol_ii_page": 18,
        "vol_ii_label": "social group of the owner / major partner (ST-1, SC-2, OBC-3, Others-4, not known-9)",
        "codes_include_gender": "no, but is a protected social category",
        "stage1_classification": "sensitive (social group / caste)",
        "stage2_classification": "sensitive (confirmed)",
        "rule14_match": "YES - social group is explicitly named in Rule 14",
        "rule13_match": "no (Rule 13 is specifically about gender)",
        "stage2_handling": "raw column kept in master as int64 (D8 deferral - label meanings are recorded but not yet Vol-I verified; NOT a blocker since the NSS code semantics are standard)",
        "stage3_verdict": "PASS - correctly preserved as raw; must be excluded from initial clustering",
        "stage4_clustering_candidate": "NO - Rule 14 blocked",
    },
    {
        "variable": "b2i213",
        "vol_ii_page": 18,
        "vol_ii_label": "establishment type during the reference period (hired worker establishment-1, own account establishment-2)",
        "codes_include_gender": "no",
        "stage1_classification": "not listed",
        "stage2_classification": "flagged by Stage 2 L2 audit",
        "rule14_match": "NO - this is an ENTERPRISE STRUCTURAL attribute (hired-worker enterprise vs own-account enterprise), not a personal/protected characteristic of the proprietor",
        "rule13_match": "no",
        "stage2_handling": "raw column kept as int64",
        "stage3_verdict": "PASS - NOT sensitive; this is a legitimate clustering candidate (enterprise typology)",
        "stage4_clustering_candidate": "YES (recommended) - enterprise structure variable, used widely in NSS literature for size/type segmentation",
    },
    {
        "variable": "religion",
        "vol_ii_page": "n/a",
        "vol_ii_label": "not a column in ASUSE 2025 Block 2 (religion is not collected in this schedule)",
        "codes_include_gender": "n/a",
        "stage1_classification": "n/a",
        "stage2_classification": "n/a",
        "rule14_match": "Rule 14 mentions religion but ASUSE 2025 does not have this item",
        "rule13_match": "no",
        "stage2_handling": "no column to preserve",
        "stage3_verdict": "PASS - Rule 14's religion clause has nothing to flag in this dataset",
        "stage4_clustering_candidate": "n/a (variable does not exist)",
    },
]

with OUT.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    for r in rows:
        w.writerow(r)
print(f"wrote {OUT}: {len(rows)} variables documented")
