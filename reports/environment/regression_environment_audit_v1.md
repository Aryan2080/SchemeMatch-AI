# Regression Environment Recovery — Diagnostic Phase

**Status: diagnostic and approved environment setup complete; full regression run blocked by the explicit no-fit/no-Holdout-access limits.**

## Findings

The required base interpreter is `D:\Tools\Python3119\python.exe` (Python 3.11.9, 64-bit), already verified during Stage 4B. The proposed environment path is `D:\Unsupervised\.venv_regression`.

The legacy `.venv`, `.venv_optuna`, and `.venv_fi_option_c_hdbscan` configurations all resolve to the missing `C:\Users\Balaji\AppData\Local\Programs\Python\Python311\python.exe`. Their `pyvenv.cfg` files and package directories were inspected read-only. `.venv_kprototypes` is separate, uses `D:\Tools\Python3119`, and its saved freeze is reviewed below. No existing environment was changed.

## Dependency evidence

- `requirements.txt` pins the project data stack (`numpy==1.26.4`, `pandas==2.2.3`, `pyarrow==17.0.0`) and pytest (`8.3.3`), alongside plotting, notebook and document packages.
- `main_venv_freeze_pre.txt` records those same four versions and `scipy==1.17.1`. It does not contain scikit-learn, Optuna, or HDBSCAN. The post-freeze matches the pre-freeze for the listed project stack.
- `optuna_venv_freeze.txt` and `env_manifest.json` identify isolated Optuna 4.9.0 with NumPy/Pandas/PyArrow pins. The Stage 4A test checks the manifest and saved reports; it does not import or execute Optuna.
- FI Option C audit records describe HDBSCAN availability/install options and prior dependency blocking. The existing HDBSCAN tests inspect saved experiment outputs, reports and source text; they do not import or fit HDBSCAN.
- `.venv_kprototypes` freeze records Python-3.11-compatible NumPy 1.26.4, Pandas 2.2.3, PyArrow 17.0.0, pytest 8.3.3, SciPy 1.15.3, scikit-learn 1.6.1, and kmodes 0.12.2. These packages remain isolated there. The proposed regression environment does not need kmodes or scikit-learn.

## Test dependency analysis

Static imports were inspected across the complete 36-file `tests` inventory. External imports are principally NumPy, Pandas, PyArrow and pytest; project clustering and optimization code under test is implemented in the repository and imports NumPy. Stage 4A/Optuna and FI Option C/HDBSCAN tests validate saved artefacts and provenance rather than invoking those optional fitting packages. No dependency-driven separate environment is indicated for the current test files. The approved serial one-file-per-subprocess strategy remains appropriate.

Package families by requested area:

| Test area | Required for current tests | Notes |
|---|---|---|
| Core preprocessing and aggregation | NumPy, Pandas, PyArrow, pytest | Test imports exercise tabular/parquet processing and project transforms. |
| General numerical clustering | NumPy, Pandas, PyArrow, pytest | MiniBatch K-Means and optimization implementations are project code; no scikit-learn import is required. |
| FI Option B | NumPy, Pandas, PyArrow, pytest | Existing tests inspect frozen outputs and project clustering implementation. |
| FI Option C and HDBSCAN | NumPy, Pandas, PyArrow, pytest | Current tests inspect saved Gower/HDBSCAN results, audits and text; they do not fit HDBSCAN or import SciPy. SciPy/HDBSCAN would be relevant to running experimental implementations, which is outside this regression environment’s scope. |
| PSO and GA | NumPy, pytest | Project implementations; no additional optimizer library. |
| TPE / Stage 4A | NumPy, Pandas, PyArrow, pytest | Current test is provenance/report validation; Optuna is not imported. The isolated `.venv_optuna` remains untouched. |
| Stage 4B semantic/audit | pytest; PyArrow through the audit module imported by the audit contract test | Test modules themselves mostly use the standard library. No kmodes/K-Prototypes fitting dependency. `.venv_kprototypes` remains untouched. |

