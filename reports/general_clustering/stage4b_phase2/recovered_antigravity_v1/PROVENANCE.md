# Recovered Antigravity Evidence — Provenance (v1)

## 1. Origin

| Item | Value |
|---|---|
| Tool | Google Antigravity (agent IDE) on the source laptop |
| Conversation ID | `5317bd73-75d7-4fb3-809e-2c5f562ae459` |
| Conversation directory | `%USERPROFILE%\.gemini\antigravity\brain\5317bd73-75d7-4fb3-809e-2c5f562ae459\` |
| Conversation database | `%USERPROFILE%\.gemini\antigravity\conversations\5317bd73-75d7-4fb3-809e-2c5f562ae459.db` (SQLite) |
| Primary source log | `%USERPROFILE%\.gemini\antigravity\brain\5317bd73-75d7-4fb3-809e-2c5f562ae459\.system_generated\logs\transcript_full.jsonl` — 723753 bytes, SHA256 `bd979bbd3a537673326b492926d31d93199d2cedc68b8bfcc3b1b0cd1b9547a2` (as read at extraction) |
| Path convention | `%USERPROFILE%` stands for the Windows profile folder of the source-laptop account. The account name is left out on purpose. |
| Extraction time (UTC) | 2026-11-29T17:42:23Z |
| Extraction method | Read-only. Strings were taken directly from the parsed JSON (`tool_calls[].args.CommandLine` for commands, `content` of `PLANNER_RESPONSE` steps for reports) and written as UTF-8 with no added or removed characters. Raw outputs were copied byte-for-byte. Each written file was read back and compared with its source. |
| Execution period of the recovered work | 2026-11-27 00:58–01:25 UTC (06:28–06:55 IST), project at `E:\SchemeMatch-AI`, commit `f37dc02`, interpreter `E:\SchemeMatch-AI\.venv_kprototypes\Scripts\python.exe` (Python 3.11.9) |

Antigravity rewrites this conversation's log files whenever the conversation is opened, so later reads of the live source may produce different hashes. A preserved copy is kept outside Git at `E:\SchemeMatch_transfer\antigravity_export\` together with its own manifest. **The raw transcript and database are deliberately not committed**, because they contain the full conversation, including prompts and local paths.

## 2. Artifact classes

- **Raw console output**: the analysis's own stdout, saved automatically by Antigravity. This is primary evidence.
- **Original inline command**: the exact `run_command` argument the agent executed (`python.exe -c "<code>"`). No `.py` file ever existed for these analyses.
- **AI-generated chat report**: the agent's written answer to the user. It interprets the raw outputs. It was never saved as a file by the analysis itself, and where it differs from the raw output, the raw output wins.

## 3. Index by analysis

| Analysis | Command (step) | Raw output (step) | Chat report (step) |
|---|---|---|---|
| Three-run gamma evaluation and comparison (gm0p5, gm1p0, gm2p0; seed 20261109) | 172 | 173 (+ completion notice) | 179 |
| Three-run artifact integrity recheck | 177 | 178 | (part of 179) |
| Exploratory cluster profiling, gamma 1.0 | 184 | 185 | 189 |
| Original-unit cluster interpretation, gamma 1.0 | 199 | 200 | 201 |
| Peer Group Discovery Architecture Audit | (read-only file and library-source inspection, steps 203–216; not recovered) | — | 217 |
| Inference readiness and categorical coverage audit | 219 | 220 (+ completion notice) | 223 |
| Prediction parity validation (20,000 sample + 463,255 Discovery records) | 219 (same command) | 220 | 223 |

## 4. Raw console outputs

| Repository file | Step | Bytes | SHA256 | Original source | Source SHA256 |
|---|---|---|---|---|---|
| `raw_console_outputs/step173_three_run_gamma_evaluation_stdout.txt` | 173 | 6960 | `a9defa27530190332c3d3e4b3823298ed80b2aae80d5a09248595d0f55d19e5a` | `%USERPROFILE%\.gemini\antigravity\brain\5317bd73-75d7-4fb3-809e-2c5f562ae459\.system_generated\tasks\task-173.log` | `a9defa27530190332c3d3e4b3823298ed80b2aae80d5a09248595d0f55d19e5a` |
| `raw_console_outputs/step178_three_run_artifact_integrity_recheck_output.txt` | 178 | 1371 | `24f677c3abecf44ec560a11df8eef4d5d25c06da2e7c7a4560ad6c8dae7c94cc` | `%USERPROFILE%\.gemini\antigravity\brain\5317bd73-75d7-4fb3-809e-2c5f562ae459\.system_generated\steps\178\output.txt` | `24f677c3abecf44ec560a11df8eef4d5d25c06da2e7c7a4560ad6c8dae7c94cc` |
| `raw_console_outputs/step185_exploratory_profiling_gm1p0_output.txt` *(kept locally and in the Antigravity archive; **not published to GitHub**)* | 185 | 14190 | `53d621d764f304b2d353097aa7a3aef69b14e3c21ddfb87c237e6874bce9f5b9` | `%USERPROFILE%\.gemini\antigravity\brain\5317bd73-75d7-4fb3-809e-2c5f562ae459\.system_generated\steps\185\output.txt` | `53d621d764f304b2d353097aa7a3aef69b14e3c21ddfb87c237e6874bce9f5b9` |
| `raw_console_outputs/step200_original_unit_interpretation_gm1p0_output.txt` | 200 | 5728 | `6e5495fa136e15eb4c0f9a67ba9646730198b677731eb7e6d04e9af6b5a49d53` | `%USERPROFILE%\.gemini\antigravity\brain\5317bd73-75d7-4fb3-809e-2c5f562ae459\.system_generated\steps\200\output.txt` | `6e5495fa136e15eb4c0f9a67ba9646730198b677731eb7e6d04e9af6b5a49d53` |
| `raw_console_outputs/step220_inference_readiness_coverage_prediction_parity_stdout.txt` *(original kept locally and in the Antigravity archive; **published only as the redacted copy in section 9**)* | 220 | 1551 | `dedaa9025a3244fd6b46b211a833cf25037623bbc4aec23f4bbb614c16c08156` | `%USERPROFILE%\.gemini\antigravity\brain\5317bd73-75d7-4fb3-809e-2c5f562ae459\.system_generated\tasks\task-220.log` | `dedaa9025a3244fd6b46b211a833cf25037623bbc4aec23f4bbb614c16c08156` |
| `raw_console_outputs/step173_background_task_completion_notice.json` *(kept locally and in the Antigravity archive; **not published to GitHub**)* | 173 | 15897 | `e95b2599fa3e540396cfdfbdff1067c4ec522a6580e5f9e73cd536e072fad843` | `%USERPROFILE%\.gemini\antigravity\brain\5317bd73-75d7-4fb3-809e-2c5f562ae459\.system_generated\messages\d0d7d32e-7816-4d86-b557-e9dcd8732552.json` | `e95b2599fa3e540396cfdfbdff1067c4ec522a6580e5f9e73cd536e072fad843` |
| `raw_console_outputs/step220_background_task_completion_notice.json` *(kept locally and in the Antigravity archive; **not published to GitHub**)* | 220 | 9072 | `5734baa94bf132382b077cd0961cba861cef4924fc3a31116e86ea79a9e80ac0` | `%USERPROFILE%\.gemini\antigravity\brain\5317bd73-75d7-4fb3-809e-2c5f562ae459\.system_generated\messages\6ea92d5e-e25c-43ad-8068-dd139d29d3fb.json` | `5734baa94bf132382b077cd0961cba861cef4924fc3a31116e86ea79a9e80ac0` |

Files saved by Antigravity as `.log` were renamed to `.txt` because the repository `.gitignore` excludes `*.log`. Their bytes are unchanged, and the original names appear in the source paths above.

## 5. Original inline commands (not executed during recovery)

Location: `scripts/experiments/general_clustering/recovered_antigravity_v1/`

| Repository file | Step | Bytes | SHA256 | Original source | Source SHA256 |
|---|---|---|---|---|---|
| `step172_three_run_gamma_evaluation.command.txt` | 172 | 4821 | `2341bc2c575c684425e34ebf28df720af5adc0c971e033cf21a2417204c3822b` | `%USERPROFILE%\.gemini\antigravity\brain\5317bd73-75d7-4fb3-809e-2c5f562ae459\.system_generated\logs\transcript_full.jsonl → step 172 tool_calls[].args.CommandLine` | (string inside transcript; hash equals file hash) |
| `step177_three_run_artifact_integrity_recheck.command.txt` | 177 | 1034 | `232960026517299757371b209d279519fce5a595001be19380e406207e607d2b` | `%USERPROFILE%\.gemini\antigravity\brain\5317bd73-75d7-4fb3-809e-2c5f562ae459\.system_generated\logs\transcript_full.jsonl → step 177 tool_calls[].args.CommandLine` | (string inside transcript; hash equals file hash) |
| `step184_exploratory_profiling_gm1p0.command.txt` | 184 | 7046 | `2ea41941962579ccc994d76bc010a62f7bf326fe045ec8a84bf33599d7cacc47` | `%USERPROFILE%\.gemini\antigravity\brain\5317bd73-75d7-4fb3-809e-2c5f562ae459\.system_generated\logs\transcript_full.jsonl → step 184 tool_calls[].args.CommandLine` | (string inside transcript; hash equals file hash) |
| `step199_original_unit_interpretation_gm1p0.command.txt` | 199 | 4727 | `dacf68f7bd57fe256d3b28df7f106299988cf2c9f7c34873a481c5bb21628fd3` | `%USERPROFILE%\.gemini\antigravity\brain\5317bd73-75d7-4fb3-809e-2c5f562ae459\.system_generated\logs\transcript_full.jsonl → step 199 tool_calls[].args.CommandLine` | (string inside transcript; hash equals file hash) |
| `step219_inference_readiness_coverage_prediction_parity.command.txt` | 219 | 5207 | `84fadcb1541f6a0a9482c695192aa8597b9a8e9d9870420fe5d4fcae820811b9` | `%USERPROFILE%\.gemini\antigravity\brain\5317bd73-75d7-4fb3-809e-2c5f562ae459\.system_generated\logs\transcript_full.jsonl → step 219 tool_calls[].args.CommandLine` | (string inside transcript; hash equals file hash) |

- **Step 172** — `step172_three_run_gamma_evaluation.command.txt` — created 2026-11-27T00:59:27Z; toolSummary: Validate 3 completed runs and compute comparison metrics; WaitMsBeforeAsync=10000; NotificationTimeoutSeconds=120
- **Step 177** — `step177_three_run_artifact_integrity_recheck.command.txt` — created 2026-11-27T01:00:21Z; toolSummary: Verify run_manifest.json artifacts_sha256 and model_sha256; WaitMsBeforeAsync=8000; NotificationTimeoutSeconds=n/a
- **Step 184** — `step184_exploratory_profiling_gm1p0.command.txt` — created 2026-11-27T01:07:14Z; toolSummary: Run exploratory profiling on Gamma 1.0 run; WaitMsBeforeAsync=10000; NotificationTimeoutSeconds=60
- **Step 199** — `step199_original_unit_interpretation_gm1p0.command.txt` — created 2026-11-27T01:13:37Z; toolSummary: Inverse-transform Gamma 1.0 cluster profiles and analyze employment; WaitMsBeforeAsync=10000; NotificationTimeoutSeconds=60
- **Step 219** — `step219_inference_readiness_coverage_prediction_parity.command.txt` — created 2026-11-27T01:24:54Z; toolSummary: Run read-only inference readiness and prediction parity audit; WaitMsBeforeAsync=10000; NotificationTimeoutSeconds=120

**Wrapper and escaping notes. Nothing was repaired.**
- Each file holds the **entire** `CommandLine` string, including the wrapper `E:\SchemeMatch-AI\.venv_kprototypes\Scripts\python.exe -c "` at the start and the closing `"` at the end. The Python code is the text between those quotes.
- The commands were run through Antigravity's `run_command` tool in PowerShell on Windows 11. A scan of the code between the quotes found no `$`, no backtick and no nested `"`, which are the characters PowerShell would expand or treat as quote boundaries. So the text recorded here is very likely what Python received, but this has not been verified by re-execution.
- Step 219 contains one non-ASCII character (`—`, U+2014). How Windows PowerShell encodes non-ASCII arguments passed to a native program is not recorded, so its exact byte form at run time is uncertain.
- The files use LF line endings, exactly as stored in the transcript. The transcript does not record whether PowerShell passed CRLF or LF.
- Steps 173 and 220 ran as background tasks, and both completion notices record `Command exited with code 0`.
- **Do not run these commands as they are.** They use absolute `E:\` paths. Steps 184 and 199 **write** into `reports/general_clustering/stage4b_phase2/p2_pilot_v1_exploratory_profiling_gm1p0/` and `..._original_unit_interpretation_gm1p0/` and would overwrite the saved outputs. Converting any of them into a maintained script needs a separate, reviewed change.

## 6. AI-generated chat reports (verbatim, conclusions unedited)

| Repository file | Step | Bytes | SHA256 | Original source | Source SHA256 |
|---|---|---|---|---|---|
| `chat_reports/step179_three_run_gamma_evaluation_report.md` | 179 | 8686 | `f136c1e8df50f01a1c25ecc1ae1939e1afea94b8c856f8e69481b4055f8e6db0` | `%USERPROFILE%\.gemini\antigravity\brain\5317bd73-75d7-4fb3-809e-2c5f562ae459\.system_generated\logs\transcript_full.jsonl → step 179 content` | (string inside transcript; hash equals file hash) |
| `chat_reports/step189_exploratory_cluster_profiling_report_gm1p0.md` *(kept locally and in the Antigravity archive; **not published to GitHub**)* | 189 | 9400 | `01e36ce0787d1acf817f345e282ccbe21a909c2349497564f1e56e25971c2af4` | `%USERPROFILE%\.gemini\antigravity\brain\5317bd73-75d7-4fb3-809e-2c5f562ae459\.system_generated\logs\transcript_full.jsonl → step 189 content` | (string inside transcript; hash equals file hash) |
| `chat_reports/step201_original_unit_cluster_interpretation_gm1p0.md` | 201 | 8610 | `c07ebb64d19e07d7b088d88809a8f018ad3c870d46af974854cb3016b37932dc` | `%USERPROFILE%\.gemini\antigravity\brain\5317bd73-75d7-4fb3-809e-2c5f562ae459\.system_generated\logs\transcript_full.jsonl → step 201 content` | (string inside transcript; hash equals file hash) |
| `chat_reports/step217_peer_group_discovery_architecture_audit_gm1p0.md` | 217 | 9412 | `5aafab24a75e452851201061f895c7a22d508fd5be5ca7592db547dfa099bf08` | `%USERPROFILE%\.gemini\antigravity\brain\5317bd73-75d7-4fb3-809e-2c5f562ae459\.system_generated\logs\transcript_full.jsonl → step 217 content` | (string inside transcript; hash equals file hash) |
| `chat_reports/step223_inference_readiness_category_coverage_audit_gm1p0.md` *(original kept locally and in the Antigravity archive; **published only as the redacted copy in section 9**)* | 223 | 8246 | `04dbcf62d0b63033e2e712b61cb4518cf636934b9016775a3acceced904469c4` | `%USERPROFILE%\.gemini\antigravity\brain\5317bd73-75d7-4fb3-809e-2c5f562ae459\.system_generated\logs\transcript_full.jsonl → step 223 content` | (string inside transcript; hash equals file hash) |

The reports contain `file:///E:/SchemeMatch-AI/...` links that point to the source laptop. They were left unchanged.

