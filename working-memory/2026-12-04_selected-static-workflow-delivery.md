# Explicit exact-head workflow install declaration — product delivery

Date: December 4, 2026. Doing-only engineering continuation; no ownership/learning work.
Entry baseline: `80fdbcc556f71671e4178530e0858b801184895f`.
Product revision: `523bd5b4387fb5932c09458edb3aef5c25e458d6` (includes implementation `395e504ea5f3984da009cfa768fd43144a2702cb` and generator-identity correction). [Prior bounded peer screen](2026-12-04_exact-peer-independent-transfer-screen.md), [engineering closeout](2026-12-04_engineering-pilot-closeout.md), [task-first route](../plans/PRODUCT_DIRECTION_AND_MAINTAINER_UTILITY_INVESTIGATION_PLAN.md#task-first-reassessment-after-delivered-reports).

## Admitted responsibility

Add one optional ordinary-report observation, not a CI coverage or runtime-state candidate. Select exactly one immutable-head workflow file and its static job ID using `--select-workflow PATH --select-workflow-job JOB_ID`. Reuse the explicit selection grammar already used by the sampled-Python route. The existing public PR/base/head and changed-file coherence guards precede the lookup. No directory listing, guessed filename, job search, peer lookup or extra provider family.

The first delivery only reads the selected file when ordinary run inventory completed with no exact-head runs. If actual runs exist, or CI inventory acquisition is unresolved, record the selection and reason without another source read; existing observed/partial CI has precedence. No attempt to bind the selected file to an actual historical job. The admitted form is one changed requirements-file context, one static job without strategy, and one unambiguous pip requirements operand plus bounded known valueless options. Unknown/dynamic arguments, multiple matching declarations, unsupported layouts, missing or mismatched sources, unreadable/ambiguous jobs and nondeclarations refuse rather than guess. The selected original workflow is bounded to 128 KiB. No new dependency or shell parser.

[Shared workflow selection and parser](../src/upgradepilot/github/workflow_definition.py) -> [selected declaration owner](../src/upgradepilot/ci/selected_workflow.py) reuses the provider command parser, dependency package-operation parser and direct-install observer; adds only a stricter literal argument-shape gate for this opt-in (unknown option roles cannot be resolved from a textual `-r` token). [Ordinary application](../src/upgradepilot/investigation.py) retains the selected typed result separately from CI and runtime; [report projection](../src/upgradepilot/report_projection.py), [renderer](../src/upgradepilot/report.py) and [report decoder](../src/upgradepilot/report_file.py) preserve selected source identity, static command occurrence and refusal. The decoder checks source identity, retained digest and declared-state prerequisites without reinterpreting workflow text. This is report delivery only, not a new native Workspace family, replay facility or action evaluator.

Static declaration is not actual checkout identity, shell state, effective installer configuration, executed command, environment, consumption, installed version, resolver outcome, failure cause or security claim. The configured directory is a source-level path interpretation only. Conditions are not evaluated. The existing abstention remains unchanged. Prior saved reports retain their original generator; new unselected ordinary reports remain generator 7, selected reports generator 8, renderer 19. The schema remains 1 with an additive admitted assessment; older readers need not support the new assessment.

## Evidence inputs and installed route

Isolated WSL clone under /tmp/upgradepilot-static-ZEgqe2, detached at exact entry main. The clone was made without hardlinks, then authoritative origin/main fetched and exact entry verified; no change to the primary checkout, active Codex work or learning track. Built owned wheels without network/build isolation using existing setuptools/wheel; installed into separate copies of the qualified closeout venv, with no dependency changes. Final wheel SHA-256 `f90686ff8ea72b2c66dbf6ebdc1cdf706dec05ef0607ee0e937b64f1860eaa13`, pip check passed, 125 installed Python modules byte-matched the final checkout. This is an isolated installed build using qualified dependencies, not a new clean dependency provisioning claim.

The two exact-head workflow texts were re-read via public GitHub connector, matched to the Git blob IDs in the prior screen, and verified in scratch:

| Case and selected job | Exact source | Git blob SHA-1 | UTF-8 bytes / SHA-256 |
|---|---|---|---|
| image-bootstrap #342 / install_and_run | [run-test-suite.yml](https://github.com/hartwork/image-bootstrap/blob/21a4261027cfdf785088662691266c5965910967/.github/workflows/run-test-suite.yml#L21-L28), base `61f325aafa4c243370ee2b397f0c0843c8ab63ff`, head `21a4261027cfdf785088662691266c5965910967` | `5dce566a2915cb4797fd84ea4fa215587eeeaf86` | 1,079 / `baec3671cc892965e23d270dd3458bdf087eeda067c0b2219f0a01854b3c74f7` |
| Tautulli #2059 / check-branch | [pull-requests.yml](https://github.com/Tautulli/Tautulli/blob/92539576f79dea91b066f3aecd8e0ba0d46011f5/.github/workflows/pull-requests.yml), base `fe4fba353e600d45ec30d381f60b68afdc67f8b5`, head `92539576f79dea91b066f3aecd8e0ba0d46011f5` | `58cb4ee4a082dd1f1b21956fa32db8c8bebb8f7c` | 750 / `addb93b0db56d078a6e655474c0890d3a4e1d51d7eb5a443cadafee8fa28782c` |

Both prior PR transitions and absence of matching CI are recorded in the preceding source screen. No third-party code or workflow was executed.

The installed comparison used the final semantic implementation at `395e504e`: actual installed CLI/application/provider path with a narrow transport guard. Only anonymous HTTPS GETs to the two exact PR/changed-files/run-inventory endpoints and two exact urllib3 releases were allowed; 10 attempts per arm, 1 MB decoded per response, 3 MB total, 10-second per request timeout. No POST, model call, target execution, peer read or other request. First arm acquired six real public responses; positive selected arm replayed the same response bodies, adding one controlled GitHub contents envelope around the qualified workflow bytes. Tautulli read its own public PR/files/runs, replayed its PR for the controlled reread and the same exact release responses, and added its own verified source envelope. Replays compare processing over retained evidence and are not fresh PR drift proof. Counts below are decoded response payload bytes, not transfer bytes.

| Installed arm | Reads fulfilled / attempted | Decoded bytes | Exit | Report ID / SHA-256 |
|---|---:|---:|---:|---|
| Image-bootstrap ordinary | 6/6 live | 227,588 | 0 | `58522bb4-bc80-4ae8-890e-26bc22fa77e4` / `1a6afb83ecbc8e3c3b225b61ac0f84b97f729038c79fc92a5ab4c836ff1a47f3` |
| Image-bootstrap selected | 7/7 retained | 229,122 | 0 | `75322dbf-e0d1-44a7-8320-53a90ac45fa2` / `d376b14a2cb279cdef5a86663f7afc7e52324260af84565b35d5ede518bf396a` |
| Tautulli selected refusal | 7/7 (3 live, 4 retained) | 227,301 | 0 | `80896e08-4a7f-4561-84c6-a62fc88c15bd` / `1bc998f68ff2b76394dd9a4be5f2377cf0ccb8e3e4e30c497ae0efe731e30fb7` |

The ordinary image-bootstrap report had no selected declaration. The selected arm preserves the full dependency, CI and runtime assessments and complete action record exactly. It adds:

```text
Declared in workflow
Repository: hartwork/image-bootstrap
Exact head: 21a4261027cfdf785088662691266c5965910967
Workflow path: .github/workflows/run-test-suite.yml
Static job ID: install_and_run
Declared dependency source: requirements.txt
Static step source index (zero-based): 2
YAML run declaration starts at line: 22
Command source order (zero-based): 2
Command rows in run text (zero-based): 2-5
Declared command: pip3 install \\
    |   --disable-pip-version-check \\
    |   --no-warn-script-location \\
    |   -r requirements.txt
Static configured working directory: .
direct_requirements_install_declared
Actual executed command, environment, consumption, installed state and failure cause are not established by this declaration.
```

Source-6 is the retained exact workflow, with locator and digest; source-7 is the producer assessment. The physical command lines are 25-28 of the original YAML. The Tautulli job is a branch-policy check, not an install; its selected report records `unresolved` / `install_declaration_not_observed`, exact path/head/job, and retains the original workflow. All three reports preserve CI `no_successful_ci` / `no_exact_head_workflows`, runtime `no_admitted_candidate`, action `abstain`. Nondeclaration is not a claim no other workflow installs dependencies.

A separate bounded actual live selected ordinary run of image-bootstrap used the same revision guards, no replay substitution, seven successful public GETs / 230,237 decoded bytes, exit 0. The additional source body was 2,649 JSON bytes, decoded workflow matched the qualified Git blob and text digest. Report `84bb3870-9ea9-4099-bb7d-2baa6ba48918`, SHA-256 `d369662ed428c3e8e9a0f7d079da9cd48c5c077029de713fa49a6628263b7268`. It recorded declared, no exact-head CI, no admitted runtime candidate, abstain.

All three paired reports reopened using the installed CLI in an isolated user/network namespace (exit 0); live and saved report bodies equal except mode banner/save acknowledgement. `--show-source source-6` recovered the original exact text bytes. The release-reader at `523bd5b4` subsequently reopened the selected, refusal and live-selected reports and selected source offline, preserving generator 8/renderer 19 and all results; the earlier peer-screen report reopened as generator 7/renderer 19. Scratch reports remain under /tmp/upgradepilot-static-ZEgqe2/final-demo, not committed and not guaranteed durable across host cleanup. Only the version-identity correction and its test assertions differ between the live comparison revision and release revision; no further external reads were needed to validate the correction. The actual comparison script and direct-live script are retained as [bounded evidence tools](evidence/2026-12-04-selected-static-workflow/README.md).

## Acceptance and regression

[12 focused controls](../tests/test_selected_workflow.py) cover exact command location, selection argument validation, no opt-in by default, other job isolation, missing/mismatched sources and acquisition errors, ambiguous context, duplicate declarations in one/multiple steps, dynamic paths, duplicate jobs, matrix strategy, ambiguous option roles, nondeclarations, observed CI and inventory failure refusal, actual CLI save/reopen, unchanged dependency/CI/runtime/action, and refusal of mismatched saved workflow identity/text. Additional fabricated missing and ambiguous reports saved and reopened with exact locator and correct reference-only versus retained-text status; no promoted finding.

The first installed behavior build ran all 1,244 deterministic product tests successfully (274.183s). Advancing generator/renderer identity then exposed two subtest failures in the existing PR-description regression expecting unselected ordinary generator 7; did not relax those tests. The final correction makes generator 8 conditional on selected evidence and preserves generator 7 without selection. The final installed 12 selected controls and 8 PR-description tests passed. Exact final full-suite receipt: 1,244 tests, 271.053 seconds, OK, exit 0 at `523bd5b4387fb5932c09458edb3aef5c25e458d6`. No target execution, package installation from target, model inference, broad discovery, peer check, stable semantics expansion, CI control change or independent usefulness claim. Hosted verification status: GitHub confirmed `main` at the product revision and zero hosted workflow runs for that exact SHA after the push. Product verification is manual-dispatch; no dispatch capability was available in this session. Prior hosted Product verification #19 remains historical proof at `a181c7fe864b7f5a414c88932bf10faf909c7523` (1,232 tests), not proof of this revision.

## Disposition

Delivered only the selected static source observation; no actual consumed-environment transfer was established by this work. Do not admit automatic peer discovery or promote abstention. A future peer check still needs an independently qualified consumed-environment case or a separately admitted static-only question with a concrete next-check benefit. This delivery does not require more engineering-pilot polishing. A narrower selected-source extension when other runs exist or run inventory fails needs a real task and separate proof; it is deliberately not implemented. Separate learner ownership and independent maintainer usefulness remain untouched.

UP-SKILL:upgradepilot-build-implement · UP-SKILL:upgradepilot-working-memory
