# Assemble the engineering pilot handoff and qualify revision refusal

November 30, 2026. Continued from `a0d74bf7` and the [clean-checkout qualification](2026-11-30_clean-checkout-ordinary-qualification.md). The doing-only cadence keeps learner assessment in the parallel track. This pass covers hosted verification reconciliation, the source-linked reviewer handoff, and the existing revision check as a public ordinary CLI input.

The normal live example initially compared revisions only after receiving a report. The existing investigation input owner already checks supplied expected revisions before changed-file reads. The opt-in source profiles use that check. Forward the ordinary CLI's existing flags through the ordinary application, preserve live calls that omit them, and give a mismatch the ordinary response-refusal exit. Offline calls continue to reject the live flags. Check correct, changed and absent guard cases, later identity drift, saved-report recovery and a fresh installed artifact. [Shared input owner](../src/upgradepilot/investigation_inputs.py) · [Previous source-profile proof](2026-11-06_caller-signature-cli-revision-guards_cycle.md)

## Hosted verification reconciliation

GitHub returned zero Product verification runs and zero commit check runs for `a0d74bf769754cb70c13afa64a27328cd666a189`. The latest recorded Product verification run was manual run `36994518662` at `1c371875ffb459ce2e2c9c913a5a87a10a434928` on October 2. Its installed-package and regression job passed, including checkout, installation, both entry points, the focused investigation step and the full deterministic regression step. That run qualifies its own commit. The current workflow uses manual dispatch. Exact delivery hosted evidence remains open. [Historical hosted job](https://github.com/motafegh/UpgradePilot/actions/runs/36994518662/job/110798059667) · [Current verification workflow](../.github/workflows/product-verification.yml)

The local workflow preflight confirmed the manual trigger, read-only contents permission and immutable action pins. Both installed entry points were also checked outside the checkout, matching the hosted job's working-directory boundary.

## Ordinary revision guard delivery

The ordinary application now forwards the CLI's optional `--expected-base` and `--expected-head` flags into the same dependency input check as the explicit source profiles. The parser accepts and normalizes existing 40- or 64-character Git object IDs. A typed refusal reaches exit 4 on the ordinary route. The source-profile delivery preserves its existing exit and public reason. After the first observation matches, the GitHub changed-file reader still checks candidate locators and the final base/head/count observation. This keeps the initial expected-revision comparison and the in-flight consistency check effective at their respective points. [CLI](../src/upgradepilot/cli.py#L118) · [Application](../src/upgradepilot/investigation.py#L190) · [GitHub reader](../src/upgradepilot/github/pull_request.py#L198)

Built and installed product commit `7e789003a6f29857eb6c236866a2e15425f07b0e` from a fresh checkout with Python 3.12.3. All 124 installed modules matched the checkout bytes. Dependency consistency and entry-point parity passed. The wheel SHA-256 was `163e1b615b4143f9e4b5a99ce33d6411311ba30788a30aa5faa496ef5321789d`.

| Check | Result |
| --- | --- |
| Matching live ordinary run | Anonymous FalkorDB PR #29 with the expected SHA pair produced a saved report. Its identity, findings, unresolved questions and action matched the previous unguarded live observation. |
| Independent base and head mismatch | Each live invocation supplied the other revision as an incorrect guard. Both returned exit 4. Neither printed an action or created a report. Controlled CLI tests established precisely one PR observation for each mismatch, with no changed-file request. |
| Later identity drift | The controlled CLI test matched both initial guards, collected one changed file, and received an updated head on the reread. It made exactly three expected calls and returned exit 4 without an action or report. The base control also verifies uppercase normalization. |
| Offline recovery | The matching report reopened in a process with networking disabled. The selected job recovered failed setup and skipped install, and the release views recovered all 58 proposed `>=3.11` and 42 old `>=3.9` declarations. The saved report SHA-256 remained `66a7c3fe95e3c58ab65828baea37793eb8dd504e5e5186885f06aa198d323347`. |
| Public Workspace control | The installed reader verified the archive manifest and recovered the two documented AV-Tracer sources from the exact committed Workspace revisions offline. |

The focused CLI suite passed 20 tests, the investigation suite passed 16, and the source-profile delivery suite passed 36. The first installed full-suite run found two authentication tests asserting the old internal call signature. Test commit `ff716a97` updates those assertions to check both optional guard values explicitly, alongside the original token behavior. All eight focused authentication tests passed after the correction. The installed product source is identical across those two commits. Existing unguarded calls and offline flag rejection remain covered. The live request sequence was not instrumented. Request-count claims for refusal apply to the controlled CLI tests.

The standard installed-suite rerun at `ff716a97` passed all 1,216 product tests with zero skips. The copy-paste revision refusal example in the handoff also ran successfully from the installed CLI.

## C1 engineering evidence and handoff

The [engineering pilot handoff](../docs/ENGINEERING_PILOT.md) now supplies the C1 reviewer demonstration, implemented architecture trace and supported claim register from a single entry point. The demonstrated paths cover matching revisions, expected-revision mismatch, in-flight head drift, local diagnosis, JSON recovery and selected Workspace recovery. The repository documentation also points to secure configuration, tests and CI, contribution disclosure, and portfolio evidence. Ali's ownership assessment remains open, and the exact delivery hosted run remains the CI evidence gap. Independent maintainer usefulness and a representative ordinary acquisition budget remain separate qualification work.

`UP-SKILL:upgradepilot-repository-audit` · `UP-SKILL:upgradepilot-build-implement` · `UP-SKILL:upgradepilot-working-memory`
