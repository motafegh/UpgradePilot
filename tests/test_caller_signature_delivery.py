"""Normal explicit CLI delivery with actual clients and controlled HTTP responses.

The existing acquisition control supplies a genuine old/proposed source pair.
These checks exercise application, installed worker, report, lifecycle/store and
offline CLI together. Faults target publication acknowledgement and consumer
delivery independently of source-comparison outcomes.
"""
from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import test_caller_signature_source_acquisition as acquisition_controls

from upgradepilot.cli import main
from upgradepilot.report import ReportFact, ReportSource, render_investigation_report
from upgradepilot.report_file import read_report, encode_report, ReportValidationError
from upgradepilot.workspace.checkpoint_revision import CheckpointStorageError, UnconfirmedPublication
from upgradepilot.workspace.checkpoint_store import CheckpointStore

_COLD_OPEN = r'''
import ast, os, socket, sys
from unittest.mock import patch
from upgradepilot.cli import main
from upgradepilot.caller_signature.correspondence import discover_source_candidates
from upgradepilot.caller_signature.analysis import compare_arguments
from upgradepilot.maintainer_action import synthesize_maintainer_action
blocked_names = {
    'acquire_dependency_inputs', 'collect_source_progress', 'run_source_analysis',
    'produce_source_analysis', 'discover_source_candidates', 'compare_arguments',
    'extract_python_source', 'analyze_python_bindings', 'synthesize_maintainer_action',
    'project_caller_signature_report', 'project_investigation_report',
}
def guard(frame, event, arg):
    if event == 'call':
        module = frame.f_globals.get('__name__', '')
        name = frame.f_code.co_name
        if ((module.startswith('upgradepilot.') and name in blocked_names)
            or (module == 'ast' and name == 'parse')
            or (module == 'os' and name == 'getenv')):
            raise AssertionError('forbidden cold-open operation ' + module + '.' + name)
sys.setprofile(guard)
with patch.object(socket.socket, 'connect', side_effect=AssertionError('network forbidden')):
    result = main(sys.argv[1:])
    # Discriminating controls prove the guard actually rejects re-entry.
    for forbidden in (
        lambda: ast.parse('pass'), lambda: os.getenv('GITHUB_TOKEN'),
        lambda: discover_source_candidates(None, None, None),
        lambda: compare_arguments(None, None, None),
        lambda: synthesize_maintainer_action(None),
    ):
        # Python clears a profile hook when it raises. Rearm each control.
        sys.setprofile(guard)
        try: forbidden()
        except AssertionError as error:
            assert str(error).startswith('forbidden cold-open operation '), error
        else: raise AssertionError('inactive cold-open guard')
sys.setprofile(None)
raise SystemExit(result)
'''


class CallerSignatureDeliveryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="upgradepilot-delivery-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.store_path = self.root / "store"
        self.report_path = self.root / "report.json"

    def run_cli(self, arguments):
        output = io.StringIO()
        with redirect_stdout(output):
            code = main(arguments)
        return code, output.getvalue()

    def live(self, *, proposed_missing=False, save=True, durable=True, forwarded=True,
             guard_arguments=(), target_object_id_length=40, repository_move=False,
             sample_adapter=False, sample_requires_python=">=3.11", **sample_controls):
        identity, session, requests = acquisition_controls.NativeSourceClientCompositionTests().controlled_transport(
            proposed_missing=proposed_missing, forwarded=forwarded,
            target_object_id_length=target_object_id_length, repository_move=repository_move,
            sample_adapter=sample_adapter, sample_requires_python=sample_requires_python,
            **sample_controls,
        )
        arguments = [identity.repository, str(identity.number), "--evidence-profile", "caller-signature", *guard_arguments]
        if durable:
            arguments += ["--workspace-store", str(self.store_path)]
        if save:
            arguments += ["--save-report", str(self.report_path)]
        def controlled_session(*, token, policy):
            self.assertIsNone(token)
            session.policy = policy
            return session
        with patch("upgradepilot.cli.AcquisitionSession", side_effect=controlled_session), patch("socket.socket.connect", side_effect=AssertionError("live network forbidden")):
            code, output = self.run_cli(arguments)
        return code, output, requests

    def revision_id(self, output):
        return next(line.removeprefix("Confirmed revision: ") for line in output.splitlines() if line.startswith("Confirmed revision: "))

    def cold(self, revision_id, *extra):
        child = subprocess.run(
            [sys.executable, "-c", _COLD_OPEN, "--open-workspace", str(self.store_path),
             "--revision", revision_id, *extra],
            cwd=self.root, env=dict(os.environ, PYTHONPATH=os.pathsep.join(str(Path(p).absolute()) for p in sys.path if p)),
            capture_output=True, text=True, timeout=45,
        )
        self.assertEqual(child.returncode, 0, child.stdout + child.stderr)
        return child.stdout

    def test_normal_cli_report_source_and_exact_workspace_open(self):
        code, output, requests = self.live()
        self.assertEqual(code, 0, output)
        self.assertEqual(len(requests), 23)
        report = read_report(self.report_path)
        self.assertEqual(report.action.state, "abstain")
        candidates = [a for a in report.assessments if a.assessment_id.startswith("caller-signature-comparison-")]
        self.assertEqual({a.state for a in candidates}, {"bound", "rejected"})
        self.assertEqual(len(candidates), 2)
        first_view = output.split("Review at a glance\n", 1)[1].split("\nDetailed evidence and action status", 1)[0]
        self.assertIn("Caller and signature fit (conditional source evidence)", first_view)
        self.assertIn("arguments fit", first_view)
        self.assertIn("arguments rejected", first_view)
        self.assertIn("Rejected keyword: option", first_view)
        self.assertNotIn("Rejected keyword: app", first_view)
        self.assertIn("Runtime dependency state: not evaluated", first_view)
        analysis = next(a for a in report.assessments if a.assessment_id == "caller-signature-analysis")
        self.assertIn("1", [f.value for f in analysis.facts if f.name == "distinct_roots"])
        self.assertTrue(all(a.status == "not_evaluated" for a in report.assessments if a.assessment_id in {"ci", "runtime"}))
        retained = next(s for s in report.sources if s.retention == "retained_text" and any(f.name == "path" and f.value == "demo/_core.py" for f in s.identity))
        revision_id = self.revision_id(output)
        from upgradepilot.caller_signature import worker
        from upgradepilot.caller_signature_delivery import open_caller_signature_checkpoint
        opened = open_caller_signature_checkpoint(CheckpointStore.open(self.store_path, read_only=True), revision_id)
        self.assertEqual(Path(opened.native.comparison.worker_module_origin).resolve(), Path(worker.__file__).resolve())
        with patch("upgradepilot.cli.AcquisitionSession", side_effect=AssertionError("acquisition forbidden")), patch("upgradepilot.cli.os.getenv", side_effect=AssertionError("credentials forbidden")), patch("upgradepilot.report_projection.synthesize_maintainer_action", side_effect=AssertionError("synthesis forbidden")):
            code, reopened = self.run_cli(["--open-workspace", str(self.store_path), "--revision", revision_id])
            self.assertEqual(code, 0, reopened)
            self.assertIn(report.report_id, reopened)
            code, source = self.run_cli(["--open-workspace", str(self.store_path), "--revision", revision_id, "--show-source", retained.source_id])
            self.assertEqual(code, 0, source)
            self.assertIn(retained.content, source)
        restored = self.cold(revision_id)
        self.assertIn(report.report_id, restored)
        self.assertIn(first_view, restored)
        self.assertIn("report: True", restored)
        self.assertIn(retained.content, self.cold(revision_id, "--show-source", retained.source_id))

    def test_replay_preview_selected_retained_input_and_no_history_or_replay(self):
        code, output, _ = self.live()
        self.assertEqual(code, 0, output)
        revision_id = self.revision_id(output)
        before = self.cold(revision_id)
        from upgradepilot.workspace.checkpoint_store import CheckpointStore
        original = CheckpointStore._read
        selected_reads = []
        def selected_only(store, connection, lineage, revision, target, **kwargs):
            self.assertEqual(revision, revision_id)
            self.assertIs(kwargs.get("validate_lifecycle"), False)
            selected_reads.append(revision)
            return original(store, connection, lineage, revision, target, **kwargs)
        with patch.object(CheckpointStore, "_read", selected_only), patch.object(
            CheckpointStore, "_history", side_effect=AssertionError("history forbidden")
        ), patch("upgradepilot.cli.open_caller_signature_checkpoint", side_effect=AssertionError("report reopen forbidden")), patch(
            "upgradepilot.investigation.run_source_analysis", side_effect=AssertionError("analysis forbidden")
        ), patch("upgradepilot.cli.AcquisitionSession", side_effect=AssertionError("provider forbidden")), patch(
            "socket.socket.connect", side_effect=AssertionError("network forbidden")
        ):
            code, preview = self.run_cli(["--open-workspace", str(self.store_path), "--revision", revision_id, "--preview-replay"])
        self.assertEqual(code, 0, preview)
        self.assertEqual(selected_reads, [revision_id])
        self.assertIn("Replay readiness: unestablished", preview)
        self.assertIn("Typed source-analysis input: retained", preview)
        self.assertIn("Optional ci_job_log_diagnostic: unavailable", preview)
        self.assertIn("demo/_core.py", preview)
        self.assertIn("content SHA-256", preview)
        self.assertIn("ancestry not checked", preview)
        self.assertEqual(preview, self.cold(revision_id, "--preview-replay"))
        self.assertEqual(before, self.cold(revision_id))

    def test_replay_preview_fabricated_missing_and_refused_and_older_native_only(self):
        import sqlite3
        from upgradepilot.workspace.checkpoint_revision import CheckpointRevision
        from upgradepilot.workspace.native_boundary import CapturedNativeBoundary
        code, output, _ = self.live()
        self.assertEqual(code, 0, output)
        original = CheckpointStore.open(self.store_path, read_only=True).inspect_selected_native_inventory(self.revision_id(output))
        old_path = self.root / "old"
        old = CheckpointStore.create(old_path, schema_version=1)
        # Fabricated owned native-only revision, without source acquisition.
        base = next(r for r in original.boundary.records if r.family == "investigation_inputs")
        missing = CapturedNativeBoundary(original.boundary.target, (base,))
        old.publish(CheckpointRevision("fabricated", "missing", None, missing))
        # Historical native-only format with actual fabricated source basis.
        old.publish(CheckpointRevision("fabricated", "older", "missing", original.boundary))
        def preview(revision):
            return self.run_cli(["--open-workspace", str(old_path), "--revision", revision, "--preview-replay"])
        code, display = preview("missing")
        self.assertEqual(code, 0, display)
        self.assertIn("Required caller_signature_sources: missing", display)
        self.assertIn("Lifecycle bytes: unavailable", display)
        self.assertNotIn("Typed source-analysis input: retained", display)
        code, display = preview("older")
        self.assertEqual(code, 0, display)
        self.assertIn("Typed source-analysis input: retained", display)
        self.assertIn("Lifecycle bytes: unavailable", display)
        self.assertIn("Replay readiness: unestablished", display)
        code, display = preview("nonexistent")
        self.assertEqual(code, 9, display)
        self.assertIn("Selected material: missing (missing_checkpoint_revision)", display)
        # Tamper only the fabricated selected revision digest.
        with sqlite3.connect(old_path / "workspace.sqlite3") as connection:
            trigger = connection.execute(
                "SELECT sql FROM sqlite_schema WHERE name='immutable_revisions_update'"
            ).fetchone()[0]
            connection.execute("DROP TRIGGER immutable_revisions_update")
            connection.execute("UPDATE revisions SET digest=? WHERE revision_id=?", ("0" * 64, "older"))
            connection.execute(trigger)
        code, display = preview("older")
        self.assertEqual(code, 9, display)
        self.assertIn("Selected material: refused (invalid_checkpoint_storage)", display)
        self.assertNotIn("Typed source-analysis input: retained", display)
        # Other revision remains readable without looking at the damaged successor.
        self.assertEqual(preview("missing")[0], 0)

    def test_replay_preview_flags_require_explicit_revision_and_exclude_source_display(self):
        for args in (
            ["--preview-replay"],
            ["--open-workspace", str(self.store_path), "--preview-replay"],
            ["--open-workspace", str(self.store_path), "--revision", "x", "--preview-replay", "--show-source", "x"],
        ):
            with self.subTest(args=args), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
                main(args)
            self.assertEqual(caught.exception.code, 2)

    def test_normal_cli_preserves_move_provenance_and_cold_canonical_source(self):
        code, output, requests = self.live(repository_move=True)
        self.assertEqual(code, 0, output)
        report = read_report(self.report_path)
        coverage = next(a for a in report.assessments if a.assessment_id == "caller-signature-coverage")
        self.assertIn("owner/demo → moved/demo verified as public GitHub repository ID 123",
                      next(f.value for f in coverage.facts if f.name == "repository_move_1"))
        self.assertEqual({a.state for a in report.assessments if a.assessment_id.startswith("caller-signature-comparison-")},
                         {"bound", "rejected"})
        self.assertTrue(any("/repos/moved/demo/contents/" in r.url for r in requests))
        self.assertFalse(any("/repositories/123/git/ref/" in r.url or "/repos/owner/demo/contents/" in r.url for r in requests))
        canonical = next(s for s in report.sources if s.retention == "retained_text"
                         and any(f.name == "repository" and f.value == "moved/demo" for f in s.identity))
        revision = self.revision_id(output)
        self.assertIn(report.report_id, self.cold(revision))
        self.assertIn(canonical.content, self.cold(revision, "--show-source", canonical.source_id))

    def test_selected_job_annotates_the_exact_adapter_sample_in_both_readers(self):
        from upgradepilot.caller_signature_delivery import open_caller_signature_checkpoint

        selection = ("--sample-python-workflow", ".github/workflows/python.yml", "--sample-python-job")
        for label, specifier, job, expected in (
            ("excludes", ">=3.11", "build", "checked non-yanked files exclude Python 3.10"),
            ("overlaps", ">=3.10.8", "build", "a checked non-yanked file allows a stable Python 3.10 patch"),
            ("missing", None, "build", "published file evidence for Python 3.10 is unresolved"),
            ("wrong-job", ">=3.11", "other", "selected_target_job_not_found"),
        ):
            with self.subTest(label=label):
                self.store_path = self.root / (label + "-store")
                self.report_path = self.root / (label + ".json")
                code, output, requests = self.live(sample_adapter=True, sample_requires_python=specifier,
                                                    forwarded=False, guard_arguments=(*selection, job))
                self.assertEqual(code, 0, output)
                first_view = output.split("\nDetailed evidence and action status", 1)[0]
                self.assertIn(expected, first_view)
                self.assertIn("Sampled adapter versions: relay 1.0.", first_view)
                self.assertEqual(1, sum("/contents/.github/workflows/python.yml?" in r.url for r in requests))
                self.assertEqual(2, sum(r.url.endswith("/pypi/relay/1.0/json") for r in requests))
                revision = self.revision_id(output)
                opened = open_caller_signature_checkpoint(CheckpointStore.open(self.store_path, read_only=True), revision)
                scenario = opened.native.sources.sample_python
                self.assertEqual((scenario.selection.job, scenario.revision, scenario.dependency_path),
                                 (job, "a" * 40, "requirements.txt"))
                self.assertEqual(opened.report, read_report(self.report_path))
                self.assertIn("Maintainer action: abstain", output)
                self.assertIn(expected, self.cold(revision).split("\nDetailed evidence and action status", 1)[0])
                if label == "excludes":
                    from upgradepilot.caller_signature.source_codec import encode_sources
                    release, = scenario.releases
                    row, = release.files
                    foreign = replace(row, file=replace(row.file, sha256="f" * 64))
                    changed = replace(scenario, releases=(replace(release, files=(foreign,)),))
                    with self.assertRaisesRegex(ValueError, "exact published release"):
                        encode_sources(replace(opened.native.sources, sample_python=changed), version=3)

    def test_ranked_adapter_selection_requires_early_workflow_and_exact_file_join(self):
        from upgradepilot.caller_signature_delivery import open_caller_signature_checkpoint
        from upgradepilot.caller_signature.source_codec import encode_sources

        flags = ("--rank-adapter-samples", "--sample-python-workflow", ".github/workflows/python.yml",
                 "--sample-python-job", "build")
        for label, kwargs, expected, state in (
            ("joined", {}, "published file matched the index", "confirmed"),
            ("foreign-file", {"rank_file_sha": "f" * 64}, "exact_release_file_mismatch", "unresolved"),
            ("higher-unknown", {"higher_rank_requires_python": None}, "unclassified_candidate_version", "unresolved"),
        ):
            with self.subTest(label=label):
                self.store_path = self.root / (label + "-store")
                self.report_path = self.root / (label + ".json")
                code, output, requests = self.live(sample_adapter=True, sample_requires_python=">=3.10.8",
                                                    forwarded=False, guard_arguments=flags, **kwargs)
                self.assertEqual(code, 0, output)
                first_view = output.split("\nDetailed evidence and action status", 1)[0]
                self.assertIn(expected, first_view)
                paths = [r.url for r in requests]
                locator = next(i for i, url in enumerate(paths) if "/contents/.github/workflows/python.yml?" in url)
                index = paths.index("https://pypi.org/simple/relay/")
                self.assertLess(locator, index)
                self.assertNotIn("https://pypi.org/pypi/relay/json", paths)
                revision = self.revision_id(output)
                opened = open_caller_signature_checkpoint(CheckpointStore.open(self.store_path, read_only=True), revision)
                ranked, = opened.native.sources.sample_python.rank_decisions
                self.assertEqual(ranked.state, state)
                self.assertEqual((ranked.index.serial, ranked.checked_versions), (12, 1 if label == "higher-unknown" else 2))
                self.assertEqual(opened.report, read_report(self.report_path))
                self.assertEqual(opened.report.action.state, "abstain")
                if label == "joined":
                    self.assertEqual((ranked.version, ranked.file.witness_patch), ("1.0", "3.10.8"))
                    self.assertEqual(ranked.file.file, ranked.exact_file)
                    self.assertIn(expected, self.cold(revision).split("\nDetailed evidence and action status", 1)[0])
                    changed = replace(opened.native.sources.sample_python,
                                      rank_decisions=(replace(ranked, exact_file=None),))
                    with self.assertRaisesRegex(ValueError, "exact release file join"):
                        encode_sources(replace(opened.native.sources, sample_python=changed), version=4)
                else:
                    self.assertNotIn("https://api.github.com/repos/owner/relay/git/ref/tags/1.0", paths)
                    self.assertFalse(any(m.role == "constraint_sample" for m in opened.native.sources.modules))

    def test_adapter_call_opt_in_acquires_exact_pair_from_relative_adapter_body(self):
        from upgradepilot.caller_signature_delivery import open_caller_signature_checkpoint
        from upgradepilot.caller_signature.source_codec import encode_sources

        flags = ("--follow-adapter-calls", "--rank-adapter-samples",
                 "--sample-python-workflow", ".github/workflows/python.yml", "--sample-python-job", "build")
        code, output, requests = self.live(sample_adapter=True, sample_requires_python=">=3.10",
                                            relative_adapter=True, forwarded=False, guard_arguments=flags)
        self.assertEqual(code, 0, output)
        self.assertIn("Conditional comparisons cover 1 target call.", output)
        fetched = [r.url for r in requests]
        helper = next(i for i, url in enumerate(fetched) if "/contents/relay/helpers.py?" in url)
        first_pair = fetched.index("https://pypi.org/pypi/demo/1.0/json")
        self.assertLess(helper, first_pair)
        revision = self.revision_id(output)
        opened = open_caller_signature_checkpoint(CheckpointStore.open(self.store_path, read_only=True), revision)
        sources = opened.native.sources
        selection = sources.adapter_calls
        self.assertEqual((selection.state, selection.module), ("examined", "demo.api"))
        path, = selection.paths
        self.assertEqual((path.target_span.line, path.adapter_span.line, path.import_line), (2, 3, 1))
        pair_reads = [event for event in sources.acquisition.transport.requests if event.stage == "adapter_call_pair"]
        self.assertTrue(pair_reads)
        history = opened.selected.revision.lifecycle_history
        acquisition, = [record for record in history.records if record.kind == "execution_attempt"
                        and record.method.owner == "caller_signature.acquisition"]
        self.assertIn("bounded_static_analysis", json.loads(acquisition.method.configuration)["effects"])
        self.assertEqual(opened.report, read_report(self.report_path))
        self.assertIn("Conditional comparisons cover 1 target call.", self.cold(revision))
        with self.assertRaisesRegex(ValueError, "retained source role"):
            encode_sources(replace(sources, adapter_calls=replace(
                selection, paths=(replace(path, adapter_file=path.target_file),),
            )), version=5)

    def test_adapter_call_opt_in_preserves_partial_and_ambiguous_evidence(self):
        from upgradepilot.caller_signature_delivery import open_caller_signature_checkpoint

        for label, kwargs, expected_state, expected_reason in (
            ("missing", {"proposed_missing": True}, "partial", "incomplete_exact_pair"),
            ("ambiguous", {"competing_adapter_calls": True}, "unresolved", "multiple_changed_modules"),
        ):
            with self.subTest(label=label):
                self.store_path = self.root / (label + "-store")
                self.report_path = self.root / (label + ".json")
                code, output, requests = self.live(sample_adapter=True, relative_adapter=True, forwarded=False,
                                                    guard_arguments=("--follow-adapter-calls",), **kwargs)
                self.assertEqual(code, 0, output)
                opened = open_caller_signature_checkpoint(
                    CheckpointStore.open(self.store_path, read_only=True), self.revision_id(output),
                )
                selection = opened.native.sources.adapter_calls
                self.assertEqual((selection.state, selection.reason), (expected_state, expected_reason))
                self.assertNotIn("Conditional comparisons cover", output)
                self.assertNotIn("Both exact signatures accept", output)
                if label == "ambiguous":
                    self.assertEqual({path.module for path in selection.paths}, {"demo.api", "demo.alt"})
                    self.assertFalse(any("/pypi/demo/" in r.url for r in requests))
                else:
                    modules = [r for r in opened.native.sources.acquisition.module_requests if r.request.package == "demo"]
                    self.assertEqual([r.state for r in modules], ["module_examined", "unavailable"])

    def test_first_view_groups_only_complete_shared_adapter_argument_fit(self):
        for label, removed in (("shared", False), ("rejected", True)):
            with self.subTest(label=label):
                self.store_path = self.root / (label + "-store")
                self.report_path = self.root / (label + ".json")
                code, output, _ = self.live(
                    sample_adapter=True, relative_adapter=True, forwarded=False, extra_adapter_call=True,
                    adapter_keyword_removed=removed, guard_arguments=("--follow-adapter-calls",),
                )
                self.assertEqual(code, 0, output)
                first_view = output.split("\nDetailed evidence and action status", 1)[0]
                self.assertIn("Conditional comparisons cover 2 target calls.", output)
                report = read_report(self.report_path)
                self.assertEqual(report.action.state, "abstain")
                if removed:
                    self.assertNotIn("Both exact signatures accept", first_view)
                    self.assertIn("More than one target or compared call is recorded.", first_view)
                    self.assertIn("Local violation: unexpected_keyword: option", output)
                    continue
                self.assertIn("Both exact signatures accept the recorded adapter call's arguments on 2 target paths.",
                              first_view)
                self.assertIn("Named keywords accepted by both: option.", first_view)
                self.assertIn("Installed versions and runtime dispatch remain unresolved", first_view)
                self.assertNotIn("More than one target or compared call is recorded.", first_view)
                for role, version in (("Old", "1.0"), ("Proposed", "2.0")):
                    source_id = next(s.source_id for s in report.sources if
                                     s.retention == "retained_text" and any(
                                         f.name == "version" and f.value == version for f in s.identity)
                                     and any(f.name == "path" and f.value == "demo/api.py" for f in s.identity))
                    self.assertIn(f"{role} {version} signature: {source_id} L1:0 send", first_view)
                    self.assertIn("def send(*, option=None)", self.cold(
                        self.revision_id(output), "--show-source", source_id,
                    ))
                saved_code, saved = self.run_cli(["--open-report", str(self.report_path)])
                self.assertEqual(saved_code, 0, saved)
                summary = first_view.split("Review at a glance\n", 1)[1]
                for reopened in (saved, self.cold(self.revision_id(output))):
                    self.assertEqual(summary, reopened.split("Review at a glance\n", 1)[1].split(
                        "\nDetailed evidence and action status", 1,
                    )[0])

    def test_adapter_call_flag_requires_live_caller_signature_profile(self):
        for arguments in (
            ("owner/target", "1", "--github-auth", "token-env"),
            ("--open-report", "missing.json"),
            ("--open-workspace", "missing", "--revision", "x"),
        ):
            with self.subTest(arguments=arguments), patch("upgradepilot.cli.AcquisitionSession") as session, \
                    redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
                self.run_cli((*arguments, "--follow-adapter-calls"))
            self.assertEqual(caught.exception.code, 2)
            session.assert_not_called()

    def test_live_cli_records_explicit_github_request_allowance(self):
        from upgradepilot.caller_signature_delivery import open_caller_signature_checkpoint
        code, output, _ = self.live(guard_arguments=("--source-github-requests", "56"))
        self.assertEqual(code, 0, output)
        opened = open_caller_signature_checkpoint(CheckpointStore.open(self.store_path, read_only=True),
                                                  self.revision_id(output))
        limits = opened.native.sources.acquisition.transport.limits
        self.assertEqual((limits.github_requests, limits.provider_requests), (56, 100))

    def test_live_cli_rejects_inconsistent_request_allowance_before_opening_workspace(self):
        for allowance in (24, 101):
            with self.subTest(allowance=allowance), patch("upgradepilot.cli.AcquisitionSession") as session:
                code, output = self.run_cli(["owner/target", "1145", "--evidence-profile", "caller-signature",
                    "--source-github-requests", str(allowance), "--workspace-store", str(self.store_path)])
                self.assertEqual(code, 2, output)
                self.assertFalse(self.store_path.exists())
                session.assert_not_called()

    def test_compact_signature_comparison_refuses_to_choose_a_partial_or_mixed_pair(self):
        code, output, _ = self.live()
        self.assertEqual(code, 0, output)
        report = read_report(self.report_path)
        witnesses = tuple(a for a in report.assessments if a.assessment_id.startswith("caller-signature-comparison-"))
        first, second = witnesses
        different_call = replace(second, facts=tuple(
            replace(fact, value="other-call") if fact.name == "root_call_id" else fact
            for fact in second.facts
        ))
        disagreeing_witness = replace(second, assessment_id=f"{second.assessment_id}-conflict", state="undetermined")
        wrong_version = replace(second, facts=tuple(
            replace(fact, value="99.0") if fact.name == "version" else fact for fact in second.facts
        ))
        other_assessments = tuple(a for a in report.assessments if a not in witnesses)
        for assessments, reason in (
            ((first,), "missing an old or proposed witness"),
            ((first, different_call), "More than one target or compared call"),
            ((first, second, disagreeing_witness), "differing or unrecognized outcomes"),
            ((first, wrong_version), "lack a consistent call or version identity"),
        ):
            with self.subTest(reason=reason):
                rendered = render_investigation_report(replace(report, assessments=other_assessments + assessments))
                summary, details = rendered.split("Detailed evidence and action status", 1)
                self.assertIn(reason, summary)
                self.assertNotIn("arguments fit", summary)
                self.assertNotIn("arguments rejected", summary)
                self.assertIn("Conditional caller/signature witness", details)
                self.assertIn("Maintainer action: abstain", details)

    def test_first_view_names_only_unambiguous_retained_rejection_facts(self):
        code, output, _ = self.live()
        self.assertEqual(code, 0, output)
        report = read_report(self.report_path)
        witnesses = tuple(a for a in report.assessments
                          if a.assessment_id.startswith("caller-signature-comparison-"))
        proposed = next(a for a in witnesses if a.state == "rejected")
        other = tuple(a for a in report.assessments if a is not proposed)
        self.assertTrue(any(f.name.startswith("violation_") for f in proposed.facts))

        def first_view_for(*replacements):
            rendered = render_investigation_report(
                replace(report, assessments=other + replacements))
            return rendered.split("Review at a glance\n", 1)[1].split(
                "\nDetailed evidence and action status", 1)[0]

        changed = replace(proposed, facts=tuple(
            replace(fact, value="unexpected_keyword: proxies")
            if fact.name.startswith("violation_") else fact
            for fact in proposed.facts
        ))
        renamed = first_view_for(changed)
        self.assertIn("Rejected keyword: proxies", renamed)
        self.assertNotIn("Rejected keyword: app", renamed)
        self.assertIn("Runtime dependency state: not evaluated", renamed)
        self.assertNotIn("breaks the tests", renamed)

        missing = replace(proposed, facts=tuple(
            fact for fact in proposed.facts if not fact.name.startswith("violation_")))
        unknown = first_view_for(missing)
        self.assertIn("Rejection detail: not recorded in the saved witnesses.", unknown)
        self.assertNotIn("Rejected keyword:", unknown)

        contradictory = replace(changed,
            assessment_id=changed.assessment_id + "-another",
            facts=tuple(
                replace(fact, value="unexpected_keyword: app")
                if fact.name.startswith("violation_") else fact
                for fact in changed.facts
            ))
        ambiguous = first_view_for(changed, contradictory)
        self.assertIn("Witnesses disagree on the recorded rejection details.", ambiguous)
        self.assertNotIn("Rejected keyword:", ambiguous)
        self.assertNotIn("arguments rejected", ambiguous)

        other_reason = replace(proposed, facts=tuple(
            replace(fact, value="missing_required_positional: path")
            if fact.name.startswith("violation_") else fact
            for fact in proposed.facts
        ))
        different = first_view_for(other_reason)
        self.assertIn("Recorded violation: missing_required_positional: path", different)
        self.assertNotIn("Rejected keyword:", different)

    def test_saved_first_view_names_only_adapter_samples_shared_by_the_paired_witnesses(self):
        code, output, _ = self.live(forwarded=False, durable=False)
        self.assertEqual(code, 0, output)
        report = read_report(self.report_path)
        witnesses = tuple(a for a in report.assessments
                          if a.assessment_id.startswith("caller-signature-comparison-"))
        old, proposed = witnesses
        other_assessments = tuple(a for a in report.assessments if a not in witnesses)
        self.assertEqual({a.state for a in witnesses}, {"bound"})
        self.assertNotIn("Sampled adapter versions:", output)

        def sample(source_id, package, version, revision, path):
            facts = {
                "role": "constraint_sample", "package": package, "version": version,
                "repository": f"owner/{package}", "revision": revision, "path": path,
            }
            return ReportSource(
                source_id, "dependency_source", None,
                tuple(ReportFact(name, name, value) for name, value in facts.items()),
                "controlled sample", None, "retained_text", "pass\n", "Source evidence",
            )

        def with_samples(witness, *sources):
            return replace(witness, source_ids=witness.source_ids + tuple(s.source_id for s in sources))

        later = sample("source-901", "z-adapter", "2.0", "b" * 40, "z_adapter/core.py")
        earlier = sample("source-902", "a-adapter", "1.0", "a" * 40, "a_adapter/core.py")
        another_module = sample("source-903", "a-adapter", "1.0", "a" * 40, "a_adapter/api.py")
        different_version = sample("source-904", "a-adapter", "1.1", "c" * 40, "a_adapter/core.py")
        different_revision = sample("source-905", "a-adapter", "1.0", "d" * 40, "a_adapter/core.py")
        missing_version = replace(earlier, identity=tuple(f for f in earlier.identity if f.name != "version"))
        reference_only = replace(earlier, retention="reference_only", content=None)
        mixed = replace(proposed, facts=tuple(
            replace(f, value="alternate-root") if f.name == "root_call_id" else f
            for f in proposed.facts
        ))
        agreed = "Sampled adapter versions: a-adapter 1.0, z-adapter 2.0."
        controls = (
            ("shared samples", (later, earlier), with_samples(old, later, earlier),
             with_samples(proposed, earlier, later), agreed),
            ("same sample in more than one module", (later, earlier, another_module),
             with_samples(old, later, earlier, another_module), with_samples(proposed, earlier, later), agreed),
            ("unrelated sample", (earlier,), old, proposed, None),
            ("different versions", (earlier, different_version),
             with_samples(old, earlier), with_samples(proposed, different_version), None),
            ("different revisions of the same version", (earlier, different_revision),
             with_samples(old, earlier), with_samples(proposed, different_revision), None),
            ("same ambiguous package versions", (earlier, different_version),
             with_samples(old, earlier, different_version), with_samples(proposed, earlier, different_version), None),
            ("missing version", (missing_version,), with_samples(old, missing_version),
             with_samples(proposed, missing_version), None),
            ("reference without retained text", (reference_only,), with_samples(old, reference_only),
             with_samples(proposed, reference_only), None),
            ("mixed call roots", (earlier,), with_samples(old, earlier), with_samples(mixed, earlier), None),
        )
        for label, sources, old_witness, proposed_witness, expected in controls:
            with self.subTest(label=label):
                witness_sources = {
                    witness.assessment_id: witness.source_ids
                    for witness in (old_witness, proposed_witness)
                }
                selected = replace(
                    report, sources=report.sources + sources,
                    assessments=other_assessments + (old_witness, proposed_witness),
                    findings=tuple(
                        replace(finding, source_ids=witness_sources[finding.assessment_id])
                        if finding.assessment_id in witness_sources else finding
                        for finding in report.findings
                    ),
                )
                path = self.root / "sample-control.json"
                payload = encode_report(selected)
                path.write_bytes(payload)
                code, saved = self.run_cli(["--open-report", str(path)])
                self.assertEqual(code, 0, saved)
                first_view = saved.split("\nDetailed evidence and action status", 1)[0]
                if expected is None:
                    self.assertNotIn("Sampled adapter versions:", first_view)
                else:
                    self.assertIn(f"Proposed 2.0: arguments fit\n{expected}\nApplies under", first_view)
                    self.assertEqual(first_view.count("Sampled adapter versions:"), 1)
                if label == "mixed call roots":
                    self.assertIn("More than one target or compared call is recorded.", first_view)
                self.assertIn("Maintainer action: abstain", saved)
                self.assertEqual(path.read_bytes(), payload)

    def test_matching_cli_guards_preserve_comparisons_sources_and_request_allocation(self):
        """Exercise the real CLI/application/clients/worker, including absent guards.

        Uppercase and individual guards must reach the same native comparison;
        supplying a guard must not add another prefix or change source work.
        """
        from upgradepilot.caller_signature_delivery import open_caller_signature_checkpoint
        cases = (
            ("unguarded", (), 40),
            ("both", ("--expected-base", "B"*40, "--expected-head", "A"*40), 40),
            ("base", ("--expected-base", "b"*40), 40),
            ("head", ("--expected-head", "a"*40), 40),
            ("sha256", ("--expected-base", "B"*64, "--expected-head", "A"*64), 64),
        )
        reference = None
        for label, arguments, size in cases:
            with self.subTest(label=label):
                self.store_path = self.root / f"{label}-store"
                self.report_path = self.root / f"{label}-report.json"
                code, output, requests = self.live(guard_arguments=arguments, target_object_id_length=size)
                self.assertEqual(code, 0, output)
                self.assertEqual(len(requests), 23)
                # The normal changed-file client rechecks PR identity after its
                # paginated diff read. Guarding must preserve that protection.
                self.assertEqual(sum(r.url.endswith("/pulls/1145") for r in requests), 2)
                report = read_report(self.report_path)
                comparisons = tuple(a for a in report.assessments if a.assessment_id.startswith("caller-signature-comparison-"))
                self.assertEqual({a.state for a in comparisons}, {"bound", "rejected"})
                if size == 40:
                    # New observations have distinct times and native snapshot IDs.
                    # Compare original text plus deterministic native facts/paths/
                    # premises/admission/work, not byte identity of timed envelopes.
                    sources = tuple(replace(source, retrieved_at=None,
                        identity=tuple(f for f in source.identity if f.name != "acquisition_snapshot_at"))
                        for source in report.sources if source.kind != "producer_assessment")
                    opened = open_caller_signature_checkpoint(
                        CheckpointStore.open(self.store_path, read_only=True), self.revision_id(output))
                    native = opened.native
                    evidence = (comparisons, sources, report.production_limits, report.action,
                        native.sources.catalog, native.sources.modules, native.sources.analysis_limits,
                        native.sources.acquisition.transport.limits, native.comparison.result)
                    if reference is None:
                        reference = evidence
                    else:
                        self.assertEqual(evidence, reference)
                else:
                    self.assertIn("a"*64, [fact.value for fact in report.identity])

    def test_cli_revision_mismatch_stops_after_one_charged_pr_observation(self):
        for flag in ("--expected-base", "--expected-head"):
            with self.subTest(flag=flag):
                identity, session, dispatched = acquisition_controls.NativeSourceClientCompositionTests().controlled_transport()
                self.store_path = self.root / (flag.removeprefix("--") + "-store")
                with patch("upgradepilot.cli.AcquisitionSession", return_value=session), \
                     patch("socket.socket.connect", side_effect=AssertionError("network forbidden")), \
                     patch("upgradepilot.investigation.collect_source_progress") as sources, \
                     patch("upgradepilot.investigation.run_source_analysis") as worker:
                    code, output = self.run_cli([identity.repository, str(identity.number),
                        "--evidence-profile", "caller-signature", "--workspace-store", str(self.store_path),
                        "--save-report", str(self.report_path), flag, "f"*40])
                self.assertEqual(code, 3, output)
                self.assertEqual((len(dispatched), session.github_requests, session.provider_requests), (1, 1, 1))
                self.assertTrue(dispatched[0].url.endswith("/pulls/1145"))
                sources.assert_not_called()
                worker.assert_not_called()
                self.assertIn("no confirmed revision", output)
                self.assertFalse(self.report_path.exists())
                receipt = CheckpointStore.open(self.store_path).backup(self.root / flag.removeprefix("--"))
                self.assertEqual(receipt.revision_count, 0)

    def test_application_delivery_forwards_individual_guards_before_source_work(self):
        from upgradepilot.caller_signature_delivery import investigate_and_deliver_caller_signature
        from upgradepilot.workspace.lifecycle_host import InvestigationWorkspaceHost
        for keyword in ("expected_base", "expected_head"):
            with self.subTest(keyword=keyword):
                identity, session, dispatched = acquisition_controls.NativeSourceClientCompositionTests().controlled_transport()
                host = InvestigationWorkspaceHost()
                with patch("socket.socket.connect", side_effect=AssertionError("network forbidden")):
                    outcome = investigate_and_deliver_caller_signature(identity.repository, identity.number,
                        session=session, host=host, **{keyword: "f"*40})
                self.assertEqual((len(dispatched), session.github_requests), (1, 1))
                self.assertIsNone(outcome.recoverable_revision)
                self.assertIsNone(outcome.report)
                self.assertEqual([(p.stage, p.reason) for p in outcome.problems], [("acquisition", "ValueError")])

    def test_guard_argument_errors_precede_credentials_sessions_and_offline_reads(self):
        for flag in ("--expected-base", "--expected-head"):
            cases = [
                ["owner/target", "1", "--evidence-profile", "caller-signature", flag, value]
                for value in ("main", "a"*39, "a"*41, "a"*63, "g"*40, " " + "a"*40, "a"*40 + "\n")
            ]
            cases += [
                ["owner/target", "1", "--github-auth", "token-env", flag, "main"],
                ["--open-report", "missing.json", flag, "a"*40],
                ["--open-workspace", "missing", "--revision", "x", flag, "a"*40],
                ["--open-report", "missing.json", "--evidence-profile", "caller-signature", flag, "a"*40],
            ]
            for arguments in cases:
                with self.subTest(arguments=arguments), \
                     patch("upgradepilot.cli.AcquisitionSession") as session, \
                     patch("upgradepilot.cli.os.getenv") as getenv, \
                     patch("upgradepilot.cli.read_report") as report, \
                     patch("upgradepilot.cli._open_workspace") as workspace, redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as caught:
                        self.run_cli(arguments)
                    self.assertEqual(caught.exception.code, 2)
                    session.assert_not_called()
                    getenv.assert_not_called()
                    report.assert_not_called()
                    workspace.assert_not_called()

    def test_analysis_failure_offers_exact_source_only_cold_recovery(self):
        with patch("upgradepilot.investigation.run_source_analysis", side_effect=RuntimeError("controlled analysis failure")) as worker:
            code, output, requests = self.live()
        self.assertEqual(code, 10, output)
        self.assertEqual(worker.call_count, 1)
        self.assertEqual(len(requests), 23)
        self.assertFalse(self.report_path.exists())
        revision_id = self.revision_id(output)
        restored = self.cold(revision_id)
        self.assertIn("retained report/action absent", restored)
        self.assertIn("comparison: False; report: False", restored)
        file_id = next(line.split()[2] for line in restored.splitlines() if line.startswith("Retained file:"))
        self.assertIn("BEGIN LITERAL SOURCE TEXT", self.cold(revision_id, "--show-source", file_id))

    def test_partial_acquisition_is_successful_delivery_with_honest_coverage(self):
        code, output, _ = self.live(proposed_missing=True, forwarded=False)
        self.assertEqual(code, 0, output)
        report = read_report(self.report_path)
        coverage = next(a for a in report.assessments if a.assessment_id == "caller-signature-coverage")
        self.assertEqual(coverage.state, "partial")
        self.assertEqual(report.action.state, "abstain")
        self.assertIn("unavailable", self.report_path.read_text())

    def test_unsupported_dependency_delivers_explained_non_evaluation(self):
        from upgradepilot.dependency.change import DependencyChangeProblem
        from upgradepilot.investigation_inputs import acquire_dependency_inputs
        def unsupported(*args, **kwargs):
            inputs = acquire_dependency_inputs(*args, **kwargs)
            return replace(inputs, dependency=DependencyChangeProblem(
                "no_supported_dependency_file", "Controlled unsupported declaration."), source_contexts=())
        with patch("upgradepilot.investigation.acquire_dependency_inputs", side_effect=unsupported), patch("upgradepilot.investigation.run_source_analysis") as worker:
            code, output, requests = self.live()
        self.assertEqual(code, 0, output)
        worker.assert_not_called()
        self.assertEqual(len(requests), 3)
        report = read_report(self.report_path)
        self.assertEqual(next(a for a in report.assessments if a.assessment_id == "dependency").state, "unsupported")
        self.assertIn(report.report_id, self.cold(self.revision_id(output)))

    def test_external_save_failure_preserves_workspace_report_delivery(self):
        self.report_path.write_text("existing")
        code, output, _ = self.live()
        self.assertEqual(code, 5, output)
        self.assertEqual(self.report_path.read_text(), "existing")
        self.assertIn("report: True", self.cold(self.revision_id(output)))

    def test_report_projection_failure_preserves_comparison_and_no_report(self):
        with patch("upgradepilot.caller_signature_delivery.project_caller_signature_report", side_effect=ValueError("controlled projection failure")):
            code, output, _ = self.live()
        self.assertEqual(code, 8, output)
        self.assertFalse(self.report_path.exists())
        self.assertIn("comparison: True; report: False", self.cold(self.revision_id(output)))

    def test_lost_report_acknowledgement_is_inspected_without_retry(self):
        real_publish = CheckpointStore.publish
        attempted = []
        def lose_receipt(store, revision):
            receipt = real_publish(store, revision)
            if revision.lifecycle_history.records and revision.lifecycle_history.records[-1].kind == "view_delivery":
                attempted.append(revision)
                raise UnconfirmedPublication(revision.lineage_id, revision.revision_id)
            return receipt
        with patch.object(CheckpointStore, "publish", lose_receipt):
            code, output, requests = self.live()
        self.assertEqual(code, 11, output)
        self.assertEqual(len(attempted), 1)
        self.assertEqual(len(requests), 23)
        self.assertIn("exact inspection: published", output)
        self.assertEqual(self.revision_id(output), attempted[0].revision_id)
        self.assertIn("report: True", self.cold(attempted[0].revision_id))

    def test_failed_acknowledgement_inspection_preserves_unknown_and_predecessor(self):
        real_publish = CheckpointStore.publish
        attempted = []
        def lose_receipt(store, revision):
            receipt = real_publish(store, revision)
            if revision.lifecycle_history.records and revision.lifecycle_history.records[-1].kind == "view_delivery":
                attempted.append(revision)
                raise UnconfirmedPublication(revision.lineage_id, revision.revision_id)
            return receipt
        with patch.object(CheckpointStore, "publish", lose_receipt), patch.object(CheckpointStore, "inspect_publication", side_effect=CheckpointStorageError("storage_io_error", "controlled inspection failure")):
            code, output, requests = self.live()
        self.assertEqual(code, 11, output)
        self.assertEqual(len(requests), 23)
        self.assertIn("exact inspection: unknown", output)
        self.assertEqual(self.revision_id(output), attempted[0].predecessor_id)
        self.assertIn("report: False", self.cold(self.revision_id(output)))
        self.assertIn("report: True", self.cold(attempted[0].revision_id))

    def test_known_failed_report_publication_preserves_predecessor(self):
        real_publish = CheckpointStore.publish
        def fail_delivery(store, revision):
            if revision.lifecycle_history.records and revision.lifecycle_history.records[-1].kind == "view_delivery":
                raise CheckpointStorageError("storage_full", "controlled full disk")
            return real_publish(store, revision)
        with patch.object(CheckpointStore, "publish", fail_delivery):
            code, output, _ = self.live()
        self.assertEqual(code, 11, output)
        self.assertIn("exact inspection: not_published", output)
        self.assertIn("comparison: True; report: False", self.cold(self.revision_id(output)))

    def test_volatile_delivery_and_preinitialization_failure_have_earned_handoffs(self):
        code, output, _ = self.live(durable=False)
        self.assertEqual(code, 0, output)
        self.assertIn("volatile-only", output)
        self.assertNotIn("Open confirmed revision:", output)
        from upgradepilot.github.api import GitHubAcquisitionError
        with patch("upgradepilot.investigation.acquire_dependency_inputs", side_effect=GitHubAcquisitionError("offline", reason="transport_error")):
            code, output, requests = self.live(save=False)
        self.assertEqual(code, 3, output)
        self.assertEqual(requests, [])
        self.assertIn("no confirmed revision", output)
        self.assertNotIn("Open confirmed revision:", output)

    def test_offline_argument_conflicts_fail_before_clients_or_credentials(self):
        for extra in (["--github-auth", "anonymous"], ["--evidence-profile", "caller-signature"],
                      ["owner/target", "1"], ["--save-report", "x"], ["--workspace-store", "x"],
                      ["--open-report", "x"]):
            with self.subTest(extra=extra), patch("upgradepilot.cli.AcquisitionSession") as client, patch("upgradepilot.cli.os.getenv") as getenv, redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as caught:
                    self.run_cli(["--open-workspace", str(self.store_path), "--revision", "x", *extra])
                self.assertEqual(caught.exception.code, 2)
                client.assert_not_called()
                getenv.assert_not_called()

    def test_missing_selected_revision_has_no_fallback(self):
        self.live()
        code, output = self.run_cli(["--open-workspace", str(self.store_path), "--revision", "absent"])
        self.assertEqual(code, 9, output)
        self.assertIn("missing_checkpoint_revision", output)

    def test_report_reader_refuses_unadmitted_comparison_states(self):
        self.live()
        report = read_report(self.report_path)
        for state in ("compatible", "safe", "tested"):
            assessments = tuple(replace(a, state=state) if a.assessment_id.startswith("caller-signature-comparison-") else a
                                for a in report.assessments)
            with self.subTest(state=state), self.assertRaises(ReportValidationError):
                encode_report(replace(report, assessments=assessments))
        code, output = self.run_cli(["--open-report", str(self.report_path)])
        self.assertEqual(code, 0, output)
        self.assertIn(report.report_id, output)

    def test_render_failure_preserves_the_retained_report(self):
        with patch("upgradepilot.cli.render_investigation_report", side_effect=ValueError("controlled render failure")):
            code, output, _ = self.live()
        self.assertEqual(code, 8, output)
        self.assertIn("report: True", self.cold(self.revision_id(output)))

    def test_report_encoding_capacity_refusal_preserves_evidence(self):
        with patch("upgradepilot.report_file.MAX_REPORT_BYTES", 1024):
            code, output, _ = self.live()
        self.assertEqual(code, 8, output)
        self.assertFalse(self.report_path.exists())
        self.assertIn("comparison: True; report: False", self.cold(self.revision_id(output)))

    def test_competing_publication_never_switches_to_the_competing_head(self):
        real_publish = CheckpointStore.publish
        attempted = []
        def conflict(store, revision):
            if revision.lifecycle_history.records and revision.lifecycle_history.records[-1].kind == "view_delivery":
                attempted.append(revision)
                real_publish(store, replace(revision, revision_id="competing-report"))
            return real_publish(store, revision)
        with patch.object(CheckpointStore, "publish", conflict):
            code, output, requests = self.live()
        self.assertEqual(code, 11, output)
        self.assertEqual(len(requests), 23)
        self.assertEqual(len(attempted), 1)
        self.assertEqual(self.revision_id(output), attempted[0].predecessor_id)
        self.assertIn("exact inspection: not_published", output)
        restored = self.cold(self.revision_id(output))
        self.assertIn("Later revisions excluded: 1", restored)
        self.assertIn("report: False", restored)

    def test_preexecution_head_conflict_is_publication_failure_without_pending_write(self):
        real_publish = CheckpointStore.publish
        def advance_after_intent(store, revision):
            receipt = real_publish(store, revision)
            if revision.lifecycle_history.records and revision.lifecycle_history.records[-1].kind == "execution_attempt":
                real_publish(store, replace(revision, revision_id="competing-before-execution", predecessor_id=revision.revision_id))
            return receipt
        with patch.object(CheckpointStore, "publish", advance_after_intent):
            code, output, requests = self.live()
        self.assertEqual(code, 11, output)
        self.assertEqual(len(requests), 3)
        self.assertIn("publication_head_changed_before_execution", output)
        self.assertNotIn("Publication attempt:", output)
        self.assertIn("Later revisions excluded: 1", self.cold(self.revision_id(output)))

    def test_fixed_workspace_consumer_offers_native_sources_and_comparison_pages(self):
        from upgradepilot.caller_signature_delivery import open_caller_signature_checkpoint
        from upgradepilot.workspace.consumer_access import WorkspaceEvidenceAccess
        from upgradepilot.workspace.lifecycle_host import InvestigationWorkspaceHost
        from upgradepilot.workspace.lifecycle_records import InvestigationNeed, ViewDelivery
        _, output, _ = self.live()
        store = CheckpointStore.open(self.store_path)
        opened = open_caller_signature_checkpoint(store, self.revision_id(output))
        revision = opened.selected.revision
        host = InvestigationWorkspaceHost(store=store, lineage_id=revision.lineage_id)
        bases = {r.basis_revision_id: store.read_revision(revision.lineage_id, r.basis_revision_id,
                  expected_target=revision.boundary.target).revision.boundary for r in revision.lifecycle_history.records}
        host.restore(opened.selected, bases=bases)
        access = WorkspaceEvidenceAccess(host, opened.native.sources.catalog,
            native_families=("caller_signature_sources", "caller_signature_comparison"), max_native_bytes=4096)
        host.configure(authority=None, capabilities=(), methods=(access.method,))
        ids = tuple(r.record_id for r in revision.boundary.records)
        purpose = host.add_purpose(InvestigationNeed("source_review", "Inspect retained evidence.", access.scope), native_record_ids=ids)
        delivery = access.native_view(purpose, ("caller_signature_sources", "caller_signature_comparison"))
        value = host.lifecycle_value(delivery)
        self.assertIsInstance(value, ViewDelivery)
        payload = json.loads(value.retained_content)
        self.assertTrue(payload["omitted"])
        record_id = next(r.record_id for r in revision.boundary.records if r.family == "caller_signature_comparison")
        page = access.native_page(purpose, record_id, character_count=100)
        page_content = json.loads(host.lifecycle_value(page).retained_content)
        original = next(r.payload.decode() for r in revision.boundary.records if r.record_id == record_id)
        self.assertEqual(page_content["text"], original[:100])

    def test_unsupported_retained_report_method_refuses_without_fallback(self):
        from upgradepilot.caller_signature_delivery import REPORT_METHOD, REPORT_REPRESENTATION, open_caller_signature_checkpoint
        from upgradepilot.workspace.lifecycle_host import InvestigationWorkspaceHost
        from upgradepilot.workspace.lifecycle_records import InvestigationNeed
        _, output, _ = self.live()
        original_id = self.revision_id(output)
        store = CheckpointStore.open(self.store_path)
        opened = open_caller_signature_checkpoint(store, original_id)
        revision = opened.selected.revision
        host = InvestigationWorkspaceHost(store=store, lineage_id=revision.lineage_id)
        bases = {r.basis_revision_id: store.read_revision(revision.lineage_id, r.basis_revision_id,
                  expected_target=revision.boundary.target).revision.boundary for r in revision.lifecycle_history.records}
        host.restore(opened.selected, bases=bases)
        unsupported = replace(REPORT_METHOD, version="999")
        host.configure(authority=None, capabilities=(), methods=(unsupported,))
        ids = tuple(r.record_id for r in revision.boundary.records)
        purpose = host.add_purpose(InvestigationNeed("report", "Controlled unsupported delivery.", "report"), native_record_ids=ids)
        view = host.prepare_view("report", ids, selection_limit="Controlled complete native basis.")
        host.deliver_view(purpose, view.view_id, representation=REPORT_REPRESENTATION,
                          content=encode_report(opened.report).decode(), method=unsupported)
        code, output = self.run_cli(["--open-workspace", str(self.store_path), "--revision", host.current.revision_id])
        self.assertEqual(code, 9, output)
        self.assertIn("unsupported_report_projection", output)
        self.assertIn(opened.report.report_id, self.cold(original_id))

    def test_unknown_report_representation_is_unsupported_rather_than_absent(self):
        from upgradepilot.caller_signature_delivery import REPORT_METHOD, open_caller_signature_checkpoint
        from upgradepilot.workspace.lifecycle_host import InvestigationWorkspaceHost
        from upgradepilot.workspace.lifecycle_records import InvestigationNeed
        _, output, _ = self.live()
        store = CheckpointStore.open(self.store_path)
        opened = open_caller_signature_checkpoint(store, self.revision_id(output))
        revision = opened.selected.revision
        host = InvestigationWorkspaceHost(store=store, lineage_id=revision.lineage_id)
        bases = {r.basis_revision_id: store.read_revision(revision.lineage_id, r.basis_revision_id,
                  expected_target=revision.boundary.target).revision.boundary for r in revision.lifecycle_history.records}
        host.restore(opened.selected, bases=bases)
        host.configure(authority=None, capabilities=(), methods=(REPORT_METHOD,))
        ids = tuple(r.record_id for r in revision.boundary.records)
        purpose = host.add_purpose(InvestigationNeed("report", "Controlled future encoding.", "report"), native_record_ids=ids)
        view = host.prepare_view("report", ids, selection_limit="Controlled complete native basis.")
        host.deliver_view(purpose, view.view_id, representation="upgradepilot-investigation-report/schema999",
                          content=encode_report(opened.report).decode(), method=REPORT_METHOD)
        code, output = self.run_cli(["--open-workspace", str(self.store_path), "--revision", host.current.revision_id])
        self.assertEqual(code, 9, output)
        self.assertIn("unsupported_report_projection", output)


if __name__ == "__main__":
    unittest.main()
