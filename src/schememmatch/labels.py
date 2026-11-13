"""Vol II code-to-label vocabularies for human-readable Enterprise Profiles output.

Every label set here is sourced from the ASUSE 2025 Volume II questionnaire.
When a code is not in Vol II's enumeration, the label resolves to 'UNKNOWN'.
"""
from __future__ import annotations

# Block 2 item 204 — type of ownership.
# For the gender-neutral derived feature `ownership_form`, codes 1/2/3 are
# collapsed into PROPRIETARY per Rule 13. Here we provide the *detailed*
# labels for audit / profile where a strict Vol II mapping is required.
B2I204_OWNERSHIP = {
    1: "proprietary (male)",
    2: "proprietary (female)",
    3: "proprietary (transgender)",
    4: "partnership — same household",
    5: "partnership — different households",
    6: "self-help group",
    7: "society / trust / association",
    8: "cooperative",
    9: "other",
}

# Gender-neutral ownership_form labels (already string in the master).
OWNERSHIP_FORM_LABELS = {
    "PROPRIETARY":                   "proprietary",
    "PARTNERSHIP_SAME_HOUSEHOLD":    "partnership — same household",
    "PARTNERSHIP_OTHER_HOUSEHOLDS":  "partnership — different households",
    "SHG":                           "self-help group",
    "SOCIETY_TRUST_ASSOCIATION":     "society / trust / association",
    "COOPERATIVE":                   "cooperative",
    "OTHER":                         "other",
}

# Block 2 item 209 — non-profit institution code.
B2I209 = {
    1: "non-profit; major receipts from donations/grants",
    2: "non-profit; major receipts NOT from donations/grants",
    3: "not a non-profit institution",
}

# Block 2 item 211 — account type.
B2I211 = {
    1: "owner's name",
    2: "establishment's name",
    3: "no account maintained",
}

# Block 2 item 212 — location of establishment.
B2I212 = {
    1: "within household premises",
    2: "outside household — fixed premises, permanent structure",
    3: "outside household — fixed premises, temporary structure",
    4: "outside household — fixed premises, no structure",
    5: "mobile market",
    6: "without fixed premises (street vendors, etc.)",
}

# Block 2 item 213 — establishment type (NOT sensitive per Stage 3).
B2I213 = {
    1: "hired-worker establishment (HWE)",
    2: "own-account establishment",
}

# Block 2 item 214 — years of operation band.
B2I214 = {
    1: "less than 1 year",
    2: "1 to 3 years",
    3: "more than 3 years",
    4: "not known",
}

# Block 2 item 216 — nature of operation.
B2I216 = {
    1: "perennial",
    2: "seasonal",
    3: "casual",
}

# Block 2 item 220 — exporter flag.
B2I220 = {
    1: True,
    2: False,
}

# Block 2 item 222 — computer use (yes/no).
B2I222 = {1: True, 2: False}
# Block 2 item 223 — internet use (yes/no).
B2I223 = {1: True, 2: False}
# Block 2 item 219 — audited books maintained.
B2I219 = {1: True, 2: False}
# Block 2 item 201 — mixed-activity flag.
B2I201 = {1: True, 2: False}
# Block 2 item 227 — any registration.
B2I227 = {1: True, 2: False}

# Block 2 item 1120 (in L12) — collateral-free/subsidized code.
B2I1120 = {
    1: "collateral-free loan",
    2: "subsidized loan",
    3: "neither (regular commercial terms)",
}


def apply_label_map(series, mapping: dict, default: str = "UNKNOWN"):
    """Map numeric or string codes to labels; NaN propagates to NaN."""
    import pandas as pd
    def _f(v):
        if pd.isna(v):
            return pd.NA
        return mapping.get(v if isinstance(v, str) else int(v), default)
    return series.map(_f)


__all__ = [
    "B2I204_OWNERSHIP", "OWNERSHIP_FORM_LABELS",
    "B2I209", "B2I211", "B2I212", "B2I213", "B2I214", "B2I216",
    "B2I220", "B2I222", "B2I223", "B2I219", "B2I201", "B2I227",
    "B2I1120", "apply_label_map",
]
