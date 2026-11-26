"""Synthetic-only tests for the controlled P2-BENCH runner contracts."""
from __future__ import annotations

from dataclasses import replace
import builtins
from collections.abc import Mapping
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
import joblib

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from schememmatch.mixed_representation import (  # noqa: E402
    CATEGORICAL_INDICES,
    FEATURE_ORDER,
    NUMERICAL_FEATURES,
    RepresentationContractError,
)
from schememmatch.p2_bench import (  # noqa: E402
    PilotExecutionError,
    PilotConfigurationError,
    _assert_output_absent,
    calculate_gamma_reference,
    decompose_cost,
    execute_selected_run,
    execute_six_run_experiment,
    interpret_convergence,
    invoke_supervised_worker,
    load_pilot_config,
    make_dry_run_plan,
    main,
    prepare_estimator_input,
    process_run_state,
    resolve_resource_limits,
    validate_runtime_environment,
    validate_execution_authorization,
    validate_fit_scope,
    validate_gamma_multiplier,
    validate_mixed_input,
    validate_sampling_frozen,
    validate_worker_result_contract,
    sample_discovery_positions,
    sample_positions_sha256,
)
from schememmatch import p2_bench as p2_bench_module  # noqa: E402

SYNTHETIC_RECEIPT_HASH = hashlib.sha256(b"synthetic receipt fixture").hexdigest()
_execute_selected_run = execute_selected_run


def execute_selected_run(*args, **kwargs):
    """Runner integration fixtures exercise only the explicit in-memory path."""
    kwargs.setdefault("sample_source", "in_memory")
    if args:
        config = args[0]
        kwargs.setdefault(
            "experiment_staging_dir",
            p2_bench_module._repo_path(config.output_root) / ".synthetic-experiment-staging",
        )
    return _execute_selected_run(*args, **kwargs)


def _synthetic_source_identity():
    files = [
        {"path": "configs/synthetic.json", "sha256": "b" * 64, "role": "configuration"},
        {"path": "src/synthetic.py", "sha256": "a" * 64, "role": "source"},
    ]
    payload = {
        "schema_id": p2_bench_module.SOURCE_IDENTITY_SCHEMA_ID,
        "schema_version": 1,
        "git_head": "c" * 40,
        "execution_worktree_state": "dirty",
        "execution_status_sha256": "d" * 64,
        "execution_files": files,
        "configuration_path": "configs/synthetic.json",
        "configuration_sha256": "b" * 64,
        "configuration_document_sha256": hashlib.sha256(b'{"synthetic":true}').hexdigest(),
        "runtime_environment": {"python": "3.11.9", "packages": {"numpy": "1.26.4"}},
    }
    payload["source_bundle_sha256"] = hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return payload


@pytest.fixture
def pilot_config():
    return load_pilot_config()


@pytest.fixture
def category_mapping():
    return {
        "ownership_form": ["sole", "company"],
        "nic_section": ["A", "B"],
        "b2i227": ["1", "2"],
        "b2i222": ["1", "2"],
        "b2i223": ["1", "2"],
    }


@pytest.fixture
def mixed_frame():
    frame = pd.DataFrame({
        feature: np.array([0.25, 1.5], dtype=np.float64)
        for feature in NUMERICAL_FEATURES
    })
    for feature, values in {
        "ownership_form": ["sole", "company"],
        "nic_section": ["A", "B"],
        "b2i227": ["1", "2"],
        "b2i222": ["1", "2"],
        "b2i223": ["1", "2"],
    }.items():
        frame[feature] = values
    return frame.loc[:, list(FEATURE_ORDER)]


def test_dry_run_plan_is_config_only_and_never_fits(pilot_config):
    plan = make_dry_run_plan(pilot_config)
    assert plan["fit_calls"] == 0
    assert plan["run_count"] == 6
    assert plan["execution_ready"] is False
    assert pilot_config.sampling_status == "FROZEN"
    assert plan["sampling_policy_frozen"] is True
    assert plan["sampling_policy_status"] == "FROZEN"
    assert plan["open_decisions"] == []
    assert plan["readiness_blockers"]
    assert plan["sample_positions_generated"] is False
    assert plan["sample_positions_reused"] is False


def test_approved_sampling_configuration_is_exact_and_shared_by_all_runs(pilot_config):
    plan = make_dry_run_plan(pilot_config)
    raw_config = json.loads((ROOT / "configs/general_clustering/stage4b_phase2/p2_pilot_v1.json").read_text(encoding="utf-8"))
    assert pilot_config.fit_scope == "DISCOVERY"
    assert pilot_config.sample_size == 20000
    assert pilot_config.sampling_status == "FROZEN"
    assert pilot_config.sampling_method == "numpy_default_rng_choice_without_replacement_v1"
    assert pilot_config.sampling_seed == 20261120
    assert pilot_config.sampling_bit_generator == "PCG64"
    assert pilot_config.preserve_sample_order is True
    assert pilot_config.sampling_seed not in {run.estimator_seed for run in pilot_config.runs}
    assert len(pilot_config.runs) == 6
    assert raw_config["sampling_policy"]["replace"] is False
    assert plan["sampling_population_size"] == 463255
    assert plan["sampling_without_replacement"] is True
    assert plan["preserve_sample_order"] is True
    assert plan["reuse_identical_ordered_positions_across_runs"] is True
    assert len(plan["runs"]) == 6
    assert all(not {"sampling_seed", "sample_size", "sampling_method"}.intersection(run) for run in plan["runs"])


@pytest.mark.parametrize(("mutation", "expected_error"), [
    ("sample_size", "exactly 20,000"),
    ("method", "unsupported frozen method"),
    ("seed", "expected PCG64"),
    ("bit_generator", "expected PCG64"),
    ("replace", "expected PCG64"),
    ("preserve_order", "expected PCG64"),
])
def test_altered_approved_sampling_settings_are_rejected(pilot_config, tmp_path, mutation, expected_error):
    source = ROOT / "configs/general_clustering/stage4b_phase2/p2_pilot_v1.json"
    config_doc = json.loads(source.read_text(encoding="utf-8"))
    if mutation == "sample_size":
        config_doc["sample_size"] = 19999
    else:
        values = {
            "method": ("sampling_policy", "method", "unapproved_method"),
            "seed": ("sampling_policy", "seed", 20261109),
            "bit_generator": ("sampling_policy", "bit_generator", "MT19937"),
            "replace": ("sampling_policy", "replace", True),
            "preserve_order": ("sampling_policy", "preserve_order", False),
        }
        section, key, value = values[mutation]
        config_doc[section][key] = value
    path = tmp_path / f"altered_{mutation}.json"
    path.write_text(json.dumps(config_doc), encoding="utf-8")
    with pytest.raises(PilotConfigurationError, match=expected_error):
        load_pilot_config(path)


def test_sampling_method_checks_pcg64_and_preserves_choice_order(pilot_config, monkeypatch):
    calls = {}
    class PCG64:
        pass
    class FakeGenerator:
        bit_generator = PCG64()
        def choice(self, population, *, size, replace):
            calls.update(population=population, size=size, replace=replace)
            return np.array([9, 2, 7], dtype=np.int64)
    monkeypatch.setattr(p2_bench_module.np.random, "default_rng", lambda seed: calls.update(seed=seed) or FakeGenerator())
    selected = sample_discovery_positions(463255, pilot_config)
    assert selected.tolist() == [9, 2, 7]
    assert calls == {"seed": 20261120, "population": 463255, "size": 20000, "replace": False}


def test_sampling_method_rejects_unexpected_default_rng_bit_generator(pilot_config, monkeypatch):
    class MT19937:
        pass
    class FakeGenerator:
        bit_generator = MT19937()
    monkeypatch.setattr(p2_bench_module.np.random, "default_rng", lambda _seed: FakeGenerator())
    with pytest.raises(PilotConfigurationError, match="bit generator mismatch"):
        sample_discovery_positions(463255, pilot_config)


def test_shared_approved_sample_positions_are_reused_without_regeneration(
    pilot_config, monkeypatch, tmp_path,
):
    config = _synthetic_frozen_config(pilot_config, sample_size=20000)
    runs_root = tmp_path / "runs"
    monkeypatch.setattr(p2_bench_module, "_repo_path", lambda _relative: runs_root)
    synthetic_positions = np.arange(config.sample_size, dtype=np.int64)
    receipt = p2_bench_module.build_sample_anchor_receipt(
        config, synthetic_positions, created_utc="2026-11-21T00:00:00+00:00",
        approval_reference=p2_bench_module.PILOT_SAMPLE_ANCHOR_APPROVAL_REFERENCE,
    )
    receipt_path = p2_bench_module.sample_anchor_path(config)
    receipt_hash = p2_bench_module.publish_sample_anchor_receipt(receipt_path, receipt)
    p2_bench_module.publish_anchored_sample_positions(
        config, synthetic_positions, input_sha256="a" * 64,
        expected_receipt_sha256=receipt_hash,
    )
    first = p2_bench_module.load_or_create_pilot_sample_positions(
        config, input_sha256="a" * 64, create_if_missing=True,
        expected_receipt_sha256=receipt_hash,
    )
    second = p2_bench_module.load_or_create_pilot_sample_positions(
        config, input_sha256="a" * 64, create_if_missing=False,
        expected_receipt_sha256=receipt_hash,
    )
    assert np.array_equal(first[0], second[0])
    assert first[1] == second[1] == sample_positions_sha256(synthetic_positions)
    assert first[2] == second[2]


def test_cli_requires_explicit_dry_run_or_execute_flag():
    with pytest.raises(SystemExit) as error:
        main([])
    assert error.value.code == 2
    with pytest.raises(PilotExecutionError, match="explicit --execute"):
        validate_execution_authorization(False)


@pytest.mark.parametrize("scope", ["VALIDATION", "HOLDOUT", "Discovery", "GENERAL_CORE3"])
def test_non_discovery_fit_scopes_are_rejected(scope):
    with pytest.raises(PilotConfigurationError, match="exactly DISCOVERY"):
        validate_fit_scope(scope)


def test_execution_without_authorization_does_not_read_inputs_or_launch(pilot_config):
    def forbidden(*_args, **_kwargs):
        raise AssertionError("preflight input access or process launch was attempted")

    with pytest.raises(PilotExecutionError, match="explicit --execute"):
        execute_selected_run(
            pilot_config, pilot_config.runs[0].run_id, authorized=False,
            memory_status_reader=forbidden, supervisor=forbidden,
        )


def test_unresolved_or_altered_sampling_policy_blocks_execution(pilot_config):
    unresolved = replace(
        pilot_config, sampling_status="OPEN_DECISION_REQUIRED", sampling_method=None,
        sampling_seed=None, sampling_bit_generator=None, preserve_sample_order=None,
    )
    with pytest.raises(PilotExecutionError, match="approved frozen protocol"):
        validate_sampling_frozen(unresolved)
    altered_seed = replace(pilot_config, sampling_seed=20261109)
    with pytest.raises(PilotExecutionError, match="approved frozen protocol"):
        validate_sampling_frozen(altered_seed)


def test_in_memory_frozen_sample_is_deterministic_and_receipt_anchored(pilot_config, monkeypatch, tmp_path):
    positions = sample_discovery_positions(p2_bench_module.PILOT_DISCOVERY_POPULATION_SIZE, pilot_config)
    digest = sample_positions_sha256(positions)
    receipt = p2_bench_module.build_sample_anchor_receipt(
        pilot_config, positions, created_utc="2026-11-22T00:00:00Z",
        approval_reference=p2_bench_module.PILOT_SAMPLE_ANCHOR_APPROVAL_REFERENCE,
    )
    monkeypatch.setattr(
        p2_bench_module, "load_or_create_pilot_sample_positions",
        lambda *_args, **_kwargs: pytest.fail("in-memory sample path must not call artifact loader"),
    )
    first, first_digest = p2_bench_module.generate_anchored_sample_positions_in_memory(
        pilot_config, receipt, expected_receipt_sha256=SYNTHETIC_RECEIPT_HASH,
    )
    second, second_digest = p2_bench_module.generate_anchored_sample_positions_in_memory(
        pilot_config, receipt, expected_receipt_sha256=SYNTHETIC_RECEIPT_HASH,
        expected_positions_sha256=digest,
    )
    assert first_digest == second_digest == digest
    assert np.array_equal(first, positions)
    assert np.array_equal(second, positions)
    assert list(first) == list(positions)  # NumPy returned order is preserved.
    assert list(tmp_path.iterdir()) == []


def test_in_memory_sample_rejects_receipt_or_parent_digest_mismatch(pilot_config):
    positions = sample_discovery_positions(p2_bench_module.PILOT_DISCOVERY_POPULATION_SIZE, pilot_config)
    wrong_positions = np.roll(positions, 1).astype(np.int64, copy=False)
    wrong_receipt = p2_bench_module.build_sample_anchor_receipt(
        pilot_config, wrong_positions, created_utc="2026-11-22T00:00:00Z",
        approval_reference=p2_bench_module.PILOT_SAMPLE_ANCHOR_APPROVAL_REFERENCE,
    )
    with pytest.raises(PilotExecutionError, match="differs from the receipt anchor"):
        p2_bench_module.generate_anchored_sample_positions_in_memory(
            pilot_config, wrong_receipt, expected_receipt_sha256=SYNTHETIC_RECEIPT_HASH,
        )
    correct_receipt = p2_bench_module.build_sample_anchor_receipt(
        pilot_config, positions, created_utc="2026-11-22T00:00:00Z",
        approval_reference=p2_bench_module.PILOT_SAMPLE_ANCHOR_APPROVAL_REFERENCE,
    )
    with pytest.raises(PilotExecutionError, match="parent-provided expected digest"):
        p2_bench_module.generate_anchored_sample_positions_in_memory(
            pilot_config, correct_receipt, expected_receipt_sha256=SYNTHETIC_RECEIPT_HASH,
            expected_positions_sha256="0" * 64,
        )


def test_all_six_configs_reconstruct_the_same_ordered_sample_digest(pilot_config):
    digests = []
    for _run in pilot_config.runs:
        positions = sample_discovery_positions(p2_bench_module.PILOT_DISCOVERY_POPULATION_SIZE, pilot_config)
        digests.append(sample_positions_sha256(positions))
    assert len(pilot_config.runs) == 6
    assert len(set(digests)) == 1


