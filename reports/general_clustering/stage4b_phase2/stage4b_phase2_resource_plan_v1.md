# Stage 4B Phase 2 — Resource and Runtime Plan

**Status:** planning only. No hardware benchmark, data read, matrix build, or model fit was run.

## Workload

The proposed full Discovery screen is five k values × three gamma values × two seeds = **30 serial fits**. At most two finalists would then receive three additional seeds each, adding up to six fits. The proposed 20,000-row pilot has six fits; the 10,000-row benchmark has one. These are proposed workloads, not approved or executed runs.

## Memory lower bounds

For 463,255 rows:

| Component | Approximate payload |
|---|---:|
| Six float64 numeric columns | 22.2 MB / 21.2 MiB |
| Five categorical object pointers | 18.5 MB / 17.7 MiB, excluding string storage |
| Eleven-column object-pointer view | 40.8 MB / 38.9 MiB, excluding pointed-to objects |
| Five categorical int32 internal codes | 9.3 MB / 8.8 MiB |
| Membership array (`k × N`, bool), k=8 | 3.7 MB / 3.5 MiB |
| `uint16` label vector | 0.93 MB / 0.88 MiB |

These are payload lower bounds, not peak RSS forecasts. The installed `kmodes==0.12.2` implementation converts and splits the dense input, encodes categories, and calls `get_unique_rows(X)`, which builds a Python set of full row tuples. Object conversion, tuple/set overhead, DataFrame memory, copies, and allocator behavior may substantially increase peak memory. Measure RSS in the approved benchmark; do not infer full-run peak from array sizes.

## Runtime risk

The package uses point-by-point Python loops for initial assignments, cost calculations, and each iteration. Work grows approximately with `N × k × iterations`, plus categorical comparisons. At 463k rows, CPU time may dominate. Parallel `n_init` runs could multiply memory, so use external seed runs, `n_init=1`, `n_jobs=1`, serial execution, and one process at a time. Sparse input is rejected; the installed implementation has no incremental/partial-fit interface.

No full-run time estimate is claimed because no benchmark was run. A 10k benchmark provides a planning signal only; tuple-set construction, Python allocation, initialization retries, convergence, and iteration count may make scaling nonlinear.

## Proposed resource gates

1. Before the approved benchmark, record physical and available RAM, CPU model/core count, D: free space, environment versions, and process limits. No Holdout or unrelated data inspection.
2. Benchmark one deterministic 10k Discovery subset, k=4, Cao, gamma derived from Discovery, one seed, `max_iter<=10`, `n_init=1`, `n_jobs=1`. Capture wall time, peak RSS, per-iteration time, termination, and logs. This is a model fit and requires separate approval.
3. Provisional ceiling: process RSS no higher than the lower of 6 GiB or 60% of physical RAM, with at least 20% system memory free. Provisional per-fit cap: 30 minutes. Halt before the full screen if the benchmark projection exceeds 12 hours. These limits are proposals and require review against measured machine capacity.
4. Stop if the RSS cap is reached, available RAM falls below 20%, the benchmark exceeds 30 minutes, or the projected screen exceeds the approved total limit. Do not silently change features, gamma, iteration cap, sample size, or parallelism to force completion.
5. Each fit is an independent serial job. Persist config, logs, cost trace, model/prototypes, labels, summary, and checksums only after a complete run. Resume only missing run IDs; partial estimator state is not a completed result.
6. Keep temporary inputs and logs on D:. Do not persist, hash, or serialize Holdout data, keys, assignments, or outputs.

Resource pressure, slow convergence, initialization fallback, empty/small clusters, and instability are review triggers, not grounds for automatic row removal or category recoding.
