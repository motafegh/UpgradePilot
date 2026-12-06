"""Staged offline review of two explicitly selected fabricated saved reports."""
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from io import StringIO
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import call, patch

from test_report_ci_handoff import fabricated_capture
from upgradepilot.cli import main
from upgradepilot.report_ci_handoff import compare_ci_captures
from upgradepilot.report_file import read_report, save_report


class SavedReviewSummaryTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.left = Path(self.temp.name) / "left report.json"
        self.right = Path(self.temp.name) / "right report.json"

    def invoke(self, first, second, status, *, ci_called=True):
        save_report(first, self.left)
        if isinstance(second, bytes):
            self.right.write_bytes(second)
        elif second is not None:
            save_report(second, self.right)
        paths = [str(self.left), str(self.right)]
        before = {p: Path(p).read_bytes() for p in paths if Path(p).exists()}
        out = StringIO()
        with (patch("upgradepilot.cli.read_report", wraps=read_report) as reader,
              patch("upgradepilot.report_ci_handoff.compare_ci_captures", wraps=compare_ci_captures) as gate,
              patch("upgradepilot.cli.investigate_public_pull_request", side_effect=AssertionError),
              patch("upgradepilot.cli.AcquisitionSession", side_effect=AssertionError),
              patch("upgradepilot.cli.CheckpointStore.open", side_effect=AssertionError),
              patch("upgradepilot.cli.save_report", side_effect=AssertionError),
              patch("socket.socket.connect", side_effect=AssertionError),
              redirect_stdout(out)):
            self.assertEqual(main(["--review-reports", *paths]), status, out.getvalue())
            self.assertEqual(reader.call_args_list, [call(p) for p in paths])
            self.assertEqual(gate.call_count, int(ci_called))
        self.assertEqual(before, {p: Path(p).read_bytes() for p in paths if Path(p).exists()})
        self.assertEqual(read_report(self.left), first)
        self.assertEqual(first.action.state, "abstain")
        if second is not None and not isinstance(second, bytes):
            self.assertEqual(read_report(self.right), second)
            self.assertEqual(second.action.state, "abstain")
        text = out.getvalue()
        self.assertIn("Recorded actions unchanged", text)
        if status:
            self.assertNotIn("3. Recorded capture observations", text)
            self.assertNotIn("Declared job package;", text)
        return text

    def test_admitted_pair_walks_all_stages(self):
        text = self.invoke(fabricated_capture(), fabricated_capture("missing"), 0)
        self.assertLess(text.index("1. Saved inputs"), text.index("2. CI comparability"))
        self.assertLess(text.index("2. CI comparability"), text.index("3. Recorded capture"))
        self.assertIn("Proposal comparison: same captured proposal", text)
        self.assertIn("CI comparison admitted", text)
        self.assertNotIn("Evidence for reconsideration", text)
        self.assertIn("Left: associated reported job 301 (completed / success)", text)
        self.assertIn("Right: job evidence missing/unavailable", text)
        self.assertIn("Left: aggregate CI supported_runtime_correlated", text)
        self.assertIn("Right: aggregate CI supported_runtime_correlated", text)
        self.assertIn("recorded action abstain", text)
        self.assertIn("actions/runs/101/attempts/1", text)
        for path in (self.left, self.right):
            self.assertIn(f"--open-report '{path}' --show-facts", text)
        self.assertIn("not proof of command execution", text)

    def test_explicit_skip_not_missing(self):
        text = self.invoke(fabricated_capture("missing"), fabricated_capture("skipped"), 0)
        self.assertIn("Left: job evidence missing/unavailable", text)
        self.assertIn("Right: explicit skipped 301", text)

    def test_no_difference_not_equality(self):
        text = self.invoke(fabricated_capture(), fabricated_capture(), 0)
        self.assertIn("No difference in the compared declared-job", text)
        self.assertIn("no freshness or equal-evidence claim", text)

    def test_unassigned_skip_separate(self):
        text = self.invoke(fabricated_capture(), fabricated_capture("unassigned"), 0)
        self.assertIn("Right unassigned observation: explicit skipped 999", text)
        self.assertIn("declared origin unresolved", text)

    def test_moved_head_stops_before_ci(self):
        text = self.invoke(fabricated_capture(), fabricated_capture("head"), 6, ci_called=False)
        self.assertIn("Proposal comparison: different head/base", text)
        self.assertIn("STOP at proposal identity", text)
        self.assertNotIn("2. CI comparability", text)

    def test_unsupported_proposal_stops_before_ci(self):
        text = self.invoke(fabricated_capture(), replace(fabricated_capture(), generator_version="6"),
                           6, ci_called=False)
        self.assertIn("Unsupported ordinary report generator", text)
        self.assertIn("STOP at proposal identity", text)

    def test_different_attempt_stops_with_individual_locators(self):
        text = self.invoke(fabricated_capture(), fabricated_capture("attempt"), 6)
        self.assertIn("Proposal comparison: same captured proposal", text)
        self.assertIn("STOP at CI comparability", text)
        self.assertIn("Incompatible observed scope", text)
        self.assertIn("actions/runs/101/attempts/1", text)
        self.assertIn("actions/runs/101/attempts/2", text)

    def test_missing_job_name_evidence_question(self):
        right = fabricated_capture()
        source = next(s for s in right.sources if s.kind == "workflow_execution")
        missing = replace(source, identity=tuple(f for f in source.identity if f.name != "job_301_name"))
        right = replace(right, sources=tuple(missing if s == source else s for s in right.sources))
        text = self.invoke(fabricated_capture(), right, 6)
        self.assertIn("Missing retained evidence in refused capture: " + source.source_id, text)
        self.assertIn(source.locator, text)
        self.assertIn("Recorded job name facts absent: job_301_name", text)
        self.assertIn("Names from the other capture do not fill this gap", text)
        self.assertIn("Other requirements remain unchecked", text)

    def test_conflicting_scope_has_no_missing_evidence_question(self):
        text = self.invoke(fabricated_capture(), fabricated_capture("other_job"), 6)
        self.assertIn("associated job IDs differ", text)
        self.assertNotIn("Evidence for reconsideration", text)

    def test_mixed_scope_stops_with_reason(self):
        text = self.invoke(fabricated_capture(), fabricated_capture("mixed"), 6)
        self.assertIn("Declared instance scope unavailable or unresolved", text)
        self.assertIn("STOP at CI comparability", text)

    def test_corrupt_input_stops_at_input(self):
        text = self.invoke(fabricated_capture(), b"fabricated corrupt report", 6, ci_called=False)
        self.assertIn("STOP at saved inputs", text)

    def test_missing_input_stops_at_input(self):
        text = self.invoke(fabricated_capture(), None, 6, ci_called=False)
        self.assertIn("STOP at saved inputs", text)

    def test_invalid_modes_do_not_read(self):
        cases = (["--review-reports", "a"],
                 ["--review-reports", "a", "b", "--review-reports", "c", "d"],
                 ["--review-reports", "a", "b", "--index-reports", "c"],
                 ["--review-reports", "a", "b", "--compare-reports", "c", "d"],
                 ["--review-reports", "a", "b", "--compare-ci-coverage", "c", "d"],
                 ["--review-reports", "a", "b", "--github-auth", "token-env"],
                 ["--review-reports", "a", "b", "--open-workspace", "c"],
                 ["--review-reports", "a", "b", "--save-report", "c"])
        for argv in cases:
            with self.subTest(argv=argv), patch("upgradepilot.cli.read_report", side_effect=AssertionError), redirect_stderr(StringIO()), self.assertRaises(SystemExit) as exc:
                main(argv)
            self.assertEqual(exc.exception.code, 2)

    def test_installed_module(self):
        save_report(fabricated_capture(), self.left)
        save_report(fabricated_capture("missing"), self.right)
        before = self.left.read_bytes(), self.right.read_bytes()
        result = subprocess.run([sys.executable, "-I", "-m", "upgradepilot", "--review-reports",
                                 str(self.left), str(self.right)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("3. Recorded capture observations", result.stdout)
        self.assertEqual(before, (self.left.read_bytes(), self.right.read_bytes()))
