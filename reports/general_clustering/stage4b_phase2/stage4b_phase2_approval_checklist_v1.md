# Stage 4B Phase 2 — Approval Checklist

**Current status: NOT AUTHORIZED FOR EXECUTION.** Every experiment-matrix row is `PROPOSED_NOT_APPROVED_FOR_EXECUTION`.

## Before representation work

- [ ] Approve the six CORE6 numeric columns and exact Stage 1B transforms/scaler reuse.
- [ ] Approve the five categorical fields and Phase 1 mappings; confirm `b2i209` remains excluded.
- [ ] Approve schema/order and categorical indices `[6,7,8,9,10]`.
- [ ] Approve using existing Stage 1B Discovery and Validation matrices as separate key allowlists to retrieve categorical values. No Holdout key, assignment, or value access.
- [ ] Approve code-only contract implementation and synthetic unit tests that do not call any estimator.
- [ ] Approve creation of Discovery/Validation mixed representations. This data/matrix work is not authorized by the methodology task.

## Before model fitting

- [ ] Approve the single 10k Discovery resource benchmark: k=4, Discovery-derived gamma, Cao, seed 20261109, `n_init=1`, `n_jobs=1`, `max_iter<=10`.
- [ ] Review benchmark evidence before approving the 20k controlled pilot: k=4, gamma ratios 0.5/1/2, two seeds, maximum 50 iterations.
- [ ] Approve or revise the full Discovery screen: k={3,4,5,6,8}, gamma ratios={0.5,1,2}, two seeds, 30 serial fits.
- [ ] Approve a Discovery-only finalist rubric before the screen. Validation must not choose k or gamma.
- [ ] Approve up to two finalist configurations with the remaining three seeds each (up to six additional fits).
- [ ] Approve resource ceilings after reviewing benchmark results. Stop if the agreed memory/runtime limits are crossed.

## Before evaluation and reporting

- [ ] Approve frozen-model prediction on Validation (99,255 records) and the predeclared metrics/subsample protocol.
- [ ] Approve access to protected numerical GA + MiniBatch baseline labels/centroids for common Validation comparison.
- [ ] Approve cluster profile data access and report outputs. Population-level claims require survey-design-aware estimates; `mlt` remains excluded from model inputs.
- [ ] Approve saving model, prototype, label, log, and result artifacts to versioned Phase 2 locations.
- [ ] Decide whether any later Holdout evaluation will ever be authorized. This proposal does not authorize one.

## Prohibited without separate, specific authorization

- Any Holdout data, assignments, keys, values, hashes, matrices, labels, or model assessment.
- K-Prototypes or other clustering fits, including synthetic estimator fits.
- Validation-based gamma/k tuning; changed transforms/scaler; automatic imputation; category pooling; rare-row deletion.
- b2i209, b2i210, sensitive/contextual attributes, identifiers, admin codes, or `mlt` as model features.
- NSGA-II, HDBSCAN, Gower, hierarchical clustering, new numerical matrices, or changes to prior experiments.

Approval of this methodology document alone authorizes none of these steps. Obtain explicit approval at each applicable gate.
