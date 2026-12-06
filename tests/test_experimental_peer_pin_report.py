"""Fabricated saved-proposal handoffs; no live providers or target execution."""
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from test_cli import _supported_investigation
from upgradepilot.cli import main
from upgradepilot.dependency.change import DependencyChangeSourceEvidence
from upgradepilot.report_file import read_report, save_report
from upgradepilot.report_projection import project_investigation_report


class SavedProposalPeerTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.report_path = self.root / "selected report.json"
        self.base = self.root / "base.txt"
        self.head = self.root / "head.txt"
        self.release = self.root / "peer.json"
        self.investigation = _supported_investigation()
        self.report = project_investigation_report(self.investigation)
        save_report(self.report, self.report_path)
        self.base.write_text("demo==1.0\npeer-pkg==2.0\n")
        self.head.write_text("demo==1.1\npeer-pkg==2.0\n")
        self.release.write_text(json.dumps({
            "info": {"name": "peer-pkg", "version": "2.0", "requires_dist": ["demo<1.1"]}
        }))
        self.command = ["--experimental-peer-pin-report", str(self.report_path),
                        str(self.base), str(self.head), "peer-pkg", str(self.release)]

    def invoke(self, expected):
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        out = StringIO()
        with (patch("upgradepilot.cli.investigate_public_pull_request", side_effect=AssertionError),
              patch("upgradepilot.cli.AcquisitionSession", side_effect=AssertionError),
              patch("upgradepilot.cli.CheckpointStore.open", side_effect=AssertionError),
              patch("upgradepilot.cli.save_report", side_effect=AssertionError),
              patch("upgradepilot.report_ci_handoff.captured_ci_scope", side_effect=AssertionError),
              patch("socket.socket.connect", side_effect=AssertionError),
              redirect_stdout(out)):
            self.assertEqual(main(self.command), expected, out.getvalue())
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})
        return out.getvalue()

    def set_report(self, report):
        self.report_path.unlink()
        save_report(report, self.report_path)

    def test_matching_saved_proposal_and_new_exclusion(self):
        output = self.invoke(0)
        for message in ("example/project PR #7", "Base: " + "a" * 40, "Head: " + "b" * 40,
                        "Recorded proposal source path: 'requirements.txt' (not verified against supplied files)",
                        "Saved proposal alignment: supplied changed pin values match",
                        "Base pin relation to same declaration: satisfies",
                        "Declared constraint relation: conflicts",
                        "Declared relation transition: new exclusion under this declaration",
                        "Recorded report action (unchanged): 'abstain'",
                        "no file-to-revision binding"):
            self.assertIn(message, output)
        self.assertEqual(read_report(self.report_path), self.report)

    def test_mismatched_old_head_or_swapped_pin_refuses_before_metadata(self):
        for old, new in (("0.9", "1.1"), ("1.0", "1.2"), ("1.1", "1.0")):
            with self.subTest(old=old, new=new):
                self.base.write_text(f"demo=={old}\npeer-pkg==2.0\n")
                self.head.write_text(f"demo=={new}\npeer-pkg==2.0\n")
                with patch("upgradepilot.dependency.peer_pin._declared_requirement",
                           side_effect=AssertionError):
                    output = self.invoke(6)
                self.assertIn("Supplied changed pins do not match recorded proposal values", output)
                self.assertNotIn("Peer release metadata:", output)
                self.assertIn("Declared relation transition: not established", output)

    def test_match_is_pep440_value_not_spelling(self):
        self.base.write_text("Demo==1.0.0\npeer-pkg==2.0\n")
        self.head.write_text("demo==1.1.0\npeer-pkg==2.0\n")
        output = self.invoke(0)
        self.assertIn("supplied changed pin values match", output)

    def test_missing_release_after_matching_values(self):
        self.release.unlink()
        output = self.invoke(6)
        self.assertIn("supplied changed pin values match", output)
        self.assertIn("selected local file missing or unreadable", output)
        self.assertIn("Declared relation transition: not established", output)
        self.assertNotIn("Exact peer declaration", output)

    def test_disputed_report_identity_refuses_before_lock_reads(self):
        source = next(s for s in self.report.sources if s.kind == "dependency_source")
        invalid = replace(source, identity=tuple(x for x in source.identity if x.name != "base_sha"))
        self.set_report(replace(self.report, sources=tuple(
            invalid if s == source else s for s in self.report.sources)))
        with patch("upgradepilot.report_peer_pin.inspect_peer_pin", side_effect=AssertionError):
            output = self.invoke(6)
        self.assertIn("recorded proposal unavailable", output)
        self.assertNotIn("Base lock:", output)

    def test_missing_legacy_or_corrupt_report(self):
        self.set_report(replace(self.report, generator_version="6"))
        output = self.invoke(6)
        self.assertIn("Unsupported ordinary report generator", output)
        self.report_path.write_bytes(b"corrupt")
        self.assertIn("selected saved report rejected or unavailable", self.invoke(6))
        self.report_path.unlink()
        self.assertIn("selected saved report rejected or unavailable", self.invoke(6))

    def test_multiple_or_non_requirements_sources_refused(self):
        dependency = self.investigation.dependency_result
        changed = self.investigation.changed_files[0]
        for sources, changed_files in (
            ((DependencyChangeSourceEvidence("uv.lock", "uv_lock", "exact_base_head_files"),),
             (replace(changed, filename="uv.lock"),)),
            ((DependencyChangeSourceEvidence("constraints.txt", "exact_requirement", "changed_file_patch"),),
             (replace(changed, filename="constraints.txt"),)),
            ((*dependency.source_evidence, DependencyChangeSourceEvidence(
                "requirements-dev.txt", "exact_requirement", "changed_file_patch")),
             (changed, replace(changed, filename="requirements-dev.txt"))),
        ):
            with self.subTest(sources=sources):
                report = project_investigation_report(replace(
                    self.investigation, dependency_result=replace(dependency, source_evidence=sources),
                    changed_files=changed_files))
                self.set_report(report)
                with patch("upgradepilot.report_peer_pin.inspect_peer_pin", side_effect=AssertionError):
                    output = self.invoke(6)
                self.assertIn("one recorded requirements-family proposal source required", output)

    def test_mode_mixing_and_repeated_selections(self):
        for suffix in (self.command, ["--open-report", "other.json"], ["--github-auth", "anonymous"],
                       ["--experimental-peer-pin", "a", "b", "c", "d", "e"]):
            with self.subTest(suffix=suffix), redirect_stderr(StringIO()):
                with patch("upgradepilot.cli.read_report", side_effect=AssertionError):
                    with self.assertRaises(SystemExit) as error:
                        main(self.command + suffix)
                self.assertEqual(error.exception.code, 2)

    def test_installed_module_invocation(self):
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        run = subprocess.run([sys.executable, "-I", "-m", "upgradepilot", *self.command],
                             capture_output=True, text=True)
        self.assertEqual(0, run.returncode, run.stdout + run.stderr)
        self.assertIn("new exclusion under this declaration", run.stdout)
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})


if __name__ == "__main__":
    unittest.main()
