# SchemeMatch — Sprint 11 Worker Confirmation Diagnostic

## Outcome

**`RESOLVED_AND_TESTED` — the Sprint 10 worker rejected a per-run confirmation phrase whose run-configuration digest contained one extra `7`. The exact-match gate behaved correctly.** No production-code correction was justified. A synthetic regression now verifies that the Sprint 10 typo is rejected and the correct phrase is accepted.

This outcome resolves the diagnosed confirmation mismatch. It does not authorize another worker, coordinator, or experiment run.

## Scope and preservation

The inspection covered the Sprint 10 report and retained staging, the worker confirmation functions, selected-run coordinator path, subprocess supervisor, worker CLI, and synthetic runner tests. No project data was read. No real worker or coordinator was launched during Sprint 11.

Initial and final repository identity:

- Branch: `master`
- HEAD: `ff3c0fa455ef82cc821d4e6da31024228e65464b`
- Existing tracked modifications and untracked files were preserved.
- No files were staged or committed.

Sprint 10 staging was left intact. Sprint 11 changed only the existing synthetic test file by adding three focused tests and created this report. No production source, frozen configuration, data artifact, mapping, receipt, approval record, or Sprint 10 failure evidence was modified.

## Sprint 10 evidence

The coordinator’s retained `experiment_failure.json` and `experiment_progress.json` show:

- `status="failed"`, `published=false`, and `completed_run_ids=[]`.
- Failed run: `stage4b_p2_pilot_kproto_k4_gm0p5_seed20261109_v1`.
- Worker exit code 1, worker reaped, not timed out.
- No subsequent run was launched.

The retained worker stderr ends at `request_worker_operator_confirmation()` with `PilotExecutionError: worker confirmation was cancelled or did not match this run`. The error originates from the exact string comparison at `src/schememmatch/p2_bench.py:720-724`; EOF is handled separately at lines 720-721, and TTY failure is handled before reading at lines 693-700.

The first run staging directory contains `run_config.json`, `operator_approval.json`, `source_identity.json`, `supervision.json`, and worker logs. It does not contain `worker_operator_confirmation.json`, `worker_result.json`, or a run manifest. The parent approval ID in `run_config.json` matches the staged approval record. The final six-run experiment directory was not published.

## Root cause

The exact per-run phrase supplied in the Sprint 10 interaction was:

```text
CONFIRM RUN stage4b_p2_pilot_kproto_k4_gm0p5_seed20261109_v1 5318592b49faa64998b7440d0f4a390df68181d9b5be632c77ee41eec8ff331c3 9f40e4444452a76ca98e30169fb85e17358e289b49b622bea5cade92a1220299 db4e98ffd9e2465ff9df7431dfe8844ae153c5eb351c46a50cd0237d676bf900
```

The run digest recomputed from the staged `selected_run` record using the source’s canonical JSON SHA-256 calculation is:

```text
5318592b49faa64998b7440d0f4a390df68181d9b5be632c7ee41eec8ff331c3
```

The supplied phrase contains `...632c77ee...`; the expected phrase contains `...632c7ee...`. The supplied run digest therefore has one extra `7`. The run ID, receipt digest, and sample-position digest in the phrase match the staged experiment values. This difference explains the mismatch exception. The exact raw line consumed by `readline()` was not written to the failure artifacts, so byte-for-byte equality between the conversational input and the worker’s received buffer cannot be independently reconstructed. The worker’s nonempty-input mismatch branch, the session’s supplied phrase, and the staged expected run digest agree on the cause.

### Hypotheses

| Hypothesis | Evidence and conclusion |
|---|---|
| Wrong input stream or closed stdin | `execute_selected_run()` asks the supervisor for `inherit_stdin=True` (`src/schememmatch/p2_bench.py:2227-2234`). `supervise_process()` omits the `stdin` override when inheritance is requested and uses `DEVNULL` only when it is false (`src/schememmatch/process_telemetry.py:912-920`). The worker reached the nonempty mismatch branch, not EOF. A wrong-stream cause is not supported by the evidence. |
| TTY check failed | The function checks `isatty()` before prompting (`p2_bench.py:691-700`). The observed exception is from the later comparison at line 724, so the TTY gate passed in this run. |
| Whitespace or line-ending handling | The helper removes only trailing CR/LF (`p2_bench.py:722`). The supplied phrase mismatch is an extra digest character, not a line-ending difference. Unexpected whitespace remains intentionally rejected. |
| Parent and child expected different run digests | The worker generates the phrase from the selected `PilotRunConfig` using canonical JSON (`p2_bench.py:625-629`). Recomputing from staged `run_config.json` yields the expected digest above. The recorded operator input has an extra character. |
| Receipt or sample digest propagation | Both digests in the recorded phrase match the Sprint 10 receipt and ordered-sample identities. The staged parent approval validates and binds those values before worker confirmation. |
| Approval artifact path/content mismatch | Worker CLI passes the staged `operator_approval.json` path. `execute_worker()` reads and validates the record before prompting (`p2_bench.py:2608-2617`). It proceeded to the prompt, and the staged approval ID agrees with `run_config.json`. |
| Timeout, cancellation, or supervisor failure | Supervision evidence records exit code 1, `worker_timed_out=false`, worker reaped, and system monitoring within thresholds. The traceback is the mismatch branch, not EOF, timeout, or a supervisor error. |
| Stale run metadata | Staged `selected_run.run_id` matches the failed run. Its digest reproduces the correct value. No conflicting run metadata was found. |

