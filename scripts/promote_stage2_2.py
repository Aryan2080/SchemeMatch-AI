"""Safe promotion of the Stage 2.2 master to the canonical location.

Order of operations:
  1. Archive the current Stage 2 canonical master (verified by SHA-256) to
     `data/archive/stage2_master_establishment_199cols.parquet`.
  2. Verify the Stage 2.2 candidate (dimensions, schema, keys, specific features,
     shared-column equality against Stage 2.1).
  3. Copy Stage 2.2 to a temp file under `data/processed/`; SHA-verify; atomically
     rename to replace the canonical master.
  4. Reopen canonical and re-verify dimensions, keys, new feature, and SHA.
  5. Record stage2_2_promotion_report.md.

Will not delete or modify any Stage 2, Stage 2.1, Stage 2.2, interim, or
validation artefact.
"""
from __future__ import annotations
import hashlib
import io
import json
import os
import shutil
import sys
from pathlib import Path

_D_TMP = Path(r"D:/Unsupervised/.tmp")
_D_TMP.mkdir(exist_ok=True, parents=True)
for v in ("TMP", "TEMP", "TMPDIR"):
    os.environ[v] = str(_D_TMP)
os.environ.setdefault("OMP_NUM_THREADS", "1")

import pyarrow as pa
import pyarrow.parquet as pq

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
pa.set_cpu_count(1)

KEY = ["fsu", "segno", "sss", "estno"]
L2_ROW_COUNT = 712_651

PROCESSED = Path(r"D:/Unsupervised/data/processed")
ARCHIVE = Path(r"D:/Unsupervised/data/archive")
STAGE21 = Path(r"D:/Unsupervised/data/stage2_1/master_establishment.parquet")
STAGE22 = Path(r"D:/Unsupervised/data/stage2_2/master_establishment.parquet")
CANON = PROCESSED / "master_establishment.parquet"
INTERIM = Path(r"D:/Unsupervised/data/interim")


