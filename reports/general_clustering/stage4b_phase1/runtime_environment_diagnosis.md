# Stage 4B Phase 1 — Python runtime and isolated environment

## Initial diagnosis

The requested diagnostics found only Python 3.13.1 plus the project virtual-environment launcher entry (`py -0p`). `Get-Command python -All` and `where.exe python` listed `D:\Unsupervised\.venv\Scripts\python.exe` and `C:\Program Files\Python313\python.exe`.

The three existing `pyvenv.cfg` files all declared version 3.11.9 and base home `C:\Users\Balaji\AppData\Local\Programs\Python\Python311`:

| Environment | Configured interpreter | Exists / runs |
|---|---|---|
| `.venv` | `C:\Users\Balaji\AppData\Local\Programs\Python\Python311\python.exe` | Missing; `.venv\Scripts\python.exe` reported “No Python at …”; exit 103. |
| `.venv_optuna` | Base home above; executable `.venv\Scripts\python.exe` | Base home missing. |
| `.venv_fi_option_c_hdbscan` | Base home above; executable `.venv\Scripts\python.exe` | Base home missing. |

None of these environments was removed, recreated, or modified.

## Previous installer failure evidence

- Installer name: official `python-3.11.9-amd64.exe`.
- First invocation encountered a stale installer registration (`WixBundleInstalled=1`), treated the run as Modify, and exited `0x0` without putting the runtime at its requested target.
- After uninstalling that stale registration, the reinstall bundle failed with `0x643` (decimal 1603). The retained execution record showed `python311_reinstall_003_lib_JustForMe.log` terminating with an MSI internal exception `0xc00000fd` and Windows Installer error 1603 during the `lib_JustForMe` package.
- The previous full logs were removed during cleanup before this diagnostic continuation. The console excerpts preserve the exact package and exception, but do not establish a deeper cause. There was no evidence that the failure came from missing disk space, permissions, or a missing dependency. The fresh diagnostic measured about 17.3 GB available on D:; WMI disk query itself was access denied.

## Successful side-by-side installation

The official installer was freshly downloaded from Python.org and run as a per-user custom installation at `D:\Tools\Python3119`, with launcher and PATH changes disabled. Installer exit code: **0** (`0x0`). The complete successful bundle log and package sublogs are preserved under `D:\Unsupervised\.tmp\python311_stage4b_install*.log`.

Direct verification:

- `D:\Tools\Python3119\python.exe --version` → `Python 3.11.9`.
- `sys.version` → `3.11.9 (tags/v3.11.9:de54cf5, Apr 2 2024, 10:12:12) [MSC v.1938 64 bit (AMD64)]`.
- `struct.calcsize('P') * 8` → `64`.
- Direct `python.exe -m pip --version` succeeded (`pip 24.0`). No PATH change was requested.
- After installation, `py -0p`, `Get-Command python -All`, and `where.exe python` still do not select the custom runtime; they continue to list the existing `.venv` launcher and Python 3.13. The custom runtime is intentionally invoked by its stable absolute path, consistent with the no-PATH-change setup.

## New isolated environment

Only `.venv_kprototypes` was created. Its `pyvenv.cfg` points to `D:\Tools\Python3119\python.exe`, records Python 3.11.9, and has `include-system-site-packages = false`.

Pinned/runtime packages:

- `kmodes==0.12.2`
- `numpy==1.26.4`
- `pandas==2.2.3`
- `pyarrow==17.0.0`
- `scipy==1.15.3`
- `scikit-learn==1.6.1`
- `pytest==8.3.3`
- `pypdf==5.0.1` (questionnaire page verification)

The first resolver selected SciPy 1.17.1 / scikit-learn 1.9.1. Although `pip check` passed, importing scikit-learn produced a reproducible `SystemError` inside SciPy's docscrape initialization. The pair was replaced only in `.venv_kprototypes` with SciPy 1.15.3 / scikit-learn 1.6.1. The final checks passed: `pip check` reported no broken requirements; NumPy, pandas, PyArrow, SciPy, scikit-learn, kmodes, and pypdf imports succeeded; `KPrototypes` class import succeeded without calling `fit`.

The pip cache is on D: at `D:\Unsupervised\.tmp\pip-cache`. Exact installed versions are recorded in `kprototypes_venv_freeze.txt`.
