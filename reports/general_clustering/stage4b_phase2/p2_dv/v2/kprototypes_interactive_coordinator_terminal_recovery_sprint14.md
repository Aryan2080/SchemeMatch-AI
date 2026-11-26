# SchemeMatch P2-PILOT Interactive Coordinator Terminal Recovery — Sprint 14

## Conclusion

The Sprint 13 EOF is best explained by the execution tool's input/session lifecycle, not a defect in Python's `input()` or the approval phrase validator. The coordinator was run in an agent-managed PTY. Its prompt was displayed and the process remained waiting; no owner response was supplied to that PTY. When the agent later stopped the session, the coordinator's `input()` raised `EOFError`. The run therefore stopped before parent approval and before any worker launch.

A synthetic test exercised the real runner `main()` and six-run coordinator setup, then stopped at a stubbed selected-run boundary after accepting a fabricated exact parent phrase. A separate synthetic PTY probe reported `isatty=True` and read a test line when explicitly sent through the tool. This shows that the PTY can carry input supplied through its tool interface. It does not show that an owner is directly attached to that interface.

Launching from a normal, foreground native PowerShell or Windows Terminal session should provide the required owner-operated stdin because Python inherits that console's standard handles. That specific owner-operated launch was not run here, so its success remains unverified. No production code change was needed or made. The Sprint 10 extra-character digest diagnosis remains separate and unchanged.

## Entry point and stdin/stdout path

The supported parent CLI is `scripts/experiments/general_clustering/run_stage4b_p2_bench.py`. It imports `schememmatch.p2_bench.main()` and exits with its return code (lines 10–14). `main()` parses the `--execute` arguments and calls `execute_six_run_experiment()` (`src/schememmatch/p2_bench.py:2726-2754`).

The parent approval is collected inside `execute_selected_run()` through `request_local_operator_approval()` (`p2_bench.py:2137`, `:2193`). That helper calls Python's `input()` by default and prints the prompt to the current stdout (`p2_bench.py:583-611`). The CLI does not create a separate stdin pipe, replace `sys.stdin`, or launch the parent coordinator as a background process. Thus the coordinator reads the standard input inherited from the shell that starts the Python CLI.

After parent approval, the coordinator requests per-run confirmation in its own process (`p2_bench.py:2232`). That helper reads `sys.__stdin__`, requires `isatty() is True`, and compares the entered line exactly (`p2_bench.py:688-726`). The supervised worker is then launched with `inherit_stdin=False` (`p2_bench.py:2250`); the supervisor configures child stdin as `DEVNULL` (`src/schememmatch/process_telemetry.py:917`). The worker validates the run-bound confirmation artifact before its `_load_discovery_inputs()` call. This keeps owner input in the foreground coordinator rather than asking a nested worker to read the console.

## EOF cause and confidence

In the earlier Sprint 13 attempt, `exec_command(tty=True)` returned a session with the coordinator visibly paused at the parent prompt. No owner line was delivered. After waiting, the agent stopped the session with a control character; the process returned `EOFError` from the parent prompt and created failure staging with zero completed runs. No worker directory or worker artifacts were created. This sequence supports the conclusion that the session was closed/interrupted without an owner response. It does not establish what would happen if that PTY were left open indefinitely, and it does not constitute a native PowerShell owner-input test.

The synthetic PTY check observed `sys.stdin.isatty() == True`; it then read `SYNTHETIC_ONLY_CONFIRMATION` after the test harness explicitly sent that value. So the PTY's terminal flag alone was not the missing property. The missing property was an owner actively supplying input through the same session. A tool-created PTY can appear interactive to Python while still having no human typing into it.

### Determination

- **Established:** the Sprint 13 coordinator reached `input()` and did not receive a parent approval line; it then recorded `EOFError` after the agent stopped the session.
- **Strongly supported:** this was caused by the agent-managed session not being owner-operated, followed by session interruption, rather than by a malformed parent phrase or a Python input parsing defect.
- **Not established:** whether native PowerShell/Windows Terminal works when the project owner types directly into the foreground prompt. It was not safe or authorized to run a real coordinator solely to test that.

## Confirmation protocol integrity

No approval checks were relaxed.

