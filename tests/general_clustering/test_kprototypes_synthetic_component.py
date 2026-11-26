"""Actual K-Prototypes component checks on fabricated mixed data only."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import sys

import joblib
import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from schememmatch.mixed_representation import (  # noqa: E402
    CATEGORICAL_FEATURES, CATEGORICAL_INDICES, FEATURE_ORDER, NUMERICAL_FEATURES,
    RepresentationContractError,
)
from schememmatch.p2_bench import (  # noqa: E402
    PilotConfigurationError, PilotExecutionError, calculate_gamma_reference,
    fit_kprototypes_component, load_pilot_config,
)


@pytest.fixture(scope="module")
def synthetic_inputs():
    """Four fabricated profiles with related numeric and nominal fields."""
    rng = np.random.default_rng(27011)
    group = np.repeat(np.arange(4, dtype=np.int64), 40)
    frame = pd.DataFrame({
        name: np.asarray((group - 1.5) * (2.5 + index * 0.2) + rng.normal(0, 0.025, len(group)),
                         dtype=np.float64)
        for index, name in enumerate(NUMERICAL_FEATURES)
    })
    categories = {}
    for feature in CATEGORICAL_FEATURES:
        categories[feature] = [f"Synthetic {feature} group {number}" for number in range(4)]
        frame[feature] = [categories[feature][number] for number in group]
    return frame.loc[:, list(FEATURE_ORDER)], categories


@pytest.fixture(scope="module")
def approved_runs():
    # Reads the small configuration document only; no configured data paths are opened.
    return load_pilot_config().runs


def _fit(frame, mapping, run, *, estimator_factory=None, row_positions=None):
    gamma_ref = calculate_gamma_reference(
        frame.loc[:, list(NUMERICAL_FEATURES)].to_numpy(copy=False), ddof=0,
    )
    return fit_kprototypes_component(
        frame, mapping, run, gamma_ref=gamma_ref,
        dataset_id="synthetic:four_profile_fixture_v1",
        experiment_id="synthetic_component_validation_v1",
        row_positions=(np.arange(len(frame), dtype=np.int64) if row_positions is None else row_positions),
        estimator_factory=estimator_factory,
    )


def test_real_kprototypes_fits_all_six_configured_runs(synthetic_inputs, approved_runs, tmp_path):
    frame, mapping = synthetic_inputs
    assert len(approved_runs) == 6
    assert len({run.run_id for run in approved_runs}) == 6
    positions = np.arange(len(frame) - 1, -1, -1, dtype=np.int64)
    for run in approved_runs:
        output = _fit(frame, mapping, run, row_positions=positions)
        metadata = output.metadata
        assert metadata["algorithm"] == "KPrototypes"
        assert metadata["run_id"] == run.run_id
        assert metadata["fit_scope"] == "SYNTHETIC"
        assert metadata["dataset_id"] == "synthetic:four_profile_fixture_v1"
        assert metadata["estimator"] == {
            "run_id": run.run_id, "estimator_seed": run.estimator_seed,
            "gamma_multiplier": run.gamma_multiplier, "n_clusters": 4,
            "init": "Cao", "n_init": 1, "n_jobs": 1, "max_iter": 50,
        }
        assert metadata["resolved_gamma"] == pytest.approx(
            metadata["gamma_ref"] * run.gamma_multiplier
        )
        assert metadata["estimator_gamma"] == pytest.approx(metadata["resolved_gamma"], rel=1e-12, abs=1e-12)
        assert output.estimator.gamma == pytest.approx(metadata["resolved_gamma"], rel=1e-12, abs=1e-12)
        fitted_params = output.estimator.get_params(deep=False)
        assert fitted_params["init"] == "Cao"
        assert fitted_params["n_clusters"] == 4
        assert fitted_params["n_init"] == 1
        assert fitted_params["n_jobs"] == 1
        assert fitted_params["max_iter"] == 50
        assert fitted_params["random_state"] == run.estimator_seed
        assert metadata["initialization_provenance"]["configured_init"] == "Cao"
        assert metadata["initialization_provenance"]["actual_init_status"] == "not_observable_from_kmodes_public_attributes"
        assert metadata["feature_order"] == list(FEATURE_ORDER)
        assert metadata["categorical_indices"] == [6, 7, 8, 9, 10]
        assert metadata["n_observations"] == len(frame)
        assert metadata["n_clusters"] == 4
        assert sum(metadata["cluster_counts"]) == len(frame)
        assert metadata["occupied_cluster_count"] == 4
        assert metadata["empty_cluster_count"] == 0
        assert len(metadata["epoch_costs_"]) == metadata["n_iter_"] + 1
        assert metadata["convergence"]["converged"] is None
        assert metadata["cost_decomposition"]["reconstructed_total_cost"] == pytest.approx(
            metadata["cost_"], rel=1e-6, abs=1e-6
        )
        assert list(output.assignments.columns) == ["sample_row_position", "cluster_label"]
        assert output.assignments["sample_row_position"].dtype == np.dtype("int64")
        assert output.assignments["cluster_label"].dtype == np.dtype("int64")
        assert output.assignments["sample_row_position"].is_unique
        assert output.assignments["sample_row_position"].tolist() == positions.tolist()
        assert output.assignments["cluster_label"].between(0, 3).all()
        assert output.prototypes["feature_order"] == list(FEATURE_ORDER)
        assert np.asarray(output.prototypes["numeric_centroids"]).shape == (4, 6)
        assert np.asarray(output.prototypes["categorical_centroids"], dtype=object).shape == (4, 5)

        # Exercise the serialized synthetic result schemas without publishing a run.
        assignments_path = tmp_path / f"{run.run_id}.parquet"
        metadata_path = tmp_path / f"{run.run_id}.json"
        output.assignments.to_parquet(assignments_path, index=False)
        metadata_path.write_text(__import__("json").dumps(metadata, sort_keys=True), encoding="utf-8")
        assert pd.read_parquet(assignments_path).shape == (len(frame), 2)
        serialized_metadata = __import__("json").loads(metadata_path.read_text(encoding="utf-8"))
        assert serialized_metadata["run_id"] == run.run_id
        model_path = tmp_path / f"{run.run_id}.joblib"
        joblib.dump(output.estimator, model_path)
        assert model_path.stat().st_size > 0


def test_repeated_configuration_is_deterministic_on_same_synthetic_rows(
    synthetic_inputs, approved_runs,
):
    frame, mapping = synthetic_inputs
    run = approved_runs[0]
    first = _fit(frame, mapping, run)
    second = _fit(frame, mapping, run)
    assert first.assignments["cluster_label"].tolist() == second.assignments["cluster_label"].tolist()
    assert first.metadata["cluster_counts"] == second.metadata["cluster_counts"]
    assert first.metadata["cost_"] == pytest.approx(second.metadata["cost_"], rel=0, abs=1e-12)
    assert first.metadata["epoch_costs_"] == pytest.approx(second.metadata["epoch_costs_"], rel=0, abs=1e-12)


@pytest.mark.parametrize("case", ["missing", "extra", "numeric_category", "nan_numeric"])
def test_invalid_synthetic_mixed_inputs_are_rejected(synthetic_inputs, approved_runs, case):
    frame, mapping = synthetic_inputs
    frame = frame.copy()
    categories = {key: list(values) for key, values in mapping.items()}
    if case == "missing":
        categories.pop(CATEGORICAL_FEATURES[0])
    elif case == "extra":
        frame["unexpected_feature"] = 1.0
    elif case == "numeric_category":
        frame[CATEGORICAL_FEATURES[0]] = [1] * len(frame)
    else:
        valid_gamma = calculate_gamma_reference(
            frame.loc[:, list(NUMERICAL_FEATURES)].to_numpy(copy=False), ddof=0,
        )
        frame.loc[0, NUMERICAL_FEATURES[0]] = np.nan
        with pytest.raises(RepresentationContractError):
            fit_kprototypes_component(
                frame, categories, approved_runs[0], gamma_ref=valid_gamma,
                dataset_id="synthetic:invalid", experiment_id="synthetic:invalid",
            )
        return
    with pytest.raises(RepresentationContractError):
        _fit(frame, categories, approved_runs[0])


def test_invalid_gamma_and_estimator_configuration_are_rejected(synthetic_inputs, approved_runs):
    frame, mapping = synthetic_inputs
    run = approved_runs[0]
    with pytest.raises(PilotConfigurationError, match="gamma_ref"):
        fit_kprototypes_component(
            frame, mapping, run, gamma_ref=float("nan"),
            dataset_id="synthetic:bad", experiment_id="synthetic:bad",
        )
    with pytest.raises(PilotConfigurationError, match="parameters"):
        _fit(frame, mapping, replace(run, n_jobs=2))


def test_empty_cluster_result_is_reported_without_fabricating_occupancy(synthetic_inputs, approved_runs):
    frame, mapping = synthetic_inputs
    run = approved_runs[0]

    class EmptyClusterEstimator:
        def __init__(self, **kwargs):
            self.gamma = kwargs["gamma"]

        def fit(self, X, *, categorical):
            assert list(X.columns) == list(FEATURE_ORDER)
            assert categorical == list(CATEGORICAL_INDICES)
            self.labels_ = np.zeros(len(X), dtype=np.int64)
            center = X.iloc[0].tolist()
            self.cluster_centroids_ = np.asarray([center] * 4, dtype=object)
            self._enc_cluster_centroids = (
                np.asarray([center[:6]] * 4, dtype=object), np.zeros((4, 5), dtype=np.int64),
            )
            numeric_cost = float(np.square(
                X.loc[:, list(NUMERICAL_FEATURES)].to_numpy() -
                np.asarray(center[:6], dtype=np.float64)
            ).sum())
            categorical_values = X.loc[:, list(CATEGORICAL_FEATURES)].to_numpy(dtype=object)
            mismatches = int(np.not_equal(categorical_values, np.asarray(center[6:], dtype=object)).sum())
            self.cost_ = numeric_cost + self.gamma * mismatches
            self.n_iter_ = 1
            self.epoch_costs_ = [self.cost_, self.cost_]
            return self

    output = _fit(frame, mapping, run, estimator_factory=EmptyClusterEstimator)
    assert output.metadata["cluster_counts"][0] == len(frame)
    assert output.metadata["cluster_counts"][1:] == [0, 0, 0]
    assert output.metadata["empty_cluster_count"] == 3
    assert output.metadata["execution_outcome"] == "fit_completed_with_empty_clusters"


@pytest.mark.parametrize("gamma_value", [999.0, float("nan"), "malformed"])
def test_component_rejects_mismatched_or_malformed_estimator_gamma(
    synthetic_inputs, approved_runs, gamma_value,
):
    frame, mapping = synthetic_inputs
    run = approved_runs[0]

    class GammaEstimator:
        def __init__(self, **kwargs):
            self.gamma = kwargs["gamma"]

        def fit(self, X, *, categorical):
            self.labels_ = np.zeros(len(X), dtype=np.int64)
            center = X.iloc[0].tolist()
            self.cluster_centroids_ = np.asarray([center] * 4, dtype=object)
            self._enc_cluster_centroids = (
                np.asarray([center[:6]] * 4, dtype=object), np.zeros((4, 5), dtype=np.int64),
            )
            numeric_cost = float(np.square(
                X.loc[:, list(NUMERICAL_FEATURES)].to_numpy() -
                np.asarray(center[:6], dtype=np.float64)
            ).sum())
            cat = X.loc[:, list(CATEGORICAL_FEATURES)].to_numpy(dtype=object)
            mismatch_count = int(np.not_equal(cat, np.asarray(center[6:], dtype=object)).sum())
            self.cost_ = numeric_cost + kwargs_gamma * mismatch_count
            self.n_iter_ = 1
            self.epoch_costs_ = [self.cost_, self.cost_]
            self.cluster_centroids_ = np.asarray([center] * 4, dtype=object)
            if gamma_value != "malformed":
                self.gamma = gamma_value
            else:
                self.gamma = gamma_value
            return self

    # The test double computes a coherent cost from the requested gamma; only
    # its reported gamma attribute is corrupted after fitting.
    kwargs_gamma = calculate_gamma_reference(
        frame.loc[:, list(NUMERICAL_FEATURES)].to_numpy(copy=False), ddof=0,
    ) * run.gamma_multiplier
    with pytest.raises(PilotExecutionError, match="estimator gamma"):
        _fit(frame, mapping, run, estimator_factory=GammaEstimator)


@pytest.mark.parametrize("direction", ["above", "below"])
def test_component_rejects_final_epoch_cost_mismatch_in_both_directions(
    synthetic_inputs, approved_runs, direction,
):
    frame, mapping = synthetic_inputs
    run = approved_runs[0]

    class InconsistentTraceEstimator:
        def __init__(self, **kwargs):
            self.gamma = kwargs["gamma"]

        def fit(self, X, *, categorical):
            self.labels_ = np.zeros(len(X), dtype=np.int64)
            center = X.iloc[0].tolist()
            self.cluster_centroids_ = np.asarray([center] * 4, dtype=object)
            self._enc_cluster_centroids = (
                np.asarray([center[:6]] * 4, dtype=object), np.zeros((4, 5), dtype=np.int64),
            )
            xnum = X.loc[:, list(NUMERICAL_FEATURES)].to_numpy()
            self.cost_ = float(np.square(xnum - np.asarray(center[:6], dtype=np.float64)).sum())
            cat_values = X.loc[:, list(CATEGORICAL_FEATURES)].to_numpy(dtype=object)
            mismatches = int(np.not_equal(cat_values, np.asarray(center[6:], dtype=object)).sum())
            self.cost_ += self.gamma * mismatches
            self.n_iter_ = 1
            delta = 1.0 if direction == "above" else -1.0
            self.epoch_costs_ = [self.cost_, self.cost_ + delta]
            return self

    with pytest.raises(PilotExecutionError, match="final epoch cost"):
        _fit(frame, mapping, run, estimator_factory=InconsistentTraceEstimator)


@pytest.mark.parametrize("bad_value", [True, "1.25", object()])
def test_component_rejects_raw_non_numeric_prototype_scalars(synthetic_inputs, approved_runs, bad_value):
    frame, mapping = synthetic_inputs
    run = approved_runs[0]

    class BadPrototypeEstimator:
        def __init__(self, **kwargs):
            self.gamma = kwargs["gamma"]

        def fit(self, X, *, categorical):
            self.labels_ = np.zeros(len(X), dtype=np.int64)
            center = X.iloc[0].tolist()
            center[0] = bad_value
            self.cluster_centroids_ = np.asarray([center] * 4, dtype=object)
            self._enc_cluster_centroids = (
                np.asarray([center[:6]] * 4, dtype=object), np.zeros((4, 5), dtype=np.int64),
            )
            self.cost_ = 0.0
            self.n_iter_ = 1
            self.epoch_costs_ = [0.0, 0.0]
            return self

    with pytest.raises(PilotExecutionError, match="numeric prototype.*numeric scalar"):
        _fit(frame, mapping, run, estimator_factory=BadPrototypeEstimator)


@pytest.mark.parametrize("offset", [-0.5e-6, 0.5e-6])
def test_component_accepts_final_epoch_cost_within_absolute_tolerance(
    synthetic_inputs, approved_runs, offset,
):
    frame, mapping = synthetic_inputs
    run = approved_runs[0]

    class BoundaryTraceEstimator:
        def __init__(self, **kwargs):
            self.gamma = kwargs["gamma"]

        def fit(self, X, *, categorical):
            self.labels_ = np.zeros(len(X), dtype=np.int64)
            center = X.iloc[0].tolist()
            self.cluster_centroids_ = np.asarray([center] * 4, dtype=object)
            self._enc_cluster_centroids = (
                np.asarray([center[:6]] * 4, dtype=object), np.zeros((4, 5), dtype=np.int64),
            )
            self.cost_ = float(np.square(
                X.loc[:, list(NUMERICAL_FEATURES)].to_numpy() -
                np.asarray(center[:6], dtype=np.float64)
            ).sum())
            category_values = X.loc[:, list(CATEGORICAL_FEATURES)].to_numpy(dtype=object)
            mismatch_count = int(np.not_equal(
                category_values, np.asarray(center[6:], dtype=object),
            ).sum())
            self.cost_ += self.gamma * mismatch_count
            self.n_iter_ = 1
            self.epoch_costs_ = [self.cost_, self.cost_ + offset]
            return self

    output = _fit(frame, mapping, run, estimator_factory=BoundaryTraceEstimator)
    assert output.metadata["epoch_costs_"][-1] == pytest.approx(
        output.metadata["cost_"] + offset, abs=1e-12,
    )


def test_real_estimator_fails_closed_on_n_unique_less_than_or_equal_to_k(synthetic_inputs, approved_runs):
    frame, mapping = synthetic_inputs
    degenerate = frame.iloc[[0, 0, 0, 0, 0, 0, 0, 0]].copy().reset_index(drop=True)
    with pytest.raises(PilotExecutionError, match="(iteration count|prototype dimensions|labels)"):
        fit_kprototypes_component(
            degenerate, mapping, approved_runs[0],
            gamma_ref=calculate_gamma_reference(
                frame.loc[:, list(NUMERICAL_FEATURES)].to_numpy(copy=False), ddof=0,
            ),
            dataset_id="synthetic:degenerate_fixture_v1",
            experiment_id="synthetic_component_validation_v1",
        )


def test_estimator_exception_is_wrapped_as_controlled_component_failure(synthetic_inputs, approved_runs):
    frame, mapping = synthetic_inputs
    class RaisingEstimator:
        def __init__(self, **_kwargs):
            pass

        def fit(self, *_args, **_kwargs):
            raise RuntimeError("synthetic estimator failure")

    with pytest.raises(PilotExecutionError, match="synthetic estimator failure"):
        _fit(frame, mapping, approved_runs[0], estimator_factory=RaisingEstimator)


def test_estimator_initialization_exception_is_wrapped_as_controlled_failure(
    synthetic_inputs, approved_runs,
):
    frame, mapping = synthetic_inputs

    def raising_factory(**_kwargs):
        raise RuntimeError("synthetic initialization failure")

    with pytest.raises(PilotExecutionError, match="synthetic initialization failure"):
        _fit(frame, mapping, approved_runs[0], estimator_factory=raising_factory)
