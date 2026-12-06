# UpgradePilot

UpgradePilot is a learning-by-building flagship for creating a **production-oriented, evidence-backed dependency-update decision system** for maintainers of public Python repositories.

Given a public Python Dependabot pull request, the intended product supports a bounded maintainer action:

- merge after normal review;
- run targeted checks;
- investigate or block;
- defer;
- abstain.

It is decision support—not an automatic merge bot, generic vulnerability scanner, or proof that an update is safe.

## For reviewers: what this project demonstrates

UpgradePilot investigates a real public dependency-update pull request using exact repository/PR identity plus bounded GitHub, CI, PyPI, upstream, repository, target-environment, and command-derived runtime dependency-state evidence. The CLI produces a traceable report that can include artifact serviceability, selected target environments, and dependency-command evidence in supported ordinary and literal matrix jobs. It preserves `missing`, `unresolved`, `unsupported`, and conflicting evidence as explicit results.

The [engineering pilot handoff](docs/ENGINEERING_PILOT.md) provides two reproducible demonstrations, an implemented source map and the supported claims.

The project is intentionally different from generic dependency automation or generic AI code review. Dependabot/Renovate can create and manage update PRs, while coding/review agents can propose or review changes; UpgradePilot focuses on the narrower decision problem of **what the available dependency-specific evidence actually establishes for this repository and where the evidence is still insufficient**.

A short inspectable flow is:

```text
public Dependabot PR
→ exact dependency transition
→ exact-head CI/dependency-consumption evidence
→ old/new package and upstream evidence
→ repository/target applicability evidence
→ explicit evidence states and proof limits
→ bounded maintainer-facing interpretation
```

**Ali's contribution and AI-assistance boundary:** Ali directs and learns through the AI-assisted development of UpgradePilot, including product/evidence decisions, repeated challenges to scope and proof boundaries, selected pre-change design decisions, and bounded current source/test reasoning. The repository's substantive implementation and tests are heavily AI-assisted; the complete Python/test architecture is not presented as independently authored or independently owned by Ali.

**Current limitation:** the CLI exposes the existing explained-abstention evaluator and bounded runtime dependency-state results; no non-abstention recommendation is admitted. UpgradePilot has a bounded direct-requirements/pip command-completion runtime witness, but it must not be interpreted as universal runtime package state, exact artifact identity, later use, behavioral compatibility, or exact target wheel compatibility. The project remains production-oriented rather than production-ready.

## Quickstart: inspect a public dependency-update PR

The CLI produces a **bounded evidence report** with exact analyzed revisions, the dependency transition, scoped CI/runtime and package/upstream evidence, findings, unresolved questions and their sources. It can save the shared structured report as versioned JSON and reopen it offline. The admitted maintainer action remains explained `abstain`; this does not mean the update is safe or unsafe. Saving and reopening do not prove usefulness, refresh evidence, resume an agent or replay an investigation.

### Install and check the command

Use Python **3.12 or newer**. The project development environment is WSL2; the commands below use a Unix shell. Git, Python's `venv` module and access to the Python package index are required. A local model is not needed to install the package or display help.

```bash
git clone https://github.com/motafegh/UpgradePilot.git
cd UpgradePilot
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
python -m pip check
upgradepilot --help
```

Use a Python 3.12+ executable explicitly if your `python3` is older. If you already have a checkout and virtual environment, use those rather than recreating them. Run `python -m pip install .` again after pulling source changes when using this non-editable installation.

The installed entry points are equivalent:

```text
upgradepilot repository pull_number [--github-auth {anonymous,token-env}] [--expected-base SHA] [--expected-head SHA] [--save-report PATH]
upgradepilot --open-report PATH
upgradepilot --compare-reports LEFT RIGHT
upgradepilot --index-reports PATH [PATH ...]
upgradepilot --compare-ci-coverage LEFT RIGHT
upgradepilot --review-reports LEFT RIGHT
upgradepilot --open-report PATH --show-source SOURCE_ID
upgradepilot --open-report PATH --show-facts SOURCE_ID
python -m upgradepilot repository pull_number [--github-auth {anonymous,token-env}] [--expected-base SHA] [--expected-head SHA] [--save-report PATH]
python -m upgradepilot --open-report PATH
```

Pass `owner/repository` and a positive PR number as separate arguments, not a full PR URL. The CLI has no model-selection, endpoint or replay flags. Installing the product does not require the separate LangGraph experiment dependencies.

### Try the pilot offline

