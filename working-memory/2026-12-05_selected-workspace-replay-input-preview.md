# Selected Workspace retained replay-input inventory — 2026-12-05

## Scope and decision

Start position and confirmed remote main: `df2073514e3c5e396c6ef49d59596470d237e593`.
This is a narrow Workspace consumer responsibility, not pilot requalification or a new replay executor.

Existing installed `--open-workspace --revision` recovers a historical report and can validate original lifecycle bases using ancestor revisions. The developer-only `tools/prepare_investigator_inputs.py` obtains missing public inputs and emits a new freeze; `tools/capture_report_sources.py` captures inputs without replay acceptance; case/experiment replay scripts are not an installed revision-to-replay contract. `CallerSignatureSources.analysis_input()` and the existing analysis input codec describe a bounded source-analysis input, not a version-bound historical replay contract. Therefore readiness is unestablished even when the typed input is retained.

Ali explicitly authorized the fallback inventory, offline verification and scoped publication, while excluding the separate learning workstream. No new lifecycle authority, resume/replay, schema migration, additional store, provider or target acquisition is introduced.

## Implementation

`upgradepilot --open-workspace PATH --revision REVISION_ID --preview-replay`

The read-only store resolves the one explicit revision identity, refusing ambiguity. It reuses selected native and lifecycle encoded integrity checks and revision digest, but neither traverses lineage history nor validates ancestor lifecycle bases. It returns a restricted inventory, not a usable lifecycle or report. The consumer shares the source-basis decoding path with existing caller/signature reconstruction; the comparison is not reconstructed. The existing typed input codec verifies the catalog, classified module joins and limits and yields the current admitted input digest. Display includes exact target, record IDs/digests, source scope/ref/path/file and content digests, module roles, limits and optional encoded comparison/CI presence. Missing sources and refused integrity are different; no trusted inventory is emitted for corrupt material. A successful preview exit means display delivery, not permission or replay success. Ordinary reopen and existing action remain independent.

## Retained acceptance

Owned checked-in example `examples/av-tracer/av-tracer-pr-11.zip`, SHA-256
`ffb9365e034833ce4ba3cd35be2080b099d331271b76214e241e6d3a8e115990`. All 10 files in its checksum manifest verified. Extracted to a private disposable workspace; no archive change. Exact same historical AV-Tracer PR 11, head `25e7205f39103456e7efbc4e9f503f3debc7b5d8`, httpx 0.25.2 -> 0.28.1:

| Capture | Selected revision | Revision digest | Optional CI diagnostic |
|---|---|---|---|
| Source only | `80a58d494a8c46009aab8dc72b94b447` | `12fb1b5b26ceb1f5ba7b184bc6b064f26da409e2e429573265ac85541b01b42f` | unavailable |
| Source and CI | `b2a491b4b7864342b920fe51a0694f4c` | `0c02614ecb1595d0560a5b3fed7b08044df20a306f29983cf302d6832f48ae73` | encoded retained, not interpreted |

Both have partial acquisition, 24 catalog files, 22 classified modules, and typed input SHA-256 `861588df002850ef0cf9c75a4f9a2d608ae87f0d3569e4aa62dfff82620d77bc`. Both saved report outputs are byte-identical before/after, continue to show abstain and the databases retain their original SHA-256. The final installed wheel reproduced the source-only preview exactly. This is an addressability result, not confirmation of evaluator version, replay readiness, execution, installation or failure cause.

Fabricated controls in existing delivery tests: normal controlled save and cold guarded preview (exact one selected read; no history, report reopen, network or analysis); absent source family and absent revision; valid native-only layout (schema 1) retained source input; fabricated selected digest corruption refused (trigger restored), earlier unrelated revision still opens in preview; conflicting/missing CLI selection refuses. All test sources are harmless owned fixtures; no third-party code or workflows executed.

## Verification and publication

- Product commit `5f28bedf6c0c9bb583ae78b8340db4e1d211d6d9` (seven scoped source/docs/test files). Normal fast-forward push succeeded; GitHub main verified at that exact commit. GitHub Actions exact head query returned `total_count: 0`; product workflow is manually dispatched, not invoked.
- Installed focused controls: 3/3 passed (5.683s), then 3/3 passed (6.048s) after final trailing-blank-line cleanup and exact wheel rebuild; 126 owned Python modules byte-identical to committed source, pip check passed. Final wheel SHA-256 `76cee116fbc6e8293250a4bb998fcb4c6809e6f4d8a3ac4cfc85298dada8e0f1`.
- Full installed deterministic discovery in isolated network namespace: 1,262 discovered in 301.202s, 1,261 passed, one environment skip because namespace UID 0 bypasses filesystem permission control. That single permission test passed separately as ordinary UID in 0.081s: all 1,262 distinct tests passed across runs, not one skip-free run. The discovery wheel precedes only deletion of one blank EOF line in the preview module; final exact wheel focused controls and installed archive parity passed. No failure or errors in final discovery.
- Explicit source/report/ordinary-reopen controls continue to pass. No third-party execution, new acquisition or external target write. No replay was attempted. No primary checkout or learning track changes.

Remaining: no supported saved-revision replay contract; no readiness grant. A later independently accepted contract would need to define required versioned inputs, exact evaluator and limits, execution and authority boundaries. No new scope implied by this receipt.