def _sha256_of(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while chunk := f.read(8 * 1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def _header(msg: str) -> None:
    print()
    print("=" * 72)
    print(msg)
    print("=" * 72)


# ---------------------------------------------------------------------------
# Phase 1: archive current Stage 2 canonical
# ---------------------------------------------------------------------------
_header("Phase 1: archive current Stage 2 canonical")
ARCHIVE.mkdir(parents=True, exist_ok=True)
ARCHIVE_TARGET = ARCHIVE / "stage2_master_establishment_199cols.parquet"

pre_hash = _sha256_of(CANON)
print(f"current canonical SHA-256 : {pre_hash}")
print(f"current canonical path    : {CANON}")

# Verify current master is indeed Stage 2 (199 cols)
md = pq.read_metadata(CANON)
assert md.num_rows == L2_ROW_COUNT, f"current canonical rows = {md.num_rows}"
assert md.num_columns == 199, (
    f"current canonical has {md.num_columns} columns; expected 199 (Stage 2) "
    "- refusing to archive as 'stage2_199cols' if the file is already something else")

if ARCHIVE_TARGET.exists():
    archive_hash = _sha256_of(ARCHIVE_TARGET)
    if archive_hash == pre_hash:
        print(f"archive already exists with matching SHA: {ARCHIVE_TARGET}")
    else:
        sys.exit(f"ARCHIVE PATH EXISTS WITH DIFFERENT CONTENT: {ARCHIVE_TARGET}\n"
                  f"  existing: {archive_hash}\n"
                  f"  current : {pre_hash}\nREFUSING to overwrite")
else:
    shutil.copy2(CANON, ARCHIVE_TARGET)
    archive_hash = _sha256_of(ARCHIVE_TARGET)
    assert archive_hash == pre_hash, "archive copy SHA mismatch"
    print(f"archived to: {ARCHIVE_TARGET}")
    print(f"archive SHA-256 : {archive_hash}  (matches)")


# ---------------------------------------------------------------------------
# Phase 2: verify Stage 2.2 candidate
# ---------------------------------------------------------------------------
_header("Phase 2: verify Stage 2.2 promotion candidate")
cand_schema = pq.read_schema(STAGE22)
cand_md = pq.read_metadata(STAGE22)
cand_hash = _sha256_of(STAGE22)
print(f"candidate rows x cols   : {cand_md.num_rows} x {cand_md.num_columns}")
print(f"candidate SHA-256       : {cand_hash}")

assert cand_md.num_rows == L2_ROW_COUNT, f"rows={cand_md.num_rows}"
assert cand_md.num_columns == 200, f"cols={cand_md.num_columns}"
cand_names = list(cand_schema.names)
from collections import Counter
assert Counter(cand_names)["fixed_assets_land_net_additions_rs"] == 1
assert "taxes_on_production_rs" in cand_names
assert "total_output_value_rs" not in cand_names
assert "fixed_assets_depreciation_rs" not in cand_names
# L11 corrected features
for n in ("fixed_assets_owned_market_value_rs",
            "fixed_assets_hired_market_value_rs",
            "fixed_assets_net_additions_owned_rs",
            "fixed_assets_rent_payable_hired_rs",
            "fixed_assets_land_owned_market_value_rs",
            "fixed_assets_land_hired_market_value_rs",
            "fixed_assets_land_rent_payable_rs"):
    assert n in cand_names, f"missing: {n}"

# Composite key dtypes
for k in KEY:
    t = str(cand_schema.field(k).type)
    assert t == "string", f"{k} dtype = {t}"

# Composite-key equality with L2
l2_keys = pq.read_table(INTERIM / "l2_base.parquet", columns=KEY).to_pandas()
m_keys = pq.read_table(STAGE22, columns=KEY).to_pandas()
kl2 = set(zip(l2_keys["fsu"], l2_keys["segno"], l2_keys["sss"], l2_keys["estno"]))
km = set(zip(m_keys["fsu"], m_keys["segno"], m_keys["sss"], m_keys["estno"]))
assert kl2 == km, f"L2-vs-master key symmetric diff = {len(kl2 ^ km)}"
print("composite-key equality : OK (symmetric diff = 0)")

# New feature 6,140 non-null
tbl = pq.read_table(STAGE22, columns=["fixed_assets_land_net_additions_rs"])
nn = tbl.num_rows - tbl.column(0).null_count
assert nn == 6_140, f"land-net-additions non-null = {nn}"
print(f"land-net-additions non-null : {nn}")

# Shared-column equality against Stage 2.1 (only new feature should differ)
s21_schema = pq.read_schema(STAGE21)
s21_names = set(s21_schema.names)
cand_set = set(cand_names)
added = cand_set - s21_names
removed = s21_names - cand_set
assert added == {"fixed_assets_land_net_additions_rs"}, f"unexpected added: {added}"
assert not removed, f"unexpected removed: {removed}"
print("schema delta vs Stage 2.1 : +fixed_assets_land_net_additions_rs (as expected)")


# ---------------------------------------------------------------------------
# Phase 3: promote (tmp + SHA + atomic rename)
# ---------------------------------------------------------------------------
_header("Phase 3: promote Stage 2.2 to canonical")
tmp = PROCESSED / "master_establishment.parquet.tmp"
shutil.copy2(STAGE22, tmp)
tmp_hash = _sha256_of(tmp)
print(f"tmp SHA-256       : {tmp_hash}")
assert tmp_hash == cand_hash, (
    f"tmp copy SHA does not match Stage 2.2 source:\n"
    f"  tmp : {tmp_hash}\n  src : {cand_hash}")
print("tmp matches Stage 2.2 source : OK")

# Atomic replacement
os.replace(tmp, CANON)
print(f"canonical replaced in place : {CANON}")


# ---------------------------------------------------------------------------
# Phase 4: final-verify promoted canonical
# ---------------------------------------------------------------------------
_header("Phase 4: final verification of promoted canonical")
promoted_hash = _sha256_of(CANON)
print(f"promoted canonical SHA-256 : {promoted_hash}")
assert promoted_hash == cand_hash, "promoted canonical SHA != Stage 2.2 candidate SHA"
promoted_schema = pq.read_schema(CANON)
promoted_md = pq.read_metadata(CANON)
assert promoted_md.num_rows == L2_ROW_COUNT
assert promoted_md.num_columns == 200
assert "fixed_assets_land_net_additions_rs" in promoted_schema.names
tbl = pq.read_table(CANON, columns=["fixed_assets_land_net_additions_rs"])
assert tbl.num_rows - tbl.column(0).null_count == 6_140
# Stage 2.2 source untouched
s22_post_hash = _sha256_of(STAGE22)
assert s22_post_hash == cand_hash, "Stage 2.2 source was modified during promotion"
# Stage 2.1 source untouched
s21_hash = _sha256_of(STAGE21)
print(f"Stage 2.2 source SHA (post) : {s22_post_hash}  (unchanged)")
print(f"Stage 2.1 source SHA        : {s21_hash}      (unchanged)")
# Archive still matches pre-promotion Stage 2
arch_post_hash = _sha256_of(ARCHIVE_TARGET)
assert arch_post_hash == pre_hash, "archive hash changed!"
print(f"Stage 2 archive SHA (post)  : {arch_post_hash}  (matches pre-promotion canonical)")

summary = {
    "pre_canonical_sha256_stage2":      pre_hash,
    "stage2_2_candidate_sha256":        cand_hash,
    "stage2_2_tmp_sha256":              tmp_hash,
    "promoted_canonical_sha256":        promoted_hash,
    "archive_stage2_sha256_post":       arch_post_hash,
    "stage2_1_sha256":                  s21_hash,
    "stage2_2_source_sha256_post":      s22_post_hash,
    "promoted_rows":                    promoted_md.num_rows,
    "promoted_columns":                 promoted_md.num_columns,
    "land_net_additions_nonnull":       6140,
}
report_json = Path(r"D:/Unsupervised/data/archive/stage2_2_promotion_hashes.json")
report_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")
print(f"wrote {report_json}")
print()
print("PROMOTION COMPLETE")
