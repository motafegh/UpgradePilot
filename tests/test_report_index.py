"""Explicit saved-report index: ordinary producer fixtures, no discovery or acquisition."""
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from io import StringIO
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch, call

from test_cli import _supported_investigation
from test_investigation import _Harness, _run, _dependency
from test_report_ci_handoff import fabricated_capture
from upgradepilot.cli import main
from upgradepilot.report_file import read_report, save_report
from upgradepilot.report_projection import project_investigation_report


class SavedReportIndexTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def saved(self, label, report):
        path = self.root / (label + ".json")
        save_report(report, path)
        return str(path)

    def invoke(self, paths, status):
        before = {p.name: p.read_bytes() for p in self.root.iterdir() if p.is_file()}
        out = StringIO()
        with (patch("upgradepilot.cli.read_report", wraps=read_report) as reader,
              patch("upgradepilot.cli.investigate_public_pull_request", side_effect=AssertionError),
              patch("upgradepilot.cli.AcquisitionSession", side_effect=AssertionError),
              patch("upgradepilot.cli.CheckpointStore.open", side_effect=AssertionError),
              patch("upgradepilot.cli.save_report", side_effect=AssertionError),
              patch("socket.socket.connect", side_effect=AssertionError),
              redirect_stdout(out)):
            self.assertEqual(main(["--index-reports", *paths]), status)
            self.assertEqual(reader.call_args_list, [call(path) for path in paths])
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir() if p.is_file()})
        self.assertIn("no pair compared or recommended", out.getvalue())
        return out.getvalue()

    def test_mixed_explicit_list(self):
        a = self.saved("report one", fabricated_capture())
        b = self.saved("other attempt", fabricated_capture("attempt"))
        c = self.saved("other head", fabricated_capture("head"))
        d = self.saved("mixed declarations", fabricated_capture("mixed"))
        e = self.saved("legacy generator", replace(fabricated_capture(), generator_version="6"))
        f = self.root / "corrupt.json"
        f.write_bytes(b"fabricated corrupt report")
        absent = str(self.root / "absent.json")
        ignored = self.saved("not selected", fabricated_capture())
        paths = [a, b, c, str(f), d, absent, e]
        text = self.invoke(paths, 6)
        for i, path in enumerate(paths, 1):
            self.assertIn(f"[{i}] {path!r}", text)
        self.assertNotIn(ignored, text)
        self.assertIn("Recorded run 101 attempt 1", text)
        self.assertIn("Recorded run 101 attempt 2", text)
        self.assertIn("Head: " + "c" * 40, text)
        self.assertIn("required recorded workflow/attempt missing", text)
        self.assertIn("Declared-job comparison scope not established", text)
        self.assertIn("Unsupported ordinary report generator", text)
        self.assertEqual(text.count("Saved report rejected or unavailable"), 2)
        self.assertIn("Recorded action: abstain", text)
        self.assertIn("Attempt facts source-", text)

    def test_matching_labels_no_pair_inference(self):
        a = self.saved("first", fabricated_capture())
        b = self.saved("same labels different coordinates", fabricated_capture("coordinates"))
        # Both are individually admitted; pair comparison still refuses.
        text = self.invoke([a, b], 0)
        self.assertEqual(text.count("Individual declared-job scope admitted: 2"), 2)
        self.assertIn("Matching labels or identity alone do not establish pair compatibility", text)
        with redirect_stdout(StringIO()) as out:
            self.assertEqual(main(["--compare-ci-coverage", a, b]), 6)
        self.assertIn("Incompatible observed scope", out.getvalue())

    def test_nonmatrix_attempt_identity_separate(self):
        h = _Harness()
        h.set_workflow("jobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n"
                       "      - uses: actions/checkout@v4\n"
                       "      - run: pip install -r requirements.txt\n")
        report = project_investigation_report(_run(h, _dependency()))
        text = self.invoke([self.saved("ordinary", report)], 6)
        self.assertIn("Recorded run 101 attempt 1", text)
        self.assertIn("no retained matrix instance records", text)

    def test_conflicting_attempt_locator(self):
        report = fabricated_capture()
        source = next(s for s in report.sources if s.kind == "workflow_execution")
        wrong = replace(source, locator=source.locator.replace("/101/", "/999/"))
        report = replace(report, sources=tuple(wrong if s == source else s for s in report.sources))
        text = self.invoke([self.saved("conflict", report)], 6)
        self.assertIn("Exact recorded attempt scope is inconsistent", text)
        self.assertNotIn("Recorded run", text)

    def test_multiple_attempt_records_refuse_single_scope(self):
        report = fabricated_capture()
        source = next(s for s in report.sources if s.kind == "workflow_execution")
        extra = replace(source, source_id="source-999", locator=source.locator.replace("/101/", "/102/"),
                        identity=tuple(replace(f, value="102") if f.name == "run_id" else f
                                       for f in source.identity))
        report = replace(report, sources=(*report.sources, extra))
        text = self.invoke([self.saved("multiple attempts", report)], 6)
        self.assertIn("multiple recorded workflows/attempts", text)
        self.assertNotIn("Recorded run", text)

    def test_maximum_list_preserves_order_without_pair_inference(self):
        a = self.saved("first", fabricated_capture())
        b = self.saved("second", fabricated_capture("attempt"))
        text = self.invoke([a, b] * 8, 0)
        self.assertEqual(text.count("Individual declared-job scope admitted"), 16)
        self.assertIn(f"[16] {b!r}", text)

    def test_conflicting_proposal_source(self):
        report = fabricated_capture()
        source = next(s for s in report.sources if s.kind == "pull_request")
        wrong = replace(source, identity=tuple(replace(f, value="c" * 40) if f.name == "head_sha" else f
                                               for f in source.identity))
        report = replace(report, sources=tuple(wrong if s == source else s for s in report.sources))
        text = self.invoke([self.saved("disputed", report)], 6)
        self.assertIn("Proposal identity not established", text)
        self.assertIn("Workflow-attempt identity not admitted without proposal identity", text)
        self.assertNotIn("Recorded run", text)

    def test_directory_is_not_discovered(self):
        folder = self.root / "folder"
        folder.mkdir()
        save_report(fabricated_capture(), folder / "inside.json")
        text = self.invoke([str(folder)], 6)
        self.assertIn("Saved report rejected or unavailable", text)
        self.assertNotIn("inside.json", text)

    def test_bounds_and_mode_conflicts_before_reading(self):
        cases = (["--index-reports"], ["--index-reports", *(str(i) for i in range(17))],
                 ["--index-reports", "a", "--index-reports", "b"],
                 ["--index-reports", "a", "--open-report", "b"],
                 ["--index-reports", "a", "--compare-reports", "b", "c"],
                 ["--index-reports", "a", "--compare-ci-coverage", "b", "c"],
                 ["--index-reports", "a", "--github-auth", "token-env"],
                 ["--index-reports", "a", "--open-workspace", "store"],
                 ["--index-reports", "a", "--save-report", "out"])
        for argv in cases:
            with self.subTest(argv=argv), patch("upgradepilot.cli.read_report", side_effect=AssertionError), redirect_stderr(StringIO()), self.assertRaises(SystemExit) as exc:
                main(argv)
            self.assertEqual(exc.exception.code, 2)

    def test_installed_invocation(self):
        a = self.saved("one", fabricated_capture())
        b = self.saved("two", project_investigation_report(_supported_investigation()))
        before = Path(a).read_bytes(), Path(b).read_bytes()
        command = [sys.executable, "-I", "-m", "upgradepilot", "--index-reports", a, b]
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 6, result.stdout + result.stderr)
        self.assertIn("Individual declared-job scope admitted", result.stdout)
        self.assertIn("Workflow-attempt identity not established", result.stdout)
        self.assertEqual(before, (Path(a).read_bytes(), Path(b).read_bytes()))
