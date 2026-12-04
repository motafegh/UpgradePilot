# Close ordinary acquisition and recovery engineering qualification

December 4, 2026. Ali requested the remaining work needed for closure. This review covers the ordinary acquisition and partial-report engineering increment and reconciles the pilot's broader completion obligations. It uses installed product `3e47db193239b4ae7ce2096c5d671a74e96149d8`, which already passed all 1,231 product tests in a clean checkout. [Installed partial delivery](2026-12-04_ordinary-ci-partial-report-build.md) · [Closure receipts](evidence/2026-12-04-ordinary-acquisition-closure/RESULTS.json)

## Live ordinary outcomes

Anonymous preflight screened seven public Dependabot PR identities. The seven captured run inventories had two to four exact-head PR runs and distinct workflow paths within each inventory. Select Freqtrade's direct requirement with three runs and Home Assistant's geopy transition with a main run at attempt 2. Run the installed CLI on both pinned base and head values, under the developer observer's 24-request, 8 MiB per-body, 16 MiB total and 75-second limits. Measure these two attempts separately from screening and from earlier exact Pydantic and small-case replays. [Prior workload comparison](2026-12-04_ordinary-acquisition-and-partial-evidence.md)

| Ordinary live input | Acquisition | Saved outcome |
| --- | --- | --- |
| [Freqtrade PR #13614](https://github.com/freqtrade/freqtrade/pull/13614), `urllib3 2.7.0 → 2.8.0` | 15 GETs, 274,936 decoded bytes, 12.39 process-monotonic seconds | Exit 0. Three attempts supplied 37 jobs, including 35 from the main workflow. Both releases available. Changed-dependency consumption remained unresolved and the action was `abstain`. |
| [Home Assistant PR #187393](https://github.com/home-assistant/core/pull/187393), `geopy 2.3.0 → 2.5.0` | Seven GETs, 113,309 decoded bytes, 12.74 process-monotonic seconds | Actual HTTP 502 on GET 5 while listing CI run `39313712222`, attempt 2. Exit 3 with a saved report, the exact transition and two subsequent live PyPI release responses. CI acquisition failed, runtime remained unevaluated and the action was `abstain`. |

Both reports reopened and both recorded request sequences replayed offline with verified body hashes, equal structured content after removing generated identifiers and observation timestamps, and their original exit codes. The Home Assistant observation demonstrates the full deployed partial-report composition against an actual provider failure and real follow-on package responses. The observed live fan-out stays within the bounded case sample. It provides limited evidence about cost across projects and no inference about provider error frequency.

## Controlled fan-out and budget disposition

Replay retained FalkorDB PR and release inputs with authored workflow run and job selections through the installed ordinary product. A diagnostic request meter denied the next GitHub request after 50 successful requests and raised a scoped acquisition failure. This tests that GitHub stopping point with independent PyPI reads available. An invocation-wide total cap would also need explicit allocation for later useful work. A separate producer probe reused only successfully acquired workflow text with identical repository, immutable head and path. Each run still acquired and validated its own metadata and attempt job pages. [Existing separate source-profile limits](../src/upgradepilot/caller_signature/acquisition.py#L30)

| Authored workload and mode | Total GETs / GitHub GETs | Completed job observations and report result |
| --- | ---: | --- |
| 20 runs × 201 jobs, installed path | 106 / 104 | 4,020 jobs, evaluated CI and runtime branches, 1,605,497 decoded bytes, exit 0. |
| Same workload, stop after 50 GitHub GETs | 52 / 50 | 3,015 jobs from 15 complete attempts, both release records, CI acquisition failure and exit 3. The next partial job list receives no completed-attempt facts. |
| Same workload, repeat workflow file reuse | 87 / 85 | Same structured report after normalizing generated IDs and times. Eliminating 19 repeated file GETs saves 44,099 decoded bytes. |
| 22 runs × 6 jobs, installed path | 72 / 70 | 132 jobs, evaluated CI and runtime branches, exit 0. |
| Same workload, stop after 50 GitHub GETs | 52 / 50 | All 132 jobs from completed lists and both releases. CI acquisition stopped later in workflow metadata and coverage was unevaluated. Exit 3. |
| Same workload, repeat workflow file reuse | 51 / 49 | Same structured report after normalization. With distinct paths, the probe again made 72 / 70 requests. |

The saved complete and capped stress reports reopened in fresh processes with networking disabled. Both cap controls expose the evidence that survived and the analysis interrupted. The many-attempts control separates receiving a complete raw inventory from completing analysis that needs the workflow sources. Transfer volume, request count and report value vary enough to reject choosing a total limit from these counts alone. Preserve the existing per-response and collection limits and defer a whole-invocation budget pending a real workload that reaches material aggregate pressure. Reopen exact workflow-file reuse if a live case actually repeats validated locators at meaningful cost. The bounded probe establishes an optimization option and no measured live prevalence. [F3 follow-up](../audits/2026-11-21_AUDIT-016_whole-project-product-and-design.md#follow-up-resolution)

## Closure against the project plan

| Responsibility | Disposition |
| --- | --- |
| Ordinary acquisition robustness | Engineering qualification complete for the exercised public PR paths. Earlier work supplies public admission, exact changed-head guards, bounded body reads and decoder checks. Current observations add retained live variation, deterministic replay, a real mid-run CI failure, saved partial evidence, offline inspection and a tested stress-limit decision. |
| Engineering pilot setup, routine failure and recovery | The installed ordinary CLI and historical AV-Tracer Workspace have reproducible entry points, scoped evidence, explicit stops, and retained reports. The current build has 1,231 local installed tests. Hosted verification applies to its separately recorded historical revision. |
| Broader evaluation and closure | The project still needs eligible independent reviewers for the usefulness study and Ali-owned evidence of modifying, diagnosing, testing and defending the central flow for complete hardening and ownership closure. The reports support the prepared development comparisons. The experimental CI association rule remains subject to its own evidence requirement. |

The [project stage plan](../plans/UPGRADEPILOT_90_DAY_PLAN.md#9-b3--acquisition-and-replay-robustness), [engineering pilot handoff](../docs/ENGINEERING_PILOT.md), [independent usefulness readiness](2026-11-23_f4-independent-pilot-readiness.md) and [experimental matcher transfer](2026-12-03_ci-step-witness-transfer.md) own the surrounding responsibilities. The local ledgers and scripts are under `/var/tmp/upgradepilot-fanout-closure.mKRXYMmd`. The repository receipt records the input index, reports, measured work and scratch result hashes.

`UP-SKILL:upgradepilot-repository-audit` · `UP-SKILL:upgradepilot-working-memory`
