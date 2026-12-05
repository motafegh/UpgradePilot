# Saved report selection index — 2026-12-05

## Scope and product contract

Verified starting main `568ba229d43fd57c744c27d82fa95f4d78e1ce2b`. Existing offline commands accepted one report for reopening or exactly two for identity/CI comparison; there was no bounded explicit list for selection before comparison.

New `upgradepilot --index-reports PATH [PATH ...]` admits one explicit list of 1–16 paths, processes each in supplied order using the existing bounded validated read-only report reader, and reports each independently. It displays the admitted exact repository/PR/base/head/transition, recorded action and separate reopen command. The existing CI handoff admission was factored into linked single workflow/attempt and declared-job scope checks, shared by index and existing comparator. A valid workflow/attempt can thus be shown independently of missing or unresolved matrix scope. The index prints the exact workflow/attempt source locators and fact-inspection command where admitted, or an explicit refusal reason without hiding subsequent rows. It never discovers directories, ranks or infers freshness, recommends a pair, establishes pair compatibility, merges evidence, or grants action. No change to report schema, stored bytes, replay or action semantics. Exit 0 means individual admission for all rows, 6 at least one unavailable/refused row, 2 invalid/repeated list or conflicting mode (before reads); no CI result implied.

## Validation and publication

Product commit `60e369ad38a0606024f506a2729712f32847011d` fast-forward pushed and independently verified on owned main; exact SHA Actions listing returned zero runs. No hosted pass/failure claimed or workflow dispatch. Local build used existing tooling, no index/dependency resolution; final wheel SHA-256 `c02dee1ad4d91477f5394eec69c680b02a0c4f7695763493ec2f721af2caa4c6`. Disposable installed environment: 129 owned modules byte-identical with source, pip check clean.

Network-isolated installed regression:
```sh
unshare -Urn sh -c 'ip link set lo up; PYTHONPATH=tests ../report-index-venv/bin/python -m unittest test_report_index test_report_identity test_report_ci_handoff test_cli test_report_file test_report test_selected_workflow_workspace test_maintainer_action test_workspace_consumer_access test_workspace_checkpoint_reconstruction -q'
```
170 tests passed (52.252 s), including 10 new index tests and existing comparison, historical report, Workspace/replay and action controls. Initial focused 40 tests passed before adding two controls; full suite not rerun. Tests use fabricated ordinary producer records and verify exclusively explicit read calls in supplied order, unchanged input bytes, no acquisition/network/save/store open, bound 16 accepted / 17 refused before reading, directory refusal, missing/corrupt/legacy/disputed source, conflicting/multiple attempt and separate absent matrix scope. Two individually admitted reports with matching labels but different coordinates still fail the actual CI gate, so individual admission is not pair admission.

Installed command demonstration (fabricated example/project PR 7, demo 1.0→1.1):

| Supplied row | Proposal | Workflow/attempt | Job scope |
|---|---|---|---|
| associated | a×40/b×40 | ci.yml run 101 attempt 1 | admitted 2 |
| attempt | same captured proposal | run 101 attempt 2 | admitted 2 |
| conflict | same captured proposal | conflicting run locator | not established |
| head | a×40/c×40 | missing | not established |
| corrupt | rejected | not admitted | not admitted |
| mixed | a×40/b×40 | run 101 attempt 1 | unresolved declarations |
| legacy | unsupported generator | not admitted | not admitted |
| absent | unavailable | not admitted | not admitted |

Exit 6; all existing rows shown, no pair recommendation. Eight checked existing fabricated file hashes unchanged (five prior owned fixtures including one additional comparison operand, three new files). Historical reopen output byte-identical for three fabricated and two previously retained reports; prior admitted CI comparison output byte-identical against previous installed product. No target execution or acquisition, no migration, no primary checkout, old Codex or learning changes.
