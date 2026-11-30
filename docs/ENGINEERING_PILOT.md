# UpgradePilot engineering pilot handoff

UpgradePilot investigates supported public Python Dependabot updates and produces a report that traces conclusions and open questions to recorded evidence. The installed CLI is read-only toward target repositories. The engineering pilot qualifies named execution and recovery paths. [Product charter](../PROJECT_CHARTER.md) · [C1 closure requirements](../plans/UPGRADEPILOT_90_DAY_PLAN.md#13-c1--hardening-and-ownership)

## Demonstrate the supported product

1. **Generate a report.** Install from the repository and run the [ordinary FalkorDB walkthrough](../README.md#try-the-ordinary-pilot-from-checkout). It pins the PR revisions and uses live public provider data. Locate the exact job's failed setup and skipped installation, then recover the old and new `Requires-Python` file metadata. The CI outcomes describe the recorded job. The release constraints exclude the declared Python 3.9 line if installation uses it.
2. **Exercise a stop and recover.** The walkthrough includes a network-disabled acquisition attempt and an offline open of the saved report. The command below also exercises revision refusal by supplying the recorded base SHA as the expected head. It checks for exit 4 and an absent report. The original expected head remains in the walkthrough for a fresh run.

   ```bash
   pin_check_dir=$(mktemp -d)
   pin_check_code=0
   timeout --kill-after=5s 25s upgradepilot FalkorDB/migrate-neo4j-falkordb 29 \
     --expected-head 5033cecb19be9dd9393695a41b90c212a70943dd \
     --github-auth anonymous --save-report "$pin_check_dir/refused.json" || pin_check_code=$?
   test "$pin_check_code" -eq 4 && test ! -e "$pin_check_dir/refused.json"
   ```

3. **Inspect a saved Workspace.** Open the committed [AV-Tracer captures](../examples/av-tracer/README.md#open-offline). In the source-only revision, `source-29` shows Starlette forwarding the `app` keyword. In the combined revision, `source-48` shows the selected job's historical error. The source comparison describes conditional argument reception. The job excerpt records a scoped observation and leaves loaded-callable identity and causality open.

For an artifact-availability contrast, the OpenCV replay retained the exact package lookup failure and the remaining CI evidence. For a successful CI contrast, the MapProxy replay retained seven scoped command observations across the literal matrix. Spotify exercised an explicitly bounded source-profile stop and preserved its partial result. [OpenCV failure contrast](../working-memory/2026-11-29_release-failure-first-view-build.md) · [MapProxy matrix acceptance](../working-memory/evidence/2026-11-21-matrix-final-acceptance/RESULTS.md) · [Spotify profile comparison](../working-memory/2026-11-27_adapter-call-request-allocation-build.md)

## Trace the implemented architecture

| Responsibility | Runtime path and evidence boundary |
| --- | --- |
| Accept and identify the request | The CLI validates syntax, selects an authentication mode and routes the invocation. The shared input step reads the public PR, checks any supplied expected revisions, then acquires the complete changed-file set. The GitHub client checks exact-head file locators and re-reads identity around the collection. A stopped prefix cannot proceed to dependency analysis. [CLI](../src/upgradepilot/cli.py#L118) · [Shared input step](../src/upgradepilot/investigation_inputs.py#L67) · [GitHub identity checks](../src/upgradepilot/github/pull_request.py#L198) |
| Build scoped evidence | The ordinary orchestrator calls the dependency, CI, package, upstream and target owners as their prerequisites allow. CI preparation connects exact jobs with supported workflow declarations. Release file requirements and published wheel capabilities supply distinct package facts. Missing scope, incompatible format and unavailable evidence can stop particular branches. [Ordinary investigation](../src/upgradepilot/investigation.py#L190) · [CI preparation](../src/upgradepilot/investigation_inputs.py#L91) · [Declared Python evaluator](../src/upgradepilot/impact/artifact_python_compatibility.py) |
| Evaluate and present | Report projection turns typed results into assessments, sources and unknowns. Maintainer action synthesis applies its own evidence requirements and currently provides explained abstention. Conditional support-drop extraction uses the local semantic provider when admitted upstream evidence reaches that branch. [Projection](../src/upgradepilot/report_projection.py#L297) · [Action synthesis](../src/upgradepilot/maintainer_action.py#L79) · [Conditional model evidence](../working-memory/evidence/2026-11-13-cross-profile-activation-matrix/ACTIVATION_MATRIX.md) |
| Preserve and reopen | Explicit saving atomically publishes a validated JSON report to a new path. Offline opening reads the historical report and available retained facts or source text. Current live acquisition is a separate command. [Report storage](../src/upgradepilot/report_file.py#L133) · [Retention and recovery](../README.md#save-and-reopen-a-report) |
| Select source analysis and durable Workspace | The explicit caller/signature routes share the dependency prefix and add bounded source acquisition and analysis. The combined route admits one selected historical job under exact coordinates. An explicitly supplied store retains confirmed immutable revisions and the offline reader opens the selected revision. [Delivery](../src/upgradepilot/caller_signature_delivery.py#L102) · [Source orchestration](../src/upgradepilot/investigation.py#L791) · [Storage ADR](architecture/ADR-0013-versioned-native-reconstruction-and-workspace-checkpoint-storage.md) |

## Claim register and acceptance evidence

| Claim or closure item | Evidence and remaining scope |
| --- | --- |
| Supported-core setup, execution, diagnosis and recovery | The installed FalkorDB exercise proves one clean-checkout public ordinary case, a controlled acquisition stop and offline recovery. The AV-Tracer archive proves offline opening from repository-supplied data. The live exercise depends on provider availability. [Clean-checkout qualification](../working-memory/2026-11-30_clean-checkout-ordinary-qualification.md) |
| Normal, failure, changed and early-stop behavior | Matching revisions led to a report. Incorrect expected base and head stopped the ordinary run. A controlled reread with a moved head stopped after changed-file acquisition. These checks complement the OpenCV release loss and Spotify budget stop. [Revision qualification](../working-memory/2026-11-30_engineering-pilot-handoff.md) |
| Secure configuration and decision authority | The product uses public reads, explicit authentication, bounded response handling and scoped evidence. The current evaluator can abstain with reasons. Target installation, loaded state, application behavior and merge permission require separate evidence. [Security boundary](../SECURITY.md) · [Action specification](specifications/UPGRADEPILOT_MAINTAINER_ACTION_SYNTHESIS_SPECIFICATION.md) |
| Local regression and hosted CI | Both local installation and GitHub Actions verified the delivered pilot. The hosted job tested commit `ff6c7c7e` and passed 1,216 deterministic product tests. [Local receipt](../working-memory/2026-11-30_engineering-pilot-handoff.md) · [Exact hosted receipt](../working-memory/2026-11-30_hosted-engineering-pilot-verification.md) |
| Evaluation and scalability | Case-scoped measurements include a larger completed Pydantic workload and its earlier stops. The installed ordinary path saved one exact lockfile request and 25.3% of decoded bytes in the retained Pydantic replay, with the same structured findings. Independent maintainer benefit, representative cost, ordinary aggregate budget policy and broader mechanism coverage need separate evidence. [B5 evaluation index](../working-memory/2026-11-29_b5-staged-evidence-review.md) · [Installed replay](../working-memory/2026-11-30_ordinary-exact-head-lockfile-reuse.md) |
| Assistance and ownership | Ali directs the product and evidence decisions. Implementation and tests are heavily AI-assisted. The two demos support engineering review. Ali's ability to modify, test, diagnose and defend the flow requires separate learner-owned evidence. [Assistance disclosure](../README.md#for-reviewers-what-this-project-demonstrates) |

Live continuation and current blockers belong in [MEMORY.md](../MEMORY.md).