## 7. Limitations and missing evidence

1. No original report files exist. The five reports are chat replies, not documents produced by the analyses.
2. The raw output of step 220 has summary results only. It contains per-feature categorical coverage counts (for example, `ownership_form` `OTHER` = 11 records and `nic_section` `D` = 17 records absent from the model vocabulary, `TOTAL_DISCOVERY_RECORDS_AFFECTED: 28 / 463255`), the prototype-integrity checks, and the parity results (`20k_sample_parity_exact: True mismatches: 0`, `463k_full_parity_exact: True mismatches: 0`, smallest margin, `unknown_and_absent_cat_parity: True`). Per-record predictions were not saved. There is no "TASK 2" section in the output.
3. The identifier `ABSENT_FROM_TRAINING_SAMPLE_VOCABULARY` is **not** in any command or raw output. It appears only as a proposed warning name in the chat report (step 223) and in the user's next request (step 224). The identifier `INFERENCE_READINESS` was not found anywhere in the Antigravity data.
4. The evidence behind the architecture audit (step 217), namely repository file reads and `kmodes` `KPrototypes.predict` / `encode_features` source inspection in steps 203–216, was not copied. Only the report was recovered.
5. Steps 184 and 199 created the existing untracked outputs in `p2_pilot_v1_exploratory_profiling_gm1p0/` and `p2_pilot_v1_original_unit_interpretation_gm1p0/`. Those files were not modified by this recovery.
6. The pure-NumPy inference engine was requested at step 224 but never implemented in this conversation.
7. None of the recovered commands was re-executed, so the results have not been independently reproduced.

