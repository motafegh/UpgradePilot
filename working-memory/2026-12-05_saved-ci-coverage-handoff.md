# Saved-review CI coverage handoff — 2026-12-05

## Concrete gap and contract

Verified starting main `6cd05622be77d99c94978399e3a5ce91a1050a3c`. The existing identity comparison admits a same captured proposal, not equal evidence. The ordinary projection already preserves `ci` and `ci-workflow-*` owner results, `ci-job-instance-*` correspondence records, reported attempt facts, workflow locators and recorded unknowns. A fabricated two-instance matrix demonstrates that two captures can both report `supported_runtime_correlated` while one associates the Windows job and the other records `runtime_job_evidence_missing`. Existing individual reopen requires manual reconciliation.

New `upgradepilot --compare-ci-coverage LEFT RIGHT` is a read-only consumer of the existing report schema, not a new evaluator or acquisition. It runs the existing captured proposal gate before CI comparison, requires one exact linked workflow/run/attempt and matching recorded declared instance scope (source index, static job key, kind, expansion slot and full recorded coordinate labels/values), including a matrix instance. It checks owner/source coherence, exact revision locators, reported job inventory closure and job identity/lifecycle fields. It shows each capture's aggregate CI state, recorded CI unknowns if present, action and separate reopen/attempt-facts commands. Only differing declared-job correspondence/lifecycle rows and separately unassigned reported observations are printed; no difference in those fields is not equality of evidence. This is not a whole-CI comparator: no step/command comparison, new association, installed-state inference, evidence transfer, refreshed head, conclusion preference or action grant.

Associated reported outcome, explicit completed/skipped, missing job evidence and unresolved declared/runtime correspondence are distinct. An unassigned skip is not assigned to a declaration from the other capture. Mixed/incomplete/unsupported scope, incompatible job identity, moved/disputed proposal or differing workflow/attempt/declared scope refuse (exit 6); admitted comparison exits 0 independently of observations, conflicting modes exit 2.

## Installed acceptance

Product commit `706cb7b55ac21ce86e4b319529b639345eb1204d` fast-forward pushed to owned main and verified independently via GitHub API. Exact SHA hosted workflow listing returned `total_count: 0`; no hosted pass/failure claimed, no workflow dispatch. Offline wheel build from available local tooling (no index/dependency resolution), final wheel SHA-256 `0797ac3fce71f5feb88514c8f08e29286b3e3231def4eb1fda9b49958e3c4376`. Installed disposable environment: 129 owned modules byte-identical to source, pip check clean.

Network-isolated installed command:
```sh
unshare -Urn sh -c 'ip link set lo up; PYTHONPATH=tests ../ci-handoff-venv/bin/python -m unittest test_report_ci_handoff test_report_identity test_cli test_report_file test_report test_ci_matrix_runtime_association test_ci_matrix_identity test_selected_workflow_workspace test_maintainer_action test_workspace_consumer_access test_workspace_checkpoint_reconstruction -q'
```
183 tests passed in 54.650 seconds including 18 focused new tests (separate focused pass 1.710 seconds). Full suite not rerun. Tests use ordinary projection of fabricated provider observations with mocks and existing inert fixtures, no target execution; comparisons patch live investigation, acquisition, store open, save, socket connect to refuse any call. Included existing Workspace reconstruction/consumer, selected-workflow replay, action and prior report identity tests. No report generator, renderer, Workspace, replay, gate or action implementation changed.

Installed CLI demonstration over disposable fabricated ordinary report pairs (example/project PR 7, base a×40/head b×40, demo 1.0→1.1, exact .github/workflows/ci.yml run 101 attempt 1); both aggregate states `supported_runtime_correlated` in admitted pairs:

| Left / right | Declared package slot 1 (os=Windows) / outcome | Exit |
|---|---|---|
| Associated / missing | job 301 completed/success vs runtime_job_evidence_missing | 0 |
| Missing / skipped | missing vs explicit completed/skipped job 301 | 0 |
| Associated / unassigned skip | missing on right; separate unassigned skipped job 999, origin unresolved | 0 |
| Associated / ambiguous | right correspondence unresolved, jobs 301/999 unassigned | 0 |
| Associated / changed run attempt | incompatible scope | 6 |
| Associated / mixed declarations | unresolved static scope | 6 |
| Associated / moved head | proposal gate refused | 6 |

Other test controls: changed workflow path or coordinates, conflicting job ID, missing attempt facts, inconsistent producer, disputed PR source, unsupported generator, absent CI, corrupt input and mode conflict. Same fields do not prove evidence equality. The initial previously retained FalkorDB generator-11/12 identity pair was checked read-only; both have same proposal but no retained matrix instance records, so second-stage comparison refused. No suitable retained positive claimed and no new acquisition. All eight fabricated report inputs plus both retained inputs verified unchanged by SHA-256; historical output from previous/current installed readers byte-identical for three fabricated controls and both retained reports. Abstain preserved in fixtures. The product does not inspect any unselected revision, modify stores or carry evidence across captures.

Learning and old Codex untouched; work confined to owned disposable checkout and scoped main publication.
