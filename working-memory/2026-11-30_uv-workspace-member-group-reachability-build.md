# Implement uv workspace member dependency-group reachability

November 30, 2026. The [qualified design](2026-11-30_uv-workspace-member-group-reachability-design.md) established an affirmative path for Pydantic's lint step using the root manifest and exact lock already in the ordinary CLI inputs. Ali authorized implementing the [bounded plan](../plans/UV_WORKSPACE_MEMBER_GROUP_REACHABILITY_PLAN.md). Continue the doing-only workflow with ownership exercises in the parallel track.

## Delivered behavior

The ordinary CI entry passes the root manifest it already validated alongside the exact lock. The lock parser supplies normalized workspace names from its existing TOML parse, with ambiguous or conflicting manifests unavailable to the fallback. Reachability tries the bound project first. For a workspace-wide sync with one explicit named group, it can use the root manifest's literal member directories and exclusions to find one unambiguous local member corroborated by the lock. Group roots and every edge come from that lock. The graph is parsed once per evaluation, and the bound root and member attempts share the 10,000-visit budget. The member order is deterministic. If a member attempt supplies no unconditional path, the previous bound-root assessment and diagnostics are preserved.

The parser accounts for the `--no-dev` alias when a workspace-wide sync explicitly selects that group. An opaque argument can hide a selection override, so it leaves the member fallback unavailable. The workflow consumer retains the original command occurrence, and the saved consumption detail identifies the member, group and both file paths. Existing witness and detail fields carry the result through the report and native CI codec. [Command selection](../src/upgradepilot/dependency/environment_selection.py) · [Lock admission](../src/upgradepilot/dependency/uv_lock_structure.py) · [Reachability](../src/upgradepilot/dependency/uv_reachability.py) · [CI consumption](../src/upgradepilot/ci/consumption.py)

## Installed verification

Built source commit `cff46ea4a9acbe816662bb05f35d27f15ac2433d` from its Git tree `220132ce911bf88bfa2c7d409c001938a59a2475` and installed the wheel in a fresh Python environment. All 124 installed module files matched the tree. `pip check` and console/module help parity passed. Wheel SHA-256 `5f370c3e88f3e9f84bff80479c58949695db0e2d16bd73c1803f8f3aa17808c9`.

| Check | Result |
| --- | --- |
| Pydantic #14439 ordinary CLI | Matched all 20 ordered GETs and body digests, accounting for 2,408,351 decoded bytes. All five lint variants gained the `pydantic-core` `linting` witness `pre-commit → virtualenv → filelock`. Main and aggregate CI became `supported_not_correlated`. The report reopened offline and displayed the path, command and file basis. |
| Structured comparison | Seven assessments and their corresponding derived records changed. The acquired source records, exact PR revisions, CodSpeed and skipped-workflow outcomes, PyEmscripten conditional facts, runtime dependency-state assessment and action `abstain` were preserved. The reported Lint 3.12 job still has `static_competing_origin_unresolved`. |
| Eligibility and bounds | Focused regressions cover nested workspace roots, a selected group found only in the member, exclusion and unresolved globs, wrong source identity, ambiguous bindings, nonmembers, conditional edges and a shared budget that prevents a later candidate from receiving a fresh search quota. The workflow-level test exercises both dev exclusion spellings and opaque arguments. |
| FalkorDB ordinary control | All nine ordered reads and body digests matched, accounting for 269,073 decoded bytes. The full structured report matched after removing the generated ID and timestamps. |
| Current and historical persistence | Round-tripped the actual Pydantic CI coverage value through native codec v6, retaining all five command/member witnesses. All ten AV-Tracer checksums passed, and its combined Workspace source reopened offline with only the displayed store directory changing. |
| Replay CPU | Three interleaved offline CLI repetitions per wheel. The prior median was 3.4916 CPU seconds and the new median was 3.5281. This small local trace measures replay CPU and leaves production latency across repositories open. |

Pydantic report SHA-256 `a573ca56c149e9996c3cb5c73e402a31dfe952138e581e49df40f94083a86046`. FalkorDB report SHA-256 `09d55bc2f4374ca61e749b13910784a734ff743445cdd9de44faef86726940fe`. All 109 focused checks passed. The full installed suite passed all 1,224 tests with zero skips.

The first broad run reused the replay namespace. Its disabled loopback failed two model-observer tests, and its root identity skipped a permission check. The exported source tree also lacked Git metadata, so a test of the Workspace location guard could not exercise a checkout. The rerun used loopback and regular user permissions. The exact Git tree was attached to the test directory before the standalone and full-run Workspace location checks, which then passed. Retained target evidence replay stayed in its isolated namespace.

The new result makes a specific static path available to maintainers. Installation, exact-job correlation, later use and compatibility require their own evidence. The next useful comparison is whether exact workflow-derived names and reported step evidence can distinguish the lint job from the remaining declared candidates without weakening the current matcher. The two unsupported object-matrix siblings and ambiguity among already expanded candidates both matter. [Pinned Pydantic CI trace](2026-11-30_pydantic-filelock-ci-consumption-trace.md)

`UP-SKILL:upgradepilot-build-implement` · `UP-SKILL:upgradepilot-working-memory`
