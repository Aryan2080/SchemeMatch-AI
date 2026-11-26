"""Synthetic tests for deterministic P2 execution source identities."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from schememmatch.p2_bench import (
    SOURCE_IDENTITY_FILES,
    PilotExecutionError,
    build_execution_source_identity,
    validate_source_identity,
)


RUNTIME = {"python": "3.11.9", "packages": {"numpy": "synthetic"}}
HEAD = "a" * 40


def _git_runner(args, **_kwargs):
    if args[1:2] == ["rev-parse"]:
        return SimpleNamespace(stdout=HEAD + "\n")
    if args[1:2] == ["status"]:
        return SimpleNamespace(stdout="")
    raise AssertionError(f"unexpected synthetic Git command: {args!r}")


def _synthetic_repo(tmp_path: Path, *, paths=("src/schememmatch/p2_bench.py",)):
    root = tmp_path / "repo"
    root.mkdir()
    config_path = root / "configs" / "pilot.json"
    config_path.parent.mkdir(parents=True)
    config_path.write_text('{"experiment":"synthetic"}\n', encoding="utf-8")
    for index, relative in enumerate(paths):
        target = root.joinpath(*relative.split("/"))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(f"synthetic source {index}\n".encode("utf-8"))
    return root, config_path


def _identity(root, config_path, paths):
    return build_execution_source_identity(
        config_path,
        RUNTIME,
        repo_root=root,
        source_paths=paths,
        git_command_runner=_git_runner,
    )


def _make_symlink_or_simulate(
    link: Path,
    target: Path,
    monkeypatch,
    *,
    directory: bool = False,
):
    try:
        link.symlink_to(target, target_is_directory=directory)
    except (OSError, NotImplementedError) as exc:
        # Some Windows test accounts lack symlink-creation privilege. Model
        # the filesystem's lstat result while keeping the target fixture real.
        original_is_symlink = Path.is_symlink

        def synthetic_is_symlink(path):
            return path == link or original_is_symlink(path)

        monkeypatch.setattr(Path, "is_symlink", synthetic_is_symlink)


def test_manifest_audit_module_is_in_the_identity_allowlist(tmp_path):
    assert "src/schememmatch/p2_manifest_audit.py" in SOURCE_IDENTITY_FILES
    root, config_path = _synthetic_repo(tmp_path, paths=SOURCE_IDENTITY_FILES)

    identity = build_execution_source_identity(
        config_path, RUNTIME, repo_root=root, git_command_runner=_git_runner,
    )

    paths = {item["path"] for item in identity["execution_files"]}
    assert "src/schememmatch/p2_manifest_audit.py" in paths
    assert len(paths) == len(SOURCE_IDENTITY_FILES) + 1


def test_included_dependency_change_changes_digest_and_restore_restores_it(tmp_path):
    root, config_path = _synthetic_repo(tmp_path)
    dependency = root / "src/schememmatch/p2_bench.py"
    original = dependency.read_bytes()
    before = _identity(root, config_path, ("src/schememmatch/p2_bench.py",))

    dependency.write_bytes(original + b"changed\n")
    changed = _identity(root, config_path, ("src/schememmatch/p2_bench.py",))
    assert changed["source_bundle_sha256"] != before["source_bundle_sha256"]

    dependency.write_bytes(original)
    restored = _identity(root, config_path, ("src/schememmatch/p2_bench.py",))
    assert restored["source_bundle_sha256"] == before["source_bundle_sha256"]


def test_unrelated_file_does_not_change_digest(tmp_path):
    root, config_path = _synthetic_repo(tmp_path)
    before = _identity(root, config_path, ("src/schememmatch/p2_bench.py",))

    (root / "unrelated.txt").write_text("outside allowlist", encoding="utf-8")
    after = _identity(root, config_path, ("src/schememmatch/p2_bench.py",))

    assert after["source_bundle_sha256"] == before["source_bundle_sha256"]


@pytest.mark.parametrize(
    "paths",
    [
        ("src/missing.py",),
        ("../outside.py",),
        ("src/./module.py",),
        ("C:/outside.py",),
        ("src/module.py", "src/module.py"),
    ],
)
def test_missing_or_ambiguous_allowlist_paths_fail_closed(tmp_path, paths):
    root, config_path = _synthetic_repo(tmp_path)

    with pytest.raises(PilotExecutionError):
        _identity(root, config_path, paths)


def test_directory_cannot_be_used_as_allowlisted_file(tmp_path):
    root, config_path = _synthetic_repo(tmp_path)
    (root / "src" / "directory.py").mkdir()

    with pytest.raises(PilotExecutionError, match="not a regular file"):
        _identity(root, config_path, ("src/directory.py",))


def test_symlink_component_is_rejected(tmp_path, monkeypatch):
    root, config_path = _synthetic_repo(tmp_path, paths=("src/link.py",))
    original_is_symlink = Path.is_symlink

    def mark_synthetic_link(path):
        return path.name == "link.py" or original_is_symlink(path)

    monkeypatch.setattr(Path, "is_symlink", mark_synthetic_link)
    with pytest.raises(PilotExecutionError, match="uses a symlink"):
        _identity(root, config_path, ("src/link.py",))


def test_recomputed_identity_with_unsafe_path_is_rejected(tmp_path):
    root, config_path = _synthetic_repo(tmp_path)
    identity = _identity(root, config_path, ("src/schememmatch/p2_bench.py",))
    identity["execution_files"][0]["path"] = "../outside.py"
    payload = {key: value for key, value in identity.items() if key != "source_bundle_sha256"}
    identity["source_bundle_sha256"] = hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
        .encode("utf-8")
    ).hexdigest()

    with pytest.raises(PilotExecutionError, match="unsafe or ambiguous"):
        validate_source_identity(identity)


def test_allowlist_order_does_not_change_canonical_identity(tmp_path):
    paths = ("src/a.py", "scripts/entry.py")
    root, config_path = _synthetic_repo(tmp_path, paths=paths)

    forward = _identity(root, config_path, paths)
    reversed_identity = _identity(root, config_path, tuple(reversed(paths)))

    assert forward == reversed_identity
    assert [item["path"] for item in forward["execution_files"]] == sorted(
        item["path"] for item in forward["execution_files"]
    )


def test_configuration_digest_is_separate_and_bound_to_bundle(tmp_path):
    root, config_path = _synthetic_repo(tmp_path)
    config_document = {"experiment": "synthetic", "revision": 1}
    identity = build_execution_source_identity(
        config_path,
        RUNTIME,
        configuration_document=config_document,
        repo_root=root,
        source_paths=("src/schememmatch/p2_bench.py",),
        git_command_runner=_git_runner,
    )
    config_entry = next(
        item for item in identity["execution_files"] if item["role"] == "configuration"
    )

    expected_document_digest = hashlib.sha256(
        json.dumps(
            config_document, ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()
    assert config_entry["path"] == "configs/pilot.json"
    assert identity["configuration_sha256"] == config_entry["sha256"]
    assert identity["configuration_document_sha256"] == expected_document_digest

    changed = dict(config_document, revision=2)
    changed_identity = build_execution_source_identity(
        config_path,
        RUNTIME,
        configuration_document=changed,
        repo_root=root,
        source_paths=("src/schememmatch/p2_bench.py",),
        git_command_runner=_git_runner,
    )
    assert changed_identity["configuration_document_sha256"] != identity["configuration_document_sha256"]
    assert changed_identity["source_bundle_sha256"] != identity["source_bundle_sha256"]


def test_normal_canonical_configuration_path_remains_valid(tmp_path):
    root, config_path = _synthetic_repo(tmp_path)

    identity = _identity(root, config_path, ("src/schememmatch/p2_bench.py",))

    assert identity["configuration_path"] == "configs/pilot.json"
    assert identity["execution_worktree_state"] == "clean"


def test_configuration_path_outside_repository_is_rejected(tmp_path):
    root, _config_path = _synthetic_repo(tmp_path)
    outside = tmp_path / "outside_config.json"
    outside.write_text('{"synthetic":true}', encoding="utf-8")

    with pytest.raises(PilotExecutionError, match="inside the repository"):
        _identity(root, outside, ("src/schememmatch/p2_bench.py",))


def test_configuration_file_symlink_is_rejected(tmp_path, monkeypatch):
    root, config_path = _synthetic_repo(tmp_path)
    target = config_path.with_name("real_config.json")
    target.write_bytes(config_path.read_bytes())
    config_path.unlink()
    _make_symlink_or_simulate(config_path, target, monkeypatch)

    with pytest.raises(PilotExecutionError, match="config path uses a symlink"):
        _identity(root, config_path, ("src/schememmatch/p2_bench.py",))


def test_configuration_parent_directory_symlink_is_rejected(tmp_path, monkeypatch):
    root, config_path = _synthetic_repo(tmp_path)
    original_directory = config_path.parent
    target_directory = root / "actual_configs"
    target_directory.mkdir()
    (target_directory / config_path.name).write_bytes(config_path.read_bytes())
    config_path.unlink()
    original_directory.rmdir()
    _make_symlink_or_simulate(original_directory, target_directory, monkeypatch, directory=True)

    with pytest.raises(PilotExecutionError, match="config path uses a symlink"):
        _identity(root, config_path, ("src/schememmatch/p2_bench.py",))


def test_configuration_symlink_to_another_internal_file_is_rejected(tmp_path, monkeypatch):
    root, config_path = _synthetic_repo(tmp_path)
    target = root / "internal_config_target.json"
    target.write_bytes(config_path.read_bytes())
    config_path.unlink()
    _make_symlink_or_simulate(config_path, target, monkeypatch)

    with pytest.raises(PilotExecutionError, match="config path uses a symlink"):
        _identity(root, config_path, ("src/schememmatch/p2_bench.py",))


def test_configuration_symlink_to_outside_file_is_rejected(tmp_path, monkeypatch):
    root, config_path = _synthetic_repo(tmp_path)
    outside_target = tmp_path / "outside_config.json"
    outside_target.write_bytes(config_path.read_bytes())
    config_path.unlink()
    _make_symlink_or_simulate(config_path, outside_target, monkeypatch)

    with pytest.raises(PilotExecutionError, match="config path uses a symlink"):
        _identity(root, config_path, ("src/schememmatch/p2_bench.py",))


def test_inspected_execution_dependency_allowlist_is_explicit():
    expected = {
        "src/schememmatch/__init__.py",
        "src/schememmatch/p2_bench.py",
        "src/schememmatch/p2_manifest_audit.py",
        "src/schememmatch/process_telemetry.py",
        "src/schememmatch/mixed_representation.py",
        "scripts/experiments/general_clustering/run_stage4b_p2_bench.py",
        "scripts/experiments/general_clustering/stage4b_p2_bench_worker.py",
    }
    assert set(SOURCE_IDENTITY_FILES) == expected
    assert len(SOURCE_IDENTITY_FILES) == len(expected)
