import pytest
from app.seed.schemes_data import SCHEMES_CATALOGUE
from app.seed.rules_data import SCHEME_RULES_MAP

def test_scheme_catalogue_minimum_count():
    assert len(SCHEMES_CATALOGUE) >= 15, "Specification requires at least 15-20 verified schemes"

def test_schemes_contain_official_sources_and_urls():
    for scheme in SCHEMES_CATALOGUE:
        assert scheme["scheme_code"], "Scheme must have unique code"
        assert scheme["official_scheme_name"], "Scheme must have official title"
        assert scheme["ministry_department"], "Scheme must list responsible ministry"
        assert scheme["application_url"].startswith("http"), "Must have valid application URL"
        assert scheme["official_information_url"].startswith("http"), "Must have official guidelines URL"
        assert len(scheme["sources"]) >= 1, f"Scheme {scheme['scheme_code']} must have at least one verified source"
        assert len(scheme["documents"]) >= 1, f"Scheme {scheme['scheme_code']} must have required documents list"

def test_rules_mapped_to_schemes():
    for scheme in SCHEMES_CATALOGUE:
        code = scheme["scheme_code"]
        assert code in SCHEME_RULES_MAP, f"Scheme {code} must have defined eligibility rules"
        rules = SCHEME_RULES_MAP[code]
        assert len(rules) >= 1, f"Scheme {code} must have at least 1 active rule"
        for r in rules:
            assert r["rule_code"], "Rule must have unique identifier code"
            assert r["field_path"], "Rule must reference target field path"
            assert r["operator"], "Rule must use valid operator"
            assert r["official_source_citation"], "Rule must cite official scheme guideline clause"
