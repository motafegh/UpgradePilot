# Distribution-family Python support — December 5, 2026

## Scope and gap

Starting main: `fb35b7d5d1b897dd5dc9ef58d6d998bd84f42221`. The prior ordinary report already compared the declared Python line against published Requires-Python metadata. It did not give a reviewer the separate wheel and source-distribution relationships, their constraint groups and provenance. A maintainer can now decide whether a source-build investigation could even address the *published Python floor*, independently of wheel-tag applicability. This does not admit an actual source build, executable artifact selection, runtime interpreter compatibility, observed installation, solver outcome, failure cause or maintainer advice.

The implemented change uses the existing Python specifier evaluator, matched exact release file filename/SHA-256 identity, typed aggregate assessment, and report sources. It groups file-level constraints per family and retains declaration location and exact package release source IDs; it does not acquire any new source or change Workspace, CI observation or action machinery. Historical renderer behavior is preserved. New family reports use generator 9 / renderer 21. Saved-report validation refuses mismatched release role and workflow declaration provenance; digest integrity is not authentication or proof of metadata truth.

- Overlaps: at least one represented file admits some stable patch on the declared line; not all patches/files, not an executable wheel or viable build.
- Excludes: every file of a represented family excludes that stable line.
- Unresolved: sufficient metadata to establish overlap or exclusion is missing, invalid or contradictory, or the supported declared-line interpretation is unavailable. Incomplete or mismatched inventory does not establish absence or exclusion.
- Absent: complete matched nonempty inventory has no files of that family.

## Retained installed comparison

Pinned public PR: FalkorDB/migrate-neo4j-falkordb #29, base `5033cecb19be9dd9393695a41b90c212a70943dd`, head `1f114dc971b29d6b93177c1bf8144078b2b7bb47`. Exact workflow `.github/workflows/ci.yml` at head, job `build-test-lint`, setup-python python-version line 22, declared 3.9, dependency path `requirements.txt`. Sources: declaration source-23, exact workflow source-21, proposed metadata source-11, old metadata source-13. CI run 42609060595 attempt 1 job 129132417413 records setup step 3 failure and install step 4 skipped. This is not proof of failure cause.

| Release | Wheels | Source distributions | Requires-Python |
|---|---|---|---|
| 2.2.3 | 41 overlap, 0 exclude, 0 unresolved | 1 overlap, 0 exclude, 0 unresolved | >=3.9 |
| 3.1.1 | 0 overlap, 57 exclude, 0 unresolved | 0 overlap, 1 exclude, 0 unresolved | >=3.11 |

The proposed source distribution exists but its published floor also excludes the declared line. Investigating source build viability under a different Python environment is a distinct question; a source build alone does not remove the published floor. The existing aggregate state `new_exclusion` and recorded `abstain` were unchanged. No independent maintainer usefulness trial is claimed.

Both installed CLI versions used the same retained, previously acquired, public exact response ledger (9 GETs, 267,452 decoded bytes, all body digests checked; index SHA-256 `6d7ed47e14686c020d1fca142a78771cb442bd2a6a591fa82ae2c5b679fd6223`). Replays used a network namespace, mock HTTP adapter and denied socket connection, no external fetch or target execution. Both exited 0. The [owned replay and comparison scripts](evidence/2026-12-05-distribution-family-python/) retain the method, not the raw target responses.

| Installed build | Report ID | Report file SHA-256 |
|---|---|---|
| Baseline | ca34aa71-7383-48a9-b3a5-2e1986e0943f | d5054257b9fdcb69f2617a7a9c0a585f64a843088e98bf7ab2b6fba2d35f6267 |
| Product | 9324adfd-6d3f-4933-8f01-cd97fd86fdd6 | 4edc7c9d3f8309eb50aff8716d1b4da3f1d72cfc58dc901866a7b336a7722e29 |

New ordinary output matches offline reopening apart from mode/save lines. Old report reopening matches byte-for-byte between readers. Comparison verifies all non-family assessments unchanged, existing aggregate facts and state preserved, only new facts on artifact environment/compatibility, identical findings, unknowns and action.

## Tests and publication

The disposable checkout recovered the previously committed, unpublished six-file implementation `f3c34327e1cd0aecf48f1b6d29d0b2ce584c66fa`. Offline wheel build SHA-256 `f5a732fe03c3cc29f171df9db6383f0d44236cf6298fdac001d76a1fdb8a91f0`; 125 installed Python modules byte-match committed source, pip check passed. Earlier focused failure was corrected before this commit (constraint group detail shadowed the aggregate detail). Final results:

- 3 installed evaluator tests, 23 installed report tests, rerun with network namespace disabled: all passed (0.001s / 0.429s).
- Full installed regression suite: 1,258 tests passed in 274.002s.
- Fabricated owned demo fixtures cover split, partial-patch overlap, absent source family, missing, invalid and contradictory constraints, mismatched and duplicate inventory rows, missing/ambiguous declarations, unsupported patch declaration, ordinary-to-saved roundtrip and refused source-role/location substitution. No target package or workflow is executed.
- `git diff HEAD^ HEAD --check` passed, clean commit; ordinary push fast-forward from baseline to product SHA succeeded.
- GitHub branch API confirmed product SHA on main. All-event workflow runs query for exact product SHA returned total_count 0; Product verification is workflow_dispatch only, no hosted execution claimed or triggered. This receipt is documentation only.

No primary checkout, Codex/learning workstream, external target writes, broader acquisition or automatic peer lookup.
