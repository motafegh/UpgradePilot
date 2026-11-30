# Measure a larger ordinary investigation

November 30, 2026. Continue the [ordinary acquisition cost review](2026-11-22_ordinary-acquisition-cost-review.md) with a live case that has substantially more CI jobs than the 8-job MapProxy matrix control. The earlier 104-request controlled stress run demonstrated amplification. This measurement asks where cost occurs on one larger public workload and which evidence those reads support.

## Case and measurement boundary

Select Pydantic PR #14439, base `534703a871c301c18bbce3e9eb879ee4496e4920`, head `374377a6bc22a062469dc13fa8b2ef77f32bad83`. The screen found one changed `uv.lock`, title filelock 3.32.7 → 4.2.1, three exact-head PR runs and 63 jobs in the main CI run `46273886693`, attempt 2. The screened Freqtrade and glyphsLib alternatives reported 35 and 7 jobs respectively in their observed comparisons. Early urllib preflight reads returned truncated responses on several candidates. A bounded retry with the installed Requests client and explicit identity encoding recovered the screening metadata. Treat screening as separate from product measurements. [PR #14439](https://github.com/pydantic/pydantic/pull/14439) · [Main CI attempt](https://github.com/pydantic/pydantic/actions/runs/46273886693/attempts/2)

Use the installed ordinary CLI's `main` with both revision flags and explicit anonymous authentication. The existing capture observer delegates admitted GETs to the original HTTP adapter and counts decoded bytes consumed by the product. It records attempts and response states, including status-only responses, and keeps raw bodies in an owner-only local directory. The diagnostic admits public GitHub and PyPI reads, caps them at 32 requests, 8 MiB per body and 16 MiB total, and stops on any non-GET or out-of-scope destination. The inner deadline is 120 seconds with a separate 125-second process deadline. These are bounds for this one observation. If the product attempts a model call, preserve the diagnostic stop as an outcome.

The frozen case contract SHA-256 is `f62532ec0cfb8f52a2fc6f0256794a3e1c885765388abfe6e6b2e8ab4cd17f17`. The driver SHA-256 is `ad213a8ef5be9aa2cd9cb19d4f5e92e9da4512a1c37f5de151ab6b709c63709d`. The observer's nine controlled tests passed against the installed package. The first test launch needed the existing `PYTHONPATH=tests` fixture import route. [HTTP source observer](../tools/capture_report_sources.py#L85)

## Live observation

Verified all 124 modules of the installed wheel against the product source at `ff6c7c7e`. The ordinary CLI returned exit 3 with `http_error` at the exact main attempt's jobs endpoint. GitHub responded HTTP 502 to request 7. The earlier requests had finished, and the output contains no saved report or maintainer action. The diagnostic limits were available and the stop came from the provider response. All six completed bodies and the unconsumed error body matched their retained lengths and digests.

| Acquisition already performed | GETs | Consumed decoded bytes |
| --- | ---: | ---: |
| PR observation, changed files and identity reread | 3 | 91,246 |
| Old and new `uv.lock` JSON responses | 2 | 1,627,752 |
| Exact-head workflow-run listing | 1 | 37,998 |
| Main CI attempt jobs response, HTTP 502 | 1 | 0 |
| **Total before exit** | **7** | **1,756,996** |

The observed interval was 17.50 seconds on the process monotonic clock and 18.24 seconds on the same host's wall clock. These intervals include observer overhead and the failed request. The source index SHA-256 is `aca5b91fa8e0529af1765948b6e90c5b0d1274b5dbd756c80f6e3190cb6c3af2`. This is a partial live observation. The original raw evidence remains local.

