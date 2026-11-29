# Compare a first view for FalkorDB’s reported CI steps

November 30, 2026. Continued the [declared Python release compatibility build](2026-11-29_declared-python-release-compatibility-build.md) at `01f437c7`. Ali's doing-only workflow keeps the learning and ownership work in the parallel track. Follow the [same-saved-evidence comparison](../plans/MAINTAINER_REPORT_PRESERVATION_AND_USEFULNESS_EVALUATION_PLAN.md#first-view-comparison-on-saved-reports) using a previously exposed engineering evaluator.

## Task and comparison criteria

For FalkorDB PR #29, identify the exact recorded run, attempt and job, the failed step, and the following reported skipped step. Then distinguish these observations from the declared Python compatibility finding. Each view must preserve the analyzed revisions, recorded action and original source access. The runner's annotation remains separate. A step label must retain its status as GitHub-reported display text. A claim about command execution, a causal link between steps or the unavailable runner version would exceed the saved step evidence.

Compare the installed offline view with a plain-text sketch over the same saved report. Check location, the source opens needed to identify the pair, retained detail and scoped uncertainty. Contrast current retained MapProxy and ApplyPilot reports, OpenCV's absent CI execution records, the historical server-nexe saved report and AV-Tracer's selected CI-log route. Use the saved Python-compatibility report for the main case. Consider an opening only when the recorded scope is one completed failed exact-head attempt containing one completed failed job, with one reported failed step and the immediately following numbered step explicitly skipped. Multiple attempts or jobs require a separately justified selection policy. Retain omissions verbatim when the saved evidence lacks the necessary rows.

## Results

The original saved FalkorDB record matched SHA-256 `0ac4edf0660e1a97572387299384dd4b2af0c3ac91a922dc20187539e6c4ed7f`. The archived PR, run listing and job-list response matched the frozen case digests. The installed Actions client interpreted the captured attempt's job through an isolated HTTP replay. The exact job head, run ID, attempt, numeric job ID and both step rows agree with `workflow_execution` source `source-4`. The saved source is cited by the ordinary CI assessment.

```text
GitHub-reported CI steps
Run 42609060595 attempt 1, job 129132417413 'build-test-lint'
Step 3 'Set up Python': failure
Step 4 'Install dependencies': skipped
Scope: reported step outcomes for this job. Failure cause and dependency command execution require separate evidence.
Inspect the captured attempt with --open-report PATH --show-facts source-4.
```

The ordinary view preserves the compatibility finding in its opening and points to the CI source at line 333 of the full report. Recovering the two reported step outcomes from that view takes one selected-facts open. The sketch places the two outcomes on lines 23 and 24 of the report, immediately before the separate Python compatibility finding. No additional source open is needed to read the two outcomes. The same selected-facts command opens the full job record, including the later skipped test step. Removing the inserted block reproduces the ordinary rendering byte-for-byte. The saved report bytes and `abstain` match across both views. These observations measure information placement and access. Independent maintainer benefit and reading time remain unmeasured.

| Control | Outcome |
| --- | --- |
| MapProxy ordinary report | The one successful attempt contains eight jobs and keeps its existing successful-command opening. |
| ApplyPilot ordinary report | Two failed attempts remain in the report. The sketch makes no choice between them and leaves the individually scoped findings intact. |
| OpenCV | The report retains no exact-head attempt. Its artifact opening and CI scope remain intact. |
| Historical server-nexe | The older report retains a successful run without saved individual step rows and opens with its original presentation. |
| AV-Tracer combined profile | The selected historical log and source evidence keep their existing opening. |

All five controls retain byte-identical rendered text and saved inputs. Eleven altered typed controls withheld the candidate for missing steps, a different job head or run, an incomplete job, a second job, duplicate step numbering, multiple failures, an absent or successful following step, a different run head, and a successful run. All 47 existing focused installed tests for report rendering, report-file handling, investigation and CI integration passed.

## Implementation disposition

The complete input already reaches report projection as typed `WorkflowRun`, `WorkflowJob` and `WorkflowStep` data. The saved `job_*_reported_steps` value is a human-formatted string of quoted provider fields. It is suitable for the current full facts viewer. For the compact opening, add a bounded structured summary under the existing `workflow_execution` source while projection still owns the typed inputs. Preserve the exact run, attempt, job, step numbers, labels and statuses. Make the summary conditional on retained step evidence and account for it under the existing step-detail budget. Keep the ordinary first-view selection narrow and preserve the selected-facts path for historical reports. [Typed CI projection](../src/upgradepilot/report_projection.py#L479) · [Saved facts renderer](../src/upgradepilot/report.py#L907)

This is a presentation of reported outcomes. FalkorDB's annotation that Python 3.9 was unavailable for the runner still requires its separate source. The existing unknown about static command correlation and the recorded action retain their scope. Future Build proof should replay the installed ordinary case, check the saved opening and full step viewer, and preserve successful, ambiguous, missing and budget-omitted controls. The exposed comparison supports that bounded Build selection.

`UP-SKILL:upgradepilot-repository-audit` · `UP-SKILL:upgradepilot-working-memory`