def test_local_operator_approval_shows_frozen_scope_and_binds_receipt(pilot_config):
    receipt_digest, positions_digest = "a" * 64, "b" * 64
    expected_phrase = f"APPROVE {pilot_config.experiment_id} {receipt_digest} {positions_digest}"
    displayed = []
    approval = p2_bench_module.request_local_operator_approval(
        pilot_config, receipt_sha256=receipt_digest, positions_sha256=positions_digest,
        input_fn=lambda prompt: expected_phrase,
        output_fn=displayed.append, operator_identity="synthetic-operator",
        attested_at_utc="2026-11-22T00:00:00Z",
    )
    preview = json.loads(displayed[0])
    assert preview["population_size"] == 463255
    assert preview["sample_size"] == 20000
    assert preview["configuration_count"] == 6
    assert len(preview["sampling"]["configurations"]) == 6
    assert preview["sampling"]["sampling_method"] == "numpy_default_rng_choice_without_replacement_v1"
    assert preview["sampling"]["sampling_seed"] == 20261120
    assert preview["sampling"]["bit_generator"] == "PCG64"
    assert preview["sampling"]["replace"] is False
    assert preview["sampling"]["preserve_returned_order"] is True
    assert preview["receipt_sha256"] == receipt_digest
    assert preview["ordered_sample_positions_sha256"] == positions_digest
    assert approval["authentication_status"] == "unauthenticated_local_attestation"
    assert approval["approval_type"] == "local_project_owner_operator_attestation"
    assert approval["receipt_sha256"] == receipt_digest
    assert approval["ordered_sample_positions_sha256"] == positions_digest
    assert approval["scope"]["sample_positions_source"] == "in_memory"


def test_local_operator_approval_rejects_missing_mismatched_and_changed_scope(pilot_config):
    receipt_digest, positions_digest = "a" * 64, "b" * 64
    with pytest.raises(PilotExecutionError, match="confirmation was missing or mismatched"):
        p2_bench_module.request_local_operator_approval(
            pilot_config, receipt_sha256=receipt_digest, positions_sha256=positions_digest,
            input_fn=lambda _prompt: "", output_fn=lambda _text: None,
        )
    valid = p2_bench_module.request_local_operator_approval(
        pilot_config, receipt_sha256=receipt_digest, positions_sha256=positions_digest,
        input_fn=lambda _prompt: f"APPROVE {pilot_config.experiment_id} {receipt_digest} {positions_digest}",
        output_fn=lambda _text: None, operator_identity="synthetic-operator",
        attested_at_utc="2026-11-22T00:00:00Z",
    )
    with pytest.raises(PilotExecutionError, match="receipt_sha256"):
        p2_bench_module.validate_local_operator_approval(
            valid, pilot_config, receipt_sha256="c" * 64,
            positions_sha256=positions_digest, sample_source="in_memory",
        )
    with pytest.raises(PilotExecutionError, match="is missing or malformed"):
        p2_bench_module.validate_local_operator_approval(
            None, pilot_config, receipt_sha256=receipt_digest,
            positions_sha256=positions_digest, sample_source="in_memory",
        )


def test_parent_local_approval_requires_interactive_stdin(pilot_config, monkeypatch):
    class NonInteractiveInput(io.StringIO):
        def isatty(self):
            return False

    monkeypatch.setattr(p2_bench_module.sys, "stdin", NonInteractiveInput(""))
    monkeypatch.setattr(
        builtins, "input",
        lambda _prompt: pytest.fail("approval input must not be read from non-TTY stdin"),
    )
    with pytest.raises(PilotExecutionError, match="interactive foreground terminal"):
        p2_bench_module.request_local_operator_approval(
            pilot_config, receipt_sha256="a" * 64, positions_sha256="b" * 64,
            output_fn=lambda _text: None,
        )


def test_parent_local_approval_eof_fails_closed(pilot_config, monkeypatch):
    class InteractiveInput(io.StringIO):
        def isatty(self):
            return True

    monkeypatch.setattr(p2_bench_module.sys, "stdin", InteractiveInput(""))
    monkeypatch.setattr(builtins, "input", lambda _prompt: (_ for _ in ()).throw(EOFError()))
    with pytest.raises(PilotExecutionError, match="ended at EOF"):
        p2_bench_module.request_local_operator_approval(
            pilot_config, receipt_sha256="a" * 64, positions_sha256="b" * 64,
            output_fn=lambda _text: None,
        )


def test_parent_rejects_preconstructed_approval_that_skips_operator_confirmation(pilot_config):
    with pytest.raises(PilotExecutionError, match="cannot replace interactive confirmation"):
        _execute_selected_run(
            pilot_config, pilot_config.runs[0].run_id, authorized=True,
            sample_anchor_receipt_sha256=SYNTHETIC_RECEIPT_HASH,
            sample_source="in_memory", operator_approval={"approval_id": "fabricated"},
            supervisor=lambda *_args, **_kwargs: pytest.fail("worker must not launch"),
        )


def test_invalid_feature_order_is_rejected(mixed_frame, category_mapping):
    wrong = mixed_frame.loc[:, list(reversed(FEATURE_ORDER))]
    with pytest.raises(RepresentationContractError, match="exact P2-REP feature order"):
        validate_mixed_input(wrong, category_mapping, CATEGORICAL_INDICES)


def test_invalid_categorical_indices_are_rejected(mixed_frame, category_mapping):
    with pytest.raises(RepresentationContractError, match="categorical indices"):
        validate_mixed_input(mixed_frame, category_mapping, [5, 6, 7, 8, 9])


def test_unknown_nominal_category_is_rejected(mixed_frame, category_mapping):
    mixed_frame.loc[0, "nic_section"] = "UNMAPPED_SYNTHETIC"
    with pytest.raises(RepresentationContractError, match="unknown category"):
        validate_mixed_input(mixed_frame, category_mapping, CATEGORICAL_INDICES)


def test_nonfinite_numeric_values_are_rejected(mixed_frame, category_mapping):
    mixed_frame.loc[0, NUMERICAL_FEATURES[0]] = np.inf
    with pytest.raises(RepresentationContractError, match="finite"):
        validate_mixed_input(mixed_frame, category_mapping, CATEGORICAL_INDICES)


def test_composite_keys_cannot_enter_estimator_matrix(mixed_frame):
    estimator_frame = prepare_estimator_input(mixed_frame)
    assert list(estimator_frame.columns) == list(FEATURE_ORDER)
    assert "establishment_key" not in estimator_frame.columns
    with pytest.raises(RepresentationContractError, match="no key or extra feature"):
        prepare_estimator_input(mixed_frame.assign(establishment_key=["SYN001", "SYN002"]))


@pytest.mark.parametrize("value", [0, 0.25, 1.5, 3, True, float("nan")])
def test_unapproved_gamma_multipliers_are_rejected(value):
    with pytest.raises(PilotConfigurationError, match="gamma_multiplier"):
        validate_gamma_multiplier(value)


def test_approved_gamma_multipliers_and_six_immutable_run_ids(pilot_config):
    assert [validate_gamma_multiplier(value) for value in (0.5, 1, 2)] == [0.5, 1.0, 2.0]
    assert len({run.run_id for run in pilot_config.runs}) == 6
    assert len({(run.estimator_seed, run.gamma_multiplier) for run in pilot_config.runs}) == 6
    with pytest.raises((AttributeError, TypeError)):
        pilot_config.runs[0].estimator_seed = 9


def test_expected_runtime_versions_are_pinned_without_installing(pilot_config):
    result = validate_runtime_environment(
        pilot_config,
        python_version="3.11.9",
        package_version_provider=lambda name: dict(pilot_config.package_versions)[name],
    )
    assert result["packages"]["kmodes"] == "0.12.2"
    with pytest.raises(PilotExecutionError, match="package version mismatch"):
        validate_runtime_environment(
            pilot_config,
            python_version="3.11.9",
            package_version_provider=lambda _name: "0.0-unapproved",
        )


def test_existing_run_directory_is_never_overwritten(tmp_path):
    destination = tmp_path / "immutable-run"
    destination.mkdir()
    sentinel = destination / "keep.txt"
    sentinel.write_text("synthetic", encoding="utf-8")
    with pytest.raises(PilotExecutionError, match="refusing to overwrite"):
        _assert_output_absent(destination)
    assert sentinel.read_text(encoding="utf-8") == "synthetic"


def _healthy_system_memory_evidence(*, commit=0.80, available=0.50):
    sample = {
        "stage": "preflight", "timestamp_utc": "2026-11-21T00:00:00Z",
        "scope": "system", "measurement_status": "complete",
        "freshness_status": "fresh", "monotonic_observation_age_seconds": 0.01,
        "evaluation": {
            "measurement_status": "complete", "resource_status": "within_thresholds",
            "available_fraction": available, "commit_utilization": commit,
        },
    }
    periodic_sample = {**sample, "stage": "periodic",
                       "timestamp_utc": "2026-11-21T00:00:01Z"}
    return {
        "system_memory_status": "within_thresholds",
        "system_memory_samples": [sample, periodic_sample],
        "system_memory_termination_reason": None,
        "system_memory_error": None,
        "system_memory_warning": commit >= 0.85,
        "system_memory_preflight_status": "passed",
        "system_memory_preflight_reason": None,
    }


def test_runner_calls_supervisor_and_preserves_worker_exit_and_telemetry_fields():
    expected = {
        "worker_exit_status": "nonzero_exit", "worker_exit_code": 19,
        "worker_reaped": True, "worker_cleanup_status": "reaped",
        "termination_requested": False, "memory_cap_status": "enforced",
        "memory_cap_exceeded": False, "peak_working_set_bytes": 123456,
        "memory_cap_bytes": 1000000, "memory_measurement_status": "complete",
        "peak_working_set_is_lifetime_complete": True,
        "worker_timed_out": False, "system_memory_status": "within_thresholds",
        "system_memory_samples": _healthy_system_memory_evidence()["system_memory_samples"],
        "system_memory_termination_reason": None, "system_memory_error": None,
        "system_memory_warning": False, "system_memory_preflight_status": "passed",
        "system_memory_preflight_reason": None,
        "supervisor_exception": None, "cleanup_errors": [],
    }
    called = {}

    class FakeTelemetry:
        def to_dict(self):
            return expected

    def fake_supervisor(command, **kwargs):
        called["command"] = list(command)
        called["kwargs"] = kwargs
        return FakeTelemetry()

    telemetry = invoke_supervised_worker(
        ["synthetic-worker"], timeout_seconds=3, memory_cap_bytes=1000,
        supervisor=fake_supervisor,
    )
    assert telemetry == expected
    assert called["kwargs"]["timeout_seconds"] == 3
    assert called["kwargs"]["memory_cap_bytes"] == 1000
    assert "memory_reader_factory" in called["kwargs"]
    assert called["kwargs"]["system_memory_reader_factory"].__name__ == "WindowsSystemMemoryReader"
    assert called["kwargs"]["min_available_fraction"] == pytest.approx(0.20)
    assert called["kwargs"]["commit_warning_fraction"] == pytest.approx(0.85)
    assert called["kwargs"]["commit_hard_stop_fraction"] == pytest.approx(0.90)
    assert process_run_state(telemetry)["run_process_status"] == "nonzero_exit"


def test_telemetry_failure_memory_cap_failure_and_unresolved_cleanup_are_explicit():
    common = {
        "worker_exit_code": None, "worker_reaped": False,
        "worker_cleanup_status": "running_unresolved", "termination_requested": False,
        "peak_working_set_bytes": 500, "peak_working_set_is_lifetime_complete": False,
        "supervisor_exception": None, "cleanup_errors": ["synthetic cleanup failure"],
    }
    telem_failure = process_run_state({
        **common, "worker_exit_status": "telemetry_failure",
        "memory_cap_status": "incomplete", "memory_cap_exceeded": None,
    })
    assert telem_failure["run_process_status"] == "telemetry_failure"
    assert telem_failure["worker_reaped"] is False
    assert telem_failure["memory_cap_status"] == "incomplete"
    exceeded = process_run_state({
        **common, "worker_exit_status": "memory_cap_exceeded",
        "memory_cap_status": "exceeded", "memory_cap_exceeded": True,
    })
    assert exceeded["run_process_status"] == "memory_cap_exceeded"
    assert exceeded["memory_cap_exceeded"] is True


def test_timeout_status_and_timeout_flag_are_preserved_from_supervisor():
    result = process_run_state({
        "worker_exit_status": "timeout_cleanup_unresolved",
        "worker_exit_code": None,
        "worker_timed_out": True,
        "worker_reaped": False,
        "worker_cleanup_status": "running_unresolved",
        "memory_cap_status": "incomplete",
        "memory_cap_exceeded": None,
        "cleanup_errors": ["synthetic unresolved worker"],
    })
    assert result["run_process_status"] == "timeout_cleanup_unresolved"
    assert result["worker_timed_out"] is True
    assert result["worker_exit_code"] is None
    assert result["worker_reaped"] is False


def test_successful_process_does_not_imply_convergence():
    state = process_run_state({
        "worker_exit_status": "success", "worker_exit_code": 0, "worker_reaped": True,
        "worker_cleanup_status": "reaped", "memory_cap_status": "enforced",
        "memory_cap_exceeded": False, "memory_cap_bytes": 1000,
        "peak_working_set_bytes": 100, "memory_measurement_status": "complete",
        "peak_working_set_is_lifetime_complete": True, "worker_timed_out": False,
        "termination_requested": False, "cleanup_errors": [],
        **_healthy_system_memory_evidence(),
    })
    assert state["run_process_status"] == "worker_succeeded_fit_result_required"
    convergence = interpret_convergence(50, 50, [10.0] * 51)
    assert convergence["status"] == "max_iter_boundary_reached_stop_reason_unavailable"
    assert convergence["converged"] is None
    assert "moves == 0" in convergence["package_stop_rule"]
    assert interpret_convergence(3, 50, [10.0, 8.0, 6.0, 5.0])["converged"] is None


def test_synthetic_cost_decomposition_reconciles_with_explicit_tolerance():
    numeric = np.array([[1] * 6, [3] * 6], dtype=np.float64)
    categorical = np.array([["x"] * 4 + ["y"], ["y"] * 5], dtype=object)
    labels = np.array([0, 1])
    centers_num = np.array([[0] * 6, [2] * 6], dtype=np.float64)
    centers_cat = np.array([["x"] * 5, ["x"] * 5], dtype=object)
    class SyntheticModel:
        cost_ = 24.0

    result = decompose_cost(
        numeric, categorical, labels, centers_num, centers_cat, 2.0,
        reported_cost=SyntheticModel.cost_, rel_tol=1e-9, abs_tol=1e-9,
    )
    assert result["numeric_squared_distance_cost"] == 12.0
    assert result["categorical_mismatch_count"] == 6
    assert result["categorical_gamma_weighted_cost"] == 12.0
    assert result["reconstructed_total_cost"] == pytest.approx(24.0, abs=1e-9)


def test_gamma_formula_helper_uses_population_standard_deviation():
    numeric = np.array([[0] * 6, [2] * 6], dtype=np.float64)
    assert calculate_gamma_reference(numeric, ddof=0) == pytest.approx(0.5)
    with pytest.raises(PilotConfigurationError, match="ddof=0"):
        calculate_gamma_reference(numeric, ddof=1)