The two response envelopes carried exact lockfiles of 590,042 and 590,039 source bytes. Together they accounted for 92.64% of the decoded response data consumed. The duplicate PR URL was the first observation and the required consistency reread. The lockfiles were read at distinct revisions. Removing either class of read needs an evidence-equivalence argument. Even before CI jobs, this run consumed about 5.1 times the decoded bytes of the 16-request MapProxy record. [Provider and revision checks](../src/upgradepilot/github/pull_request.py) · [Prior baseline](2026-11-22_ordinary-acquisition-cost-review.md#retained-normal-run-observations)

## Discriminating endpoint checks

Separate diagnostic reads returned HTTP 200 for the exact same `per_page=100&page=1` URL and all 63 jobs in 161,482 decoded bytes. A 25-job page also succeeded and returned 71,407 bytes. The Freqtrade 35-job control succeeded with the normal page setting. The same-page recovery makes a permanent 100-item page failure an unsupported explanation. Reducing the page size would require at least three jobs requests to retrieve all 63 jobs in this attempt. Preserve the original 502 and distinguish the diagnostic responses from the product invocation.

The anonymous quota check returned 12 requests remaining. The expected ordinary prefix, three job pages, three run details and three exact workflow reads require at least 15 GitHub requests, before other possible acquisition. A fresh anonymous run would risk a known avoidable quota stop. The successful endpoint diagnostic justifies one separate successor attempt when enough quota is available. Use the same frozen PR identity and preserve both outcomes. A token-backed run requires explicit scoped approval and an observer that verifies token destination and excludes credentials from capture.

## First observation disposition

This case establishes substantial lockfile transfer before CI completion and a correctly surfaced live provider stop. The complete application workload and evidence yield remain open. Keep current CI page sizing and the ordinary budget unchanged at this evidence horizon. The next comparison should measure the complete same-revision path, including CI, downstream requests and report facts. Any later budget or payload optimization should preserve the exact evidence that justified those reads.

## Same-revision retry and CI capture repair

The quota reset returned 60 anonymous requests. The same contract, driver and 124-module installation ran against the two frozen PR revisions. All 17 GitHub reads completed, including the earlier failing page. The three exact attempts reported 63, 5 and 18 jobs. The product then raised `native_resource_limit` in `ci_inputs` codec 2 before requesting PyPI metadata, saving a report or emitting an action. It consumed 2,940,820 decoded bytes in 23.56 seconds on both recorded clocks. The new ledger SHA-256 is `a6305ae92c2ba0a71cbf1ab5457893a1f4a53a5e6dd9333bba42ed88376e5cd9`.

An offline reproduction checked all 17 bodies against their retained digests, matched the request order and reached the same failure. The rejected encoded record was 5,212,313 bytes and 319,041 structural tokens. Prepared workflows contributed 306,917 tokens, with 197,013 for main CI, 10,416 for Codspeed and 99,488 for third-party tests. Externally acquired JSON response limits and internal typed representation capacity are separate boundaries.

Product commit `8c284d20` gives scoped `ci_inputs` codec 2 a 524,288-token structural ceiling and applies that ceiling symmetrically to encoding and decoding. The existing layout, shared default structural limit, byte and depth guards, and other codecs retain their contracts. The ordinary CLI reports an explicit exit 8 when native material crosses its admitted capacity. The affected CLI, normal codec refusal and scoped capacity controls verify that excess material is rejected before parsing and that old records still decode. An offline prefix replay with the repaired source consumed all 17 retained responses and reached the next expected public request, proposed filelock 4.2.1 metadata. [Codec selection](../src/upgradepilot/workspace/native_codecs.py) · [Bounded parser](../src/upgradepilot/workspace/native_representation.py) · [CLI failure route](../src/upgradepilot/cli.py)

## Completed live measurement on the repaired release

Built and installed `8c284d20e1bc17e13e0e99351a45bf48e72a63e5` from a clean checkout. The wheel SHA-256 was `89ced1cd563d7c4897b5f46216994eae9f0acd6f6eb7b3ca13685da0eadc2497`. Both CLI help entry points matched, `pip check` passed and the same observer verified all 124 product modules. The fresh anonymous attempt had 43 GitHub requests available at preflight. It used the same pinned PR identity, diagnostic limits and capture method. The CLI returned exit 0 and saved the report.

| Acquisition | GETs | Consumed decoded bytes |
| --- | ---: | ---: |
| PR observations, changed files and project metadata | 4 | 104,912 |
| Exact lockfile reads | 3 | 2,441,625 |
| GitHub CI run, job and workflow evidence | 10 | 394,283 |
| PyPI release metadata | 2 | 261,809 |
| PyPI proposed-file provenance | 2 | 19,595 |
| **Completed total** | **21** | **3,222,224** |

All requests completed with HTTP 200. GitHub supplied 17 responses and PyPI supplied four. The capture took 27.13 seconds on the process monotonic clock and 28.08 seconds wall interval, including observer overhead. These are consumed decoded bytes and case intervals. The ledger SHA-256 is `938d0c2c88a524bf08bb95a8a978af62cb27e96e57ce49fbb63901fe422b4c4d`. The preserved report SHA-256 is `ffeac9ffb4cf8300455093117b37346be21f9704532c0ae3e07f25256f9c5a11`.

The report identifies filelock 3.32.7 → 4.2.1 and records `abstain`. It exposes all three job counts through saved facts `source-4`, `source-5` and `source-6`, including 63 jobs for main CI attempt 2. The admitted CI evidence leaves changed-dependency consumption unresolved. Both exact PyPI releases reopen through `source-235` and `source-237`. The report found no bounded published wheel-capability loss. A disagreement between the package repository candidate and provenance publisher left upstream identity unresolved. Upstream Python-support analysis did not activate.

In a network-disabled process, the installed CLI opened the saved report and all five cited facts views. A separate offline replay matched all 21 ordered requests and verified all body digests. The replay report differed only in its ID, generation time and three source observation times. The original saved file digest was preserved. The scoped codec decoded the exact 5,212,313-byte CI material back to all three typed workflow inputs. The general parser still refused it at its 262,144-token ceiling. The committed AV-Tracer historical Workspace also reopened offline and recovered the selected job error.

All 21 CLI tests and 44 native reconstruction tests passed in focused runs. The full clean-checkout suite passed all 1,218 product tests with zero skips using the installed repaired package.

## Cost decision

The repeated head `uv.lock` response had the identical exact locator and body digest at requests 5 and 11. One read served dependency comparison and the other served CI environment preparation. Both base and head lockfiles remain necessary inputs. The initial PR observation and later consistency reread have a mutable identity purpose and remain separate.

A diagnostic replay enabled the repository client's existing exact-file reuse and removed only the duplicated head response from the ledger. It matched the 20 remaining requests, reduced decoded evidence from 3,222,224 to 2,408,351 bytes and preserved the structured report apart from the same five generated or observation fields. This demonstrates an 813,873-byte reduction, or 25.3%, on this captured workload. The live measurement used the current production default.

Select bounded reuse of the already acquired exact head lockfile as the strongest follow-up. Qualify the retention cost and any other affected read paths before applying the optimization to the ordinary product route. This single case supplies no general whole-run threshold or stable page-size failure. Keep the measured CI capacity repair, existing page sizes and provider limits. [Repository exact-file reuse](../src/upgradepilot/github/repository.py) · [CI environment preparation](../src/upgradepilot/investigation_inputs.py)

`UP-SKILL:upgradepilot-build-implement` · `UP-SKILL:upgradepilot-working-memory`
