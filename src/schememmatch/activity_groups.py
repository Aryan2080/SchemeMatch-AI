"""L3 Block 2.1 activity-flag -> 5 broader economic group crosswalk.

Vol II p.20 defines 14 binary activity flags (items 251-264) carried in L3
columns b2pt1i251..b2pt1i264. Per the Stage 4 authorization, we expose:

  1. All 14 original flags (preserved for traceability).
  2. 5 multi-hot activity groups derived from them.

An establishment can declare multiple activities, so the derived groups are
multi-hot (an establishment with items 252 = 1 and 256 = 1 has BOTH
`activity_group_trade = 1` AND `activity_group_accommodation_food = 1`).

The group definitions follow Vol II p.20 NIC mapping and Stage 2.2 lineage.
"""
from __future__ import annotations

ACTIVITY_FLAGS = {
    "b2pt1i251": "manufacturing / non-captive power / transmission",
    "b2pt1i252": "trading",
    "b2pt1i253": "transportation, travel agency, tour operator",
    "b2pt1i254": "warehousing and support activities of transportation",
    "b2pt1i255": "postal and courier activities",
    "b2pt1i256": "accommodation and food service activities",
    "b2pt1i257": "information and communications activities",
    "b2pt1i258": "financial activities",
    "b2pt1i259": "real estate, rental and leasing activities",
    "b2pt1i260": "business and professional service activities",
    "b2pt1i261": "educational activities",
    "b2pt1i262": "human health, social work, veterinary activities",
    "b2pt1i263": "other personal service activities",
    "b2pt1i264": "other activities",
}

# Multi-hot group definitions. Each key is a derived feature name, each value
# is the set of underlying activity-flag columns that contribute to it. An
# establishment gets group=1 if ANY underlying flag is 1 (per Vol II yes-1 code).
ACTIVITY_GROUPS: dict[str, set[str]] = {
    "activity_group_manufacturing":          {"b2pt1i251"},
    "activity_group_trade":                   {"b2pt1i252"},
    "activity_group_transport_logistics":     {"b2pt1i253", "b2pt1i254", "b2pt1i255"},
    "activity_group_accommodation_food":      {"b2pt1i256"},
    "activity_group_other_services":          {"b2pt1i257", "b2pt1i258", "b2pt1i259",
                                                "b2pt1i260", "b2pt1i261", "b2pt1i262",
                                                "b2pt1i263", "b2pt1i264"},
}

__all__ = ["ACTIVITY_FLAGS", "ACTIVITY_GROUPS"]