def test_pre_run_resource_limit_derivation_and_memory_floor(pilot_config):
    limits = resolve_resource_limits(pilot_config, {
        "total_physical_bytes": 16 * 1024**3,
        "available_physical_bytes": 8 * 1024**3,
    })
    assert limits["memory_cap_bytes"] == 6 * 1024**3
    assert limits["timeout_seconds"] == 1800
    with pytest.raises(PilotExecutionError, match="below the configured pre-run floor"):
        resolve_resource_limits(pilot_config, {
            "total_physical_bytes": 16 * 1024**3,
            "available_physical_bytes": 1,
        })


def _synthetic_frozen_config(config, *, sample_size=3):
    """Build a config copy for synthetic fixtures without changing project config."""
    return replace(
        config, sample_size=sample_size, sampling_status="FROZEN",
        sampling_method="numpy_default_rng_choice_without_replacement_v1",
        sampling_seed=20261120, sampling_bit_generator="PCG64", preserve_sample_order=True,
    )


def _synthetic_worker_result(config, run, *, overrides=None):
    gamma_ref = 2.0
    resolved_gamma = gamma_ref * run.gamma_multiplier
    numeric_cost = 4.0
    mismatch_count = 2
    categorical_cost = resolved_gamma * mismatch_count
    total = numeric_cost + categorical_cost
    epochs = [total + 1.0, total]
    result = {
        "fit_status": "fit_completed",
        "convergence": {
            "status": "package_stopped_before_iteration_limit", "converged": None,
            "n_iter": 1, "max_iter": run.max_iter, "epoch_costs": epochs,
        },
        "experiment_id": config.experiment_id,
        "run_id": run.run_id,
        "fit_scope": "DISCOVERY",
        "sample_size": config.sample_size,
        "sample_seed": config.sampling_seed,
        "sample_method": config.sampling_method,
        "sample_order_preserved": config.preserve_sample_order,
        "estimator": {
            "run_id": run.run_id, "estimator_seed": run.estimator_seed,
            "gamma_multiplier": run.gamma_multiplier, "n_clusters": run.n_clusters,
            "init": run.init, "n_init": run.n_init, "n_jobs": run.n_jobs,
            "max_iter": run.max_iter,
        },
        "gamma_formula": config.gamma_formula,
        "gamma_std_ddof": config.gamma_std_ddof,
        "gamma_ref": gamma_ref,
        "gamma_multiplier": run.gamma_multiplier,
        "resolved_gamma": resolved_gamma,
        "estimator_gamma": resolved_gamma,
        "cost_": total,
        "n_iter_": 1,
        "epoch_costs_": epochs,
        "occupied_cluster_count": 4,
        "cluster_counts": [5000, 5000, 5000, 5000],
        "cost_decomposition": {
            "numeric_squared_distance_cost": numeric_cost,
            "categorical_mismatch_count": mismatch_count,
            "categorical_gamma_weighted_cost": categorical_cost,
            "reconstructed_total_cost": total,
            "estimator_cost": total,
        },
        "feature_order": list(FEATURE_ORDER),
        "categorical_indices": list(CATEGORICAL_INDICES),
        "source_manifest_id": config.input_manifest_id,
        "input_sha256": "a" * 64,
        "mapping_sha256": "b" * 64,
        "sample_positions_sha256": "c" * 64,
        "sample_positions_source": "in_memory",
        "operator_approval_id": "synthetic-approval-id",
        "sample_anchor_receipt_id": f"{config.experiment_id}:" + "c" * 64,
        "sample_anchor_receipt_sha256": SYNTHETIC_RECEIPT_HASH,
        "source_identity": _synthetic_source_identity(),
        "environment": _synthetic_source_identity()["runtime_environment"],
    }
    result.update(overrides or {})
    return result


