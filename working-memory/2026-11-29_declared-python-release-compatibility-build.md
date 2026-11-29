# Deliver declared Python release compatibility in ordinary reports

November 29, 2026. Started from `bce4e779` under the [bounded plan](../plans/DECLARED_PYTHON_RELEASE_COMPATIBILITY_PLAN.md). Ali authorized implementation and verification at the doing-only cadence. The product path binds already-observed PyPI file constraints to the same exact releases and consuming workflow declarations. The proof compares the frozen FalkorDB ordinary run before and after the change, with independent wheel, acquisition, saved-report and uncertainty controls.

## Delivered behavior

The default ordinary release client attaches its existing file-metadata observer. The application binds the observation to the exact release object returned by the client. It reuses the existing static consuming-job association whether or not a wheel-tag loss was found. Comparisons are reused across eligible jobs sharing the same literal Python line, while the report retains the job, workflow, revision and dependency source for each result. [Application composition](../src/upgradepilot/investigation.py#L335)

The artifact evaluator requires a complete nonempty inventory joined by filename and digest. It checks each distinct constraint against the stable Python line and counts overlap, exclusion and unresolved files. A known overlap refutes release-wide exclusion, including on a yanked file or source distribution. A known proposed exclusion survives an unavailable old release as a proposed-side result. The transition claim needs old overlap. The Python-line method rejects unbounded declaration text before numeric conversion. [Compatibility evaluator](../src/upgradepilot/impact/artifact_python_compatibility.py) · [Stable-line method](../src/upgradepilot/target/python_specifier.py#L58)

Generator 6 projects the scoped comparison and the observed constraints under the exact file facts. Renderer 15 leads with a decisive exclusion, includes the existing evidence references and leaves unresolved comparisons in the detailed report. The source-build question now refers to an environment that meets the Python requirements when an exclusion is recorded. The existing saved envelope, wheel result, cause of CI failure and action synthesis keep their proof boundaries. [Report projection](../src/upgradepilot/report_projection.py#L1788) · [Report rendering](../src/upgradepilot/report.py#L695)

## Verification

The fresh Python 3.12.3 wheel matched all 124 installed product modules to the candidate source. `pip check` passed. Wheel SHA-256 was `626b280e26c91bcde9d99a25036eee32d84dda11e60be05246113aa557c6bcc3`. The replay and saved opens ran with networking isolated.

| Check | Observed result |
| --- | --- |
| Frozen FalkorDB ordinary CLI | Same nine GETs, ordered response digests and 269,073 consumed bytes. The opening identifies `build-test-lint` and Python 3.9, reports that all 58 proposed pandas files exclude that line including the sdist, and records old-version overlap. CI assessments and `abstain` match the prior installed run. |
| Saved report and sources | A fresh offline open reproduced the installed report apart from save/mode navigation. `--show-facts` recovered all 42 old `>=3.9` constraints and 58 proposed `>=3.11` constraints, with the same exact file identities. The exact captured CI steps remain inspectable. Report SHA-256 is `0ac4edf0660e1a97572387299384dd4b2af0c3ac91a922dc20187539e6c4ed7f`. |
| Release-stop and source controls | A controlled old-version 429 kept the proposed exclusion, marked the change from the old release unresolved, preserved the artifact acquisition stop and displayed `abstain` once. Removing the proposed sdist's constraint withheld the exclusion with one unresolved file. Giving only that sdist `>=3.9.7` produced one overlap and withheld the exclusion. Both controls kept the wheel publication finding. |
| Unchanged tags and distinct job scopes | A product regression test with identical old/new wheel tags established the Python 3.9 exclusion while recording an overlap for the separate Python 3.11 job. Both states survived the saved-report round trip. The first fixture omitted checkout, so the existing CI owner correctly withheld the source association. Adding the normal checkout step reached the intended comparison. |
| Retained publication contrasts | Installed evaluation returned old overlap and proposed exclusion for NumPy on 3.10. Both exact NumPy releases and both retained Soup Sieve releases overlapped the illustrative 3.11 line. |
| MapProxy ordinary contrast | The 16-response installed replay preserved seven CI command observations and recorded Python 3.14 overlap separately for coverage, lint and type checking. The exact pinned workflow confirmed those three literal declarations. The matrix test job stayed outside the declaration comparison. The initial control assumed the entire workflow used a matrix; the exact workflow check corrected that assumption. |
| Historical controls | Eight archived reports, including the original FalkorDB result and both AV-Tracer profiles, retained their bytes and report content apart from the renderer version banner. |

The compatibility criterion for the FalkorDB review is now satisfied on the frozen case. The CI job annotation, actual effective interpreter, installation, runtime behavior and independent reviewer usefulness retain their separate evidence requirements.

All 103 focused tests and all 1,213 tests in the installed product suite passed. The full suite ran from the repository checkout under the normal unprivileged user with zero skips.

`UP-SKILL:upgradepilot-build-implement` · `UP-SKILL:upgradepilot-working-memory`
