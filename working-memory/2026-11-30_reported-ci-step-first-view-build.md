# Deliver reported CI step outcomes in the ordinary opening

November 30, 2026. Continued the [FalkorDB same-evidence comparison](2026-11-30_falkordb-ci-step-first-view-comparison.md) from `5067a236`. Ali authorized the bounded renderer and projection change at the doing-only cadence. Compare the installed FalkorDB replay and offline report with the agreed sketch while preserving the full CI source and the separate Python compatibility result.

## Delivered behavior

Generator 7 selects a failure and adjacent skip from the typed GitHub Actions records at report projection. The selection requires one captured completed failed exact-head PR attempt, one completed failed job, a sole completed failed step, and the next numbered step explicitly marked skipped. It saves two numbers and two reported labels under the existing `workflow_execution` source. Those fields share the step-detail byte budget and have lower retention priority than the full reported rows. [Typed step projection](../src/upgradepilot/report_projection.py#L518)

Renderer 16 verifies the saved attempt and job identities and checks that the summary fields still name matching retained rows. It displays the outcomes in their recorded scope and quotes the reported labels. The full facts viewer, prior report envelope, compatibility finding and action remain available. [Scoped CI opening](../src/upgradepilot/report.py#L235)

## Installed verification

Built and installed a fresh Python 3.12.3 wheel. All 124 installed product modules matched the build snapshot, and `pip check` passed. Wheel SHA-256 was `f81e0520ee533794d3f8b6ff5b386642679edba60677844ea1cc0b8f89d69ca4`. The replay and reopen checks ran with networking isolated.

| Check | Result |
| --- | --- |
| Frozen FalkorDB ordinary CLI | The ordered nine requests, response digests and 269,073 consumed bytes match the previous replay. The live and offline openings match the agreed sketch. Lines 23–24 show `Set up Python` failed and `Install dependencies` skipped for run `42609060595`, attempt `1`, job `129132417413`. |
| Saved provenance and prior product meaning | The four summary fields are the only added source facts. PR identity, CI and compatibility assessments, findings, unknowns and action match the earlier report. `--show-facts source-4` retains the full step rows, including skipped tests. The new report SHA-256 is `60ad1f4b6d5115812314bf0ca46dbf6aba2b92f82a584fa81eba353bbc0c0171`. |
| Missing, ambiguous and oversized step evidence | Controlled installed replays removed step 4, added a second failure, or grew the retained step body past its budget. Each withheld the opening while preserving the release finding and `abstain`. The budget case kept the explicit step-detail omission. The focused budget test also verifies that a tight budget can preserve full step rows while omitting the smaller duplicate summary. |
| Inconsistent saved evidence | Two separately encoded controls changed a saved summary label or replaced the full step rows with an unavailable marker. Both reopened with the existing detailed report output and without the compact CI block. |
| Successful and historical controls | A fresh 16-response MapProxy replay kept its seven successful scoped command observations. FalkorDB's earlier report and the five historical comparison controls preserved their bytes and full rendering apart from the renderer version banner. |

The [original FalkorDB task](2026-11-29_b5_falkordb-held-out-case.md#acceptance-criteria-frozen-before-the-report) now has both core answers in the ordinary opening. The observed job stopped at the recorded setup step and skipped installation. Independently, all proposed pandas files exclude the declared Python 3.9 line. Both findings have source references and `abstain` stays explicit. The specific runner explanation remains attributable to the external annotation. Exact command correlation, effective Python, installation and runtime behavior require their own proof. The case has informed implementation and remains a development qualification for future transfer evaluation.

All 74 focused tests passed. All 1,214 tests in the full installed product suite passed with zero skips under the normal unprivileged checkout-root invocation.

`UP-SKILL:upgradepilot-build-implement` · `UP-SKILL:upgradepilot-working-memory`