def _install_parent_orchestration_fakes(
    monkeypatch, tmp_path, config, run, *, overrides=None, omit_artifact=None,
    artifact_mutation=None, mapping_checksum_case="valid", telemetry_overrides=None,
):
    output_root = tmp_path / "runs"
    experiment_stage = output_root / ".synthetic-experiment-staging"
    experiment_stage.mkdir(parents=True)
    manifest_path = tmp_path / "synthetic_manifest.json"
    mapping_path = tmp_path / "synthetic_mapping.json"
    source_hash = "a" * 64
    mapping_doc = {
        "mapping_id": "stage4b_phase1_discovery_observed_category_vocabulary_v2",
        "output_version": "v2", "fit_split": "DISCOVERY",
        "categories": {
            "ownership_form": ["Synthetic owner"], "nic_section": ["Synthetic section"],
            "b2i227": ["1"], "b2i222": ["1"], "b2i223": ["1"],
        },
    }
    mapping_path.write_text(json.dumps(mapping_doc), encoding="utf-8")
    mapping_hash = hashlib.sha256(mapping_path.read_bytes()).hexdigest()
    if mapping_checksum_case == "missing":
        recorded_mapping_hash = None
    elif mapping_checksum_case == "mismatch":
        recorded_mapping_hash = "0" * 64
    else:
        recorded_mapping_hash = mapping_hash
    checksum_entries = {"data/discovery_mixed_v2.parquet": source_hash}
    if recorded_mapping_hash is not None:
        checksum_entries["reports/discovery_category_mapping_v2.json"] = recorded_mapping_hash
    manifest_path.write_text(json.dumps({
        "manifest_id": config.input_manifest_id,
        "status": "validated", "output_version": "v2",
        "categorical_vocabulary_source": "Observed valid Discovery categories under the approved Phase 1 mapping",
        "sha256_approved_discovery_validation_outputs_only": checksum_entries,
    }), encoding="utf-8")
    monkeypatch.setattr(p2_bench_module, "_repo_path", lambda relative: (
        output_root if relative == config.output_root else
        manifest_path if relative == config.input_manifest_path else mapping_path
    ))
    monkeypatch.setattr(p2_bench_module, "validate_runtime_environment", lambda _config: {
        "python": config.python_version, "packages": dict(config.package_versions),
    })
    # Generate the deterministic vector in memory only; no position artifact is created.
    synthetic_positions = sample_discovery_positions(
        p2_bench_module.PILOT_DISCOVERY_POPULATION_SIZE, config,
    )
    synthetic_positions_hash = sample_positions_sha256(synthetic_positions)
    synthetic_receipt = p2_bench_module.build_sample_anchor_receipt(
        config, synthetic_positions, created_utc="2026-11-22T00:00:00Z",
        approval_reference=p2_bench_module.PILOT_SAMPLE_ANCHOR_APPROVAL_REFERENCE,
    )
    synthetic_receipt_hash = SYNTHETIC_RECEIPT_HASH
    synthetic_receipt_path = tmp_path / "sample_anchor_synthetic.json"
    monkeypatch.setattr(p2_bench_module, "load_sample_anchor_receipt", lambda *_args, **_kwargs: (
        synthetic_receipt, synthetic_receipt_hash, synthetic_receipt_path,
    ))
    monkeypatch.setattr(
        p2_bench_module, "load_or_create_pilot_sample_positions",
        lambda *_args, **_kwargs: pytest.fail("in-memory runner path must not access a sample-position artifact"),
    )
    monkeypatch.setattr(builtins, "input", lambda prompt: prompt.rsplit(": ", 1)[1].splitlines()[0])

    class SyntheticTTY(io.StringIO):
        def isatty(self):
            return True

    monkeypatch.setattr(p2_bench_module.sys, "stdin", SyntheticTTY(""))
    actual_request = p2_bench_module.request_worker_operator_confirmation

    def synthetic_owner_confirmation(selected_config, selected_run, *, receipt_sha256, positions_sha256):
        phrase = p2_bench_module._worker_operator_confirmation_phrase(
            selected_config, selected_run, receipt_sha256, positions_sha256,
        )
        return actual_request(
            selected_config, selected_run, receipt_sha256=receipt_sha256,
            positions_sha256=positions_sha256, input_stream=SyntheticTTY(phrase + "\r\n"),
            output_stream=io.StringIO(), operator_identity="synthetic-worker-operator",
            confirmed_at_utc="2026-11-22T00:00:00Z",
        )

    monkeypatch.setattr(
        p2_bench_module, "request_worker_operator_confirmation", synthetic_owner_confirmation,
    )

    def fake_supervisor(command, **_kwargs):
        assert _kwargs.get("inherit_stdin") is False
        stage = Path(command[command.index("--staging-dir") + 1])
        stage.joinpath("worker_stdout.log").write_text("synthetic worker stdout\n", encoding="utf-8")
        stage.joinpath("worker_stderr.log").write_text("synthetic worker stderr\n", encoding="utf-8")
        selected_run_id = command[command.index("--run-id") + 1]
        selected_run = next(item for item in config.runs if item.run_id == selected_run_id)
        selected_mutation = (
            artifact_mutation.get(selected_run_id)
            if isinstance(artifact_mutation, Mapping) else artifact_mutation
        )
        selected_omit = omit_artifact.get(selected_run_id) if isinstance(omit_artifact, Mapping) else omit_artifact
        selected_overrides = overrides.get(selected_run_id) if isinstance(overrides, Mapping) and selected_run_id in overrides else overrides
        result = _synthetic_worker_result(config, selected_run, overrides=selected_overrides)
        result["source_identity"] = json.loads(
            Path(command[command.index("--source-identity-path") + 1]).read_text(encoding="utf-8")
        )
        result["environment"] = result["source_identity"]["runtime_environment"]
        result["sample_anchor_receipt_id"] = synthetic_receipt["receipt_id"]
        result["sample_anchor_receipt_sha256"] = synthetic_receipt_hash
        approval_path = Path(command[command.index("--operator-approval-path") + 1])
        operator_approval = json.loads(approval_path.read_text(encoding="utf-8"))
        result["operator_approval_id"] = operator_approval["approval_id"]
        result["sample_positions_source"] = "in_memory"
        if selected_mutation == "worker_run_identity_mismatch":
            result["run_id"] = "unexpected-synthetic-run"
        worker_confirmation = json.loads(
            (stage / p2_bench_module.WORKER_OPERATOR_CONFIRMATION_FILENAME).read_text(encoding="utf-8")
        )
        result["worker_operator_confirmation_id"] = worker_confirmation["confirmation_id"]
        (stage / p2_bench_module.WORKER_OPERATOR_CONFIRMATION_CONSUMED_FILENAME).write_text(
            json.dumps({
                "schema_id": "stage4b_p2_worker_operator_confirmation_consumption_v1",
                "confirmation_id": worker_confirmation["confirmation_id"],
                "run_id": selected_run.run_id,
            }), encoding="utf-8",
        )
        if selected_mutation == "worker_anchor_receipt_mismatch":
            result["sample_anchor_receipt_sha256"] = "e" * 64
        if selected_mutation == "worker_operator_approval_mismatch":
            result["operator_approval_id"] = "f" * 64
        if selected_mutation == "worker_confirmation_id_mismatch":
            result["worker_operator_confirmation_id"] = "e" * 64
        if selected_mutation == "worker_source_identity_mismatch":
            result["source_identity"] = dict(result["source_identity"], git_head="f" * 40)
        elif selected_mutation == "worker_source_identity_missing":
            result["source_identity"] = None
        result["mapping_sha256"] = mapping_hash
        result["sample_positions_sha256"] = synthetic_positions_hash
        if selected_mutation == "worker_sample_positions_mismatch":
            result["sample_positions_sha256"] = "e" * 64
        if selected_mutation == "worker_mapping_checksum_mismatch":
            result["mapping_sha256"] = "f" * 64
        model_bytes = b"synthetic model payload"
        result["model_sha256"] = "0" * 64 if selected_mutation == "model_checksum_mismatch" else hashlib.sha256(model_bytes).hexdigest()
        for name in p2_bench_module.REQUIRED_WORKER_ARTIFACTS:
            if name == selected_omit:
                continue
            if name == "worker_result.json":
                stage.joinpath(name).write_text(json.dumps(result), encoding="utf-8")
            elif name in {
                p2_bench_module.WORKER_OPERATOR_CONFIRMATION_FILENAME,
                p2_bench_module.WORKER_OPERATOR_CONFIRMATION_CONSUMED_FILENAME,
            }:
                continue
            elif name == "model.joblib":
                stage.joinpath(name).write_bytes(model_bytes)
            elif name == "prototypes.json":
                prototype_doc = {
                    "feature_order": list(FEATURE_ORDER),
                    "categorical_indices": list(CATEGORICAL_INDICES),
                    "numeric_centroids": [[0.0] * 6 for _ in range(4)],
                    "categorical_centroids": [["Synthetic owner", "Synthetic section", "1", "1", "1"] for _ in range(4)],
                }
                if selected_mutation == "prototype_dimensions":
                    prototype_doc["numeric_centroids"][0] = [0.0] * 5
                elif selected_mutation == "categorical_prototype_dimensions":
                    prototype_doc["categorical_centroids"][0] = ["Synthetic owner"] * 4
                elif selected_mutation == "categorical_prototype_unknown_value":
                    prototype_doc["categorical_centroids"][0][0] = "UNKNOWN_SYNTHETIC_CATEGORY"
                prototype_json = "{ malformed" if selected_mutation == "prototype_invalid_json" else json.dumps(prototype_doc)
                stage.joinpath(name).write_text(prototype_json, encoding="utf-8")
            elif name == "sample_assignments.parquet":
                positions = synthetic_positions
                labels = np.repeat(np.arange(4, dtype=np.int64), config.sample_size // 4)
                assignments = pd.DataFrame({"sample_row_position": positions, "cluster_label": labels})
                if selected_mutation == "assignment_missing_column":
                    assignments = assignments.drop(columns="cluster_label")
                elif selected_mutation == "assignment_extra_column":
                    assignments["establishment_key"] = ["SYNTHETIC"] * len(assignments)
                elif selected_mutation == "assignment_row_count":
                    assignments = assignments.iloc[:-1]
                elif selected_mutation == "assignment_invalid_label":
                    assignments.loc[0, "cluster_label"] = 4
                elif selected_mutation == "assignment_duplicate_positions":
                    assignments.loc[1, "sample_row_position"] = assignments.loc[0, "sample_row_position"]
                elif selected_mutation == "assignment_inconsistent_positions":
                    assignments["sample_row_position"] = assignments["sample_row_position"].iloc[::-1].to_numpy()
                elif selected_mutation == "assignment_wrong_dtype":
                    assignments["sample_row_position"] = assignments["sample_row_position"].astype(np.int32)
                assignments.to_parquet(stage / name, index=False)
        selected_telemetry = (
            telemetry_overrides.get(selected_run_id)
            if isinstance(telemetry_overrides, Mapping) and selected_run_id in telemetry_overrides
            else telemetry_overrides
        )
        return {
            "worker_exit_status": "success", "worker_exit_code": 0,
            "worker_reaped": True, "worker_cleanup_status": "reaped",
            "memory_cap_status": "enforced", "memory_cap_exceeded": False,
            "memory_cap_bytes": 6 * 1024**3, "peak_working_set_bytes": 1024,
            "memory_measurement_status": "complete", "peak_working_set_is_lifetime_complete": True,
            "worker_timed_out": False,
            **_healthy_system_memory_evidence(),
            "termination_requested": False, "cleanup_errors": [],
            **(selected_telemetry or {}),
        }

    return output_root, fake_supervisor


def test_parent_publishes_only_contract_valid_synthetic_worker_result(pilot_config, monkeypatch, tmp_path):
    config = _synthetic_frozen_config(pilot_config, sample_size=20000)
    run = config.runs[0]
    output_root, supervisor = _install_parent_orchestration_fakes(monkeypatch, tmp_path, config, run)
    result = execute_selected_run(
        config, run.run_id, authorized=True, memory_status_reader=lambda: {
            "total_physical_bytes": 16 * 1024**3, "available_physical_bytes": 8 * 1024**3,
        }, supervisor=supervisor, sample_anchor_receipt_sha256=SYNTHETIC_RECEIPT_HASH,
    )
    assert result["published"] is False
    assert result.get("run_staged") is True, {key: result.get(key) for key in (
        "run_process_status", "error", "system_memory_evidence_error", "supervisor_exception",
    )}
    assert result["run_process_status"] == "worker_succeeded_fit_result_required"
    assert (Path(result["run_dir"]) / "run_manifest.json").is_file()
    assert not (output_root / run.run_id).exists()
    manifest = json.loads((Path(result["run_dir"]) / "run_manifest.json").read_text(encoding="utf-8"))
    assert manifest["sample_positions_source"] == "in_memory"
    assert manifest["sample_positions_artifact"] is None
    assert manifest["operator_approval"]["authentication_status"] == "unauthenticated_local_attestation"
    assert manifest["operator_approval_id"] == manifest["operator_approval"]["approval_id"]
    assert not list(tmp_path.rglob("*sample*position*"))


@pytest.mark.parametrize("stages", [
    ["preflight"],
    ["preflight", "preflight"],
    ["periodic"],
])
def test_parent_fast_success_without_both_memory_stages_is_not_published(
    pilot_config, monkeypatch, tmp_path, stages,
):
    config = _synthetic_frozen_config(pilot_config, sample_size=20000)
    run = config.runs[0]
    telemetry = {
        "worker_exit_status": "success", "worker_exit_code": 0,
        "worker_reaped": True, "worker_cleanup_status": "reaped",
        "memory_cap_status": "enforced", "memory_cap_exceeded": False,
        "memory_cap_bytes": 6 * 1024**3, "peak_working_set_bytes": 1024,
        "memory_measurement_status": "complete", "peak_working_set_is_lifetime_complete": True,
        "termination_requested": False, "cleanup_errors": [],
        "worker_timed_out": False, **_healthy_system_memory_evidence(),
    }
    samples = telemetry["system_memory_samples"]
    by_stage = {sample["stage"]: sample for sample in samples}
    telemetry["system_memory_samples"] = [
        {**by_stage[stage], "timestamp_utc": f"2026-11-21T00:00:0{index}Z"}
        for index, stage in enumerate(stages)
    ]
    output_root, supervisor = _install_parent_orchestration_fakes(
        monkeypatch, tmp_path, config, run, telemetry_overrides=telemetry,
    )
    result = execute_selected_run(
        config, run.run_id, authorized=True, memory_status_reader=lambda: {
            "total_physical_bytes": 16 * 1024**3, "available_physical_bytes": 8 * 1024**3,
        }, supervisor=supervisor, sample_anchor_receipt_sha256=SYNTHETIC_RECEIPT_HASH,
    )
    assert result["published"] is False
    assert result["run_process_status"] == "system_memory_monitoring_incomplete"
    assert not (output_root / run.run_id).exists()
    assert Path(result["staging_dir"]).is_dir()
    expected_missing_stage = "periodic" if "preflight" in stages else "preflight"
    assert expected_missing_stage in result["system_memory_evidence_error"]


def _publication_telemetry_failure(case):
    telemetry = {
        "worker_exit_status": "success", "worker_exit_code": 0,
        "worker_reaped": True, "worker_cleanup_status": "reaped",
        "memory_cap_status": "enforced", "memory_cap_exceeded": False,
        "memory_cap_bytes": 6 * 1024**3, "peak_working_set_bytes": 1024,
        "memory_measurement_status": "complete", "peak_working_set_is_lifetime_complete": True,
        "termination_requested": False, "cleanup_errors": [],
        "worker_timed_out": False, **_healthy_system_memory_evidence(),
    }
    if case == "worker_memory_hard_stop":
        telemetry.update(worker_exit_status="memory_cap_exceeded",
                         memory_cap_status="exceeded", memory_cap_exceeded=True)
    elif case in {"system_memory_hard_stop", "simultaneous_pressure"}:
        sample = _healthy_system_memory_evidence(commit=0.90)["system_memory_samples"][0]
        telemetry.update(system_memory_status="pressure", system_memory_samples=[sample],
                         system_memory_termination_reason="system_commit_pressure")
        telemetry["worker_exit_status"] = (
            "memory_cap_exceeded" if case == "simultaneous_pressure" else "system_commit_pressure"
        )
        if case == "simultaneous_pressure":
            telemetry.update(memory_cap_status="exceeded", memory_cap_exceeded=True)
    elif case == "physical_memory_hard_stop":
        sample = _healthy_system_memory_evidence(available=0.19)["system_memory_samples"][0]
        telemetry.update(worker_exit_status="system_available_memory_pressure",
                         system_memory_status="pressure", system_memory_samples=[sample],
                         system_memory_termination_reason="system_available_memory_pressure")
    elif case in {"stale_system_sample", "future_system_sample"}:
        sample = _healthy_system_memory_evidence()["system_memory_samples"][0]
        sample["freshness_status"] = "stale" if case == "stale_system_sample" else "future"
        telemetry.update(system_memory_status="incomplete", system_memory_samples=[sample],
                         system_memory_error="stale or future observation")
    elif case == "missing_system_sample":
        telemetry.update(system_memory_samples=[])
    elif case == "missing_periodic_sample":
        telemetry["system_memory_samples"] = [
            sample for sample in telemetry["system_memory_samples"] if sample["stage"] == "preflight"
        ]
    elif case in {"invalid_periodic_sample", "stale_periodic_sample", "incomplete_periodic_sample"}:
        periodic = next(sample for sample in telemetry["system_memory_samples"]
                        if sample["stage"] == "periodic")
        if case == "invalid_periodic_sample":
            periodic["evaluation"]["measurement_status"] = "invalid"
        elif case == "stale_periodic_sample":
            periodic["freshness_status"] = "stale"
        else:
            periodic["measurement_status"] = "incomplete"
        telemetry.update(system_memory_status="incomplete", system_memory_error=case)
    elif case == "missing_system_status":
        telemetry["system_memory_status"] = None
    elif case == "invalid_system_sample":
        sample = _healthy_system_memory_evidence()["system_memory_samples"][0]
        sample["evaluation"]["measurement_status"] = "invalid"
        telemetry.update(system_memory_status="incomplete", system_memory_samples=[sample])
    elif case == "worker_nonzero_exit":
        telemetry.update(worker_exit_status="nonzero_exit", worker_exit_code=17)
    elif case == "worker_timeout":
        telemetry.update(worker_exit_status="timeout", worker_exit_code=1, worker_timed_out=True,
                         worker_reaped=True, worker_cleanup_status="reaped")
    elif case == "termination_failure":
        telemetry.update(worker_exit_status="telemetry_failure", worker_exit_code=None,
                         worker_reaped=False, worker_cleanup_status="running_unresolved",
                         termination_requested=False, cleanup_errors=["terminate failed"])
    elif case == "unresolved_cleanup":
        telemetry.update(worker_exit_status="timeout_cleanup_unresolved", worker_exit_code=None,
                         worker_reaped=False, worker_cleanup_status="running_unresolved",
                         worker_timed_out=True, cleanup_errors=["child remains running"])
    elif case == "preflight_refusal":
        telemetry.update(worker_exit_status="preflight_system_commit_pressure",
                         worker_exit_code=None, worker_reaped=None, worker_cleanup_status="not_started",
                         system_memory_status="pressure",
                         system_memory_preflight_status="pressure",
                         system_memory_preflight_reason="preflight_system_commit_pressure",
                         system_memory_termination_reason="preflight_system_commit_pressure")
    return telemetry


@pytest.mark.parametrize("case", [
    "worker_memory_hard_stop", "system_memory_hard_stop", "physical_memory_hard_stop",
    "simultaneous_pressure", "stale_system_sample", "future_system_sample",
    "missing_system_sample", "missing_periodic_sample", "invalid_periodic_sample",
    "stale_periodic_sample", "incomplete_periodic_sample", "missing_system_status",
    "invalid_system_sample", "preflight_refusal",
    "worker_nonzero_exit", "worker_timeout", "termination_failure", "unresolved_cleanup",
])
def test_parent_blocks_publication_for_failed_or_incomplete_supervision(
    pilot_config, monkeypatch, tmp_path, case,
):
    config = _synthetic_frozen_config(pilot_config, sample_size=20000)
    run = config.runs[0]
    telemetry = _publication_telemetry_failure(case)
    output_root, supervisor = _install_parent_orchestration_fakes(
        monkeypatch, tmp_path, config, run, telemetry_overrides=telemetry,
    )
    result = execute_selected_run(
        config, run.run_id, authorized=True, memory_status_reader=lambda: {
            "total_physical_bytes": 16 * 1024**3, "available_physical_bytes": 8 * 1024**3,
        }, supervisor=supervisor, sample_anchor_receipt_sha256=SYNTHETIC_RECEIPT_HASH,
    )
    assert result["published"] is False, case
    assert not (output_root / run.run_id).exists(), case
    staging = Path(result["staging_dir"])
    assert staging.is_dir(), case
    assert (staging / "worker_result.json").is_file(), "artifact existence must not override failed supervision"
    if case == "simultaneous_pressure":
        assert result["run_process_status"] == "memory_cap_exceeded"
        assert result["system_memory_termination_reason"] == "system_commit_pressure"
        assert result["memory_cap_exceeded"] is True


def test_parent_allows_commit_warning_when_other_supervision_evidence_is_valid(
    pilot_config, monkeypatch, tmp_path,
):
    config = _synthetic_frozen_config(pilot_config, sample_size=20000)
    run = config.runs[0]
    telemetry = {
        "worker_exit_status": "success", "worker_exit_code": 0,
        "worker_reaped": True, "worker_cleanup_status": "reaped",
        "memory_cap_status": "enforced", "memory_cap_exceeded": False,
        "memory_cap_bytes": 6 * 1024**3, "peak_working_set_bytes": 1024,
        "memory_measurement_status": "complete", "peak_working_set_is_lifetime_complete": True,
        "termination_requested": False, "cleanup_errors": [],
        "worker_timed_out": False, **_healthy_system_memory_evidence(commit=0.87),
    }
    output_root, supervisor = _install_parent_orchestration_fakes(
        monkeypatch, tmp_path, config, run, telemetry_overrides=telemetry,
    )
    result = execute_selected_run(
        config, run.run_id, authorized=True, memory_status_reader=lambda: {
            "total_physical_bytes": 16 * 1024**3, "available_physical_bytes": 8 * 1024**3,
        }, supervisor=supervisor, sample_anchor_receipt_sha256=SYNTHETIC_RECEIPT_HASH,
    )
    assert result["published"] is False
    assert result["run_staged"] is True
    assert result["system_memory_warning"] is True
    assert (Path(result["run_dir"]) / "run_manifest.json").is_file()
    assert not (output_root / run.run_id).exists()


@pytest.mark.parametrize(("field", "bad_value", "message"), [
    ("run_id", "synthetic_wrong_run", "run_id"),
    ("sample_size", 2, "sample_size"),
    ("input_sha256", "b" * 64, "input_sha256"),
])
def test_parent_rejects_worker_result_mismatch_and_keeps_staging(
    pilot_config, monkeypatch, tmp_path, field, bad_value, message,
):
    config = _synthetic_frozen_config(pilot_config, sample_size=20000)
    run = config.runs[0]
    output_root, supervisor = _install_parent_orchestration_fakes(
        monkeypatch, tmp_path, config, run, overrides={field: bad_value},
    )
    result = execute_selected_run(
        config, run.run_id, authorized=True, memory_status_reader=lambda: {
            "total_physical_bytes": 16 * 1024**3, "available_physical_bytes": 8 * 1024**3,
        }, supervisor=supervisor, sample_anchor_receipt_sha256=SYNTHETIC_RECEIPT_HASH,
    )
    assert result["published"] is False
    assert result["run_process_status"] == "output_failure"
    assert message in result["error"]
    assert Path(result["staging_dir"]).is_dir()
    assert not (output_root / run.run_id).exists()


def test_parent_rejects_missing_required_artifact(pilot_config, monkeypatch, tmp_path):
    config = _synthetic_frozen_config(pilot_config, sample_size=20000)
    run = config.runs[0]
    output_root, supervisor = _install_parent_orchestration_fakes(
        monkeypatch, tmp_path, config, run, omit_artifact="prototypes.json",
    )
    result = execute_selected_run(
        config, run.run_id, authorized=True, memory_status_reader=lambda: {
            "total_physical_bytes": 16 * 1024**3, "available_physical_bytes": 8 * 1024**3,
        }, supervisor=supervisor, sample_anchor_receipt_sha256=SYNTHETIC_RECEIPT_HASH,
    )
    assert result["published"] is False
    assert "prototypes.json" in result["error"]
    assert not (output_root / run.run_id).exists()


@pytest.mark.parametrize("artifact_mutation, error_part", [
    ("prototype_invalid_json", "prototypes.json is invalid JSON"),
    ("prototype_dimensions", "prototype dimensions"),
    ("assignment_missing_column", "exactly sample_row_position, cluster_label"),
    ("assignment_extra_column", "exactly sample_row_position, cluster_label"),
    ("assignment_row_count", "exactly 20000 rows"),
    ("assignment_invalid_label", "invalid cluster labels"),
    ("assignment_duplicate_positions", "positions contain duplicates"),
    ("assignment_inconsistent_positions", "do not match the shared ordered Discovery vector"),
    ("assignment_wrong_dtype", "must use int64"),
    ("model_checksum_mismatch", "model.joblib SHA-256"),
])
def test_parent_rejects_invalid_synthetic_artifacts(
    pilot_config, monkeypatch, tmp_path, artifact_mutation, error_part,
):
    config = _synthetic_frozen_config(pilot_config, sample_size=20000)
    run = config.runs[0]
    output_root, supervisor = _install_parent_orchestration_fakes(
        monkeypatch, tmp_path, config, run, artifact_mutation=artifact_mutation,
    )
    result = execute_selected_run(
        config, run.run_id, authorized=True, memory_status_reader=lambda: {
            "total_physical_bytes": 16 * 1024**3, "available_physical_bytes": 8 * 1024**3,
        }, supervisor=supervisor, sample_anchor_receipt_sha256=SYNTHETIC_RECEIPT_HASH,
    )
    assert result["published"] is False
    assert error_part in result["error"]
    assert Path(result["staging_dir"]).is_dir()
    assert not (output_root / run.run_id).exists()


@pytest.mark.parametrize(("artifact_mutation", "error_part"), [
    ("worker_mapping_checksum_mismatch", "worker result mapping_sha256"),
    ("worker_anchor_receipt_mismatch", "worker result sample_anchor_receipt_sha256"),
    ("worker_operator_approval_mismatch", "worker result operator approval or sampling source"),
    ("worker_source_identity_mismatch", "source identity"),
    ("worker_source_identity_missing", "source identity"),
    ("categorical_prototype_dimensions", "categorical prototype dimensions"),
    ("categorical_prototype_unknown_value", "not in the Discovery vocabulary"),
])
def test_parent_rejects_final_sampling_provenance_and_categorical_prototype_gaps(
    pilot_config, monkeypatch, tmp_path, artifact_mutation, error_part,
):
    config = _synthetic_frozen_config(pilot_config, sample_size=20000)
    run = config.runs[0]
    output_root, supervisor = _install_parent_orchestration_fakes(
        monkeypatch, tmp_path, config, run, artifact_mutation=artifact_mutation,
    )
    result = execute_selected_run(
        config, run.run_id, authorized=True, memory_status_reader=lambda: {
            "total_physical_bytes": 16 * 1024**3, "available_physical_bytes": 8 * 1024**3,
        }, supervisor=supervisor, sample_anchor_receipt_sha256=SYNTHETIC_RECEIPT_HASH,
    )
    assert result["published"] is False
    assert error_part in result["error"]
    assert Path(result["staging_dir"]).is_dir()
    assert not (output_root / run.run_id).exists()


@pytest.mark.parametrize("checksum_case, error_part", [
    ("missing", "lacks checksum entry"), ("mismatch", "mapping checksum"),
])
def test_parent_refuses_unverified_mapping_before_launch(
    pilot_config, monkeypatch, tmp_path, checksum_case, error_part,
):
    config = _synthetic_frozen_config(pilot_config, sample_size=20000)
    run = config.runs[0]
    _output_root, supervisor = _install_parent_orchestration_fakes(
        monkeypatch, tmp_path, config, run, mapping_checksum_case=checksum_case,
    )
    def forbidden_supervisor(*_args, **_kwargs):
        pytest.fail("worker must not launch with unverified mapping provenance")
    with pytest.raises(PilotExecutionError, match=error_part):
        execute_selected_run(
            config, run.run_id, authorized=True, memory_status_reader=lambda: {
                "total_physical_bytes": 16 * 1024**3, "available_physical_bytes": 8 * 1024**3,
            }, supervisor=forbidden_supervisor, sample_anchor_receipt_sha256=SYNTHETIC_RECEIPT_HASH,
        )


@pytest.mark.parametrize("mutation", [
    "estimator_parameter", "cost_decomposition", "epoch_trace_above",
    "epoch_trace_below", "estimator_gamma_mismatch",
])
def test_worker_result_validator_rejects_configuration_or_cost_inconsistency(pilot_config, mutation):
    config = _synthetic_frozen_config(pilot_config, sample_size=20000)
    run = config.runs[0]
    result = _synthetic_worker_result(config, run)
    if mutation == "estimator_parameter":
        result["estimator"]["max_iter"] = run.max_iter - 1
    elif mutation == "cost_decomposition":
        result["cost_decomposition"]["categorical_gamma_weighted_cost"] += 1.0
        result["cost_decomposition"]["reconstructed_total_cost"] += 1.0
        result["cost_decomposition"]["estimator_cost"] += 1.0
        result["cost_"] += 1.0
        result["epoch_costs_"][-1] += 1.0
        result["convergence"]["epoch_costs"][-1] += 1.0
    elif mutation == "epoch_trace_above":
        result["epoch_costs_"][-1] += 1e-3
        result["convergence"]["epoch_costs"][-1] += 1e-3
    elif mutation == "epoch_trace_below":
        result["epoch_costs_"][-1] -= 1e-3
        result["convergence"]["epoch_costs"][-1] -= 1e-3
    elif mutation == "estimator_gamma_mismatch":
        result["estimator_gamma"] += 1e-3
    with pytest.raises(PilotExecutionError):
        validate_worker_result_contract(
            result, config, run, expected_input_sha256="a" * 64, expected_mapping_sha256="b" * 64,
            expected_sample_positions_sha256="c" * 64,
            expected_sample_anchor_receipt_sha256=SYNTHETIC_RECEIPT_HASH,
            expected_source_identity=_synthetic_source_identity(),
        )


@pytest.mark.parametrize("offset", [-0.5e-6, 0.5e-6])
def test_worker_result_validator_accepts_final_epoch_cost_at_tolerance_boundary(pilot_config, offset):
    config = _synthetic_frozen_config(pilot_config, sample_size=20000)
    run = config.runs[0]
    result = _synthetic_worker_result(config, run)
    result["epoch_costs_"][-1] += offset
    result["convergence"]["epoch_costs"][-1] += offset
    validate_worker_result_contract(
        result, config, run, expected_input_sha256="a" * 64,
        expected_mapping_sha256="b" * 64,
        expected_sample_positions_sha256="c" * 64,
        expected_sample_anchor_receipt_sha256=SYNTHETIC_RECEIPT_HASH,
        expected_source_identity=_synthetic_source_identity(),
    )


def _synthetic_mapping_and_manifest(tmp_path, *, mapping_checksum="valid"):
    mapping_path = tmp_path / "mapping.json"
    mapping_doc = {
        "mapping_id": "stage4b_phase1_discovery_observed_category_vocabulary_v2",
        "output_version": "v2", "fit_split": "DISCOVERY",
        "categories": {
            "ownership_form": ["Synthetic owner"], "nic_section": ["Synthetic section"],
            "b2i227": ["1"], "b2i222": ["1"], "b2i223": ["1"],
        },
    }
    mapping_path.write_text(json.dumps(mapping_doc), encoding="utf-8")
    mapping_hash = hashlib.sha256(mapping_path.read_bytes()).hexdigest()
    if mapping_checksum == "missing":
        checksum_entries = {}
    elif mapping_checksum == "malformed":
        checksum_entries = {"reports/discovery_category_mapping_v2.json": "not-a-sha"}
    elif mapping_checksum == "mismatch":
        checksum_entries = {"reports/discovery_category_mapping_v2.json": "0" * 64}
    else:
        checksum_entries = {"reports/discovery_category_mapping_v2.json": mapping_hash}
    data_path = tmp_path / "synthetic_discovery.parquet"
    data_path.write_bytes(b"fabricated parquet placeholder")
    manifest_path = tmp_path / "manifest.json"
    manifest = {
        "manifest_id": "stage4b_p2_dv_representation_v2", "status": "validated",
        "output_version": "v2", "validation": {"gamma_or_model_fit": False},
        "mixed_feature_order": list(FEATURE_ORDER), "categorical_indices": list(CATEGORICAL_INDICES),
        "authorized_splits": {"DISCOVERY": {"expected_rows": 463255, "actual_rows": 463255}},
        "categorical_vocabulary_source": "Observed valid Discovery categories under the approved Phase 1 mapping",
        "transformations": {
            "transformation_metadata_id": p2_bench_module.TRANSFORMATION_METADATA_ID,
            "scaler_metadata_id": p2_bench_module.SCALER_METADATA_ID,
            "numerical_features": list(NUMERICAL_FEATURES),
            "transforms": p2_bench_module.validate_transformation_metadata.__globals__["APPROVED_TRANSFORMS"],
            "scaler_definition": p2_bench_module.validate_transformation_metadata.__globals__["APPROVED_SCALER_DEFINITION"],
            "gva_transform": "signed_log1p",
        },
        "sha256_approved_discovery_validation_outputs_only": {
            "data/discovery_mixed_v2.parquet": hashlib.sha256(data_path.read_bytes()).hexdigest(),
            **checksum_entries,
        },
    }
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    return manifest_path, mapping_path, data_path


@pytest.mark.parametrize("checksum_case, error_match", [
    ("mismatch", "mapping checksum"), ("missing", "lacks checksum entry"),
    ("malformed", "checksum.*malformed"),
])
def test_discovery_mapping_provenance_checksum_fails_closed(
    pilot_config, monkeypatch, tmp_path, checksum_case, error_match,
):
    manifest_path, mapping_path, data_path = _synthetic_mapping_and_manifest(
        tmp_path, mapping_checksum=checksum_case,
    )
    monkeypatch.setattr(p2_bench_module, "_repo_path", lambda relative: {
        pilot_config.input_manifest_path: manifest_path,
        pilot_config.input_path: data_path,
        pilot_config.mapping_path: mapping_path,
    }[relative])
    with pytest.raises(PilotExecutionError, match=error_match):
        p2_bench_module._load_discovery_inputs(pilot_config)


def test_discovery_mapping_provenance_accepts_manifest_verified_frozen_mapping(
    pilot_config, monkeypatch, tmp_path,
):
    manifest_path, mapping_path, data_path = _synthetic_mapping_and_manifest(tmp_path)
    class SyntheticDiscoveryFrame:
        def __len__(self):
            return 463255
    frame = SyntheticDiscoveryFrame()
    monkeypatch.setattr(p2_bench_module, "_repo_path", lambda relative: {
        pilot_config.input_manifest_path: manifest_path,
        pilot_config.input_path: data_path,
        pilot_config.mapping_path: mapping_path,
    }[relative])
    monkeypatch.setattr(pd, "read_parquet", lambda _path: frame)
    monkeypatch.setattr(p2_bench_module, "validate_mixed_input", lambda *_args, **_kwargs: None)
    loaded, mapping, manifest, input_hash = p2_bench_module._load_discovery_inputs(pilot_config)
    assert loaded is frame
    assert mapping["ownership_form"] == ["Synthetic owner"]
    assert manifest["categorical_vocabulary_source"].startswith("Observed valid Discovery")
    assert input_hash == hashlib.sha256(data_path.read_bytes()).hexdigest()


def test_execute_worker_runs_only_a_fake_estimator_on_synthetic_discovery(
    pilot_config, monkeypatch, tmp_path,
):
    config = _synthetic_frozen_config(pilot_config, sample_size=2)
    run = config.runs[0]
    numeric = pd.DataFrame({
        feature: np.array([0.0, 2.0], dtype=np.float64) for feature in NUMERICAL_FEATURES
    })
    for feature in ("ownership_form", "nic_section", "b2i227", "b2i222", "b2i223"):
        numeric[feature] = ["Synthetic A", "Synthetic B"]
    frame = numeric.loc[:, list(FEATURE_ORDER)]
    mapping = {
        "ownership_form": ["Synthetic A", "Synthetic B"],
        "nic_section": ["Synthetic A", "Synthetic B"],
        "b2i227": ["Synthetic A", "Synthetic B"],
        "b2i222": ["Synthetic A", "Synthetic B"],
        "b2i223": ["Synthetic A", "Synthetic B"],
    }
    stage_parent = tmp_path / "runs"
    stage_parent.mkdir()
    stage = stage_parent / ".synthetic-stage"
    stage.mkdir()
    monkeypatch.setattr(p2_bench_module, "load_pilot_config", lambda _path: config)
    # The worker unit test deliberately uses a tiny fabricated frame, not the
    # approved 20,000-row pilot sample. Do not alter or bypass project config.
    monkeypatch.setattr(p2_bench_module, "validate_sampling_frozen", lambda _config: None)
    monkeypatch.setattr(p2_bench_module, "validate_runtime_environment", lambda _config: {"python": "synthetic", "packages": {}})
    source_identity = _synthetic_source_identity()
    source_identity_path = stage_parent / "synthetic_source_identity.json"
    source_identity_path.write_text(json.dumps(source_identity), encoding="utf-8")
    monkeypatch.setattr(p2_bench_module, "verify_execution_source_identity", lambda *_args, **_kwargs: source_identity)
    monkeypatch.setattr(p2_bench_module, "_repo_path", lambda _relative: stage_parent)
    monkeypatch.setattr(p2_bench_module, "_load_discovery_inputs", lambda _config: (
        frame, mapping, {
            "manifest_id": config.input_manifest_id,
            "sha256_approved_discovery_validation_outputs_only": {
                "reports/discovery_category_mapping_v2.json": "b" * 64,
            },
        }, "a" * 64,
    ))
    fake_positions = np.array([0, 1], dtype=np.int64)
    monkeypatch.setattr(p2_bench_module, "sample_discovery_positions", lambda *_args, **_kwargs: fake_positions)
    fake_positions_digest = sample_positions_sha256(fake_positions)
    synthetic_receipt = p2_bench_module.build_sample_anchor_receipt(
        config, fake_positions, created_utc="2026-11-22T00:00:00Z",
        approval_reference=p2_bench_module.PILOT_SAMPLE_ANCHOR_APPROVAL_REFERENCE,
    )
    monkeypatch.setattr(p2_bench_module, "load_sample_anchor_receipt", lambda *_args, **_kwargs: (
        synthetic_receipt, SYNTHETIC_RECEIPT_HASH, stage_parent / "anchor.json",
    ))
    monkeypatch.setattr(
        p2_bench_module, "load_or_create_pilot_sample_positions",
        lambda *_args, **_kwargs: pytest.fail("in-memory worker path must not access a sample-position artifact"),
    )
    approval_phrase = f"APPROVE {config.experiment_id} {SYNTHETIC_RECEIPT_HASH} {fake_positions_digest}"
    approval = p2_bench_module.request_local_operator_approval(
        config, receipt_sha256=SYNTHETIC_RECEIPT_HASH,
        positions_sha256=fake_positions_digest,
        input_fn=lambda _prompt: approval_phrase,
        output_fn=lambda _text: None,
        operator_identity="synthetic-operator",
        attested_at_utc="2026-11-22T00:00:00Z",
    )
    operator_approval_path = stage_parent / "operator_approval_synthetic.json"
    operator_approval_path.write_text(json.dumps(approval), encoding="utf-8")
    monkeypatch.setattr(joblib, "dump", lambda _model, path: Path(path).write_bytes(b"fake model"))

    class FakeKPrototypes:
        fit_calls = 0
        def __init__(self, **kwargs):
            self.gamma = kwargs["gamma"]
        def fit(self, X, *, categorical):
            type(self).fit_calls += 1
            assert list(X.columns) == list(FEATURE_ORDER)
            assert "establishment_key" not in X.columns
            assert categorical == [6, 7, 8, 9, 10]
            self.labels_ = np.array([0, 1], dtype=np.int64)
            self.cluster_centroids_ = np.array([
                [0.0] * 6 + ["Synthetic A"] * 5,
                [2.0] * 6 + ["Synthetic B"] * 5,
                [0.0] * 6 + ["Synthetic A"] * 5,
                [2.0] * 6 + ["Synthetic B"] * 5,
            ], dtype=object)
            self._enc_cluster_centroids = (
                np.asarray([[0.0] * 6, [2.0] * 6, [0.0] * 6, [2.0] * 6], dtype=np.float64),
                np.zeros((4, 5), dtype=np.int64),
            )
            self.cost_ = 0.0
            self.n_iter_ = 1
            self.epoch_costs_ = [1.0, 0.0]
            return self

    import builtins
    original_import = builtins.__import__
    def fake_import(name, *args, **kwargs):
        if name == "kmodes.kprototypes":
            return SimpleNamespace(KPrototypes=FakeKPrototypes)
        return original_import(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", fake_import)
    class SyntheticTTY(io.StringIO):
        def isatty(self):
            return True
    worker_phrase = p2_bench_module._worker_operator_confirmation_phrase(
        config, run, SYNTHETIC_RECEIPT_HASH, fake_positions_digest,
    )
    worker_input = SyntheticTTY(worker_phrase + "\n")
    worker_output = io.StringIO()
    worker_confirmation = p2_bench_module.request_worker_operator_confirmation(
        config, run, receipt_sha256=SYNTHETIC_RECEIPT_HASH,
        positions_sha256=fake_positions_digest, input_stream=worker_input,
        output_stream=worker_output, operator_identity="synthetic-operator",
        confirmed_at_utc="2026-11-22T00:00:00Z",
    )
    (stage / p2_bench_module.WORKER_OPERATOR_CONFIRMATION_FILENAME).write_text(
        json.dumps(worker_confirmation), encoding="utf-8",
    )
    result = p2_bench_module.execute_worker(
        "synthetic-config", run.run_id, stage,
        sample_anchor_receipt_sha256=SYNTHETIC_RECEIPT_HASH,
        source_identity_path=source_identity_path,
        sample_source="in_memory",
        expected_sample_positions_sha256=fake_positions_digest,
        operator_approval_path=operator_approval_path,
    )
    assert result["fit_status"] == "fit_completed"
    assert result["sample_size"] == 2
    assert result["sample_anchor_receipt_sha256"] == SYNTHETIC_RECEIPT_HASH
    assert result["sample_positions_source"] == "in_memory"
    assert result["operator_approval_id"] == approval["approval_id"]
    assert result["worker_operator_confirmation_id"]
    stored_confirmation = json.loads(
        (stage / p2_bench_module.WORKER_OPERATOR_CONFIRMATION_FILENAME).read_text(encoding="utf-8")
    )
    assert stored_confirmation["authentication_status"] == "unauthenticated_local_attestation"
    assert "confirmation_phrase" not in stored_confirmation
    assert (stage / p2_bench_module.WORKER_OPERATOR_CONFIRMATION_CONSUMED_FILENAME).is_file()
    assert worker_phrase in worker_output.getvalue()
    assert f"Run ID: {run.run_id}" in worker_output.getvalue()
    assert result["source_identity"] == source_identity
    assert FakeKPrototypes.fit_calls == 1
    assert (stage / "worker_result.json").is_file()
    assert (stage / "prototypes.json").is_file()


class _SyntheticTTY(io.StringIO):
    def isatty(self):
        return True


@pytest.mark.parametrize("response, tty, expected_error", [
    ("", True, "input ended"),
    ("NO\n", True, "did not match"),
    ("", False, "requires an interactive terminal"),
])
def test_worker_confirmation_rejects_missing_cancelled_or_noninteractive_input(
    pilot_config, response, tty, expected_error,
):
    config = _synthetic_frozen_config(pilot_config, sample_size=2)
    run = config.runs[0]

    class Input(io.StringIO):
        def isatty(self):
            return tty

    with pytest.raises(PilotExecutionError, match=expected_error):
        p2_bench_module.request_worker_operator_confirmation(
            config, run, receipt_sha256=SYNTHETIC_RECEIPT_HASH,
            positions_sha256="c" * 64, input_stream=Input(response), output_stream=io.StringIO(),
        )


def test_worker_confirmation_is_bound_to_exact_run_and_cannot_be_reused(pilot_config):
    config = _synthetic_frozen_config(pilot_config, sample_size=2)
    run = config.runs[0]
    phrase = p2_bench_module._worker_operator_confirmation_phrase(
        config, run, SYNTHETIC_RECEIPT_HASH, "c" * 64,
    )
    confirmation = p2_bench_module.request_worker_operator_confirmation(
        config, run, receipt_sha256=SYNTHETIC_RECEIPT_HASH,
        positions_sha256="c" * 64, input_stream=_SyntheticTTY(phrase + "\n"),
        output_stream=io.StringIO(), operator_identity="synthetic operator",
        confirmed_at_utc="2026-11-22T00:00:00Z",
    )
    assert confirmation["authentication_status"] == "unauthenticated_local_attestation"
    with pytest.raises(PilotExecutionError, match="run_id"):
        p2_bench_module.validate_worker_operator_confirmation(
            confirmation, config, config.runs[1], receipt_sha256=SYNTHETIC_RECEIPT_HASH,
            positions_sha256="c" * 64,
        )


def test_worker_confirmation_handoff_is_validated_in_a_separate_child_with_stdin_closed(
    pilot_config, tmp_path,
):
    config = pilot_config
    run = config.runs[0]
    receipt_digest = SYNTHETIC_RECEIPT_HASH
    positions_digest = "c" * 64
    phrase = p2_bench_module._worker_operator_confirmation_phrase(
        config, run, receipt_digest, positions_digest,
    )
    confirmation = p2_bench_module.request_worker_operator_confirmation(
        config, run, receipt_sha256=receipt_digest,
        positions_sha256=positions_digest, input_stream=_SyntheticTTY(phrase + "\r\n"),
        output_stream=io.StringIO(), operator_identity="synthetic owner",
        confirmed_at_utc="2026-11-24T00:00:00Z",
    )
    confirmation_path = tmp_path / "confirmation.json"
    confirmation_path.write_text(json.dumps(confirmation), encoding="utf-8")
    script = (
        "import json,sys; "
        f"sys.path.insert(0, {str(ROOT / 'src')!r}); "
        "from schememmatch.p2_bench import load_pilot_config,validate_worker_operator_confirmation; "
        "config=load_pilot_config(sys.argv[1]); "
        "run=next(r for r in config.runs if r.run_id==sys.argv[2]); "
        "record=json.load(open(sys.argv[3],encoding='utf-8')); "
        "verified=validate_worker_operator_confirmation(record,config,run,"
        "receipt_sha256=sys.argv[4],positions_sha256=sys.argv[5]); "
        "print(verified['confirmation_id'])"
    )
    completed = subprocess.run(
        [sys.executable, "-c", script, str(p2_bench_module.DEFAULT_CONFIG_PATH), run.run_id,
         str(confirmation_path), receipt_digest, positions_digest],
        stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False,
        cwd=ROOT,
    )
    assert completed.returncode == 0, completed.stderr
    assert completed.stdout.strip() == confirmation["confirmation_id"]
    assert "confirmation_phrase" not in confirmation
    assert confirmation["schema_version"] == 2


def test_sprint10_run_confirmation_digest_typo_is_rejected_and_correct_phrase_passes(pilot_config):
    """The Sprint 10 confirmation differed by one character in the run digest."""
    config = pilot_config
    run = next(
        item for item in config.runs
        if item.run_id == "stage4b_p2_pilot_kproto_k4_gm0p5_seed20261109_v1"
    )
    receipt_digest = "9f40e4444452a76ca98e30169fb85e17358e289b49b622bea5cade92a1220299"
    positions_digest = "db4e98ffd9e2465ff9df7431dfe8844ae153c5eb351c46a50cd0237d676bf900"
    expected = p2_bench_module._worker_operator_confirmation_phrase(
        config, run, receipt_digest, positions_digest,
    )
    expected_digest = hashlib.sha256(
        p2_bench_module._canonical_json_bytes(p2_bench_module.asdict(run))
    ).hexdigest()
    assert expected_digest == "5318592b49faa64998b7440d0f4a390df68181d9b5be632c7ee41eec8ff331c3"
    assert expected == (
        "CONFIRM RUN stage4b_p2_pilot_kproto_k4_gm0p5_seed20261109_v1 "
        "5318592b49faa64998b7440d0f4a390df68181d9b5be632c7ee41eec8ff331c3 "
        f"{receipt_digest} {positions_digest}"
    )
    sprint10_supplied = expected.replace(
        "b5be632c7ee41", "b5be632c77ee41", 1,
    )
    assert len(sprint10_supplied) == len(expected) + 1
    assert sprint10_supplied != expected

    with pytest.raises(PilotExecutionError, match="did not match this run"):
        p2_bench_module.request_worker_operator_confirmation(
            config, run, receipt_sha256=receipt_digest,
            positions_sha256=positions_digest,
            input_stream=_SyntheticTTY(sprint10_supplied + "\r\n"),
            output_stream=io.StringIO(),
        )

    accepted = p2_bench_module.request_worker_operator_confirmation(
        config, run, receipt_sha256=receipt_digest,
        positions_sha256=positions_digest,
        input_stream=_SyntheticTTY(expected + "\r\n"),
        output_stream=io.StringIO(), operator_identity="synthetic operator",
        confirmed_at_utc="2026-11-24T00:00:00Z",
    )
    assert accepted["run_id"] == run.run_id
    assert accepted["run_configuration_sha256"] == expected_digest
    assert accepted["receipt_sha256"] == receipt_digest
    assert accepted["ordered_sample_positions_sha256"] == positions_digest


def test_worker_confirmation_rejects_each_run_and_sampling_identity_mismatch(pilot_config):
    config = _synthetic_frozen_config(pilot_config, sample_size=2)
    run = config.runs[0]
    receipt_digest = SYNTHETIC_RECEIPT_HASH
    positions_digest = "c" * 64
    phrase = p2_bench_module._worker_operator_confirmation_phrase(
        config, run, receipt_digest, positions_digest,
    )
    confirmation = p2_bench_module.request_worker_operator_confirmation(
        config, run, receipt_sha256=receipt_digest,
        positions_sha256=positions_digest,
        input_stream=_SyntheticTTY(phrase + "\n"), output_stream=io.StringIO(),
        operator_identity="synthetic operator", confirmed_at_utc="2026-11-24T00:00:00Z",
    )

    # Preserve run_id so the assertion specifically reaches the run-config digest check.
    wrong_run = replace(run, estimator_seed=run.estimator_seed + 1)
    wrong_config = replace(config, sample_size=config.sample_size + 1)
    invalid_bindings = [
        (confirmation, config, wrong_run, receipt_digest, positions_digest),
        (confirmation, wrong_config, run, receipt_digest, positions_digest),
        (confirmation, config, run, "d" * 64, positions_digest),
        (confirmation, config, run, receipt_digest, "e" * 64),
    ]
    for record, bound_config, bound_run, bound_receipt, bound_positions in invalid_bindings:
        with pytest.raises(PilotExecutionError, match="does not match this run"):
            p2_bench_module.validate_worker_operator_confirmation(
                record, bound_config, bound_run, receipt_sha256=bound_receipt,
                positions_sha256=bound_positions,
            )


def test_worker_confirmation_rejects_whitespace_beyond_line_ending(pilot_config):
    config = _synthetic_frozen_config(pilot_config, sample_size=2)
    run = config.runs[0]
    phrase = p2_bench_module._worker_operator_confirmation_phrase(
        config, run, SYNTHETIC_RECEIPT_HASH, "c" * 64,
    )
    with pytest.raises(PilotExecutionError, match="did not match this run"):
        p2_bench_module.request_worker_operator_confirmation(
            config, run, receipt_sha256=SYNTHETIC_RECEIPT_HASH,
            positions_sha256="c" * 64,
            input_stream=_SyntheticTTY(phrase + " \r\n"), output_stream=io.StringIO(),
        )


@pytest.mark.parametrize("ending", ["\n", "\r\n"])
def test_worker_confirmation_accepts_one_exact_line_ending_and_displays_copyable_identity(
    pilot_config, ending,
):
    config = _synthetic_frozen_config(pilot_config, sample_size=2)
    run = config.runs[0]
    receipt = SYNTHETIC_RECEIPT_HASH
    sample = "c" * 64
    phrase = p2_bench_module._worker_operator_confirmation_phrase(config, run, receipt, sample)

    class SplitTTY:
        def __init__(self, chunks):
            self.chunks = list(chunks)
        def isatty(self):
            return True
        def readline(self):
            return "".join(self.chunks)

    output = io.StringIO()
    record = p2_bench_module.request_worker_operator_confirmation(
        config, run, receipt_sha256=receipt, positions_sha256=sample,
        input_stream=SplitTTY([phrase[:28], phrase[28:73], phrase[73:] + ending]),
        output_stream=output, operator_identity="synthetic owner",
        confirmed_at_utc="2026-11-24T00:00:00Z",
    )
    shown = output.getvalue()
    assert f"Run ID: {run.run_id}" in shown
    assert f"Run configuration SHA-256: {record['run_configuration_sha256']}" in shown
    assert f"Frozen configuration SHA-256: {record['frozen_configuration_sha256']}" in shown
    assert f"Receipt SHA-256: {receipt}" in shown
    assert f"Ordered sample SHA-256: {sample}" in shown
    assert phrase in shown
    assert record["confirmation_phrase_sha256"] == hashlib.sha256(phrase.encode("utf-8")).hexdigest()


@pytest.mark.parametrize("response", [
    "CONFIRM RUN wrong\n",
    "CONFIRM RUN stage4b_p2_pilot_core6_v1 " + "0" * 64 + " " + SYNTHETIC_RECEIPT_HASH + " " + "c" * 64 + "\n",
    "CONFIRM RUN stage4b_p2_pilot_core6_v1 " + "0" * 64 + " " + "f" * 64 + " " + "c" * 64 + "\n",
])
def test_worker_confirmation_rejects_fragmented_or_malformed_line(pilot_config, response):
    config = _synthetic_frozen_config(pilot_config, sample_size=2)
    run = config.runs[0]
    with pytest.raises(PilotExecutionError):
        p2_bench_module.request_worker_operator_confirmation(
            config, run, receipt_sha256=SYNTHETIC_RECEIPT_HASH,
            positions_sha256="c" * 64, input_stream=_SyntheticTTY(response),
            output_stream=io.StringIO(),
        )


def test_worker_confirmation_rejects_multiline_input_and_keyboard_cancellation(pilot_config):
    config = _synthetic_frozen_config(pilot_config, sample_size=2)
    run = config.runs[0]
    phrase = p2_bench_module._worker_operator_confirmation_phrase(
        config, run, SYNTHETIC_RECEIPT_HASH, "c" * 64,
    )

    class MultilineTTY:
        def isatty(self):
            return True
        def readline(self):
            return phrase + "\nextra\n"

    with pytest.raises(PilotExecutionError, match="did not match"):
        p2_bench_module.request_worker_operator_confirmation(
            config, run, receipt_sha256=SYNTHETIC_RECEIPT_HASH,
            positions_sha256="c" * 64, input_stream=MultilineTTY(), output_stream=io.StringIO(),
        )

    class CancelledTTY:
        def isatty(self):
            return True
        def readline(self):
            raise KeyboardInterrupt

    with pytest.raises(PilotExecutionError, match="unavailable or cancelled"):
        p2_bench_module.request_worker_operator_confirmation(
            config, run, receipt_sha256=SYNTHETIC_RECEIPT_HASH,
            positions_sha256="c" * 64, input_stream=CancelledTTY(), output_stream=io.StringIO(),
        )


def _prepare_worker_preconfirmation_boundary(pilot_config, monkeypatch, tmp_path, *, approval_tamper=False):
    config = _synthetic_frozen_config(pilot_config, sample_size=2)
    run = config.runs[0]
    parent = tmp_path / "worker-boundary"
    parent.mkdir()
    stage = parent / ".worker-stage"
    stage.mkdir()
    source_identity = _synthetic_source_identity()
    source_path = parent / "source_identity.json"
    source_path.write_text(json.dumps(source_identity), encoding="utf-8")
    positions = np.array([0, 1], dtype=np.int64)
    positions_hash = sample_positions_sha256(positions)
    monkeypatch.setattr(p2_bench_module, "validate_sampling_frozen", lambda _config: None)
    receipt = p2_bench_module.build_sample_anchor_receipt(
        config, positions, created_utc="2026-11-22T00:00:00Z", approval_reference=p2_bench_module.PILOT_SAMPLE_ANCHOR_APPROVAL_REFERENCE,
    )
    monkeypatch.setattr(p2_bench_module, "load_pilot_config", lambda _path: config)
    monkeypatch.setattr(p2_bench_module, "validate_sampling_frozen", lambda _config: None)
    monkeypatch.setattr(p2_bench_module, "validate_runtime_environment", lambda _config: {"python": "synthetic", "packages": {}})
    monkeypatch.setattr(p2_bench_module, "verify_execution_source_identity", lambda *_args, **_kwargs: source_identity)
    monkeypatch.setattr(p2_bench_module, "_repo_path", lambda _relative: parent)
    monkeypatch.setattr(p2_bench_module, "load_sample_anchor_receipt", lambda *_args, **_kwargs: (
        receipt, SYNTHETIC_RECEIPT_HASH, parent / "synthetic_receipt.json",
    ))
    monkeypatch.setattr(p2_bench_module, "generate_anchored_sample_positions_in_memory", lambda *_args, **_kwargs: (
        positions, positions_hash,
    ))
    monkeypatch.setattr(
        p2_bench_module, "_load_discovery_inputs",
        lambda *_args, **_kwargs: pytest.fail("worker must refuse before Discovery input loading"),
    )
    approval = p2_bench_module.request_local_operator_approval(
        config, receipt_sha256=SYNTHETIC_RECEIPT_HASH, positions_sha256=positions_hash,
        sample_source="in_memory",
        input_fn=lambda _prompt: f"APPROVE {config.experiment_id} {SYNTHETIC_RECEIPT_HASH} {positions_hash}",
        output_fn=lambda _message: None, operator_identity="synthetic parent",
        attested_at_utc="2026-11-22T00:00:00Z",
    )
    if approval_tamper:
        approval["operator_identity"] = "fabricated direct caller"
        approval["approval_id"] = hashlib.sha256(
            p2_bench_module._canonical_json_bytes(
                {key: value for key, value in approval.items() if key != "approval_id"}
            )
        ).hexdigest()
    approval_path = parent / "fabricated_parent_approval.json"
    approval_path.write_text(json.dumps(approval), encoding="utf-8")
    return config, run, stage, source_path, positions_hash, approval_path


@pytest.mark.parametrize("approval_tamper", [False, True])
def test_worker_direct_invocation_cannot_bypass_interactive_confirmation_with_approval_file(
    pilot_config, monkeypatch, tmp_path, approval_tamper,
):
    _config, run, stage, source_path, positions_hash, approval_path = _prepare_worker_preconfirmation_boundary(
        pilot_config, monkeypatch, tmp_path, approval_tamper=approval_tamper,
    )
    monkeypatch.setattr(p2_bench_module.sys, "__stdin__", io.StringIO("\n"))
    monkeypatch.setattr(p2_bench_module.sys, "__stdout__", io.StringIO())
    with pytest.raises(PilotExecutionError, match="confirmation evidence is unavailable"):
        p2_bench_module.execute_worker(
            "synthetic-config", run.run_id, stage,
            sample_anchor_receipt_sha256=SYNTHETIC_RECEIPT_HASH,
            source_identity_path=source_path, sample_source="in_memory",
            expected_sample_positions_sha256=positions_hash,
            operator_approval_path=approval_path,
        )
    assert not (stage / p2_bench_module.WORKER_OPERATOR_CONFIRMATION_CONSUMED_FILENAME).exists()


@pytest.mark.parametrize("response", ["", "NO\n"])
def test_worker_direct_invocation_rejects_cancel_or_wrong_phrase_before_input_load(
    pilot_config, monkeypatch, tmp_path, response,
):
    _config, run, stage, source_path, positions_hash, approval_path = _prepare_worker_preconfirmation_boundary(
        pilot_config, monkeypatch, tmp_path,
    )
    monkeypatch.setattr(p2_bench_module.sys, "__stdin__", _SyntheticTTY(response))
    monkeypatch.setattr(p2_bench_module.sys, "__stdout__", io.StringIO())
    with pytest.raises(PilotExecutionError):
        p2_bench_module.execute_worker(
            "synthetic-config", run.run_id, stage,
            sample_anchor_receipt_sha256=SYNTHETIC_RECEIPT_HASH,
            source_identity_path=source_path, sample_source="in_memory",
            expected_sample_positions_sha256=positions_hash,
            operator_approval_path=approval_path,
        )


@pytest.mark.parametrize("tamper", ["run_id", "receipt_sha256", "sample_digest", "replay"])
def test_worker_confirmation_handoff_rejects_tampering_and_replay_before_data_load(
    pilot_config, monkeypatch, tmp_path, tamper,
):
    config, run, stage, source_path, positions_hash, approval_path = _prepare_worker_preconfirmation_boundary(
        pilot_config, monkeypatch, tmp_path,
    )
    phrase = p2_bench_module._worker_operator_confirmation_phrase(
        config, run, SYNTHETIC_RECEIPT_HASH, positions_hash,
    )
    confirmation = p2_bench_module.request_worker_operator_confirmation(
        config, run, receipt_sha256=SYNTHETIC_RECEIPT_HASH,
        positions_sha256=positions_hash, input_stream=_SyntheticTTY(phrase + "\n"),
        output_stream=io.StringIO(), operator_identity="synthetic owner",
        confirmed_at_utc="2026-11-22T00:00:00Z",
    )
    if tamper == "run_id":
        confirmation["run_id"] = config.runs[1].run_id
    elif tamper == "receipt_sha256":
        confirmation["receipt_sha256"] = "f" * 64
    elif tamper == "sample_digest":
        confirmation["ordered_sample_positions_sha256"] = "e" * 64
    (stage / p2_bench_module.WORKER_OPERATOR_CONFIRMATION_FILENAME).write_text(
        json.dumps(confirmation), encoding="utf-8",
    )
    if tamper == "replay":
        (stage / p2_bench_module.WORKER_OPERATOR_CONFIRMATION_CONSUMED_FILENAME).write_text(
            json.dumps({
                "schema_id": "stage4b_p2_worker_operator_confirmation_consumption_v1",
                "confirmation_id": confirmation["confirmation_id"], "run_id": run.run_id,
            }), encoding="utf-8",
        )
    with pytest.raises(PilotExecutionError):
        p2_bench_module.execute_worker(
            "synthetic-config", run.run_id, stage,
            sample_anchor_receipt_sha256=SYNTHETIC_RECEIPT_HASH,
            source_identity_path=source_path, sample_source="in_memory",
            expected_sample_positions_sha256=positions_hash,
            operator_approval_path=approval_path,
        )
    assert not (stage / "worker_result.json").exists()


def test_frozen_run_id_cli_cannot_individually_publish(pilot_config, monkeypatch):
    config = _synthetic_frozen_config(pilot_config, sample_size=2)
    monkeypatch.setattr(p2_bench_module, "load_pilot_config", lambda _path: config)
    with pytest.raises(SystemExit) as error:
        main([
            "--execute", "--run-id", config.runs[0].run_id,
            "--sample-anchor-receipt-sha256", SYNTHETIC_RECEIPT_HASH,
            "--sample-source", "in_memory",
        ])
    assert error.value.code == 2


def test_six_run_coordinator_publishes_only_complete_atomic_experiment(
    pilot_config, monkeypatch, tmp_path,
):
    config = _synthetic_frozen_config(pilot_config, sample_size=20000)
    output_root, supervisor = _install_parent_orchestration_fakes(
        monkeypatch, tmp_path, config, config.runs[0],
    )
    result = execute_six_run_experiment(
        config, authorized=True, sample_anchor_receipt_sha256=SYNTHETIC_RECEIPT_HASH,
        memory_status_reader=lambda: {
            "total_physical_bytes": 16 * 1024**3, "available_physical_bytes": 8 * 1024**3,
        }, supervisor=supervisor,
    )
    assert result["published"] is True, result.get("error", result)
    assert result["experiment_status"] == "complete"
    experiment_dir = Path(result["experiment_dir"])
    assert experiment_dir.is_dir()
    assert (experiment_dir / "experiment_manifest.json").is_file()
    assert len(result["run_ids"]) == 6
    assert len(list(experiment_dir.glob("*/run_manifest.json"))) == 6
    assert not any((output_root / run.run_id).exists() for run in config.runs)
    manifest = json.loads((experiment_dir / "experiment_manifest.json").read_text(encoding="utf-8"))
    assert manifest["sample_positions_sha256"] == result["sample_positions_sha256"]
    assert manifest["six_run_audit"]["run_count"] == 6


@pytest.mark.parametrize("failure_kind", [
    "worker_failure", "timeout", "missing_result", "sample_digest_mismatch",
    "worker_identity_mismatch", "incomplete_telemetry", "manifest_audit_failure",
])
def test_six_run_coordinator_failure_never_publishes_and_preserves_staging(
    pilot_config, monkeypatch, tmp_path, failure_kind,
):
    config = _synthetic_frozen_config(pilot_config, sample_size=20000)
    last_run = config.runs[-1]
    telemetry = None
    omit = None
    mutation = None
    if failure_kind == "worker_failure":
        telemetry = {last_run.run_id: {"worker_exit_status": "failed", "worker_exit_code": 1}}
    elif failure_kind == "timeout":
        telemetry = {last_run.run_id: {
            "worker_exit_status": "timeout", "worker_exit_code": 1, "worker_timed_out": True,
        }}
    elif failure_kind == "missing_result":
        omit = {last_run.run_id: "worker_result.json"}
    elif failure_kind == "sample_digest_mismatch":
        mutation = {last_run.run_id: "worker_sample_positions_mismatch"}
    elif failure_kind == "worker_identity_mismatch":
        mutation = {last_run.run_id: "worker_run_identity_mismatch"}
    elif failure_kind == "incomplete_telemetry":
        telemetry = {last_run.run_id: {
            "system_memory_status": "incomplete",
            "system_memory_error": "synthetic missing periodic observation",
        }}
    output_root, supervisor = _install_parent_orchestration_fakes(
        monkeypatch, tmp_path, config, config.runs[0], telemetry_overrides=telemetry,
        omit_artifact=omit, artifact_mutation=mutation,
    )
    if failure_kind == "manifest_audit_failure":
        from schememmatch import p2_manifest_audit
        monkeypatch.setattr(
            p2_manifest_audit, "audit_six_run_manifests",
            lambda *_args, **_kwargs: (_ for _ in ()).throw(
                p2_bench_module.PilotExecutionError("synthetic manifest audit refusal")
            ),
        )
    result = execute_six_run_experiment(
        config, authorized=True, sample_anchor_receipt_sha256=SYNTHETIC_RECEIPT_HASH,
        memory_status_reader=lambda: {
            "total_physical_bytes": 16 * 1024**3, "available_physical_bytes": 8 * 1024**3,
        }, supervisor=supervisor,
    )
    assert result["published"] is False, failure_kind
    staging = Path(result["experiment_staging_dir"])
    assert staging.is_dir()
    assert (staging / "experiment_failure.json").is_file()
    failure_record = json.loads((staging / "experiment_failure.json").read_text(encoding="utf-8"))
    assert failure_record["status"] == "failed"
    assert not (output_root / f"{config.experiment_id}_six_run").exists()
    assert not any((output_root / run.run_id).exists() for run in config.runs)
    if failure_kind == "manifest_audit_failure":
        assert len(list(staging.glob("*/run_manifest.json"))) == 6
    else:
        assert len(list(staging.glob("*/run_manifest.json"))) == 5


def test_six_run_coordinator_never_overwrites_existing_experiment_destination(
    pilot_config, monkeypatch, tmp_path,
):
    config = _synthetic_frozen_config(pilot_config, sample_size=20000)
    output_root, supervisor = _install_parent_orchestration_fakes(
        monkeypatch, tmp_path, config, config.runs[0],
    )
    destination = output_root / f"{config.experiment_id}_six_run"
    destination.mkdir()
    sentinel = destination / "keep.txt"
    sentinel.write_text("pre-existing synthetic output", encoding="utf-8")
    with pytest.raises(PilotExecutionError, match="refusing to overwrite existing run output"):
        execute_six_run_experiment(
            config, authorized=True, sample_anchor_receipt_sha256=SYNTHETIC_RECEIPT_HASH,
            supervisor=supervisor,
        )
    assert sentinel.read_text(encoding="utf-8") == "pre-existing synthetic output"
    assert not any((output_root / run.run_id).exists() for run in config.runs)


def test_six_run_coordinator_records_keyboard_interruption_and_preserves_staging(
    pilot_config, monkeypatch, tmp_path,
):
    config = _synthetic_frozen_config(pilot_config, sample_size=20000)
    output_root = tmp_path / "runs"
    monkeypatch.setattr(p2_bench_module, "_repo_path", lambda _relative: output_root)

    def interrupt_before_first_worker(*_args, **_kwargs):
        raise KeyboardInterrupt("synthetic owner cancellation")

    monkeypatch.setattr(p2_bench_module, "execute_selected_run", interrupt_before_first_worker)
    with pytest.raises(KeyboardInterrupt, match="synthetic owner cancellation"):
        p2_bench_module.execute_six_run_experiment(
            config, authorized=True, sample_anchor_receipt_sha256=SYNTHETIC_RECEIPT_HASH,
        )
    stages = list(output_root.glob(f".{config.experiment_id}.six-run-staging-*"))
    assert len(stages) == 1
    progress = json.loads((stages[0] / "experiment_progress.json").read_text(encoding="utf-8"))
    failure = json.loads((stages[0] / "experiment_failure.json").read_text(encoding="utf-8"))
    assert progress["status"] == "interrupted"
    assert failure["status"] == "interrupted"
    assert failure["failure"]["error"].startswith("KeyboardInterrupt:")
    assert not (output_root / f"{config.experiment_id}_six_run").exists()


def test_six_run_coordinator_rejects_modified_frozen_parameters_before_staging(
    pilot_config, monkeypatch, tmp_path,
):
    config = _synthetic_frozen_config(pilot_config, sample_size=20000)
    modified_runs = (replace(config.runs[0], max_iter=49),) + config.runs[1:]
    modified_config = replace(config, runs=modified_runs)
    with pytest.raises(PilotConfigurationError, match="modified frozen run parameters"):
        execute_six_run_experiment(
            modified_config, authorized=True, sample_anchor_receipt_sha256=SYNTHETIC_RECEIPT_HASH,
        )


def test_execute_worker_rejects_non_discovery_scope_before_input_access(pilot_config, monkeypatch, tmp_path):
    config = replace(pilot_config, fit_scope="VALIDATION")
    monkeypatch.setattr(p2_bench_module, "load_pilot_config", lambda _path: config)
    monkeypatch.setattr(p2_bench_module, "_load_discovery_inputs", lambda *_args: pytest.fail("input access must not occur"))
    with pytest.raises(PilotConfigurationError, match="exactly DISCOVERY"):
        p2_bench_module.execute_worker(
            "synthetic-config", config.runs[0].run_id, tmp_path / "stage",
            sample_anchor_receipt_sha256="a" * 64,
            source_identity_path=tmp_path / "source_identity.json",
        )


def test_synthetic_six_run_end_to_end_uses_coordinator_worker_cli_supervisor_and_publisher(
    pilot_config, monkeypatch, tmp_path,
):
    """Run the actual six-run path and worker CLI with only synthetic rows substituted."""
    config = _synthetic_frozen_config(pilot_config, sample_size=20)
    monkeypatch.setattr(p2_bench_module, "validate_sampling_frozen", lambda _cfg: None)
    repo_root = tmp_path / "repo"
    output_root = tmp_path / "runs"
    worker_script = repo_root / "scripts/experiments/general_clustering/stage4b_p2_bench_worker.py"
    worker_script.parent.mkdir(parents=True)
    worker_script.write_text(
        (ROOT / "scripts/experiments/general_clustering/stage4b_p2_bench_worker.py").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    synthetic_config_path = tmp_path / "synthetic_config.json"
    synthetic_config_path.write_text("{}", encoding="utf-8")

    positions = np.arange(config.sample_size, dtype=np.int64)
    positions_hash = sample_positions_sha256(positions)
    receipt = p2_bench_module.build_sample_anchor_receipt(
        config, positions, created_utc="2026-11-24T00:00:00Z",
        approval_reference=p2_bench_module.PILOT_SAMPLE_ANCHOR_APPROVAL_REFERENCE,
    )
    source_identity = _synthetic_source_identity()
    source_identity["runtime_environment"] = {
        "python": config.python_version, "packages": dict(config.package_versions),
    }
    source_identity["source_bundle_sha256"] = hashlib.sha256(
        json.dumps(
            {key: value for key, value in source_identity.items() if key != "source_bundle_sha256"},
            ensure_ascii=False, sort_keys=True, separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
    input_hash, mapping_hash = "a" * 64, "b" * 64
    mapping = {
        "ownership_form": ["Synthetic owner A", "Synthetic owner B"],
        "nic_section": ["Synthetic section A", "Synthetic section B"],
        "b2i227": ["1", "2"], "b2i222": ["1", "2"], "b2i223": ["1", "2"],
    }
    manifest = {
        "manifest_id": config.input_manifest_id,
        "sha256_approved_discovery_validation_outputs_only": {
            p2_bench_module.P2DV_MAPPING_CHECKSUM_KEY: mapping_hash,
        },
    }
    state_path = tmp_path / "synthetic_worker_state.json"
    state_path.write_text(json.dumps({
        "repo_root": str(ROOT), "output_root": str(output_root),
        "receipt": receipt, "receipt_sha256": SYNTHETIC_RECEIPT_HASH,
        "positions": positions.tolist(), "positions_sha256": positions_hash,
        "source_identity": source_identity, "mapping": mapping,
        "manifest": manifest, "input_sha256": input_hash,
    }), encoding="utf-8")

    # This runs in each actual worker interpreter before the production worker CLI.
    sitecustomize = tmp_path / "synthetic_bootstrap"
    sitecustomize.mkdir()
    (sitecustomize / "sitecustomize.py").write_text(
        "import json, os, sys, time\n"
        "from dataclasses import replace\n"
        "from pathlib import Path\n"
        f"sys.path.insert(0, {str(ROOT / 'src')!r})\n"
        "import numpy as np\nimport pandas as pd\n"
        "from schememmatch import p2_bench as p\n"
        "state=json.loads(Path(os.environ['SCHEMEMATCH_SYNTHETIC_STATE']).read_text(encoding='utf-8'))\n"
        "cfg=replace(p.load_pilot_config(p.DEFAULT_CONFIG_PATH), sample_size=20)\n"
        "p.load_pilot_config=lambda _path=None: cfg\n"
        "p.validate_sampling_frozen=lambda _cfg: None\n"
        "p.validate_runtime_environment=lambda _cfg: {'python':cfg.python_version,'packages':dict(cfg.package_versions)}\n"
        "p.verify_execution_source_identity=lambda *_a,**_k: state['source_identity']\n"
        "p._repo_path=lambda _relative: Path(state['output_root'])\n"
        "p.load_sample_anchor_receipt=lambda *_a,**_k:(state['receipt'],state['receipt_sha256'],Path('synthetic-anchor.json'))\n"
        "p.generate_anchored_sample_positions_in_memory=lambda *_a,**_k:(np.asarray(state['positions'],dtype=np.int64),state['positions_sha256'])\n"
        "rows=[]\n"
        "for i in range(32):\n"
        " row={name:float(i*(j+1)%17)/7.0 for j,name in enumerate(p.NUMERICAL_FEATURES)}\n"
        " row.update({'ownership_form':['Synthetic owner A','Synthetic owner B'][i%2],'nic_section':['Synthetic section A','Synthetic section B'][(i//2)%2],'b2i227':str(i%2+1),'b2i222':str((i//2)%2+1),'b2i223':str((i//3)%2+1)})\n"
        " rows.append(row)\n"
        "frame=pd.DataFrame(rows).loc[:,list(p.FEATURE_ORDER)]\n"
        "p._load_discovery_inputs=lambda _cfg:(frame,state['mapping'],state['manifest'],state['input_sha256'])\n"
        "p._repo_path=lambda _relative: Path(state['output_root'])\n",
        encoding="utf-8",
    )
    monkeypatch.setenv(
        "PYTHONPATH", str(sitecustomize) + os.pathsep + str(ROOT / "src")
        + (os.pathsep + os.environ["PYTHONPATH"] if os.environ.get("PYTHONPATH") else ""),
    )
    monkeypatch.setenv("SCHEMEMATCH_SYNTHETIC_STATE", str(state_path))
    monkeypatch.setattr(p2_bench_module, "ROOT", repo_root)
    monkeypatch.setattr(p2_bench_module, "_repo_path", lambda _relative: output_root)
    monkeypatch.setattr(p2_bench_module, "validate_sampling_frozen", lambda _cfg: None)
    monkeypatch.setattr(p2_bench_module, "validate_runtime_environment", lambda _cfg: {
        "python": config.python_version, "packages": dict(config.package_versions),
    })
    monkeypatch.setattr(p2_bench_module, "build_execution_source_identity", lambda *_a,**_k: source_identity)
    monkeypatch.setattr(p2_bench_module, "_expected_discovery_provenance", lambda _cfg: (
        manifest, mapping, input_hash, mapping_hash,
    ))
    monkeypatch.setattr(p2_bench_module, "load_sample_anchor_receipt", lambda *_a,**_k: (
        receipt, SYNTHETIC_RECEIPT_HASH, tmp_path / "synthetic_anchor.json",
    ))
    monkeypatch.setattr(p2_bench_module, "generate_anchored_sample_positions_in_memory", lambda *_a,**_k: (
        positions, positions_hash,
    ))
    monkeypatch.setattr(builtins, "input", lambda _prompt: (
        f"APPROVE {config.experiment_id} {SYNTHETIC_RECEIPT_HASH} {positions_hash}"
    ))
    owner_request = p2_bench_module.request_worker_operator_confirmation

    class SyntheticTTY(io.StringIO):
        def isatty(self):
            return True

    monkeypatch.setattr(p2_bench_module.sys, "stdin", SyntheticTTY(""))

    def synthetic_owner_request(selected_config, selected_run, *, receipt_sha256, positions_sha256):
        phrase = p2_bench_module._worker_operator_confirmation_phrase(
            selected_config, selected_run, receipt_sha256, positions_sha256,
        )
        return owner_request(
            selected_config, selected_run, receipt_sha256=receipt_sha256,
            positions_sha256=positions_sha256,
            input_stream=SyntheticTTY(phrase + "\r\n"), output_stream=io.StringIO(),
            operator_identity="synthetic owner", confirmed_at_utc="2026-11-24T00:00:00Z",
        )

    monkeypatch.setattr(p2_bench_module, "request_worker_operator_confirmation", synthetic_owner_request)
    from schememmatch import p2_manifest_audit
    monkeypatch.setattr(p2_manifest_audit, "load_pilot_config", lambda _path: config)

    class SyntheticSystemMemoryReader:
        def read(self):
            now = datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
            total, available, commit, limit = 16 * 1024**3, 8 * 1024**3, 8 * 1024**3, 16 * 1024**3
            return {
                "scope": "system", "timestamp_utc": now, "observed_monotonic": time.monotonic(),
                "measurement_status": "complete", "total_physical_bytes": total,
                "available_physical_bytes": available, "physical_memory_load_percent": 50,
                "system_commit_bytes": commit, "system_commit_limit_bytes": limit,
                "system_commit_utilization": commit / limit,
            }

    result = p2_bench_module.execute_six_run_experiment(
        config, authorized=True, sample_anchor_receipt_sha256=SYNTHETIC_RECEIPT_HASH,
        config_path=synthetic_config_path,
        memory_status_reader=lambda: {
            "total_physical_bytes": 16 * 1024**3, "available_physical_bytes": 8 * 1024**3,
        },
        system_memory_reader_factory=SyntheticSystemMemoryReader,
    )
    assert result["published"] is True, result
    assert len(result["run_ids"]) == 6
    final_dir = Path(result["experiment_dir"])
    experiment_manifest = json.loads((final_dir / "experiment_manifest.json").read_text(encoding="utf-8"))
    assert experiment_manifest["six_run_audit"]["run_count"] == 6
    assert len(list(final_dir.glob("*/sample_assignments.parquet"))) == 6
    assert len(list(final_dir.glob("*/confirm_used.json"))) == 6
    assert all(
        json.loads(path.read_text(encoding="utf-8"))["fit_status"] == "fit_completed"
        for path in final_dir.glob("*/worker_result.json")
    )
    assert not any((output_root / run.run_id).exists() for run in config.runs)


def test_runner_cli_parent_approval_uses_synthetic_stdin_and_stops_before_worker(
    pilot_config, monkeypatch, tmp_path, capsys,
):
    """Exercise the real CLI/coordinator initialization with a synthetic owner line."""
    config = pilot_config
    synthetic_runs_root = tmp_path / "runs"
    receipt_digest = "a" * 64
    sample_digest = "b" * 64
    phrase = p2_bench_module._local_approval_phrase(
        config.experiment_id, receipt_digest, sample_digest,
    )
    monkeypatch.setattr(p2_bench_module, "load_pilot_config", lambda _path: config)
    monkeypatch.setattr(p2_bench_module, "_repo_path", lambda _relative: synthetic_runs_root)
    class InteractiveInput(io.StringIO):
        def isatty(self):
            return True

    monkeypatch.setattr(sys, "stdin", InteractiveInput(phrase + "\n"))
    selected_run_ids = []

    def stop_at_worker_boundary(selected_config, run_id, **kwargs):
        selected_run_ids.append(run_id)
        approval = p2_bench_module.request_local_operator_approval(
            selected_config,
            receipt_sha256=receipt_digest,
            positions_sha256=sample_digest,
            sample_source=kwargs["sample_source"],
        )
        assert p2_bench_module.validate_local_operator_approval(
            approval, selected_config,
            receipt_sha256=receipt_digest,
            positions_sha256=sample_digest,
            sample_source=kwargs["sample_source"],
        ) == approval
        return {
            "published": False,
            "run_staged": False,
            "run_process_status": "synthetic_stopped_before_worker",
            "staging_dir": str(tmp_path / "synthetic-run-staging"),
        }

    monkeypatch.setattr(p2_bench_module, "execute_selected_run", stop_at_worker_boundary)
    monkeypatch.setattr(
        p2_bench_module, "invoke_supervised_worker",
        lambda *_args, **_kwargs: pytest.fail("synthetic parent gate must stop before worker launch"),
    )

    exit_code = p2_bench_module.main([
        "--execute", "--config", str(tmp_path / "synthetic-config.json"),
        "--sample-anchor-receipt-sha256", receipt_digest,
        "--sample-source", "in_memory",
    ])

    output = capsys.readouterr().out
    assert exit_code == 2  # no worker result means no experiment publication
    assert selected_run_ids == [config.runs[0].run_id]
    assert phrase in output
    assert "synthetic_stopped_before_worker" in output
    stage_dirs = list(synthetic_runs_root.glob(f".{config.experiment_id}.six-run-staging-*"))
    assert len(stage_dirs) == 1
    assert json.loads((stage_dirs[0] / "experiment_progress.json").read_text(encoding="utf-8"))["status"] == "failed"
    assert not list(stage_dirs[0].rglob("worker_stdout.log"))
    assert not list(stage_dirs[0].rglob("worker_operator_confirmation.json"))
    assert not (synthetic_runs_root / f"{config.experiment_id}_six_run").exists()

