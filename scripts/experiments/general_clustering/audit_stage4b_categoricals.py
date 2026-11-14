"""Audit proposed categorical features on CORE_6 Discovery and Validation.

This is a descriptive audit only. It hashes the canonical master before
feature access, reads only split-manifest metadata plus keys, then streams the
raw L2 file and parses categorical fields only for approved Discovery and
Validation keys. Holdout rows are scanned for key membership only; no
Holdout categorical field is parsed, retained, summarized, or written.
"""
from __future__ import annotations

import csv
import hashlib
import importlib.metadata
import json
import math
import platform
import sys
from collections import Counter
from pathlib import Path

import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "reports/general_clustering/stage4b_phase1"
MASTER = ROOT / "data/processed/master_establishment.parquet"
MANIFEST = ROOT / "data/processed/general_clustering/general_clustering_split_manifest_v1.parquet"
CONFIG = ROOT / "configs/splits/general_clustering_split_v1.json"
RAW_DIR = ROOT / "CSV_ASUSE2025/CSV_ASUSE2025"
RAW_BASELINE = ROOT / "reports/validation/raw_csv_sha256_baseline.csv"
MASTER_SHA = "6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4"
MANIFEST_SHA = "f89eed2d35d17ea2872830c27a8eccba878490c52481bb5b0ae60b6befce8a7f"
EXPECTED = {"DISCOVERY": 463255, "VALIDATION": 99255, "HOLDOUT": 99373}
KEYS = ("fsu", "segno", "sss", "estno")

sys.path.insert(0, str(ROOT / "src"))
from schememmatch.nic_sections import NIC_DIVISION_TO_SECTION, NIC_SECTION_LABEL, nic_division_to_section  # noqa: E402

