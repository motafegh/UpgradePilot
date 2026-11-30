# Verify the engineering pilot on GitHub Actions

November 30, 2026. Continued the [engineering pilot handoff](2026-11-30_engineering-pilot-handoff.md) at delivered commit `ff6c7c7e6f99ee6d9b285f318671afaf0af43423`. This verifies the existing manual Product verification workflow on the exact delivered revision. Ali's ownership assessment remains in the parallel learning track.

The public workflow lookup confirmed the workflow was active and found zero runs for the requested SHA. Remote `main` matched the SHA immediately before the single manual dispatch. The repository credential was scoped to that authorized request. GitHub returned HTTP 200 and run `46435530600`. The public run and attempt both identify `ff6c7c7e6f99ee6d9b285f318671afaf0af43423` with event `workflow_dispatch`. [Exact run](https://github.com/motafegh/UpgradePilot/actions/runs/46435530600) · [Dispatch API](https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event)

## Exact hosted result

Run `46435530600`, attempt 1, and job `141906391469` completed successfully on November 30. All recorded job steps passed, including checkout, Python setup, a fresh package installation and dependency check, and both installed CLI entry points. The hosted job log printed the requested SHA and Python 3.12.16. [Job and log](https://github.com/motafegh/UpgradePilot/actions/runs/46435530600/job/141906391469)

| Hosted test step | Result |
| --- | --- |
| Focused investigation composition | 16 tests passed, 0.158 seconds reported by unittest. |
| Full deterministic product regression | 1,216 tests passed, 294.249 seconds reported by unittest. |

A polling response was truncated during execution. The GitHub connector returned the completed run, exact job metadata and test counts. That read retry caused no additional workflow dispatch.

## C1 disposition

The exact delivery revision now has both the [installed local qualification](2026-11-30_engineering-pilot-handoff.md) and hosted verification. The two reviewer walkthroughs, source-linked architecture, claim limits and assistance disclosure remain collected in the [engineering pilot handoff](../docs/ENGINEERING_PILOT.md). This closes the outstanding hosted engineering proof for the delivered revision. Ali's ability to modify, test, diagnose and defend the flow remains a separate C1 ownership obligation. The hosted job used controlled fixtures. Live provider behavior, independent usefulness and aggregate cost have their own evidence.

`UP-SKILL:upgradepilot-working-memory`
