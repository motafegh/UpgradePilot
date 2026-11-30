# Qualify an ordinary investigation from a clean checkout

November 30, 2026. Continued the [engineering pilot review](2026-11-30_engineering-pilot-closure-review.md) from `87da38ba`. This slice covers the existing ordinary CLI from installation through investigation, saving, evidence inspection and recovery. Ali's doing-only cadence places learning and ownership assessment in the parallel track. The affected product behavior is the report display.

The anonymous preflight returned HTTP 200 for FalkorDB PR #29 at base `5033cecb19be9dd9393695a41b90c212a70943dd` and head `1f114dc971b29d6b93177c1bf8144078b2b7bb47`. Freeze that identity, pandas 2.2.3 → 3.1.1 and `requirements.txt` for the comparison. The reviewer exercise uses a new public observation. The original held-out report remains the historical reference. [Frozen historical rubric](2026-11-29_b5_falkordb-held-out-case.md#acceptance-criteria-frozen-before-the-report)

Use a clean source snapshot and a fresh non-editable installation, with anonymous provider acquisition and a 120-second outer investigation deadline. Compare the saved base/head and exact release versions. Check the recorded CI outcome, release facts, uncertainty, multiline command fidelity and action, then reopen and inspect the saved result with networking disabled. For a controlled acquisition stop, repeat with networking disabled and a separate save path. Expect exit 3 and no new report, then recover the previously saved report offline. Record any provider unavailability or revision drift as an outcome. Preserve the existing report encoding and inert display of untrusted characters.

## Command display correction

The existing assessment formatter already renders explicit LF as indented continuation lines before the terminal sanitizer runs. The source inventory and the action uncertainty view previously passed a multiline value as a single display line. The sanitizer removed the LF and joined the commands. Renderer 17 reuses the existing continuation format in those views. Nonprinting controls still go through the same final filter, and each continuation has a visible prefix so source text cannot appear as a report heading. Report generation, saved encoding, source identities and the recorded action keep their existing contracts. The regression first reproduced the merged source-inventory value. With the fix it covers both report paths, saved encoding, command boundaries and an attempted heading in untrusted text. [Renderer](../src/upgradepilot/report.py) · [Regression](../tests/test_report.py#L683)

## Installed checkout verification

Cloned product commit `b71d81120425c64be83bb5e991a9e62991419154` into a new directory and installed from that checkout using Python 3.12.3 in a new virtual environment. `pip check` passed. Console and module help matched, and all 124 Python modules installed into the environment matched the checkout bytes. The built wheel SHA-256 was `3b1ae13947bcd3b6341a2dda3ef0500eebca1a102672c0020498b74e47adc50c`. The tested resolver selected requests 2.34.2, packaging 26.4 and PyYAML 6.0.4 under the existing dependency bounds.

| Check | Observed result |
| --- | --- |
| Live public ordinary investigation | Explicit anonymous GitHub and no token in the process environment. The normal CLI returned exit 0 and saved report `53f9de59-7072-4a72-91ba-f15cce00bbb0` at 11:17:04 UTC. The recorded base, head, versions and dependency file matched the frozen comparison. The report showed `abstain`. Ambiguous upstream repository identity left support-drop semantics unevaluated. |
| Job and release answers | Run `42609060595`, attempt 1, job `129132417413` reported failed setup and skipped installation. All 58 proposed files report `>=3.11`, excluding the declared Python 3.9 line. The 42 older files report `>=3.9`. Exact source views `source-4`, `source-11` and `source-13` recovered the job facts, including skipped tests, and both sets of release metadata offline. |
| Controlled stop and recovery | With network access disabled and a different destination, the normal CLI returned exit 3 with `transport_error` before a usable GitHub response. No result or new report was created. The same installed command reopened the successful report and its selected facts with network access disabled and a clean process environment. |
| Command display fidelity | In the live display, its offline reopen and the historical report, both affected views show all three commands on separate lines. The historical output diff changes only those two values and the renderer banner. The two saved files matched their respective digests after recovery. |
| Offline example control | The same installation verified the AV-Tracer archive manifest, reopened the public source-only report and recovered the selected historical job error from the combined Workspace revision with networking disabled. |

New report SHA-256 `20627a7eac3e253d0dfb248c3578de715cb25f98a1b29606b26183ef32fa34d9`. The previously saved report remains at SHA-256 `60ad1f4b6d5115812314bf0ca46dbf6aba2b92f82a584fa81eba353bbc0c0171`. The new investigation used the ordinary client with current public inputs. Its generator version, structured findings, unresolved questions and action match the historical report. The historical report serves as a rendering control and comparison. Request counts and byte totals for the new observation remain unmeasured.

All 49 focused report and CLI tests passed. The full product suite passed all 1,214 tests with zero skips, using the new installed package from the clean checkout as the normal user. The documented source inspection and controlled recovery commands also ran successfully against the new report.

## Disposition

The [ordinary reviewer walkthrough](../README.md#try-the-ordinary-pilot-from-checkout) now covers clean installation, a new public investigation, report inspection, an explicit acquisition stop and offline recovery. It requires normal public provider access for the live step. The existing AV-Tracer archive gives an offline starting point if the provider is unavailable. The new observation repeats the historical answers at the same revisions. The exact original response stream remains a separately qualified local replay.

The engineering pilot now has both a checkout-only live ordinary walkthrough and a checkout-only offline Workspace walkthrough. Independent utility, representative aggregate costs, extended target behavior and Ali's ownership assessment retain separate proof requirements. The next engineering acceptance step is to reconcile the exact delivery revision with hosted verification status and produce the source-linked pilot handoff, including any C1 evidence still open. The two walkthroughs provide the practical entry points for that handoff.

`UP-SKILL:upgradepilot-build-implement` · `UP-SKILL:upgradepilot-working-memory`