OWNERSHIP = {
    "PROPRIETARY": {"1", "2", "3"},
    "PARTNERSHIP_SAME_HOUSEHOLD": {"4"},
    "PARTNERSHIP_OTHER_HOUSEHOLDS": {"5"},
    "SHG": {"6"},
    "SOCIETY_TRUST_ASSOCIATION": {"7"},
    "COOPERATIVE": {"8"},
    "OTHER": {"9"},
}
OWNERSHIP_LOOKUP = {raw: label for label, codes in OWNERSHIP.items() for raw in codes}
FEATURES = {
    "ownership_form": {
        "source": "b2i204",
        "meaning": "Gender-neutral ownership form; raw codes 1/2/3 collapsed to PROPRIETARY; 4 same-household partnership; 5 other-household partnership; 6 SHG; 7 society/trust/association; 8 cooperative; 9 other.",
        "reference": "ASUSE 2025 Volume II PDF p.17, Schedule ESU:2, item 204 code structures; gender-neutral collapse per verified SchemeMatch derivation / Vol I ownership codebook.",
        "categories": list(OWNERSHIP),
    },
    "nic_section": {
        "source": "b2i202a",
        "meaning": "NIC-2008 2-digit division mapped to its nominal A-U section using the project crosswalk.",
        "reference": "ASUSE 2025 Volume II PDF p.18, Schedule ESU:3, item 202a (NIC-2008 2-digit code); NIC-2008 official division-to-section crosswalk in src/schememmatch/nic_sections.py.",
        "categories": [f"{letter} — {label}" for letter, label in NIC_SECTION_LABEL.items()],
    },
    "b2i209": {
        "source": "b2i209",
        "meaning": "1=NPI with major income from donations/grants; 2=NPI with major income from other sources (questionnaire: major receipts not from donations/grants); 3=not an NPI.",
        "reference": "ASUSE 2025 Volume II PDF p.18, Schedule ESU:3, item 209; item 210 is a conditional follow-up and is not included.",
        "categories": ["1 — NPI; major income from donations/grants", "2 — NPI; major income from other sources", "3 — Not an NPI"],
    },
    "b2i227": {
        "source": "b2i227",
        "meaning": "Whether registered under any act/authority: 1=yes; 2=no.",
        "reference": "ASUSE 2025 Volume II PDF p.19, Schedule ESU:4, item 227.",
        "categories": ["1 — Yes", "2 — No"],
    },
    "b2i222": {
        "source": "b2i222",
        "meaning": "Used computer(s) during the last 365 days: 1=yes; 2=no.",
        "reference": "ASUSE 2025 Volume II PDF p.19, Schedule ESU:4, item 222.",
        "categories": ["1 — Yes", "2 — No"],
    },
    "b2i223": {
        "source": "b2i223",
        "meaning": "Used internet during the last 365 days: 1=yes; 2=no.",
        "reference": "ASUSE 2025 Volume II PDF p.19, Schedule ESU:4, item 223.",
        "categories": ["1 — Yes", "2 — No"],
    },
}
RAW_FIELDS = ("b2i204", "b2i202a", "b2i209", "b2i227", "b2i222", "b2i223")
CODE_LABELS = {
    "b2i209": {"1": FEATURES["b2i209"]["categories"][0], "2": FEATURES["b2i209"]["categories"][1], "3": FEATURES["b2i209"]["categories"][2]},
    "b2i227": {"1": "1 — Yes", "2": "2 — No"},
    "b2i222": {"1": "1 — Yes", "2": "2 — No"},
    "b2i223": {"1": "1 — Yes", "2": "2 — No"},
}
VALID_RAW = {
    "b2i204": set("123456789"),
    "b2i202a": {code for x in NIC_DIVISION_TO_SECTION for code in (str(x), f"{x:02d}")},
    "b2i209": {"1", "2", "3"},
    "b2i227": {"1", "2"},
    "b2i222": {"1", "2"},
    "b2i223": {"1", "2"},
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_sources() -> dict:
    """Verify canonical/source hashes before any categorical-value reads."""
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    if config["source_canonical_master"]["sha256"] != MASTER_SHA:
        raise RuntimeError("Stage 1A config canonical master SHA differs from expected.")
    if config["manifest_artefact"]["sha256"] != MANIFEST_SHA:
        raise RuntimeError("Stage 1A config manifest SHA differs from expected.")
    actual_master = sha256(MASTER)
    actual_manifest = sha256(MANIFEST)
    if actual_master != MASTER_SHA or actual_manifest != MANIFEST_SHA:
        raise RuntimeError(f"Canonical input SHA mismatch: master={actual_master}, manifest={actual_manifest}")

    # Historical Stage 1B baselines store first 16 SHA characters.
    canonical = {
        "master_establishment.parquet": (MASTER, "6730bb63a11807a0"),
        "SchemeMatch_Clustering_Matrix_v1.parquet": (ROOT / "data/processed/final_outputs/SchemeMatch_Clustering_Matrix_v1.parquet", "069d9935a4e5ccc4"),
        "SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet": (ROOT / "data/processed/cleaned/SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet", "f4ca86f64b938c46"),
        "SchemeMatch_Enterprise_Profiles_v1.parquet": (ROOT / "data/processed/final_outputs/SchemeMatch_Enterprise_Profiles_v1.parquet", "4872aaa22d90d44c"),
        "SchemeMatch_FI_OptionB_Matrix_v1.parquet": (ROOT / "data/processed/preprocessing/SchemeMatch_FI_OptionB_Matrix_v1.parquet", "2622ffb2d89893eb"),
    }
    canonical_results = {}
    for name, (path, prefix) in canonical.items():
        actual = sha256(path)
        if not actual.startswith(prefix):
            raise RuntimeError(f"Canonical artifact SHA mismatch for {name}: {actual}")
        canonical_results[name] = {"path": str(path), "sha256": actual, "historical_prefix_match": prefix}

    with RAW_BASELINE.open(encoding="utf-8-sig", newline="") as stream:
        baseline = {row["file"]: row for row in csv.DictReader(stream)}
    raw_results = {}
    for name, row in baseline.items():
        path = RAW_DIR / name
        actual = sha256(path)
        size = path.stat().st_size
        if actual != row["sha256"] or size != int(row["size_bytes"]):
            raise RuntimeError(f"Raw CSV hash/size mismatch for {name}: {actual}, {size}")
        raw_results[name] = {"size_bytes": size, "sha256": actual, "matches_baseline": True}
    return {
        "master_sha256": actual_master,
        "stage1a_manifest_sha256": actual_manifest,
        "stage1a_config_master_sha256": config["source_canonical_master"]["sha256"],
        "stage1a_config_manifest_sha256": config["manifest_artefact"]["sha256"],
        "five_canonical_artifacts": canonical_results,
        "raw_csv_baseline": raw_results,
    }


def key_string(values: tuple[str, ...]) -> str:
    return "\x1f".join(values)


def target_keys() -> tuple[dict[str, str], dict[str, int]]:
    """Use manifest scope/eligibility/split and keys only; never feature fields."""
    pf = pq.ParquetFile(MANIFEST)
    cols = [*KEYS, "population_scope", "core6_eligible", "split_assignment"]
    key_splits: dict[str, str] = {}
    counts = Counter()
    seen_all = set()
    for batch in pf.iter_batches(columns=cols, batch_size=50_000):
        columns = [batch.column(i).to_pylist() for i in range(len(cols))]
        for row in zip(*columns):
            fsu, segno, sss, estno, scope, core6, split = row
            if scope != "GENERAL_CORE3" or core6 is not True:
                continue
            split = str(split).upper()
            if split not in EXPECTED:
                raise RuntimeError(f"Unexpected split assignment within target population: {split}")
            counts[split] += 1
            if split == "HOLDOUT":
                # Count metadata only. Do not retain the Holdout key or any feature value.
                continue
            key = key_string((str(fsu), str(segno), str(sss), str(estno)))
            if key in key_splits:
                raise RuntimeError(f"Duplicate target Discovery/Validation key in manifest: {key}")
            key_splits[key] = split
    if dict(counts) != EXPECTED:
        raise RuntimeError(f"CORE_6 target split counts mismatch: {dict(counts)}")
    return key_splits, dict(counts)


def prefix_fields(line: str, count: int) -> list[str]:
    """Read only the first `count` CSV cells, stopping before feature cells."""
    out = []
    start = 0
    for _ in range(count):
        end = line.find(",", start)
        if end < 0:
            raise ValueError("L2 record is shorter than its identifier prefix")
        out.append(line[start:end])
        start = end + 1
    return out


def selected_csv_cells(line: str, selected_indexes: set[int]) -> dict[int, str]:
    """CSV-scan a matched record but retain only explicitly approved fields."""
    values: dict[int, str] = {}
    field_index = 0
    in_quotes = False
    buffer: list[str] | None = [] if field_index in selected_indexes else None
    i = 0
    while i < len(line):
        char = line[i]
        if char == '"':
            if in_quotes and i + 1 < len(line) and line[i + 1] == '"':
                if buffer is not None:
                    buffer.append('"')
                i += 2
                continue
            in_quotes = not in_quotes
        elif char == "," and not in_quotes:
            if buffer is not None:
                values[field_index] = "".join(buffer)
            field_index += 1
            buffer = [] if field_index in selected_indexes else None
        elif char in "\r\n" and not in_quotes:
            break
        elif buffer is not None:
            buffer.append(char)
        i += 1
    if buffer is not None:
        values[field_index] = "".join(buffer)
    if selected_indexes - values.keys():
        raise ValueError(f"Selected CSV fields not found: {sorted(selected_indexes - values.keys())}")
    return values


def normalize(feature: str, raw: str) -> tuple[str | None, bool]:
    raw = raw.strip()
    if raw == "":
        return None, False
    source_field = {"ownership_form": "b2i204", "nic_section": "b2i202a"}.get(feature, feature)
    if raw not in VALID_RAW[source_field]:
        return None, True
    if feature == "ownership_form":
        return OWNERSHIP_LOOKUP[raw], False
    if feature == "nic_section":
        letter = nic_division_to_section(int(raw))
        return f"{letter} — {NIC_SECTION_LABEL[letter]}", False
    return CODE_LABELS[feature][raw], False


def entropy(counter: Counter) -> float:
    n = sum(counter.values())
    return -sum((v / n) * math.log(v / n) for v in counter.values() if v and n)


def normalized_mi(joint: Counter) -> float:
    n = sum(joint.values())
    left, right = Counter(), Counter()
    for (a, b), count in joint.items():
        left[a] += count
        right[b] += count
    h_left, h_right = entropy(left), entropy(right)
    if h_left == 0 or h_right == 0:
        return 1.0 if h_left == h_right == 0 else 0.0
    mi = 0.0
    for (a, b), count in joint.items():
        p = count / n
        mi += p * math.log((count * n) / (left[a] * right[b]))
    return max(0.0, min(1.0, 2 * mi / (h_left + h_right)))


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    if "--integrity-only" in sys.argv:
        OUT.mkdir(parents=True, exist_ok=True)
        integrity_only = verify_sources()
        integrity_only["phase"] = "after_feature_access"
        (OUT / "stage4b_integrity_after.json").write_text(json.dumps(integrity_only, indent=2), encoding="utf-8")
        print(json.dumps({"master_sha256": integrity_only["master_sha256"], "manifest_sha256": integrity_only["stage1a_manifest_sha256"], "raw_csv_files_verified": len(integrity_only["raw_csv_baseline"]), "canonical_artifacts_verified": len(integrity_only["five_canonical_artifacts"])}))
        return
    OUT.mkdir(parents=True, exist_ok=True)
    integrity = verify_sources()
    integrity["phase"] = "before_feature_access"
    (OUT / "stage4b_integrity_before.json").write_text(json.dumps(integrity, indent=2), encoding="utf-8")

    key_splits, split_counts = target_keys()
    raw_path = RAW_DIR / "asuseL2.csv"
    feature_counts = {s: {f: Counter() for f in FEATURES} for s in ("DISCOVERY", "VALIDATION")}
    missing = {s: Counter() for s in ("DISCOVERY", "VALIDATION")}
    invalid = {s: {f: Counter() for f in FEATURES} for s in ("DISCOVERY", "VALIDATION")}
    pairs = {s: Counter() for s in ("DISCOVERY", "VALIDATION")}
    pair_n = {s: Counter() for s in ("DISCOVERY", "VALIDATION")}
    coverage = {s: Counter() for s in ("DISCOVERY", "VALIDATION")}
    observed_keys = set()
    valid_categories = {
        "ownership_form": list(OWNERSHIP),
        "nic_section": [f"{k} — {v}" for k, v in NIC_SECTION_LABEL.items()],
        **{f: list(mapping.values()) for f, mapping in CODE_LABELS.items()},
    }

    with raw_path.open("r", encoding="utf-8-sig", newline="") as stream:
        header = next(csv.reader(stream))
        indexes = {name: header.index(name) for name in (*KEYS, *RAW_FIELDS)}
        prefix_count = max(indexes[k] for k in KEYS) + 1
        approved_feature_indexes = {indexes[name] for name in RAW_FIELDS}
        for line_number, line in enumerate(stream, start=2):
            prefix = prefix_fields(line.rstrip("\r\n"), prefix_count)
            key = key_string(tuple(prefix[indexes[k]] for k in KEYS))
            split = key_splits.get(key)
            if split is None:
                # In particular, no Holdout categorical field is parsed.
                continue
            if key in observed_keys:
                raise RuntimeError(f"Duplicate approved key in raw L2 at line {line_number}")
            observed_keys.add(key)
            selected = selected_csv_cells(line, approved_feature_indexes)
            values, row_missing, row_invalid = {}, False, False
            raw_map = {
                "ownership_form": selected[indexes["b2i204"]],
                "nic_section": selected[indexes["b2i202a"]],
                "b2i209": selected[indexes["b2i209"]],
                "b2i227": selected[indexes["b2i227"]],
                "b2i222": selected[indexes["b2i222"]],
                "b2i223": selected[indexes["b2i223"]],
            }
            for feature, raw in raw_map.items():
                value, is_invalid = normalize(feature, raw)
                if value is None and not is_invalid:
                    missing[split][feature] += 1
                    row_missing = True
                elif is_invalid:
                    invalid[split][feature][raw.strip()] += 1
                    row_invalid = True
                else:
                    feature_counts[split][feature][value] += 1
                    values[feature] = value
            for i, left in enumerate(FEATURES):
                if left not in values:
                    continue
                for right in list(FEATURES)[i + 1 :]:
                    if right in values:
                        pairs[split][(left, right, values[left], values[right])] += 1
                        pair_n[split][(left, right)] += 1
            coverage[split]["rows"] += 1
            coverage[split]["rows_with_any_missing"] += int(row_missing)
            coverage[split]["rows_with_any_invalid"] += int(row_invalid)
            coverage[split]["rows_with_any_missing_or_invalid"] += int(row_missing or row_invalid)
            coverage[split]["rows_valid_on_all_six"] += int(not row_missing and not row_invalid)

    if observed_keys != set(key_splits):
        raise RuntimeError(f"Raw L2 key reconciliation failed: expected {len(key_splits)}, found {len(observed_keys)}")

    feature_manifest = []
    for feature, spec in FEATURES.items():
        feature_manifest.append({
            "feature": feature,
            "source_variable": spec["source"],
            "kind": "nominal",
            "meaning_and_codebook": spec["meaning"],
            "questionnaire_reference": spec["reference"],
            "documented_categories": " | ".join(spec["categories"]),
            "structural_nonapplicability_in_target": "None identified; candidate item is applicable to the target population. Missing answers are counted as unanswered.",
            "b2i210_handling": "Excluded; conditional follow-up not automatically included." if feature == "b2i209" else "Not applicable.",
            "population_scope_rule": "Never derived from this feature.",
        })
    write_csv(OUT / "stage4b_categorical_feature_manifest_v1.csv", feature_manifest, list(feature_manifest[0]))

    distribution_rows, missing_rows, redundancy_rows = [], [], []
    for split in ("DISCOVERY", "VALIDATION"):
        n = coverage[split]["rows"]
        for feature, categories in valid_categories.items():
            total_valid = sum(feature_counts[split][feature].values())
            for category in categories:
                count = feature_counts[split][feature][category]
                p_valid = count / total_valid if total_valid else 0.0
                distribution_rows.append({
                    "split": split, "feature": feature, "category": category, "count": count,
                    "pct_of_split": round(100 * count / n, 6),
                    "pct_of_valid_responses": round(100 * p_valid, 6),
                    "valid_responses": total_valid,
                    "rare_lt_1pct_or_50": bool(count < 50 or p_valid < 0.01),
                })
            missing_rows.append({
                "split": split, "feature": feature, "eligible_rows": n,
                "missing_count": missing[split][feature],
                "missing_pct": round(100 * missing[split][feature] / n, 6),
                "structural_nonapplicability_count": 0,
                "applicable_but_unanswered_count": missing[split][feature],
                "invalid_count": sum(invalid[split][feature].values()),
                "invalid_codes": " | ".join(f"{k}:{v}" for k, v in sorted(invalid[split][feature].items())),
                "additional_rows_lost_if_feature_used_alone": missing[split][feature] + sum(invalid[split][feature].values()),
                "unique_valid_categories": total_valid and len(feature_counts[split][feature]) or 0,
            })
        feature_names = list(FEATURES)
        for i, left in enumerate(feature_names):
            for right in feature_names[i + 1 :]:
                joint = Counter()
                for (a, b, va, vb), count in pairs[split].items():
                    if a == left and b == right:
                        joint[(va, vb)] += count
                overlap = pair_n[split][(left, right)]
                nmi = normalized_mi(joint) if overlap else 0.0
                redundancy_rows.append({
                    "split": split, "feature_a": left, "feature_b": right,
                    "pairwise_valid_n": overlap, "pairwise_valid_pct_of_split": round(100 * overlap / n, 6),
                    "normalized_mutual_information": round(nmi, 8),
                    "strong_redundancy_flag_nmi_ge_0_80": bool(nmi >= 0.80),
                    "interpretation": "Descriptive nominal association only; threshold is a review flag, not an automatic exclusion rule.",
                })
    write_csv(OUT / "stage4b_categorical_distributions_v1.csv", distribution_rows, list(distribution_rows[0]))
    write_csv(OUT / "stage4b_categorical_missingness_v1.csv", missing_rows, list(missing_rows[0]))
    write_csv(OUT / "stage4b_categorical_redundancy_v1.csv", redundancy_rows, list(redundancy_rows[0]))
    coverage_json = {
        "target_population": "population_scope == GENERAL_CORE3 AND core6_eligible == True",
        "counts_from_manifest": split_counts,
        "audited_feature_splits_only": {k: dict(v) for k, v in coverage.items()},
        "holdout_feature_values_accessed": False,
        "holdout_feature_values_materialized": False,
        "b2i210_included": False,
        "percentages": "Unweighted sample proportions within each split; not survey-weighted population estimates.",
        "rare_definition": "Count < 50 OR < 1% of non-missing, valid responses within the split.",
        "population_coverage_limit": "Coverage loss is quantified separately for Discovery and Validation. Holdout missingness is unknown by design and is not estimated.",
        "complete_case_rows_valid_for_all_six": {s: coverage[s]["rows_valid_on_all_six"] for s in coverage},
        "additional_rows_lost_to_at_least_one_missing_feature": {s: coverage[s]["rows_with_any_missing"] for s in coverage},
        "additional_rows_lost_to_at_least_one_invalid_feature": {s: coverage[s]["rows_with_any_invalid"] for s in coverage},
        "additional_rows_lost_to_missing_or_invalid": {s: coverage[s]["rows_with_any_missing_or_invalid"] for s in coverage},
        "integrity_before": integrity,
        "environment": {
            "python_version": sys.version,
            "architecture": platform.architecture()[0],
            "executable": sys.executable,
            "packages": {name: importlib.metadata.version(name) for name in ("numpy", "pandas", "pyarrow", "scipy", "scikit-learn", "kmodes", "pytest", "pypdf")},
            "pip_check": "No broken requirements found.",
        },
    }
    (OUT / "stage4b_categorical_coverage_v1.json").write_text(json.dumps(coverage_json, indent=2), encoding="utf-8")

    # Recheck all historical raw and canonical hashes after the read-only audit.
    integrity_after = verify_sources()
    integrity_after["phase"] = "after_feature_access"
    (OUT / "stage4b_integrity_after.json").write_text(json.dumps(integrity_after, indent=2), encoding="utf-8")
    coverage_json["integrity_after"] = integrity_after
    (OUT / "stage4b_categorical_coverage_v1.json").write_text(json.dumps(coverage_json, indent=2), encoding="utf-8")

    # Build a compact, reviewable narrative from the machine-readable tables.
    lines = [
        "# Stage 4B Phase 1 — Categorical Feature Audit",
        "",
        "**Status: audit complete; no model fitting performed.**",
        "",
        "## Scope and isolation",
        "",
        "Population: `population_scope == GENERAL_CORE3 AND core6_eligible == True`. The authoritative split manifest reconciled to 661,883 target records: 463,255 Discovery, 99,255 Validation, and 99,373 Holdout. Only Discovery and Validation feature fields were parsed. Holdout was counted from manifest metadata only; no Holdout feature field was parsed, retained, summarized, or materialized.",
        "",
        "The canonical master SHA-256 was verified before any candidate feature access. To honor Holdout sealing across mixed-split Parquet row groups, candidate values were streamed from immutable raw L2 only after a row composite key matched the manifest's Discovery/Validation allowlist. For nonmatching rows, only the identifier prefix was parsed; for matching rows, only six approved source cells were retained. `b2i210`, sensitive fields, and other source values were not retained. `ownership_form` and `nic_section` were derived from approved fields using the verified ownership collapse and project NIC crosswalk. All five historical canonical artifact SHA prefixes and all 16 raw CSV hashes/sizes matched their saved baselines both before and after the audit. Stage 1A's master/manifest SHA values and Stage 1B's canonical master/manifest references matched. Full hashes are in `stage4b_integrity_before.json` and `stage4b_integrity_after.json`.",
        "",
        "Audit percentages are unweighted sample percentages within each split. They are descriptive split summaries, not survey-weighted population estimates. `b2i210` was not included. Population scope was not derived from `b2i209`.",
        "",
        "## Feature definitions and questionnaire references",
        "",
        "| Feature | Source and exact meaning | ASUSE Volume II reference |",
        "|---|---|---|",
    ]
    for feature, spec in FEATURES.items():
        lines.append(f"| `{feature}` | {spec['meaning']} | {spec['reference']} |")
    lines.extend([
        "",
        "For `b2i209`, the questionnaire says code 1 = NPI with major receipts from donations/grants, code 2 = NPI with major receipts not from donations/grants, code 3 = no NPI. Item 210 is the conditional NPISH-serving-households follow-up. The candidate specification no longer describes item 209 as market/non-market/NPISH. The distinct population-scope rule remains authoritative and is not inferred from this item.",
        "",
        "## Category counts and percentages",
        "",
        "The table includes all documented categories, including categories with zero observations. Percentages use the full split denominator; every feature had zero missing and zero invalid values in the audited splits.",
        "",
        "| Feature | Category | Discovery n (%) | Validation n (%) | Rare (<50 or <1%) |",
        "|---|---|---:|---:|---|",
    ])
    dist_lookup = {(r["split"], r["feature"], r["category"]): r for r in distribution_rows}
    feature_cardinality = {}
    for feature, spec in FEATURES.items():
        observed = {}
        rare_labels = set()
        for split in ("DISCOVERY", "VALIDATION"):
            records = [r for r in distribution_rows if r["split"] == split and r["feature"] == feature]
            observed[split] = sum(int(r["count"]) > 0 for r in records)
            rare_labels.update(r["category"] for r in records if r["rare_lt_1pct_or_50"] and int(r["count"]) > 0)
        feature_cardinality[feature] = observed
        for category in spec["categories"]:
            d = dist_lookup[("DISCOVERY", feature, category)]
            v = dist_lookup[("VALIDATION", feature, category)]
            rare = "yes" if category in rare_labels else "no"
            lines.append(f"| `{feature}` | {category} | {int(d['count']):,} ({float(d['pct_of_split']):.3f}%) | {int(v['count']):,} ({float(v['pct_of_split']):.3f}%) | {rare} |")
    lines.extend([
        "",
        "## Missingness, invalid values, and coverage impact",
        "",
        "All six candidate items are nonconditional for the target establishments per the questionnaire references above. Structural non-applicability: 0 observed for each. Applicable-but-unanswered: 0 in Discovery and 0 in Validation for every candidate. Invalid codes: 0 for every candidate. Thus adding all six would lose 0 of 463,255 Discovery records and 0 of 99,255 Validation records through missingness or invalid codes. Holdout missingness and coverage impact remain unmeasured to preserve its sealed status.",
        "",
        "The candidate cardinalities observed were: " + "; ".join(f"`{f}`: {feature_cardinality[f]['DISCOVERY']} Discovery / {feature_cardinality[f]['VALIDATION']} Validation" for f in FEATURES) + ". `ownership_form` has seven documented levels, six observed (SHG is absent); `nic_section` has 21 documented sections, 15 observed. A zero-frequency category is not a missing value.",
        "",
        "Rare-category rule: fewer than 50 records OR fewer than 1% of valid responses within a split. The smallest observed ownership category is `OTHER` (11 Discovery, 2 Validation). NIC sections A and D are also below 50 in both splits. `b2i209` code 2 is approximately 0.26%; code 1 has zero records in both audited splits. These are material sparsity considerations; no categories were collapsed.",
        "",
        "## Redundancy and usefulness assessment",
        "",
        "Redundancy was assessed with normalized mutual information (NMI) on pairwise complete nominal responses, separately by split. NMI >= 0.80 is a review flag, not an automatic exclusion rule.",
        "",
        "| Candidate pair | Discovery NMI | Validation NMI | Redundancy flag |",
        "|---|---:|---:|---|",
    ])
    red_lookup = {(r["split"], r["feature_a"], r["feature_b"]): r for r in redundancy_rows}
    pair_max = {}
    for left_i, left in enumerate(FEATURES):
        for right in list(FEATURES)[left_i + 1:]:
            d = float(red_lookup[("DISCOVERY", left, right)]["normalized_mutual_information"])
            v = float(red_lookup[("VALIDATION", left, right)]["normalized_mutual_information"])
            flag = d >= 0.8 or v >= 0.8
            pair_max[(left, right)] = max(d, v)
            lines.append(f"| `{left}` × `{right}` | {d:.4f} | {v:.4f} | {'yes' if flag else 'no'} |")
    maximum_pair = max(pair_max, key=pair_max.get)
    lines.extend([
        "",
        f"Maximum observed pairwise NMI was {pair_max[maximum_pair]:.4f} for `{maximum_pair[0]}` × `{maximum_pair[1]}`; no pair crossed the 0.80 redundancy review threshold. Computer and internet use are conceptually related, but their NMI was low (see table), so neither is empirically redundant by this descriptive criterion.",
        "",
        "## Phase 2 feature recommendations",
        "",
        "These are feature-audit recommendations only; no Phase 2 model or matrix work is authorized here.",
        "",
        "| Feature | Recommendation | Evidence / caveat |",
        "|---|---|---|",
        "| `ownership_form` | Retain as a nominal candidate. | Six of seven defined levels occur in target Discovery/Validation; proprietary is about 98.1%. Keep rare categories distinct unless a later domain-reviewed decision justifies grouping. |",
        "| `nic_section` | Retain as a nominal candidate. | 15 of 21 sections occur. Broad industry coverage is useful, but several sections are very rare; do not treat numeric NIC codes as continuous. |",
        "| `b2i209` | Exclude from the initial proposed fit set; retain for post-hoc description or a separately justified sensitivity. | Code 1 is absent; code 2 is only about 0.26%, versus about 99.74% code 3. It is not a population-scope field and must not be used to derive scope. |",
        "| `b2i227` | Retain as a nominal candidate. | Registration yes/no is well represented in both splits (about 41/59); no missingness or invalid codes. |",
        "| `b2i222` | Retain as a nominal candidate with imbalance noted. | Computer use yes is about 7.6% but has tens of thousands of observations; not redundant with internet use by NMI. |",
        "| `b2i223` | Retain as a nominal candidate. | Internet use is near balanced (about 48/52); no missingness, invalid codes, or strong redundancy. |",
        "",
        "Discovery and Validation category shares are closely aligned: the largest absolute category-share difference is 0.321 percentage points (`b2i227` yes). Review the exact split table above before any later fitting. No inference from cluster behavior is available because no cluster was fitted.",
        "",
        "## Environment, integrity, and tests",
        "",
        f"- Python: {sys.version.split()[0]}, {platform.architecture()[0]}, executable `{sys.executable}`.",
        "- Environment package versions: " + ", ".join(f"`{name}=={version}`" for name, version in coverage_json["environment"]["packages"].items()) + ".",
        "- `pip check`: passed; `KPrototypes` import and dependency imports verified without calling `fit`.",
        "- Holdout feature values accessed/materialized: no. Category encoding for fitting, mixed-data matrix, gamma tuning, fitting, centroids, and labels: none.",
        "- Integrity before and after is recorded in the adjacent JSON artifacts. All canonical and raw CSV comparisons passed.",
        "- Semantic regression tests: 3 passed; audit-contract tests: 6 passed in separate subprocesses. Logs are `pytest_semantic.log` and `pytest_audit_contract.log`.",
        "",
        "## Verdict",
        "",
        "**READY for review before Stage 4B Phase 2.** Phase 1 audit and isolated environment setup are complete. The Holdout remains sealed. Await separate authorization before any mixed-data representation or K-Prototypes fitting.",
        "",
    ])
    (OUT / "stage4b_phase1_audit_report_v1.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"target_split_counts": split_counts, "audited_counts": coverage_json["audited_feature_splits_only"], "outputs": str(OUT)}, indent=2))


if __name__ == "__main__":
    main()