The [AV-Tracer walkthrough](examples/av-tracer/README.md#open-offline) uses the installed CLI and two checked-in captures of the same dependency update. Start with the saved source comparison, then open the combined capture to inspect the selected CI job observation. Both reports record an `abstain` decision and explain the remaining uncertainty. The walkthrough uses the files in this checkout and works without a local model or GitHub credentials.

### Try the ordinary pilot from checkout

After installing, run this public FalkorDB case in a fresh directory. The revision flags require the verified base and head before UpgradePilot gathers changed files or CI and package evidence. A mismatch stops the run with exit 4. The live anonymous run depends on GitHub and PyPI availability. The verified case reached the artifact and CI evidence without a local model.

```bash
run_dir=$(mktemp -d)
timeout --kill-after=5s 120s upgradepilot FalkorDB/migrate-neo4j-falkordb 29 \
  --expected-base 5033cecb19be9dd9393695a41b90c212a70943dd \
  --expected-head 1f114dc971b29d6b93177c1bf8144078b2b7bb47 \
  --github-auth anonymous --save-report "$run_dir/report.json" &&
  upgradepilot --open-report "$run_dir/report.json"
```

The verified report showed pandas 2.2.3 → 3.1.1, failed Python setup and skipped installation in the captured job, plus the independent metadata exclusion of Python 3.9. The published distribution family comparison now distinguishes wheels from source distributions: both proposed families exclude the declared line in this retained case. Overlap only means some stable patch satisfies published metadata, not a usable artifact or observed installation; unresolved metadata is not exclusion. See the [installed and offline acceptance receipt](working-memory/2026-12-05_distribution-family-python-delivery.md). The recorded action was `abstain`. For a single exact declared target with a new exclusion and complete linked release-file evidence, new reports also pose a read-only scope question: is the declared Python line still the intended supported target for that job and dependency input? The hint names the pinned declaration and exact release facts, including the offline inspection command. It does not grant a targeted-check action, infer a replacement Python version, or explain the historical failure; abstention remains independent. Missing or ambiguous scope and non-excluding metadata do not produce this hint. For the same single declared target, the published minimum constraint comparison additionally asks whether a single literal major/minor lower bound describes every file of each exact release across the same represented distribution families. This is stricter than the aggregate old/new exclusion result: missing, mixed, patch-specific or differing-family inputs do not establish a uniform pair. It does not compare executable artifact selection or installers. Existing saved reports keep their historical rendering. Use the IDs marked `selected facts` in your report’s source inventory. In the verified run the commands below recovered the job and both exact release inventories. If a release lookup fails, the opening identifies the failed lookup and its evidence may contain only the error. You can still inspect the saved job facts if they were retained. [Qualification and limits](working-memory/2026-12-04_engineering-pilot-closeout.md#clean-checkout-demos)

```bash
upgradepilot --open-report "$run_dir/report.json" --show-facts source-4
upgradepilot --open-report "$run_dir/report.json" --show-facts source-11
upgradepilot --open-report "$run_dir/report.json" --show-facts source-13
```

To check recovery on Linux with user and network namespaces available, use the installed command with networking disabled. The first command should return exit 3 and leave `stopped.json` absent. The second should still reopen the historical evidence from your saved report. If the live run failed before saving, use the AV-Tracer walkthrough above to try offline inspection.

```bash
cli=$(command -v upgradepilot)
stop_code=0
timeout --kill-after=5s 25s unshare -Urn env -i PATH=/usr/bin:/bin HOME="$run_dir" \
  "$cli" FalkorDB/migrate-neo4j-falkordb 29 \
  --github-auth anonymous --save-report "$run_dir/stopped.json" || stop_code=$?
test "$stop_code" -eq 3 && test ! -e "$run_dir/stopped.json" &&
  unshare -Urn env -i PATH=/usr/bin:/bin HOME="$run_dir" \
    "$cli" --open-report "$run_dir/report.json"
```

### Inspect one declared install when exact-head CI is unavailable

The ordinary report can optionally inspect **one explicitly selected workflow and static job**
at the verified PR head. No filename or job is inferred. The first release of this check
admits one unambiguous literal pip requirements-file install tied to the changed requirements
source, with no job strategy and only the bounded literal argument shape. Unknown options,
dynamic values, multiple install declarations, unsupported layouts and unavailable source
produce an explicit unresolved selection instead. The workflow source is retained up to 128
KiB; use its source ID with `--open-report PATH --show-source SOURCE_ID`.

For example, the independent image-bootstrap case has an exact-head declaration but no
available exact-head CI run:

```bash
run_dir=$(mktemp -d)
upgradepilot hartwork/image-bootstrap 342 \
  --expected-base 61f325aafa4c243370ee2b397f0c0843c8ab63ff \
  --expected-head 21a4261027cfdf785088662691266c5965910967 \
  --select-workflow .github/workflows/run-test-suite.yml \
  --select-workflow-job install_and_run \
  --github-auth anonymous --save-report "$run_dir/report.json"
upgradepilot --open-report "$run_dir/report.json"
```

Look for **Declared in workflow**, the exact head/path, static job and run-step/command
location. The command and configured directory are source declarations, not evidence that
the command ran, that it consumed the file in practice, that a particular environment
existed, or that installation succeeded or failed. The existing CI/runtime and maintainer
action results are not strengthened. This opt-in performs no selected source lookup when
ordinary exact-head CI runs exist or its run inventory is unresolved. The caller/signature
profile's independent sampled-Python selection is unchanged.

The **Selected install evidence gap** view distinguishes retained source and static
declarations from missing exact run/job/step-to-consumed-input evidence. It names
the next evidence needed based on the recorded refusal or declaration, not a
maintainer action. The same view is available on reopening an existing selected
report or Workspace revision without refreshing or changing the recorded evidence.

#### Retain the selected observation in Workspace

To preserve the ordinary selected-workflow report and its typed source observation in
the existing Workspace store, add `--workspace-store "$run_dir/workspace"` to the
command above. Use an owner-only scratch directory outside Git. This is only available
with an explicit selected workflow/job (or the existing caller/signature profiles).
The command prints the confirmed revision and exact reopen command. For example:

```bash
upgradepilot --open-workspace "$run_dir/workspace" --revision REVISION_ID
upgradepilot --open-workspace "$run_dir/workspace" --revision REVISION_ID --show-source SOURCE_ID
```

Use the revision and source IDs from that invocation. Reopening does not refresh or
re-evaluate the evidence. A selected declaration or refusal can have original text
retained; when text was unavailable or not read, the exact locator and refusal reason
remain and source inspection is unavailable. An earlier revision with the native
selection but no delivered ordinary report exposes only the selected evidence, not
an action. Neither route proves actual checkout, execution, consumption, installation,
resolution or advice. The ordinary report/action is preserved, not re-synthesized.

### Configure the conditional semantic provider

A real investigation reads public GitHub/PyPI/upstream evidence. When sufficient upstream evidence activates Python-support semantic extraction, it calls the local provider configured in [the extractor](src/upgradepilot/upstream/support_drop_extractor.py):

- LM Studio base: `http://127.0.0.1:18080`;
- model key: `gemma-4-e4b-it-ud`;
- semantic request timeout: 180 seconds, not a total-investigation time limit.

Before a model-backed run, start your configured local server and make that model available under the expected key. [Environment configuration](ENVIRONMENT.md#5-lm-studio-service-boundary) owns the project's WSL/Windows topology and [model deployment settings](ENVIRONMENT.md#6-adopted-local-semantic-deployment). Installation alone does not provision the server or download the model. Provider errors can produce unresolved semantic evidence; missing or non-activated semantics do not establish absence of impact.

### Run an investigation

This example uses a preserved public case. It performs live acquisition and may invoke the local model; results depend on the evidence available at execution time. It is not a replay of the historical simulation.

```bash
upgradepilot pydantic/pydantic 13432
```

GitHub access is **anonymous by default**, even when an unrelated `GITHUB_TOKEN` is set in the shell. If authenticated public acquisition is deliberately required (for example, due to anonymous API rate limits), set `GITHUB_TOKEN` securely and opt in explicitly:

```bash
upgradepilot pydantic/pydantic 13432 --github-auth token-env
```

The explicit mode rejects a missing or empty token before acquisition. In either mode, GitHub must confirm the requested base repository is public before UpgradePilot retains the PR description or requests changed files. Keep tokens out of command arguments, history, and shared logs. Public API rate limits and network failures can still prevent acquisition.

For revision-specific investigations, supply either or both of `--expected-base` and `--expected-head` using full 40- or 64-character Git object IDs. Omit them to investigate the currently observed revisions. UpgradePilot also rechecks PR identity after fetching changed files to catch observable movement during acquisition.

### Save and reopen a report

```bash
upgradepilot pydantic/pydantic 13432 --save-report report.json
upgradepilot --open-report report.json
```

The saved file preserves structured findings, questions, source identities, already-retained upstream text/quotes and explicit preservation limits. Selected metadata remains distinct from a complete raw provider response. Source references alone do not guarantee offline access to their original content. The file has a versioned JSON envelope and a corruption-detection digest; neither establishes authenticity or semantic truth.

For a saved-review handoff, select **two explicit ordinary report files**:

```bash
upgradepilot --compare-reports first.json second.json
```

The offline consumer checks the recorded repository/PR, full frozen base/head IDs,
and admitted exact Python package transition against its linked PR, producer and
dependency source identities. Ordinary generator versions 7–12 with complete,
consistent Dependabot evidence are supported. It prints both recorded identities
and one result: `same captured proposal`, `different head/base` (same PR, changed
base and/or head), or `identity not established` (not comparable). The last
includes different repositories/PRs, incomplete, unsupported or inconsistent
records. The first two exit 0, the last exits 6; combining with any other mode
or argument exits 2. Different observations can belong to the same proposal;
identity agreement is not evidence equality or authenticity. No report is
merged or amended, no finding or action is transferred, and neither head is
claimed current. It requires neither a Workspace store nor any provider access.
Open either original report separately to inspect its own evidence and action.

Before choosing a pair, index an explicit list of 1–16 saved report paths:

```bash
upgradepilot --index-reports first.json second.json archived.json
```

The index processes only those files in supplied order. It shows each report's
admitted frozen proposal identity, separately admitted recorded workflow/run/attempt,
and whether the individual declared-job scope is admitted, with its own reopen
and fact-inspection commands. Missing, rejected, conflicting or unsupported scopes
are identified without hiding other rows. An admitted attempt can lack matrix
instance evidence; that is not pair compatibility. The index never discovers
directories, ranks captures by freshness, or selects or recommends a pair. Choose
two explicit paths for the actual identity or CI comparison gates. Exit 0 means
all listed rows have individual proposal/attempt/job scope admission; exit 6 means
at least one row has an unavailable or refused scope; exit 2 rejects invalid list
size, repeated list option or other mode arguments. None of these codes signifies
a CI result or action permission.

For a second-stage CI handoff of two reports admitted as the same captured proposal:

```bash
upgradepilot --compare-ci-coverage first.json second.json
```

This narrowly compares **recorded declared-job correspondence and lifecycle** for
one identical workflow path and run/attempt, with matching retained matrix-instance
scope. It shows each capture's own aggregate CI state, recorded unknowns, action,
workflow reference, attempt fact link and separate reopen command. Changed job rows
distinguish associated reported outcomes, explicit skipped outcomes, missing job
evidence and unresolved correspondence; unassigned reported jobs remain separate.
No difference in these fields is not evidence equality. A reported success or skip
is not a claim about command execution, installed versions, test success or dependency
compatibility; missing evidence is not a regression. No conclusions move between
reports.

The command refuses comparison (exit 6) on disputed or moved proposal identity,
different workflow/attempt/declared instances, incompatible job identity, incomplete
or mixed scope or unavailable/unsupported legacy records. An admitted comparison
exits 0 regardless of differences, not as a CI pass. Other modes/arguments are
rejected (exit 2). No network, replay, evaluation or writes are performed.

For a single staged saved-review handoff:

```bash
upgradepilot --review-reports first.json second.json
```

Reads exactly the two supplied ordinary reports, shows each recorded action and
reopen command, then applies the existing proposal identity gate. A moved or
unestablished proposal stops before CI. A same-proposal pair proceeds to the
existing CI scope gate; refusal shows its reason and independently admitted
attempt locators without paired job observations. Admission shows each capture's
aggregate, unknowns, source locators and differing declared-job observations.
Exit 0 means comparison admitted, 6 means a refused stage, and 2 means invalid
arguments. No freshness, evidence equality, merged findings or new action claim
follows. No acquisition, replay or writes occur.

### Experimental offline explicit-peer pin declaration view

Supply a base and head copy of the **same** flat exact requirements lock, the
changed distribution, one nominated unchanged peer, and retained exact-release
PyPI JSON for that peer. The command reads only those explicit local paths.

```bash
upgradepilot --experimental-peer-pin base-lock.txt head-lock.txt changed-pkg peer-pkg peer-release.json
```

For example, fabricated base/head files contain `changed-pkg==1.4` /
`changed-pkg==2.0` respectively, plus `peer-pkg==2.0` in both. The
fabricated release response is:

```json
{"info":{"name":"peer-pkg","version":"2.0","requires_dist":["changed-pkg>=1,<2"]}}
```

The view reports the file digests, exact pins with line numbers, matching
release identity, raw declaration at its JSON index, and `conflicts` for the
proposed 2.0 pin. It also evaluates the base pin against the **same**
unchanged peer declaration. The four determinate transitions distinguish both
pins satisfying, a new exclusion, an exclusion removed, and both pins excluded.
`satisfies` describes membership in that one specifier (including explicitly
pinned prereleases), not a compatibility verdict; a new exclusion is not proof
of CI causation. Both determinate proposed relations exit 0; missing or
unsupported premises exit 6 with an evidence gap and no established transition.
Mixed modes or repeated selections exit 2.

Only unique, plain `name==version` lines plus blank lines/full-line comments
are supported (1 MiB per lock); no includes, options, hashes, markers, extras,
URLs or non-exact pins. The selected peer must have the same version in both
locks, and its release JSON (8 MiB maximum) must contain a unique unconditional
version constraint on the changed package. Ambiguous or malformed evidence is
incomplete; absent edges are not a compatibility result. Digests identify the
supplied bytes, not their authenticity, revision, CI consumption or index.
No automatic discovery, network, resolution, report mutation or evaluation
of the historical failure occurs; existing admission, recommendations and
abstention remain independent.

To compare the same explicit local artifacts with a recorded ordinary proposal,
select one existing saved report instead of entering the changed package name:

```bash
upgradepilot --experimental-peer-pin-report report.json base-lock.txt head-lock.txt peer-pkg peer-release.json
```

This checks the saved report through the existing recorded proposal identity
reader, requires a single recorded requirements-family transition source, then
uses the report's normalized package and old/proposed PEP 440 version values.
If the supplied pin values disagree, the comparison stops before peer release
metadata is read. A match is value alignment only: the recorded source path,
frozen revisions and the separate local file digests do **not** prove that
those local files came from the recorded path/revisions or were consumed by CI.
The saved report and its action remain unchanged. Unsupported reports,
multiple or non-requirements sources, and evidence gaps remain incomplete.
There is no automatic file selection or evidence acquisition.

New investigations also preserve the first observed PR description when it fits the 256KiB UTF-8 bound. The PR source records its state, observation time, API locator, byte count and digest where available. Empty, missing, null, invalid and oversized bodies remain distinct; older reports may have no recorded description. Copied release notes remain unverified PR context, with upstream coverage unassessed.

When the upstream repository source is unavailable and the report retains a PR description with text, the assessment includes the command to open that source. A new investigation also gives the save option needed for offline inspection.

Use the actual source ID listed by the saved report to inspect retained original text:

```bash
upgradepilot --open-report report.json --show-source source-1
```

This offline command displays literal HTML/Markdown with attribution and limitations. It removes nonprinting terminal controls for display while preserving saved text; it follows no links, executes no content and writes no files. The default summary does not dump the description. Durability is opt-in through `--save-report` or the explicit Workspace store below. Producer-result text and reference-only sources are not retained original text.

Use `--show-facts SOURCE_ID` with `--open-report` to inspect saved artifact capabilities, package metadata, or a workflow execution source. For a workflow source, the view groups GitHub-reported job and step outcomes for the captured attempt by numeric job ID. Older or incomplete reports may retain only job rows or counts. For package and artifact sources, the view includes values such as distribution filenames, digests and wheel tags where recorded. Each view preserves the saved report identity, source context, and retention limits. Choose one inspection option per invocation.

In new ordinary reports, each available exact package source shows what PyPI returned about advisories for that release. Open the source with `--show-facts` to see the retained IDs and their reported or withdrawn state. An explicit empty list describes that PyPI response. Missing, invalid, and over-limit data have separate statuses, and older reports may have no advisory observation. Target exposure and mitigation require separate evidence.

When a saved or new report has a complete group of exact successful CI command observations that share the same reason for leaving the pip environment unresolved, its opening summarizes the command, jobs and steps, and points to their saved facts. The detailed CI and package-state assessments remain accessible.

When exact-head CI evidence leaves dependency consumption unestablished or leaves a static consumption finding uncorrelated to runtime, the opening shows the recorded coverage limit and points to inspectable saved attempts at that head.

Saving never replaces an existing destination. Reopening validates the file and displays the original report identity, generation time and examined revisions without GitHub/model requests. It cannot be combined with investigation or authentication arguments. Obtain a new investigation to examine later CI or repository changes. Generation time does not substitute for missing source-acquisition times.

If CI acquisition fails after the exact dependency transition is established, the ordinary CLI prints a partial investigation report and saves it when `--save-report` is supplied. The report retains the verified transition, any fully acquired attempt job lists, and the available exact release metadata. It shows where CI acquisition stopped and leaves CI coverage and runtime package state unevaluated. This outcome still returns **exit 3**. An offline open succeeds when the saved report validates.

The output starts with `UpgradePilot public pull-request evidence`, then repository/PR metadata and exact base/head revisions. Read these groups as evidence:

| Output | How to interpret it |
|---|---|
| `Dependency change`, package and versions | The admitted exact transition, or a precise unsupported reason; unsupported input does not imply compatibility |
| `CI dependency coverage`, workflow execution sources | Reported outcomes for the captured attempt, alongside the admitted dependency-consumption and command evidence. Supported literal matrices preserve each job variant and its own step correspondence. Installed-package state and later use require separate evidence. |
| `Package evidence`, `Upstream repository`, `Upstream interval authority` | Evidence availability and attribution at those boundaries; inspect recorded problems before relying on later stages |
| `Upstream support-drop result` | A bounded grounded result or recorded limitation, not a complete inventory of every possible impact |
| `Runtime dependency state`, `Command-completion requirement state` | Scoped direct-requirements/pip satisfaction or its blocker; successful completion does not prove fresh installation, later use or compatibility |
| `Unresolved questions`, `Evidence sources`, `Report limits` | Why a question remains open, the evidence retained or referenced, and what cannot be established from this record |
| `Maintainer action` | Current explained abstention and its limits; no approval, merge or target mutation is authorized |
| `Target Python declaration`, `Target Python relevance` | Declaration evidence and scoped relationship to the support-drop claim; `not activated` is not a successful compatibility check |

An exit code of **0 means an investigation result was printed**, including unsupported or unresolved results. It does not mean the upgrade is safe, all evidence was available, or the maintainer should merge.

### Caller/signature evidence and retained progress

The explicit source-only profile acquires bounded exact target and dependency source material and compares local argument reception. It uses no model. It records CI/runtime-state and applicability as not evaluated by this invocation. Distinct target roots and their alternative comparison witnesses are counted separately. Existing maintainer synthesis supplies explained abstention.

```bash
upgradepilot owner/repo 123 --evidence-profile caller-signature \
  --workspace-store "$HOME/upgradepilot-private/example-workspace" \
  --save-report report.json
upgradepilot --open-workspace "$HOME/upgradepilot-private/example-workspace" \
  --revision EXACT_CONFIRMED_REVISION
upgradepilot --open-workspace "$HOME/upgradepilot-private/example-workspace" \
  --revision EXACT_CONFIRMED_REVISION --show-source SOURCE_ID
```

Create the parent directory first if needed. The store itself must be private, owner-only and outside Git checkouts. A new store path is created explicitly; an existing store is opened without migration. Without `--workspace-store`, progress is volatile. `--save-report` delivers a separate external report file and never replaces an existing file.

Completed and failed invocations identify their confirmed revision and print its exact offline opening command. Sources can survive a later analysis or report failure. An unacknowledged publication lists its attempted revision separately and is inspected once. Failed inspection leaves it unknown and preserves the last acknowledged recovery point. No capability is retried. Offline opening requires an exact revision, excludes later progress and cannot be combined with live/authentication arguments. A source-only checkpoint lists retained file identities and its absent report/action. A report-bearing checkpoint opens its exact historical report without synthesis or reanalysis.

The saved format remains schema1 with explicit new caller/signature assessment states. Current readers also open older reports. Older readers may refuse the newly admitted assessment IDs or states. Original source display preserves exact repository/revision/path/hash attribution. Per-file observation times remain unavailable where only the enclosing acquisition snapshot time was recorded.

For this profile, exit0 means requested delivery completed, including an honest partial or unsupported result. Exit9 rejects the selected Workspace revision. Exit10 reports hard analysis failure. Exit11 reports publication failure, conflict or acknowledgement uncertainty. Existing input/acquisition/response/report/source codes2–8 still apply. Publication takes precedence over producer, report and external-save errors. Inspect evidence coverage separately from command success.

### Check sampled adapters against a declared Python version

Add `--sample-python-workflow .github/workflows/python.yml --sample-python-job build` to a live caller/signature command to select one static job from the investigated PR head. UpgradePilot checks the published files for the exact adapter versions used by the report. The job must declare a literal Python major/minor line and show a direct installation from the changed dependency file. The report records metadata overlap, complete exclusion of the checked non-yanked files, or unresolved evidence. The workflow and published metadata leave the actual installed versions and runtime dispatch open.

Add `--rank-adapter-samples` with that workflow and job to select adapter versions using the declared Python line. Within the checked stable version identities, the ranked path requires a non-yanked index file with a known Python overlap and an exact release response that agrees on the file. Unclassified candidate metadata or a failed file join leaves that choice unresolved. The report retains the index identity, selected file and source disposition for offline inspection.

Add `--follow-adapter-calls` to a live caller/signature command to look for one additional changed-module pair. UpgradePilot uses a reached adapter declaration and the unresolved call's recorded import to select the module. Both exact versions share the original acquisition limits. The option can spend some of the remaining GitHub requests on the pair before continuing other source reads. If the admitted paths suggest several modules, the report records the ambiguity and ordinary source closure can use the remaining slots. The report distinguishes module acquisition from a paired signature comparison and preserves the conditional path and any displaced coverage. This option also works with `--rank-adapter-samples`.

When multiple recorded target calls share one complete argument-fit result, the first view puts the shared outcome, conditional path and both exact signature references together. Use `--show-source` to open the referenced source. The detailed report retains the individual comparisons and their premises.

### Inspect retained caller/signature inputs

For one explicitly selected caller/signature Workspace revision, inspect its
retained source-analysis inputs **before** considering replay:

```bash
upgradepilot --open-workspace "$run_dir/workspace" --revision REVISION_ID --preview-replay
```

This is a read-only inventory, not a replay command or report reopen. It checks
the selected revision's encoded digest and typed source basis, lists exact
source ref/path/content digests, module roles and analysis limits, and distinguishes
missing inputs from refused material. Optional comparison and CI records are
shown as encoded presence only; lifecycle ancestry is not checked and no other
revision or provider is contacted. Even when a typed source-analysis input is
retained, replay readiness is **unestablished**: no supported caller/signature
source-analysis replay contract is defined. Report delivery, ordinary offline reopen,
historical evaluator identity and replay success are separate questions. The
preview does not change the saved report or its action.

### Replay one retained selected-workflow report projection

```bash
upgradepilot --open-workspace PATH --revision REVISION_ID --replay-selected-workflow-projection
```

After an ordinary selected-workflow Workspace save or exact offline reopen,
the Workspace handoff checks the same replay admission contract read-only.
If its comparison inputs are admitted, it prints the exact revision's
`Compare selected projection:` command and says **not replayed**. Otherwise
it reports a refusal reason and offers no comparison command. A native-only
earlier revision remains readable without backfill. The handoff is outside the
saved report; admission is not a reproduced result, and comparison remains
explicitly opt-in.

This opt-in contract admits only a complete, positive selected-workflow
declaration with its typed exact native inputs and one historical report
delivery (method `selected-workflow/1`, report generator `8`). The reader
validates the selected revision and its declared original lifecycle bases in
the same store, then compares the assessment and both linked source records
with a fresh in-memory invocation of the existing deterministic projector.
Report-local source IDs are aligned before comparison. Missing/ambiguous
delivery, incomplete input, integrity or identity disagreement, and unsupported
versions refuse. Exit 0 = reproduced, 12 = different, 9 = refused. Digests
identify the compared slice, not a complete report or source authenticity.
There is no workflow parsing or execution, source analysis, installation, CI,
provider access, report replacement or action synthesis. Other historical
profiles and caller/signature analysis readiness remain unestablished.

### Add one selected historical CI job

The explicit `caller-signature-ci` profile combines caller/signature analysis with a bounded log observation from one selected failed GitHub Actions job. It requires `--expected-base`, `--expected-head`, positive `--ci-run-id`, `--ci-run-attempt`, and `--ci-job-id`, and a private `--workspace-store`. Use the exact PR head and attempt when selecting the job. Access to the log depends on GitHub permissions, and a missing log remains an explicit evidence problem.

A retained error excerpt can support an exact-job observation. Loaded-module identity and whether the proposed update caused the failure require separate proof. The [AV-Tracer example](examples/av-tracer/README.md) provides saved source-only and combined reports with exact offline Workspace opening commands.

### Diagnose a failed or incomplete run

| Symptom | Meaning / next check |
|---|---|
| `upgradepilot: command not found` | Activate the installation environment, or use its Python with `python -m upgradepilot --help` |
| Python version or `venv` error | Check the interpreter is 3.12+ and that its virtual-environment support is installed |
| Exit 2 / `Input rejected` / argument usage | Use `owner/repository` and a positive integer PR number; explicit `--github-auth token-env` also requires `GITHUB_TOKEN` |
| Exit 3 / acquisition failure | Inspect the failed operation, reason and HTTP status when available. A partial report can accompany a failure during CI acquisition. |
| Exit 4 / `GitHub response could not establish the required evidence` | Inspect the detail. For a revision mismatch, verify the current PR identity before selecting a new investigation. Observable revision drift and other invalid response evidence also use this exit. |
| Exit 5 / `Report save failed` | The report could not be saved as requested; inspect the destination and failure detail. Existing files are protected |
| Exit 6 / `Saved report rejected` | The file is unreadable, unsupported, malformed or inconsistent; no new investigation was performed |
| Exit 7 / `Source unavailable` | The source ID is absent or the requested original text or selected facts view is unavailable. Use the source inventory to check its kind and retention. |
| Exit 8 / `Investigation evidence rejected` or `Report projection rejected` | Native material crossed a representation limit or failed validation. The CLI stops before emitting a report or action. |
| Local semantic provider problem or unresolved support-drop result | Check server/model configuration and the recorded detail; a running server alone does not establish a valid semantic response |
| Proxy/TLS failure or unexpected 401 | Diagnose proxy/transport separately; for 401 under explicit token-env mode, check token validity without displaying its value. See [credential and proxy diagnosis](ENVIRONMENT.md#7-github-credential-and-proxy-caveat); do not globally change VPN/proxy settings |
| Unexpected traceback | Preserve the command, checkout revision and public-safe error details as a defect report; do not interpret it as semantic abstention |

For a safe startup-only input check, `upgradepilot invalid 1` returns exit 2 with `Repository must use the supported 'owner/repository' form.` It does not investigate a target.

**Verification scope:** [The dated quickstart record](working-memory/2026-09-07_installation-and-cli-quickstart.md) records a clean temporary WSL/Python 3.12 installation, installed imports, dependency consistency, both help entry points and invalid-input handling. The live PR command and local model inference were not rerun for this walkthrough. Full acquisition, interpretation and release acceptance require their own evidence.

## Manual product verification

The [Product verification workflow](.github/workflows/product-verification.yml) installs the package in a fresh Python 3.12 environment on Ubuntu 24.04, checks both installed CLI entry points, then runs the focused investigation tests and full deterministic product suite. It records the selected commit, interpreter and resolved package versions in the run log.

Once the workflow is on the default branch, a repository maintainer can open **Actions → Product verification → Run workflow** and select a branch. This uses GitHub's [manual workflow dispatch](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow). It does not run on pushes or pull requests, publish a package, invoke the local model, or run live-proof tools/experiment suites. Checkout has read-only repository permission and does not retain credentials for later steps.

Dependency installation needs network access; the selected tests use controlled evidence. The workflow is not a network sandbox or a locked dependency build. A green run establishes the selected installed-package and product-test behavior on that hosted environment, not live acquisition, local-model quality or final product acceptance. A failed focused test stops the job before the broad suite.

**Validation boundary:** the workflow has now been exercised successfully through repeated manual hosted runs. The dated [preparation evidence](working-memory/2026-09-08_manual-product-verification-workflow.md) remains the historical setup record; exact latest run/claim status belongs in [`MEMORY.md`](MEMORY.md) and the applicable cycle evidence. Manual dispatch remains intentional; any change to automatic push/PR triggers requires a separate decision.

## Product boundary

UpgradePilot focuses on:

- public GitHub-hosted Python repositories;
- Dependabot dependency-update pull requests;
- lawful public GitHub, PyPI, upstream, repository, and available CI evidence;
- exact identity, evidence state, provenance/authority, uncertainty, and abstention;
- repository-specific dependency/CI context;
- bounded decision reports with traceable evidence;
- captured evidence, replay, evaluation, and evidence-gated experiments.

The stable mission, user, product boundary, evidence doctrine, admission rules, termination conditions, and claim limits are controlled by [`PROJECT_CHARTER.md`](PROJECT_CHARTER.md).

## Intended product flow

```text
public repository and Dependabot PR locator
→ read-only public acquisition
→ exact repository / PR / base / head / dependency identity
→ relevant CI, package, upstream, and repository evidence
→ explicit evidence states and authority
→ bounded interpretation/evaluation
→ conditional analysis or non-activation
→ bounded recommendation or abstention
→ concise human and machine output
→ captured evidence for testing, replay, and diagnosis
```

Passing CI, a version number, merged status, model output, or one score is never proof that an update is safe.

## Repository executable boundaries

```text
src/upgradepilot/   → installable product runtime
tests/              → active deterministic product regression
experiments/        → bounded non-product research/evaluation
experiments/tests/  → regression of experiment/evaluation machinery
tools/              → developer-operated diagnostics and live proofs
```

Product runtime does not import `tests/`, `experiments/`, or `tools/`.

The durable source/package decisions are recorded in:

- [`docs/architecture/ADR-0001-initial-python-source-layout.md`](docs/architecture/ADR-0001-initial-python-source-layout.md)
- [`docs/architecture/ADR-0007-responsibility-based-python-subpackages.md`](docs/architecture/ADR-0007-responsibility-based-python-subpackages.md)

The earlier M2 implementation is historical evidence rather than an active code/design baseline; see [`docs/architecture/ADR-0003-clean-slate-b2-source-reset.md`](docs/architecture/ADR-0003-clean-slate-b2-source-reset.md).

## Project controls

Use the owner that matches the question rather than treating every Markdown file as equivalent authority. [`docs/README.md`](docs/README.md) is the detailed documentation/decision map and durable decision-promotion guide.

| Need | Read |
|---|---|
| Repository-wide agent/artifact rules | [`AGENTS.md`](AGENTS.md) |
| Documentation/decision ownership and promotion map | [`docs/README.md`](docs/README.md) |
| Sole live position and exact continuation | [`MEMORY.md`](MEMORY.md) |
| Stable product mission/boundary/claims | [`PROJECT_CHARTER.md`](PROJECT_CHARTER.md) |
| Route sequence and gates | [`plans/UPGRADEPILOT_90_DAY_PLAN.md`](plans/UPGRADEPILOT_90_DAY_PLAN.md) |
| Learning/execution method | [`OPERATING_GUIDE.md`](OPERATING_GUIDE.md) |
| Reusable local environment baseline | [`ENVIRONMENT.md`](ENVIRONMENT.md) |
| Security/privacy/credential/external-action rules | [`SECURITY.md`](SECURITY.md) |
| Stable technical invariants/standards | [`docs/specifications/`](docs/specifications/) |
| Accepted impact/applicability/investigation/stopping semantics | [`docs/specifications/UPGRADEPILOT_PRODUCT_DECISION_MODEL_SPECIFICATION.md`](docs/specifications/UPGRADEPILOT_PRODUCT_DECISION_MODEL_SPECIFICATION.md) |
| Accepted consequential methods/structures | [`docs/architecture/`](docs/architecture/) |
| Bounded implementation/investigation plans | [`plans/`](plans/) |

Detailed execution evidence, learning snapshots, proposals, audits, historical implementation, and the informal chronicle remain in their dedicated repository areas. Root [`AGENTS.md`](AGENTS.md) is the canonical artifact-routing owner.

## Evidence-derived route

The route is controlled by [`plans/UPGRADEPILOT_90_DAY_PLAN.md`](plans/UPGRADEPILOT_90_DAY_PLAN.md):

```text
D0 → D1 → B1 → B2 → B3 → B4 → B5 → X1 → C1
```

The experimental checkpoint can be selected earlier when its evidence gate is met. The [route plan](plans/UPGRADEPILOT_90_DAY_PLAN.md#4-route-overview) defines that sequencing. [`MEMORY.md`](MEMORY.md) states the live selected position.

## Learning by building

UpgradePilot is also a learning system: important responsibilities are meant to be understood through explanation, prediction, implementation, testing, diagnosis, and changed-case practice—not merely by accepting AI-generated code or seeing tests pass.

The detailed operating/learning model lives in [`OPERATING_GUIDE.md`](OPERATING_GUIDE.md).

## Claim discipline

- Documentation/ADRs/plans do not prove implemented behavior.
- Historical code/tests do not establish active coverage.
- Product regression and experiment regression prove different responsibilities.
- AI-generated output or passing tests do not establish learner ownership.
- Product maturity, evidence quality, learning depth, and AI assistance remain separate.
- Default language is **production-oriented**, not production-ready.
- Preserve limitations, failures, abstentions, rejected methods, and uncertainty.
