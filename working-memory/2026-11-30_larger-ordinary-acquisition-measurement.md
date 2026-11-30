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

## Disposition

This case establishes substantial lockfile transfer before CI completion and a correctly surfaced live provider stop. The complete application workload and evidence yield remain open. Keep current CI page sizing and the ordinary budget unchanged at this evidence horizon. The next comparison should measure the complete same-revision path, including CI, downstream requests and report facts. Any later budget or payload optimization should preserve the exact evidence that justified those reads.

`UP-SKILL:upgradepilot-working-memory`
