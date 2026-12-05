# Saved-review proposal identity handoff — 2026-12-05

## Decision and scope

Starting main `3f3a1541887030cb80142d57eb6c9457db4220f3` was independently confirmed. The changed-head acquisition contract in `github/pull_request.py` rechecks base/head/count after changed-file acquisition; `investigation_inputs.py` supports a frozen expected base/head. Workspace's `ExactInvestigationTarget` owns repository/PR, base/head, normalized package and exact old/proposed version identity. Ordinary report projection already linked these fields to the PR, dependency producer and admitted file sources; the existing offline reader only opened or inspected one report. The handoff gap was comparing two explicitly selected report files without re-acquiring anything.

New opt-in `upgradepilot --compare-reports LEFT RIGHT` uses the existing validated read-only report reader and exact target type; nothing changes the file format, stored report, ordinary render, action, gates, Workspace storage or replay. Generator versions 7–12 only; it requires supported ordinary Dependabot evidence with complete, consistent linked identity, recognized source format/method and exact revision/path. It checks required requirements/uv.lock source consensus coverage. It does not re-extract pins or authenticate producer claims. A legacy/partial/inconsistent record or unrelated repository/PR is not comparable (exit 6). Same PR with different base/head is distinguishable (exit 0), with both independently admitted transitions shown. Same captured proposal (exit 0) requires agreement of exact target and admitted source paths, not equal observations. No current-head, freshness, authenticity, evidence merge or action grant; conflicting modes exit 2. Repository spelling and raw version strings are preserved, not inferred from names, timestamps or active state. No additional support for arbitrary report generators or Workspace revisions.

## Installed evidence

Product commit `cf468d2f77477bc7a19a50f8b1f77d14006a8ec4` fast-forward pushed to owned main and independently verified via GitHub branch API. At that check the exact SHA's Actions run list returned `total_count: 0`; no hosted pass or failure is claimed. No workflow dispatch. Build used system Python's available local build tooling after copied venv lacked setuptools, using no dependency resolution/index/network; final wheel SHA-256 `41a5617547574064c1321194d63cf17f93354194ef7b5330459c97d12b704182`, installed in disposable report-identity-venv, no broken requirements, 128 owned modules byte-identical to source. Main product source and tests only plus README; no primary checkout, learning or old Codex changes.

Offline command (network namespace isolated, loopback only for owned local tests):

```sh
unshare -Urn sh -c 'ip link set lo up; PYTHONPATH=tests ../report-identity-venv/bin/python -m unittest test_report_identity test_cli test_report_file test_report test_selected_workflow_workspace test_maintainer_action test_workspace_consumer_access test_workspace_checkpoint_reconstruction -q'
```

142 tests passed (50.929s); includes 14 focused new tests. Full suite not rerun. Focused tests used fabricated normal projection and save, patched live acquisition, socket connect, save and store open to refuse any call, asserted unchanged report bytes, preserved abstain, and exercised installed module subprocess, malformed/missing record, moved base/head, mismatched repository/PR, inconsistent dependency transition/source, missing consensus source, legacy generator and argument conflicts. Fixture demonstration used exact requirements route; other recognized ordinary formats reuse the existing dependency producer identity but were not separately positively demonstrated in this milestone.

An additional installed CLI invocation over disposable fabricated ordinary reports produced:

| Pair vs example/project PR 7, base a×40/head b×40/demo 1.0→1.1 | Result | Exit |
|---|---|---|
| Different CI observation, same proposal | same captured proposal | 0 |
| head c×40 | different head/base | 0 |
| PR 8 | identity not established | 6 |
| dependency source missing base SHA | identity not established | 6 |

All five fabricated report file SHA-256 checks unchanged.

Previously retained FalkorDB/migrate-neo4j-falkordb PR 29 ordinary generator-11 and generator-12 reports (minimum-pair-baseline and minimum-pair-demo) compared as same captured proposal: base `5033cecb19be9dd9393695a41b90c212a70943dd`, head `1f114dc971b29d6b93177c1bf8144078b2b7bb47`, pandas 2.2.3→3.1.1. Both have linked exact requirements.txt evidence. These are two report captures from the same previously retained evidence ledger, not independent acquisitions. Both input hashes passed and each historical `--open-report` output was byte-identical between previous/new installed readers. No conclusion transported, no inference about current PR status, no target acquisition or execution.

The maintainer decision enabled is whether the two documents describe the same captured proposal, or must remain separate due to different revisions or unestablished identity. Even same identity permits no automatic evidence transfer. Existing action dispositions remain independently recorded. This is not a new evidence-gap widget, pilot qualification or full Workspace migration.
