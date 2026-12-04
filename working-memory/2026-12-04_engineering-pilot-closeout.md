# Reverify the engineering pilot on current main

December 4, 2026. Ali selected the engineering closeout after the [CI evidence opening](2026-12-04_ordinary-ci-evidence-opening.md) shipped. The proof target is `a181c7fe864b7f5a414c88932bf10faf909c7523`. This is a verification continuation under the doing-only cadence. Ownership assessment remains in the parallel learning track. [Engineering handoff](../docs/ENGINEERING_PILOT.md) · [Project stage plan](../plans/UPGRADEPILOT_90_DAY_PLAN.md#13-c1--hardening-and-ownership)

A clean clone and fresh Python 3.12.3 environment installed the exact revision with `pip install .`. The wheel SHA-256 was `487e6250e343106eb95d6f06811fd36f68a04369c61fe0ad0eef3c4a62683457`. `pip check` and installed entry-point help parity passed. All 124 installed product modules matched the checkout. The 22 report tests and 18 focused investigation tests passed. The previous all-1,232 local test receipt covers identical product source and tests at `b6549e50`. The intervening commit changes documentation only.

## Hosted verification

GitHub rejected the first dispatch credential with HTTP 401. The configured Git credential differed and was used for the authorized Actions request. With the workflow confirmed active, exact remote `main` and no existing run for that SHA checked again, it accepted one dispatch. [Run 47385683760](https://github.com/motafegh/UpgradePilot/actions/runs/47385683760) reported the expected head and manual trigger.

Run `47385683760`, attempt 1, and job `145225287582` completed successfully. The job log confirms the exact checkout, Python 3.12.16 and successful installation and dependency check. Both installed CLI entry points passed. The focused step ran 18 tests in 0.172 seconds and the full deterministic suite ran 1,232 tests in 304.794 seconds. GitHub reports success for every job step. [Exact hosted job](https://github.com/motafegh/UpgradePilot/actions/runs/47385683760/job/145225287582)

## Clean-checkout demos

The first anonymous FalkorDB attempt hit GitHub's rate limit on the direct route. The configured route obtained the exact PR and captured job and saved an ordinary report. That report records a PyPI timeout and withholds the release comparison. Its full report and retained job reopened offline. The live and saved renderings differ only in the mode banner and save confirmation. The disconnected start returned exit 3 and the deliberately incorrect expected head returned exit 4. Both used fresh save paths and neither created a report. The README now directs the reader to the current source inventory and explains that a failed release lookup can leave error evidence alongside inspectable CI data.

A separate network-disabled replay used the previous exact FalkorDB ledger. It consumed all nine responses and 267,452 decoded bytes, returned exit 0 and reached `abstain`. A fresh offline reader opened the exact job and both release file inventories from `source-4`, `source-11` and `source-13`. The replay records the declared Python 3.9 exclusion for the proposed release metadata. Scratch outputs, including the live degraded and retained-input reports, are under `/var/tmp/upgradepilot-closeout.2CyO2XDI`. [Retained input qualification](2026-12-04_ordinary-acquisition-and-partial-evidence.md#cost-and-output)

After the anonymous rate-limit reset, the direct route completed the pinned live demo with exit 0 using process-local proxy settings. Report `13582696-2dae-4554-b853-bb9093a580fe` has SHA-256 `8133242ba7a8f935254849418dcb1191a7968a955f67ce74a5157101acc5eb13`. The report retains exact run `42609060595`, attempt 1 and job `129132417413`, failed Python setup and skipped installation, and `abstain`. Its saved body matches the live display apart from mode and save confirmation. All three source commands succeeded offline. The proposed inventory returned 58 `>=3.11` requirements and the old inventory returned 42 `>=3.9` requirements, reproducing the declared Python 3.9 exclusion. The other route timeouts remain results of their own attempts.

The committed AV-Tracer archive and all ten manifest entries matched their digests. Both exact Workspace revisions and their saved reports opened with networking disabled. Both views match through the entire report body. The Workspace adds its confirmed-revision metadata. `source-29` recovered the Starlette `app` argument and `source-48` recovered the recorded unexpected-keyword error. Both captures retain `abstain`. [Archive and exact revisions](../examples/av-tracer/README.md#open-offline)

## Disposition

The hosted suite and clean-checkout demos close the scoped engineering pilot for this source revision. They cover successful, degraded and refused ordinary runs and offline report and Workspace inspection. Independent maintainer usefulness remains open pending eligible reviewers and equivalent source packets. Project-level ownership evidence remains in the separate learning track. Reassess feature work when a real upgrade review exposes a missing fact that would change the finding or next check. [Usefulness protocol](2026-11-23_f4-independent-pilot-readiness.md) · [Task-first reassessment](../plans/PRODUCT_DIRECTION_AND_MAINTAINER_UTILITY_INVESTIGATION_PLAN.md#task-first-reassessment-after-delivered-reports)

`UP-SKILL:upgradepilot-build-implement` · `UP-SKILL:upgradepilot-working-memory`
