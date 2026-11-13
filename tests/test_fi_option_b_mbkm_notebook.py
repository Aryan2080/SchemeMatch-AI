"""Tests for the FI Option B MBKM Jupyter notebook and the audit report."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path

import pyarrow.parquet as pq
import pytest

ROOT = Path(r"D:/Unsupervised")
NB = ROOT / "notebooks/experiments/fi_option_b/01_minibatch_kmeans_experiments.ipynb"
FIG = ROOT / "notebooks/experiments/fi_option_b/fig_quality_and_stability.png"
BUILDER = ROOT / "notebooks/experiments/fi_option_b/build_notebook.py"
AUDIT = ROOT / "reports/experiments/fi_option_b_implementation_and_notebook_audit.md"
LABELS = ROOT / "data/processed/experiments/fi_option_b/labels_all_runs.parquet"
MATRIX = ROOT / "data/processed/preprocessing/SchemeMatch_FI_OptionB_Matrix_v1.parquet"
MASTER = ROOT / "data/processed/master_establishment.parquet"


def _req(p: Path) -> Path:
    if not p.exists():
        pytest.skip(f"missing: {p}")
    return p


def _read_nb():
    with _req(NB).open("r", encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# Notebook presence and structure
# ---------------------------------------------------------------------------
def test_nb_01_notebook_exists_and_has_26_cells():
    nb = _read_nb()
    assert len(nb["cells"]) == 26


def test_nb_02_has_12_code_cells_in_sequence():
    nb = _read_nb()
    code = [c for c in nb["cells"] if c["cell_type"] == "code"]
    assert len(code) == 12
    # execution_count should be present and sequential 1..12
    counts = [c.get("execution_count") for c in code]
    assert counts == list(range(1, 13)), f"execution counts not sequential: {counts}"


def test_nb_03_no_cell_has_error_output():
    nb = _read_nb()
    for c in nb["cells"]:
        if c["cell_type"] == "code":
            for o in c.get("outputs", []):
                assert o.get("output_type") != "error", \
                    f"notebook has an error output in a code cell: {o}"


def test_nb_04_every_code_cell_has_at_least_one_output():
    nb = _read_nb()
    for c in nb["cells"]:
        if c["cell_type"] == "code":
            assert len(c.get("outputs", [])) > 0, \
                f"code cell has no outputs: {''.join(c['source'])[:80]}"


# ---------------------------------------------------------------------------
# Specific cell outputs — reproducibility assertion must have passed
# ---------------------------------------------------------------------------
def test_nb_05_reproducibility_cell_reports_bit_exact_match():
    nb = _read_nb()
    code = [c for c in nb["cells"] if c["cell_type"] == "code"]
    # Cell 11 (0-indexed 10) is the reproducibility check
    cell = code[10]
    streams = [o for o in cell["outputs"] if o.get("output_type") == "stream"]
    text = "".join("".join(o.get("text", "")) for o in streams)
    assert "reproduce bit-exact" in text, f"reproducibility text missing: {text[:200]}"


def test_nb_06_sha_integrity_cell_confirms_hashes_unchanged():
    nb = _read_nb()
    code = [c for c in nb["cells"] if c["cell_type"] == "code"]
    cell = code[11]  # cell 12 is the SHA integrity check
    streams = [o for o in cell["outputs"] if o.get("output_type") == "stream"]
    text = "".join("".join(o.get("text", "")) for o in streams)
    assert "unchanged" in text


def test_nb_07_30_runs_cell_shows_completion_in_reasonable_time():
    nb = _read_nb()
    code = [c for c in nb["cells"] if c["cell_type"] == "code"]
    cell = code[4]  # cell 5 is the 30-run fit
    streams = [o for o in cell["outputs"] if o.get("output_type") == "stream"]
    text = "".join("".join(o.get("text", "")) for o in streams)
    assert "all 30 runs complete" in text
    # 30 runs on this host take ~150-200 s; sanity-check the reported time is in that range
    import re
    m = re.search(r"all 30 runs complete in (\d+(?:\.\d+)?)s", text)
    assert m, f"could not parse completion time: {text}"
    sec = float(m.group(1))
    assert 60 <= sec <= 600, f"30-run time {sec}s outside sanity range"


# ---------------------------------------------------------------------------
# Visualisation + supporting files
# ---------------------------------------------------------------------------
def test_nb_08_figure_png_exists_and_nontrivial():
    assert _req(FIG).stat().st_size > 5_000  # > 5 KB for a real plot


def test_nb_09_builder_script_exists():
    assert _req(BUILDER).stat().st_size > 1_000


# ---------------------------------------------------------------------------
# Audit report
# ---------------------------------------------------------------------------
def test_audit_01_report_exists():
    assert _req(AUDIT).stat().st_size > 2_000


def test_audit_02_report_names_the_correct_module_path():
    txt = _req(AUDIT).read_text(encoding="utf-8")
    assert "src/schememmatch/clustering.py" in txt
    # The user's typo'd path must be noted explicitly
    assert "schemematch" in txt  # must mention the typo path to document the correction


def test_audit_03_report_declares_no_sklearn_equivalence_claim():
    txt = _req(AUDIT).read_text(encoding="utf-8")
    # The report must state honestly that we don't claim sklearn equivalence
    assert "I do not claim sklearn behavioural equivalence" in txt or \
           "not a byte-for-byte reimplementation of sklearn" in txt


def test_audit_04_report_names_all_five_synthetic_scenarios():
    txt = _req(AUDIT).read_text(encoding="utf-8")
    for s in ("Well-separated", "Overlapping", "Imbalanced",
              "different feature scales", "One-hot"):
        assert s in txt, f"audit report missing scenario: {s}"


def test_audit_05_report_documents_differences_from_sklearn():
    txt = _req(AUDIT).read_text(encoding="utf-8")
    assert "Differences from sklearn" in txt
    # Must mention the 5 key differences: centroid update, tol, max_no_improvement, reassignment_ratio, n_init
    for k in ("Centroid update", "tol", "max_no_improvement", "reassignment_ratio", "n_init"):
        assert k in txt


def test_audit_06_report_cites_the_bit_exact_reproducibility_result():
    txt = _req(AUDIT).read_text(encoding="utf-8")
    assert "ALL 30 runs reproduce bit-exact" in txt or "bit-exact" in txt.lower()


# ---------------------------------------------------------------------------
# Saved runs unchanged
# ---------------------------------------------------------------------------
def test_saved_01_labels_parquet_still_25849_x_34():
    md = pq.read_metadata(_req(LABELS))
    assert md.num_rows == 25_849
    assert md.num_columns == 34


# ---------------------------------------------------------------------------
# SHA invariance across all 5 canonical artefacts
# ---------------------------------------------------------------------------
def test_sha_01_master_unchanged():
    h = hashlib.sha256()
    with _req(MASTER).open("rb") as f:
        while c := f.read(8 * 1024 * 1024):
            h.update(c)
    assert h.hexdigest() == (
        "6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4")


def test_sha_02_matrix_unchanged():
    h = hashlib.sha256()
    with _req(MATRIX).open("rb") as f:
        while c := f.read(8 * 1024 * 1024):
            h.update(c)
    assert h.hexdigest().startswith("2622ffb2d89893eb")


def test_sha_03_approved_outputs_shape_unchanged():
    for p, (rows, cols) in {
        ROOT / "data/processed/final_outputs/SchemeMatch_Clustering_Matrix_v1.parquet":   (712_651, 87),
        ROOT / "data/processed/cleaned/SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet": (712_651, 67),
        ROOT / "data/processed/final_outputs/SchemeMatch_Enterprise_Profiles_v1.parquet":   (712_651, 61),
    }.items():
        md = pq.read_metadata(p)
        assert md.num_rows == rows
        assert md.num_columns == cols
