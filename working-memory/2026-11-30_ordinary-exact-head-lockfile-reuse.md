# Reuse the exact head lockfile in ordinary CI preparation

November 30, 2026. Continue from `ed5bc1ae` and the [completed Pydantic cost measurement](2026-11-30_larger-ordinary-acquisition-measurement.md#cost-decision). Ali's doing-only workflow keeps ownership exercises in the parallel learning track. The measured ordinary trace read the same exact head `uv.lock` twice. The diagnostic replay showed that reusing it removes 813,873 decoded response bytes and preserves the report.

The ordinary dependency analysis can hand off one successful, relevant head lockfile for its CI preparation. The admission already bounds each exact text file to 1,000,000 UTF-8 bytes. Reuse the supplied object only for the same repository, revision and path. Other contexts use their existing acquisition path. This handoff is local to the investigation and uses the exact file already read for analysis. It avoids enabling general repository caching or changing persisted schemas. The two mutable PR identity reads retain their separate consistency purpose. Verify through real dependency extraction and CI preparation, then replay Pydantic and reopen the saved report offline.

## Delivered behavior

The ordinary path requests retention during dependency analysis. The first lockfile yielding a successful file-level transition supplies its exact head object. PR-wide comparison still has to establish a trusted transition before the handoff reaches CI. CI uses the object only for a matching repository, revision and path. Every distinct file keeps its normal read. This applies to one retained object per ordinary investigation and adds no persisted fields. Existing source-profile and bootstrap callers use the default acquisition behavior. [Dependency analysis](../src/upgradepilot/dependency/analysis.py) · [CI source preparation](../src/upgradepilot/investigation_inputs.py) · [Ordinary entry](../src/upgradepilot/investigation.py#L237)

The integration regression uses two exact lockfiles with the same transition, including one in a nested project. Real dependency extraction reads both snapshots for each source. CI reuses the retained root lockfile object and still reads the distinct nested lockfile plus both project manifests. The dependency analysis and investigation suites passed 12 and 17 tests respectively.

## Installed verification

Built product commit `0769dad41f2f21355c421a08c5771c142cefb750` from a clean checkout and installed it in a new Python environment. All 124 product modules matched the checkout bytes. `pip check` and installed console/module help parity passed. Wheel SHA-256 `e6dfa298c307b984434d3310299ca05d9db5f039fc69432a9fd14877009fcbee`.

| Check | Result |
| --- | --- |
| Pinned Pydantic ordinary CLI replay | Reused the original response ledger with only the second byte-identical head-lockfile response removed. In an isolated network namespace, the installed command followed the remaining 20 GETs in order and verified all response bodies. The trace retains both PR reads and reads the base and head lockfiles once each. It exited 0 and saved the report. |
| Evidence equivalence | Structured differences from the live baseline are the new generated report ID and four timestamps. The report preserves exact revisions, filelock 3.32.7 → 4.2.1, unresolved CI consumption and `abstain`. The installed CLI reopened all three saved job counts of 63, 5 and 18 offline. Report SHA-256 `15a2f31486c44d7534ef470c5c27974c1f7d7c9b0f6aec5bea4fc0f8e25773df`. |
| Ordinary requirements control | FalkorDB matched nine ordered requests and 269,073 decoded bytes with the previous structured report. |
| Historical Workspace control | Verified the AV-Tracer archive checksums and reopened the exact combined Workspace revision's selected job source offline. |

The Pydantic ledger moved from 21 requests and 3,222,224 consumed decoded bytes to 20 and 2,408,351. The real production code removes the 813,873-byte duplicate in replay. The replay establishes request and decoded-byte equivalence on these retained inputs. A separate live timing comparison would be necessary to quantify latency or wire savings.

The full clean-checkout suite passed all 1,219 product tests with zero skips using the installed package.

## Disposition

The bounded acquisition follow-up is complete. These results justify the local reuse and keep the existing page sizes and ordinary budget policy. A useful next evidence question is whether the pinned Pydantic jobs consumed filelock through a specific supported CI path. The replay report still leaves consumption unresolved for both workflows with successful jobs. Trace the exact workflow and lock-root selection before choosing among a missing-evidence disposition, a documented coverage boundary or a targeted B4 fix. [Deterministic context plan](../plans/UPGRADEPILOT_90_DAY_PLAN.md#10-b4--deterministic-context-and-decision-support)

`UP-SKILL:upgradepilot-build-implement` · `UP-SKILL:upgradepilot-working-memory`