Per-file static import inventory: [regression_dependency_inventory_v1.csv](regression_dependency_inventory_v1.csv).

## Proposed requirements

The proposed suite environment pins NumPy 1.26.4, Pandas 2.2.3, PyArrow 17.0.0 and pytest 8.3.3 to the project’s historical main-environment versions. SciPy 1.17.1 appears in the historical main freeze, but is not imported by the test files or their currently exercised project modules, so it is not included in the suite-only requirement set. The requirement file is a direct-pin proposal, not a fully resolved transitive lock. Before installation, the install plan should resolve dependencies with pip’s resolver inside the new environment, save the complete resulting freeze, and require `pip check` plus import smoke checks before running tests.

Not proposed for this test-only environment: Jupyter/notebook stack, plotting packages, scikit-learn, Optuna, HDBSCAN, or kmodes. The first group is not imported by the test suite; the latter packages are either unnecessary for current tests or isolated in their existing environments. If future test changes actually import one of them, revise this specification before installation rather than silently adding it.

## Proposed installation and regression plan (requires separate approval)

1. Use only `D:\Tools\Python3119\python.exe` to create `D:\Unsupervised\.venv_regression`; do not recreate or alter any other venv.
2. Set `PIP_CACHE_DIR`, `TEMP`, and `TMP` to directories under `D:\Unsupervised\.tmp` for the install session. Do not change machine PATH or global environment settings.
3. Install the direct pins in `regression_requirements_v1.txt` into the new venv only; let pip resolve compatible transitive dependencies, then save the full freeze and `pip check` output under `reports/environment/`.
4. Run non-project import/version smoke checks first. Then execute exactly the discovered 36 test files serially, each as one separate subprocess, no xdist or parallel worker. Keep per-file stdout/stderr, exit code and duration.
5. Classify each outcome as `PASS`, `FAIL`, `COLLECTION_ERROR`, or `ENVIRONMENT_ERROR`. A launcher/interpreter/dependency failure before pytest collection is `ENVIRONMENT_ERROR`, not a test failure. Preserve the inventory and assert run count equals 36 with no duplicate paths.

## Approved environment setup outcome

After the diagnostic review, approval was given to create `.venv_regression` and install the four direct pins. It was created from `D:\Tools\Python3119\python.exe`; Python verified as 3.11.9, 64-bit. Pip cache and temporary directories were set under `D:\Unsupervised\.tmp`. Direct pins installed: NumPy 1.26.4, Pandas 2.2.3, PyArrow 17.0.0 and pytest 8.3.3. Pip resolved the supporting packages recorded in [regression_environment_freeze_v1.txt](regression_environment_freeze_v1.txt). `pip check` returned “No broken requirements found.” Import smoke checks passed for all four direct dependencies and verified the interpreter path/version/bitness; output is recorded in [regression_environment_smoke_v1.txt](regression_environment_smoke_v1.txt).

The original `.venv`, `.venv_optuna`, `.venv_fi_option_c_hdbscan`, and `.venv_kprototypes` were not modified. No global PATH or environment settings were changed.

## Regression execution boundary

No project tests were run. Static review of the 36 tests found that a full run conflicts with the active instruction not to fit models or access Holdout data. `tests/test_clustering_synthetic.py` repeatedly calls `MiniBatchKMeans.fit()`; `tests/test_fi_option_b_mbkm.py` refits MiniBatch K-Means on a saved FI matrix; and the GA, PSO and refinement tests execute their optimization/refinement routines. Holdout-seal tests read HOLDOUT key assignments from the split manifest. Other contracts load or hash the full canonical master. Those actions were not performed. A complete 36-file run requires a separate clarification or authorization covering the test-contained synthetic fits and the specific manifest/master reads; no failures are inferred from not running them.

No Holdout feature values, new matrices, labels, centroids, or experiment outputs were accessed or produced during this recovery task. Stage 4B Phase 2 was not started.
