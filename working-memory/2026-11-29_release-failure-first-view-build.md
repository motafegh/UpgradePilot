# Surface release acquisition failures in the report opening

November 29, 2026. Continued the [saved-report comparison](2026-11-29_release-failure-first-view-comparison.md) from `5b15117b`. Ali's doing-only instruction keeps the learning and ownership work in its parallel track. This record follows the renderer implementation, installed delivery and preservation checks.

The agreed behavior is a compact summary when the ordinary artifact comparison was unevaluated and an exact required release lookup recorded `acquisition_failed`. The opening should identify the blocked side, the other side's recorded state and the inspectable metadata reference. The renderer consumes the existing report, and the saved record remains the authority for the action and evidence. Compare both OpenCV failure arms with the intact baseline and five historical control renderings, and check the attribution guards at the public rendering boundary.

## Delivered behavior

Renderer 14 adds a block under `Review at a glance` for the two ordinary release-acquisition conditions. A proposed-side failure requires the old release to be unevaluated. An old-side failure requires an available proposed assessment for the exact update. In each condition the failed assessment and its uniquely cited `package_metadata` source must agree with the package and version in the transition. The renderer presents the recorded error detail and cites the inspectable selected facts first. It displays the report's recorded action once in the opening, including when an existing CI block already displays it. The saved schema, report generator and acquisition path retain their existing contracts. [Renderer](../src/upgradepilot/report.py)

## Installed verification

Built the wheel in a fresh temporary environment with Python 3.12.3. The 123 installed product modules matched the candidate files, and `pip check` passed. Wheel SHA-256 was `49c252c7655eef305c1804186494a04b9155bb70590b4f9f4135de4862c0d4ba`.

| Check | Evidence |
| --- | --- |
| OpenCV proposed-side and old-side 429 | The installed CLI ran the ordinary path with the same frozen responses and controlled substitutions as the B5 contrast. Both new and offline openings matched the accepted sketch. Each exact error is at line 22 of the historical reopen, with the other release state and `abstain` visible. Original and newly saved `--show-facts` opened the requested versions through `source-6` and `source-8` respectively. |
| Intact OpenCV | The installed replay preserved the published comparison and unknown target applicability. Across the three OpenCV replays the attempt order, status and consumed bytes matched the previous traces. Report identity, assessments, findings, unknowns, action and source material matched after accounting for generated report IDs and timestamps. |
| Historical saved reports | All seven historical inputs reopened without changing their bytes. The two failure reports matched the prior sketches. The intact OpenCV, MapProxy, Dashboard API and two AV-Tracer control renderings matched their earlier renderings apart from the renderer version banner. |
| CI and package evidence together | An additional MapProxy control replay injected HTTP 429 on the proposed Soup Sieve release request after the exact-head CI capture. The opening kept all seven scoped command observations, the release stop and one recorded `abstain`. It used eight frozen requests. |
| Source attribution and state guards | An altered-record check withheld the block for a wrong version, a source for the other release, ambiguous sources, a different release problem state, missing available proposed evidence and an established artifact comparison. The product regression test verifies both covered transitions through report encoding and reopening and refuses mismatched metadata. |

Replay and reopening ran in an isolated network namespace using retained responses. These checks exercised the installed rendering and report path under controlled failures. The line placement captures the information now visible in the opening. Independent maintainer benefit and occurrence rates under live acquisition remain unmeasured.

All 73 focused pre-install tests passed. The full product suite used the new wheel and the checkout-root test invocation under an unprivileged user. All 1,210 tests passed with zero skips.

`UP-SKILL:upgradepilot-build-implement` · `UP-SKILL:upgradepilot-working-memory`
