# Exact peer-pin transfer screen — bounded independent targets

Date: December 4, 2026. Doing-only engineering workstream; separate ownership/learning track untouched.
Baseline: `c58b13d82a01f648eafd5929f7023b2735984a9c`. [Engineering closeout](2026-12-04_engineering-pilot-closeout.md), [design](2026-11-22_exact-peer-pin-conflict-design-review.md), [acquisition proof](2026-11-22_exact-peer-pin-acquisition-proof.md), [task-first gate](../plans/PRODUCT_DIRECTION_AND_MAINTAINER_UTILITY_INVESTIGATION_PLAN.md#task-first-reassessment-after-delivered-reports).

## Decision and frozen boundary

No product implementation admitted. One new source-bound conflict changes a concrete diagnostic question, but none of the three targets establishes actual exact-head CI consumption. The installed ordinary comparator confirms the missing evidence. These are new target cases relative to S017, not independent human usefulness assessment; the assistant knew the general Requests/urllib3 compatibility hypothesis before selection. This is a deliberately conflict-enriched diagnostic sample, not a prevalence estimate.

Before examining candidate outcomes, the chat fixed three distinct public Dependabot PRs for urllib3 1.26.x -> 2.0.x, with Requests as the only nominated peer; no substitutions, no automatic fan-out. Admit a simple unique unconditional exact old/new pin, unchanged exact peer in the same scope, actually consumed environment input when established, and the identified exact peer release's unconditional declaration. Unsupported directives, direct references or unqualified hashed syntax are outside the simple form. Missing scope/run/metadata means unresolved for actual application. A named-edge match is not global consistency. Stop after the three slots and one ordinary installed comparison on the strongest source-bound case; do not extend the sample to find a pass.

Discovery used the GitHub connector's public search endpoint: first query `is:pr author:app/dependabot "Bump urllib3 from 1.26" "to 2.0" in:title created:2023-04-26..2023-06-30` returned zero. Removing author and using `is:pr urllib3 "from 1.26" "to 2.0" in:title created:2023-04-26..2023-06-30` returned 13 non-exact requirement updates. Before inspecting any PR diff, pin, workflow, run or metadata, the title-only query `is:pr urllib3 bump in:title created:2023-04-26..2023-05-10`, sorted created ascending, first 50 results, returned 1,611 search matches in total. Selected the first three distinct repositories with bot author dependabot[bot] and title matching `urllib3 from 1.26.<digits> to 2.0.<digits>`. This produced image-bootstrap #342, Tautulli #2059 and ankatare/envoy #402. The broader search and the old-version compatible control were chosen by the assistant; selection is not blind to the suspected package pair. The three discovery calls were not byte-instrumented.

S017 remains exposed development evidence: old pyee 14.0.0, new 16.0.1, retained Playwright 1.64.1 declaration pyee>=13,<15. One explicit lookup versus 17 automatic attempts (one fulfilled, 16 unresolved). Recorded failed install step and abstention do not identify the historical cause.

## Exact case receipts

All three PR API responses identify dependabot[bot] and one changed file; the changed-files patches confirm a single exact package transition, with two changed hash entries on the Envoy case. For each, the PR and files REST endpoints, base and head file blobs, exact-head Actions runs, exact-head check-runs, workflow directory and one relevant workflow were read. Both run and check-run collections returned zero for each head. This is an absence of available observations, not proof no CI ran.

| Case | Exact base -> head | Source at base/head; blob SHA-1 and decoded bytes | Result |
|---|---|---|---|
| [image-bootstrap #342](https://github.com/hartwork/image-bootstrap/pull/342) | `61f325aafa4c243370ee2b397f0c0843c8ab63ff` -> `21a4261027cfdf785088662691266c5965910967` | [base requirements.txt](https://github.com/hartwork/image-bootstrap/blob/61f325aafa4c243370ee2b397f0c0843c8ab63ff/requirements.txt) `5aadb7cf02560c81dbd809d78c6d6953130aec33` 381 B; [head](https://github.com/hartwork/image-bootstrap/blob/21a4261027cfdf785088662691266c5965910967/requirements.txt) `443e16363eba9ae21095819dea84c6249ccba4f5` 379 B | Requests 2.28.2 line 7 unchanged; urllib3 1.26.15 -> 2.0.0 line 23. Plain pins; declared workflow consumption only. |
| [Tautulli #2059](https://github.com/Tautulli/Tautulli/pull/2059) | `fe4fba353e600d45ec30d381f60b68afdc67f8b5` -> `92539576f79dea91b066f3aecd8e0ba0d46011f5` | [base requirements.txt](https://github.com/Tautulli/Tautulli/blob/fe4fba353e600d45ec30d381f60b68afdc67f8b5/requirements.txt) `49c32ff6e56b51fe562257f17886df120c82a664` 1,152 B; [head](https://github.com/Tautulli/Tautulli/blob/92539576f79dea91b066f3aecd8e0ba0d46011f5/requirements.txt) `36d52e481d6fe480592ff771a0c1302d96fc1e32` 1,150 B | Requests 2.28.2 line 39 unchanged; urllib3 1.26.15 -> 2.0.0 line 49. Direct Git reference line 24 and conditional requirements: unsupported layout, no actual consuming job established. |
| [ankatare/envoy #402](https://github.com/ankatare/envoy/pull/402) | `aac4631c26745de1a39556abc68bd1d3ed95aa2f` -> `d9979e91f0892aa84d6db6e994d071fda15e41c0` | [base tools/dependency/requirements.txt](https://github.com/ankatare/envoy/blob/aac4631c26745de1a39556abc68bd1d3ed95aa2f/tools/dependency/requirements.txt) `9eb48be5c543d8a16a4bab14859541da3c89991d` 13,304 B; [head](https://github.com/ankatare/envoy/blob/d9979e91f0892aa84d6db6e994d071fda15e41c0/tools/dependency/requirements.txt) `6ec2838f6429dee28cbe33c4c243aae0dbdb3eaa` 13,303 B | Requests 2.26.0 line 125 unchanged; urllib3 1.26.7 -> 2.0.0 line 133. Hash continuations outside simple form; consumption not established. |

Exact-head workflow sources inspected:

- [image-bootstrap run-test-suite.yml](https://github.com/hartwork/image-bootstrap/blob/21a4261027cfdf785088662691266c5965910967/.github/workflows/run-test-suite.yml), blob `5dce566a2915cb4797fd84ea4fa215587eeeaf86`, 1,079 bytes. Pull-request/push/schedule workflow, job install_and_run; checkout, declared Python 3.7, step Install test dependencies creates venv and declares pip3 install -r requirements.txt, then pip3 check and freeze comparison. It is an exact-head static command, not the observed executed workflow source or completed job. No claim about actual Python or index.
- [Tautulli pull-requests.yml](https://github.com/Tautulli/Tautulli/blob/92539576f79dea91b066f3aecd8e0ba0d46011f5/.github/workflows/pull-requests.yml), blob `58cb4ee4a082dd1f1b21956fa32db8c8bebb8f7c`, 750 bytes. Branch policy workflow using pull_request_target; no dependency installation shown. Do not equate that workflow with the PR environment.
- [Envoy check-deps.yml](https://github.com/ankatare/envoy/blob/d9979e91f0892aa84d6db6e994d071fda15e41c0/.github/workflows/check-deps.yml), blob `9cdc3508284b923ed78a938e612ee809c8a2a17e`, 1,040 bytes. Scheduled/manual workflow conditional on owner envoyproxy; inspected fork's YAML is not proof of a consuming command or execution. No script execution or transitive script chase.

Exact peer release metadata, anonymous direct HTTPS from WSL using Python stdlib urllib with ProxyHandler({}), one-million-byte read limit and eight-second timeout. Retrieved JSON info.name and info.version and the relevant Requires-Dist edge; no package download or execution:

| Source | HTTP / decoded bytes / raw-body SHA-256 | Declaration |
|---|---|---|
| [Requests 2.28.2](https://pypi.org/pypi/requests/2.28.2/json) | 200 / 16,302 / `a3eed2037d4bdbaa5c805d6c4838dc25b81b4668513689f08ebf38ebb71f9d9d` | info.requires_dist[2] = `urllib3 (<1.27,>=1.21.1)` |
| [Requests 2.26.0](https://pypi.org/pypi/requests/2.26.0/json) | 200 / 16,561 / `a38ac8c874ee9dc2698909287db39f0e35480add493911fa86d479ba17379707` | info.requires_dist[0] = `urllib3 (<1.27,>=1.21.1)` |

The second 2.28.2 nomination reuses the first release observation; two unique successful release reads, one maximum per named peer identity per case. The metadata for the two unsupported layouts was inspected only as a diagnostic contrast, not an eligible product evaluation. Before these successful reads, the web reader could not access either JSON endpoint, and the local sandbox had DNS failure for 2.28.2. These are distinct tool/transport failures, not missing release metadata. Raw responses were not saved; public endpoint, observation and digest are recorded, and re-fetch is not guaranteed byte-identical.

## Ordinary installed baseline and controls

Image-bootstrap was selected as the sole installed comparator after the source screen because only it had a plain pin file and explicit static install command. Used the closeout's existing isolated WSL venv at /var/tmp/upgradepilot-closeout.2CyO2XDI/venv (the closeout records installation at a181c7fe; no new module-by-module install verification here). Did not access the active checkout. From /tmp, env -i, new scratch directory, Python -I, called installed upgradepilot.cli.main with repository, PR, both full expected revisions, --github-auth anonymous and --save-report. An external trial transport guard on requests.adapters.HTTPAdapter.send allowed only HTTPS GET to api.github.com, raw.githubusercontent.com, pypi.org and github.com, max 12 attempts, 1 MB per response, 3 MB total, 10-second request timeout and 55-second shell deadline. It buffered decoded bodies for byte accounting and would refuse local model POSTs. This is an instrumented installed ordinary route, not a pristine uninstrumented timing or a new product feature. No denied request or model invocation occurred.

| Read | Status | Decoded bytes |
|---|---:|---:|
| PR initial | 200 | 40,571 |
| PR files | 200 | 679 |
| PR identity recheck | 200 | 40,571 |
| Exact-head Actions runs | 200 | 36 |
| Proposed urllib3 2.0.0 release | 200 | 51,600 |
| Old urllib3 1.26.15 release | 200 | 94,131 |
| Total | 6 fulfilled / 6 attempted | 227,588 |

Exit 0. Report ID `8847d552-a54a-4e59-a9a0-bbd5e07a581c`, generated 2026-12-04T18:07:37.227782Z, generator 7, renderer 18. Saved report SHA-256 `33747a2bee1483f44fb7bc116daa82e407e7047c5883368978a800b18adb9b20`; scratch path /tmp/upgradepilot-peer-KtwOjN/report.json (not committed; not durable across host cleanup). Offline reopen via unshare -Urn, env -i and the installed --open-report exited 0, same report ID and abstain. It states no_successful_ci/no_exact_head_workflows, no_admitted_candidate for runtime, target environments not established and artifact applicability unresolved. It notes one removed wheel-tag capability and available source distribution. Both urllib3 releases available; upstream unsupported, semantic branch not evaluated. No Requests release or exact-head workflow was acquired by the ordinary route. No installed comparator was run for the two unsupported source layouts.

The installed venv's packaging.Requirement parsed the exact unconditional edge. SpecifierSet.contains returned True for 1.26.15 and 1.26.7, False for 2.0.0. Thus the compatible old-pin control and proposed exclusion are actual predicate checks, not resolver checks. Tautulli and Envoy supply real unsupported controls. Missing actual execution is unresolved for all three; no synthetic extra/marker/missing-metadata test or product regression suite was run in this screen.

## Acquisition accounting

GitHub connector returns decoded content strings; measured UTF-8 bytes of those strings, not raw wire transfer or total connector overhead. Eight reads per case in order below; all fulfilled. PR and files endpoints are /repos/{owner}/{repo}/pulls/{number} and /files?per_page=30. CI inventory /actions/runs?head_sha={head}&per_page=20, check inventory /commits/{head}/check-runs?per_page=20, workflow inventory /contents/.github/workflows?ref={head}. Blob reads use the exact paths/revisions above.

| Case | PR | Files | Head file | Runs | Workflow directory | Workflow file | Checks | Base file | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| image-bootstrap | 40,573 | 679 | 379 | 36 | 10,680 | 1,079 | 33 | 381 | 53,840 |
| Tautulli | 39,870 | 701 | 1,150 | 36 | 8,511 | 750 | 33 | 1,152 | 52,203 |
| Envoy | 39,211 | 1,324 | 13,303 | 36 | 6,221 | 1,040 | 33 | 13,304 | 74,472 |

24 source reads / 180,515 measured bytes; 2 successful unique PyPI reads / 32,863 bytes; 6 installed baseline reads / 227,588 bytes. Total measured successful comparison reads 32 / 440,966 bytes. Three title-discovery reads and three unsuccessful transport attempts reported separately, no payload measurement for them. Owned-project governance/CI reads, CLI help, offline open and predicate checks excluded. No automatic peer fan-out, target/package execution, target writes, advisory assessment, model calls or user checkout changes.

## Maintainer next-check comparison and disposition

Ordinary image-bootstrap output asks for target environment and artifact applicability; no exact-head job observation. The source-aware explicit peer comparison identifies a more concrete potential incompatibility: **before investigating wheel fallback, inspect whether the intended install really consumes the unchanged Requests 2.28.2 alongside urllib3 2.0.0 under the declared package source; check the named constraint in actual resolver/install evidence if available, or consider changing the co-pin pair rather than only the urllib3 pin.** This is a diagnostic next observation, not an authorized product action. Old pin matches this edge. No historical run, historical failure cause, installation/resolution result, global environment consistency, security exposure or advice readiness established. Ordinary report remains unchanged and abstains. Tautulli/Envoy do not supply defensible execution-scope transfer.

Source evidence is independently inspectable but author-side usefulness only. Build acceptance: **not met**, 0/3 exact executed-consumption admissions; one conditional source-bound result and two unsupported layouts. Automatic nomination remains deferred. No product, tests, CI controls or stable specification changes. Do not resume unbounded peer search.

Substantive next direction: qualify an explicitly selected exact-head workflow static-consumption witness for ordinary reports with no exact-head job evidence, using the retained image-bootstrap source and Tautulli branch-only workflow as a refusal contrast, not new PR discovery. Compare to the installed baseline; keep exact source locator, command/workdir and declared-vs-executed distinction visible, never promote runtime or action. Inspect existing CI/static parser and explicit selected-workflow ownership first; only propose a bounded design if the existing path cannot deliver it. This addresses the earliest missing evidence producer revealed here and is independently useful even without peer checks. No broader automatic source scan, no implementation admission in this record.

Hosted Product verification #19 [run 47385683760](https://github.com/motafegh/UpgradePilot/actions/runs/47385683760), attempt 1, completed success on a181c7fe864b7f5a414c88932bf10faf909c7523 (closeout reports 1,232 tests); verified run metadata during this screen. That is not CI for c58b13d or for this documentation increment. No new hosted dispatch or full test run. Source screen and report reopening/predicate checks are the acceptance actually performed.

UP-SKILL:upgradepilot-working-memory