## 8. Publication exclusions

The files below were recovered and are kept **locally** in this folder and in the private Antigravity archive (`E:\SchemeMatch_transfer\antigravity_export\`), but they are **deliberately not published to GitHub**. Their contents and hashes are unchanged and listed above.

| File | Reason for exclusion |
|---|---|
| `raw_console_outputs/step185_exploratory_profiling_gm1p0_output.txt` | Prints the representative-records table: individual sample positions with their scaled feature values, distances and category labels. This is the same record-level data as the excluded `representative_records.csv`. |
| `chat_reports/step189_exploratory_cluster_profiling_report_gm1p0.md` | Lists individual sample positions with their distances and category labels. |
| `raw_console_outputs/step173_background_task_completion_notice.json` | Contains a source-laptop profile path and an opaque internal Antigravity signature string. Its only unique evidence, `Command exited with code 0`, is recorded in this document. |
| `raw_console_outputs/step220_background_task_completion_notice.json` | Same as above. |
| `../p2_pilot_v1_exploratory_profiling_gm1p0/representative_records.csv` | Record-level representative rows (8 records). It is listed with its SHA256 in `reports/storage_migration/p2_pilot_artifact_manifest_v1.csv` and transferred separately. |

The aggregate profiling outputs and the step 184 command that produced them are still published. Someone with access to the private data can regenerate the excluded material from those.

## 9. Publication-redacted copies

Two recovered files contain an internal Discovery sample row locator: the row index of the near-tie record found by the parity check. The **originals are unchanged**. They are kept locally and in the private Antigravity archive, and they are not published. GitHub receives separate copies that are clearly labelled as redacted.

| Original (not published) | Bytes | SHA256 |
|---|---|---|
| `raw_console_outputs/step220_inference_readiness_coverage_prediction_parity_stdout.txt` | 1551 | `dedaa9025a3244fd6b46b211a833cf25037623bbc4aec23f4bbb614c16c08156` |
| `chat_reports/step223_inference_readiness_category_coverage_audit_gm1p0.md` | 8246 | `04dbcf62d0b63033e2e712b61cb4518cf636934b9016775a3acceced904469c4` |

| Publication copy (published) | Bytes | SHA256 |
|---|---|---|
| `raw_console_outputs/step220_inference_readiness_coverage_prediction_parity_stdout.publication_redacted.txt` | 1818 | `efb6c3986ef811f41e64cc63e4400670a03679ffc54b78da5fe454ff6aa52904` |
| `chat_reports/step223_inference_readiness_category_coverage_audit_gm1p0.publication_redacted.md` | 8520 | `e302a612b5a5f7e0cdb310f761ef1e0be8ff13f8460121a076eb728238adc679` |

Exact changes, and the only ones made:
- **step 220 copy:** one header line was added at the top, and on the `smallest_margin_in_20k` line the values after `sample_idx:` and `pos:` were each replaced with `[REDACTED]`. The margin value `0.00029103142921060865` and every other line are byte-identical, including the CRLF line endings.
- **step 223 copy:** one blockquote label was added at the top, and in the "Near-tie boundary" bullet `sample_row_position = <locator>` was replaced with `sample_row_position = [REDACTED]`. The margin, the agreement statement and all other text are verbatim.

The redaction was checked mechanically. After removing the added label and reversing the single substitution, each copy matches its original exactly. No analytical result, metric or conclusion was changed.
