# P2-PILOT 20,000-Row Sampling Methodology Decision v1

**Decision status: APPROVED — 2026-11-20.**

This records the approved sample protocol. It does not authorize execution of the P2-PILOT or generate the sample.

## Approved protocol

| Item | Approved value |
|---|---|
| Population | All 463,255 approved Discovery representation rows, in the existing representation row order |
| Sample size | Exactly 20,000 rows |
| Design | Uniform random sample without replacement |
| Implementation | `numpy_default_rng_choice_without_replacement_v1`; NumPy `default_rng(seed).choice(population_size, size=20000, replace=False)` |
| Sampling seed | `20261120` |
| Bit generator | `PCG64`, explicitly verified at runtime |
| Returned order | Preserve the exact order returned by `choice`; do not sort or otherwise reorder positions |
| Reuse | Generate one ordered position vector and reuse it identically across all six estimator configurations |
| NumPy version | Retain the existing pinned version, `1.26.4` |

The sampling seed identifies the Discovery rows selected. It is separate from the estimator seeds `20261109` and `20261110`, which control estimator initialization. The approved sampling seed is a dedicated value, not derived from or reused as either estimator seed. This separation makes provenance and the purpose of each random stream clear.

The six configurations remain unchanged: both estimator seeds crossed with gamma multipliers 0.5, 1.0 and 2.0. Sharing one sample and order isolates those configured differences from sample-composition differences.

## Reproducibility and preservation

The runner must verify that `default_rng(20261120)` actually provides `PCG64` before drawing. It must preserve the returned position order and record the protocol, population size, sample size, seed, NumPy version, ordered positions and a checksum of the position artifact. The same saved ordered vector is the authoritative replay source for all six configurations; establishment keys are not part of this sampling artifact.

NumPy's `Generator` does not provide a general version-to-version bitstream compatibility guarantee, and `default_rng` is allowed to change its default bit generator. Pinning NumPy 1.26.4 and checking PCG64 constrain the execution environment, but do not justify claiming identical regeneration across arbitrary machines, builds or NumPy versions. Preserve and replay the realized ordered positions for exact cross-machine or cross-version replay. See the official [NumPy Generator reference](https://numpy.org/doc/stable/reference/random/generator.html) and [random compatibility policy](https://numpy.org/doc/stable/reference/random/compatibility.html).

## Relationship to the earlier 10,000-row benchmark

The earlier 10,000-row benchmark used sampling seed `20261109`. The approved 20,000-row protocol uses the separate seed `20261120`. Reusing a prior seed could obscure the distinction between sample selection and estimator initialization and could imply an unplanned relationship between the two draws. Seed equality alone would not establish a specific overlap or nesting relationship between samples. The approved dedicated seed avoids that ambiguity.

## Authorization boundary

This decision approves the sampling configuration only. It does **not** authorize pilot execution, read Discovery data, calculate gamma, create positions, run a worker, or fit a model. The runner's separate `--execute` authorization and all input, mapping, destination and resource preflight checks remain required. Until those checks are performed in a separately authorized execution task, dry-run must report `execution_ready: false`.
