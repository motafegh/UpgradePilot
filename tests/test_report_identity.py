"""Fabricated ordinary report pairs; no target acquisition or execution."""
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys
import unittest
from unittest.mock import patch

from test_cli import _supported_investigation
from upgradepilot.cli import main
from upgradepilot.report_file import read_report, save_report
from upgradepilot.report_projection import project_investigation_report


class SavedReportIdentityTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.result = _supported_investigation()
        self.left = project_investigation_report(self.result)

    def generate(self, **identity):
        result = replace(self.result, pull_request=replace(self.result.pull_request, **identity))
        if "head_sha" in identity:
            result = replace(result, target_python_result=replace(
                result.target_python_result, revision=identity["head_sha"]))
        return project_investigation_report(result)

    def invoke(self, right, expected, detail=None):
        left_path, right_path = self.root / "left report.json", self.root / "right report.json"
        save_report(self.left, left_path)
        if right is not None:
            save_report(right, right_path)
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        output = StringIO()
        with (patch("upgradepilot.cli.investigate_public_pull_request", side_effect=AssertionError),
              patch("upgradepilot.cli.AcquisitionSession", side_effect=AssertionError),
              patch("upgradepilot.cli.CheckpointStore.open", side_effect=AssertionError),
              patch("upgradepilot.cli.save_report", side_effect=AssertionError),
              patch("socket.socket.connect", side_effect=AssertionError),
              redirect_stdout(output)):
            status = main(["--compare-reports", str(left_path), str(right_path)])
        self.assertEqual(status, 6 if expected == "identity not established" else 0)
        self.assertIn(f"Comparison: {expected}.", output.getvalue())
        self.assertIn("not proof of equal evidence", output.getvalue())
        if detail:
            self.assertIn(detail, output.getvalue())
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})
        self.assertEqual(read_report(left_path), self.left)
        self.assertEqual(read_report(left_path).action.state, "abstain")
        if right is not None:
            self.assertEqual(read_report(right_path), right)

    def test_same_proposal_different_observations(self):
        right = project_investigation_report(replace(
            self.result, ci_coverage_result=replace(
                self.result.ci_coverage_result, detail="Fabricated different CI observation.")))
        self.assertNotEqual(self.left.assessments, right.assessments)
        self.invoke(right, "same captured proposal")

    def test_moved_head(self):
        self.invoke(self.generate(head_sha="c" * 40), "different head/base", "head differs")

    def test_moved_base(self):
        self.invoke(self.generate(base_sha="d" * 40), "different head/base", "base differs")

    def test_other_pr(self):
        self.invoke(self.generate(number=8), "identity not established", "Different repository or PR")

    def test_other_repository(self):
        self.invoke(self.generate(repository="example/other"), "identity not established",
                    "Different repository or PR")

    def test_missing_report(self):
        self.invoke(None, "identity not established", "Right: saved report rejected")

    def test_partial_source(self):
        right = self.generate()
        source = next(s for s in right.sources if s.kind == "dependency_source")
        partial = replace(source, identity=tuple(f for f in source.identity if f.name != "base_sha"))
        self.invoke(replace(right, sources=tuple(partial if s == source else s for s in right.sources)),
                    "identity not established", "does not bind the exact revision")

    def test_inconsistent_pr_source(self):
        right = self.generate()
        source = next(s for s in right.sources if s.kind == "pull_request")
        inconsistent = replace(source, identity=tuple(
            replace(f, value="c" * 40) if f.name == "head_sha" else f for f in source.identity))
        self.invoke(replace(right, sources=tuple(inconsistent if s == source else s for s in right.sources)),
                    "identity not established", "PR source disagrees")

    def test_same_revisions_inconsistent_transition(self):
        result = replace(self.result, dependency_result=replace(
            self.result.dependency_result, proposed_version="1.2"))
        self.invoke(project_investigation_report(result), "identity not established",
                    "inconsistent admitted proposal")

    def test_legacy_generator(self):
        self.invoke(replace(self.generate(), generator_version="6"), "identity not established",
                    "Unsupported ordinary report generator")

    def test_non_dependabot(self):
        self.invoke(self.generate(author="example"), "identity not established",
                    "Exact Dependabot PR identity")

    def test_missing_consensus_source(self):
        result = replace(self.result, changed_files=(
            *self.result.changed_files,
            replace(self.result.changed_files[0], filename="requirements-dev.txt"),
        ))
        self.invoke(project_investigation_report(result), "identity not established",
                    "admitted changed dependency source is missing")

    def test_installed_module_invocation_and_corrupt_input(self):
        left, right = self.root / "first.json", self.root / "second.json"
        save_report(self.left, left)
        save_report(self.generate(head_sha="c" * 40), right)
        command = [sys.executable, "-I", "-m", "upgradepilot", "--compare-reports",
                   str(left), str(right)]
        before = left.read_bytes(), right.read_bytes()
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Comparison: different head/base.", result.stdout)
        self.assertEqual(before, (left.read_bytes(), right.read_bytes()))
        right.write_bytes(b"fabricated corrupt report")
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 6, result.stderr)
        self.assertIn("Comparison: identity not established.", result.stdout)
        self.assertEqual(right.read_bytes(), b"fabricated corrupt report")
        self.assertEqual(left.read_bytes(), before[0])

    def test_mode_conflicts(self):
        for flags in (["--open-report", "other"], ["--github-auth", "token-env"],
                      ["--workspace-store", "store"], ["--preview-replay"],
                      ["--save-report", "out"], ["example/project", "7"],
                      ["--show-source", "source-1"], ["--expected-head", "b" * 40]):
            with self.subTest(flags=flags), redirect_stderr(StringIO()), self.assertRaises(SystemExit) as exc:
                main(["--compare-reports", "left", "right", *flags])
            self.assertEqual(exc.exception.code, 2)
