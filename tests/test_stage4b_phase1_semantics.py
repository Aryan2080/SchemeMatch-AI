"""Stage 4B Phase 1 guards for authoritative nominal-variable semantics."""

import csv
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_b2i209_candidate_does_not_claim_market_non_market_codes():
    path = ROOT / "reports" / "general_clustering" / "readiness" / "mixed_data_feature_candidates.csv"
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = {row["candidate_feature"]: row for row in csv.DictReader(stream)}

    item = rows["b2i209"]
    assert "NOT a market/non-market/NPISH code" in item["notes"]
    assert "1=major receipts from donations/grants" in item["rationale"]
    assert "2=major receipts not from donations/grants" in item["rationale"]
    assert "3=no" in item["rationale"]
    assert "nominal" in item["kind"]
    semantic_report = (ROOT / "reports" / "audit" / "variable_semantic_verification.md").read_text(encoding="utf-8")
    assert "1 = major receipts from donations/grants" in semantic_report
    assert "Whether non-profit institution (NPISH)" not in semantic_report
    semantic_generator = (ROOT / "scripts" / "variable_semantic_verification.py").read_text(encoding="utf-8")
    readiness_generator = (ROOT / "scripts" / "experiments" / "general_clustering" / "audit_readiness.py").read_text(encoding="utf-8")
    assert "Whether non-profit institution (NPISH). 3 distinct codes" not in semantic_generator
    assert "market / non-market / NPISH" not in readiness_generator
    assert "3=no." in semantic_generator


def test_ownership_form_candidate_uses_seven_gender_neutral_levels():
    path = ROOT / "reports" / "general_clustering" / "readiness" / "mixed_data_feature_candidates.csv"
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = {row["candidate_feature"]: row for row in csv.DictReader(stream)}

    item = rows["ownership_form"]
    assert "7-level" in item["pre_transform"]
    assert "7 observed/defined levels" in item["notes"]


def test_stage4b_correction_report_preserves_scope_distinction():
    path = ROOT / "reports" / "general_clustering" / "stage4b_phase1_b2i209_semantic_correction.md"
    text = path.read_text(encoding="utf-8")
    assert "item 209 = 1` **or** `item 202b = 70100`" in text
    assert "full Phase 1 audit is documented" in text
    assert "No category encoding" in text