- Parent approval derives `APPROVE <experiment_id> <receipt_sha256> <ordered_sample_sha256>` and requires exact string equality (`p2_bench.py:498`, `:610-611`). The validated local record binds those values and the frozen configuration digest.
- Per-run confirmation derives `CONFIRM RUN <run_id> <run_configuration_sha256> <receipt_sha256> <ordered_sample_sha256>`. It requires a TTY, removes only one terminal line ending, then compares the full remaining string (`p2_bench.py:626-628`, `:688-726`). The confirmation record is validated against the current frozen config, selected run, receipt, and sample.
- Worker stdin is closed and worker-side record validation and one-time consumption remain in place before project data loading.
- The local confirmation records are consistency attestations, not cryptographic proof of operator identity.

One source-level limitation remains: the parent `request_local_operator_approval()` calls `input()` but does not itself require `sys.stdin.isatty()`. A redirected input stream containing the exact phrase could be accepted. This Sprint did not add a production guard because the immediate failure was the agent-session handoff and the requested preference was an environment-level remedy. The recommended command below must be run in a foreground owner-operated console with no stdin redirection, pipeline, or background launch.

## Synthetic test evidence

Added `test_runner_cli_parent_approval_uses_synthetic_stdin_and_stops_before_worker` to `tests/general_clustering/test_p2_bench_runner.py`. It exercises the real `p2_bench.main()` argument path and real `execute_six_run_experiment()` initialization, provides only fabricated receipt/sample digests and a synthetic input line, then stubs the selected-run function to stop before source identity creation, subprocess launch, or worker access. The test verifies the exact phrase was accepted, only the first run reached the synthetic stop, no worker artifacts were created, and no final experiment directory was published.

An initial test run failed because pytest's temporary directory was on `C:` and the runner correctly rejected the path as outside its repository boundary. The harness was corrected to redirect the coordinator's synthetic output path through the existing path-resolution seam into its temporary fixture. No production path validation was changed.

Exact test commands and results:

```powershell
& .\.venv_kprototypes\Scripts\python.exe -m pytest -q tests/general_clustering/test_p2_bench_runner.py -k 'runner_cli_parent_approval_uses_synthetic_stdin_and_stops_before_worker'
# 1 passed, 139 deselected

& .\.venv_kprototypes\Scripts\python.exe -m pytest -q tests/general_clustering/test_p2_bench_runner.py -k 'local_operator_approval or worker_confirmation or sprint10_run_confirmation'
# 20 passed, 120 deselected
```

A separate disposable PTY probe used `exec_command(tty=True)` to run a minimal Python `input()` prompt. It reported `isatty=True`; after the harness sent the synthetic line `SYNTHETIC_ONLY_CONFIRMATION`, the child printed that exact received line and exited 0. This is process/terminal plumbing evidence only and did not use an approval phrase or project data. The full combined suite was not rerun for Sprint 14.

## Recommended owner-operated launch method

Use a normal, foreground native PowerShell or Windows Terminal opened by the project owner. Do not start the command with `Start-Process`, as a background job, through a pipeline, or with stdin redirected. Keep the terminal open and personally type each exact phrase shown by the running coordinator. If the prompt is not readable or input is unavailable, stop rather than retrying through an agent-managed PTY.

After a fresh prelaunch check and any separately required execution authorization, the exact command is:

```powershell
Set-Location -LiteralPath 'D:\Unsupervised'
& '.\.venv_kprototypes\Scripts\python.exe' '.\scripts\experiments\general_clustering\run_stage4b_p2_bench.py' --execute --config '.\configs\general_clustering\stage4b_phase2\p2_pilot_v1.json' --sample-anchor-receipt-sha256 '9f40e4444452a76ca98e30169fb85e17358e289b49b622bea5cade92a1220299' --sample-source in_memory
```

The command is documented, not executed in Sprint 14. At the parent prompt, type the exact `APPROVE ...` line the process displays. At each per-run prompt, type the exact `CONFIRM RUN ...` line displayed by that coordinator process; do not copy digests from old reports. A phrase must not be relayed or supplied by an agent. If any prompt receives EOF, is interrupted, or fails exact comparison, preserve staging and stop.

## Preservation and boundaries

- Branch and HEAD before/after: `master` / `ff3c0fa455ef82cc821d4e6da31024228e65464b`.
- Existing tracked modifications and untracked work remain present. No staging or commit occurred.
- Existing Sprint 10, Sprint 12, and Sprint 13 failure staging directories were not modified or removed.
- Sprint 14 changed one synthetic test file and created this report; no production source was changed.
- No real coordinator or worker was launched in Sprint 14. No Discovery feature rows were read; no gamma or K-Prototypes operation was performed.