## Confirmation protocol and data boundary

The protocol has two distinct confirmations:

1. `request_local_operator_approval()` asks for the experiment-level phrase binding experiment ID, receipt digest, and ordered sample digest (`p2_bench.py:582-622`). Its validated record is written to the run staging directory.
2. The worker derives a run-specific phrase binding run ID, canonical run-configuration digest, receipt digest, and sample digest (`p2_bench.py:625-629`, `685-744`). It records a confirmation artifact only after exact matching.

The worker process is launched through the existing supervisor with inherited stdin. `stage4b_p2_bench_worker.py` redirects Python stdout/stderr to run logs, while the confirmation helper deliberately writes to `sys.__stdout__`; therefore the interactive prompt is not captured in `worker_stdout.log`. Stderr captured the traceback. This logging choice did not cause the digest mismatch but means the entered line is not retained as evidence.

In `execute_worker()`, the `in_memory` path regenerates the anchored sample positions before the per-run confirmation. The worker does not write `worker_operator_confirmation.json` until confirmation succeeds (`p2_bench.py:2595-2628`). `_load_discovery_inputs()` is called only afterward at line 2630. The failure therefore occurred before Discovery feature rows, gamma, or estimator initialization. No project rows were read and no sample-position artifact was written.

## Synthetic reproduction and regression

Added to `tests/general_clustering/test_p2_bench_runner.py`:

- `test_sprint10_run_confirmation_digest_typo_is_rejected_and_correct_phrase_passes` (line 1530): reconstructs the exact frozen run digest, rejects the Sprint 10 extra-`7` phrase, and accepts the correct phrase with CRLF input.
- `test_worker_confirmation_rejects_each_run_and_sampling_identity_mismatch` (line 1578): checks mismatched run configuration digest, frozen configuration digest, receipt digest, and sample digest.
- `test_worker_confirmation_rejects_whitespace_beyond_line_ending` (line 1609): verifies trailing whitespace is not normalized into approval.

Existing relevant tests also exercise empty input, wrong phrases, non-TTY refusal, run-specific confirmation non-reuse, direct-worker refusal before input loading, and parent runner use of `inherit_stdin=True`.

Exact test commands and results:

```text
.venv_kprototypes\Scripts\python.exe -m pytest -q tests/general_clustering/test_p2_bench_runner.py -k "worker_confirmation or sprint10_run_confirmation"
7 passed, 119 deselected

.venv_kprototypes\Scripts\python.exe -m pytest -q tests/general_clustering/test_p2_bench_runner.py tests/general_clustering/test_system_memory_telemetry.py
165 passed in 19.16s
```

All executed tests used synthetic fixtures or mocked workers/estimators. No test loaded the project feature matrix, launched the real worker/coordinator, or fit an estimator.

A separate terminal probe launched a trivial Python process under the attached PowerShell terminal. It observed `sys.stdin.isatty() == True` and read the synthetic line `CONFIRM RUN SYNTHETIC\n`. This confirms basic terminal line input in this environment; it does not execute the project supervisor or reproduce the Sprint 10 worker process.

## Correction decision

No production source change was made. The implementation binds the worker confirmation to all required identifiers and fails closed on a one-character difference. Changing normalization or weakening equality would reduce the approval guarantee and would not be justified. The test-only regression makes the diagnosed typo reproducible and protects the intended exact-match behavior.

The error text groups mismatch and cancellation together, but the retained evidence allows the cause to be diagnosed. No error-message change was necessary to resolve this incident.

## Risks and next safe step

- The exact line read by the worker is not persisted; the root cause is established by the supplied session phrase and the recomputed staged digest, with that evidentiary limit stated above.
- The confirmation reference is a local operator attestation, not a digital signature.
- Successful synthetic confirmation tests do not establish memory, disk, or model readiness.
- No retry is authorized by Sprint 11. Any future attempt requires separate explicit authorization and a newly reviewed execution preflight; the owner should copy the displayed run phrase exactly, including the complete run digest.

## Final boundary check

- Branch/HEAD unchanged: `master` / `ff3c0fa455ef82cc821d4e6da31024228e65464b`.
- Sprint 10 staging directory and failure artifacts remain present and unmodified.
- No real worker, coordinator, or six-run experiment was launched.
- No Discovery feature rows, gamma calculation, K-Prototypes initialization, fit, or prediction occurred.
- No files were staged or committed.
- Sprint 11 does not authorize a Sprint 10 retry.
