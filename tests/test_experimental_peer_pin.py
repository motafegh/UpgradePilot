"""Fabricated controls for the offline explicit-peer declaration diagnostic."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from upgradepilot.cli import main
from upgradepilot.dependency.peer_pin import inspect_peer_pin


class ExperimentalPeerPinTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base, self.head, self.release = [
            Path(temp.name) / name for name in ("old.txt", "new.txt", "peer.json")
        ]
        self.base.write_text("# fabricated\nchanged_pkg==1.4\npeer-pkg==2.0\n")
        self.head.write_text("# fabricated\nChanged.Pkg==2.0\nPeer_Pkg==2.0\n")
        self.metadata(["Changed-Pkg>=1,<2", "other; python_version > '3.9'"])
        self.args = [str(self.base), str(self.head), "changed-pkg", "PEER.pkg", str(self.release)]

    def metadata(self, requirements, name="Peer_Pkg", version="2.0"):
        self.release.write_text(json.dumps({
            "info": {"name": name, "version": version, "requires_dist": requirements}
        }))

    def result(self, expected, message):
        result = inspect_peer_pin(*self.args)
        self.assertEqual(expected, result.outcome, result.render())
        self.assertIn(message, result.render())
        return result.render()

    def test_conflict_and_satisfaction(self):
        report = self.result("conflicts", "Changed-Pkg>=1,<2")
        self.assertIn("changed-pkg: base 1.4 (line 2); head 2.0 (line 2)", report)
        self.assertIn("peer-pkg: base 2.0 (line 3); head 2.0 (line 3)", report)
        self.assertEqual(report.count("SHA-256"), 3)
        self.assertIn("info.requires_dist[0]", report)
        self.head.write_text("changed-pkg==1.5\npeer-pkg==2.0\n")
        self.result("satisfies", "Changed-Pkg>=1,<2")

    def test_all_four_declaration_transitions_and_unknown(self):
        for raw, base, proposed, transition in (
            ("changed-pkg>=1,<2", "satisfies", "conflicts", "new exclusion under this declaration"),
            ("changed-pkg>=1", "satisfies", "satisfies", "both satisfy"),
            ("changed-pkg>=2", "conflicts", "satisfies", "exclusion removed under this declaration"),
            ("changed-pkg<1", "conflicts", "conflicts", "both excluded under this declaration"),
        ):
            with self.subTest(raw=raw):
                self.metadata([raw])
                view = inspect_peer_pin(*self.args)
                self.assertEqual((view.base_outcome, view.outcome, view.transition),
                                 (base, proposed, transition))
                self.assertIn(f"Base pin relation to same declaration: {base}.", view.render())
                self.assertIn(f"Declared relation transition: {transition}.", view.render())
        self.metadata(["changed-pkg>=1; python_version < '3.12'"])
        view = inspect_peer_pin(*self.args)
        self.assertEqual((view.base_outcome, view.outcome, view.transition),
                         ("incomplete", "incomplete", "not established"))

    @unittest.skipUnless(hasattr(os, "mkfifo"), "POSIX FIFO control")
    def test_nonregular_file_refused_without_blocking(self):
        self.release.unlink()
        os.mkfifo(self.release)
        self.result("incomplete", "regular local file required")

    def test_missing_lock_and_peer(self):
        self.head.unlink()
        self.result("incomplete", "Head lock: selected local file missing")
        self.head.write_text("changed-pkg==2.0\n")
        self.result("incomplete", "Head lock: exact pin for peer-pkg missing")

    def test_unchanged_proof_requires_both_versions(self):
        self.head.write_text("changed-pkg==2.0\npeer-pkg==2.1\n")
        self.result("incomplete", "unchanged exact pin not established")
        self.head.write_text("changed-pkg==1.4\npeer-pkg==2.0\n")
        self.result("incomplete", "distinct proposed pin not established")

    def test_unsupported_or_ambiguous_lock(self):
        for suffix, message in [
            ("Peer.Pkg==2.0\n", "duplicate normalized pin"),
            ("-r other.txt\n", "unsupported non-plain exact pin"),
            ("unrelated>=2\n", "unsupported non-plain exact pin"),
            ("other==1.*\n", "unsupported non-plain exact pin"),
        ]:
            with self.subTest(suffix=suffix):
                self.head.write_text("changed-pkg==2.0\npeer-pkg==2.0\n" + suffix)
                self.result("incomplete", message)

    def test_missing_or_mismatched_release(self):
        self.release.unlink()
        self.result("incomplete", "Peer release metadata: selected local file missing")
        for name, version in [("other", "2.0"), ("peer-pkg", "2.1")]:
            with self.subTest(name=name, version=version):
                self.metadata(["changed-pkg<2"], name, version)
                self.result("incomplete", "exact unchanged peer name/version not established")

    def test_missing_or_ambiguous_declaration(self):
        for requirements, message in [
            (None, "info.requires_dist missing or malformed"),
            ([], "no declared requirement"),
            (["other>=1"], "no declared requirement"),
            (["changed-pkg>=1", "changed-pkg<2"], "multiple declarations"),
            (["changed-pkg"], "supported version constraint missing"),
            (["changed-pkg===2.0"], "supported version constraint missing"),
            (["changed-pkg<2; python_version<'3.12'"], "applicability unsupported"),
            (["changed-pkg[extra]<2"], "applicability unsupported"),
            (["changed-pkg @ https://example.invalid/wheel"], "applicability unsupported"),
            (["changed-pkg<2", False], "invalid info.requires_dist[1]"),
            (["changed-pkg<2", "not a requirement"], "malformed info.requires_dist[1]"),
        ]:
            with self.subTest(requirements=requirements):
                self.metadata(requirements)
                self.result("incomplete", message)

    def test_malformed_and_oversized_metadata(self):
        for data, message in [
            (b'{"info":', "malformed JSON"),
            (b'{"info":{},"info":{}}', "duplicate JSON key"),
            (b'{"info":NaN}', "non-JSON numeric constant"),
            (b'\xff', "invalid UTF-8"),
            (b' ' * (8 * 1024 * 1024 + 1), "byte limit exceeded"),
        ]:
            with self.subTest(message=message):
                self.release.write_bytes(data)
                self.result("incomplete", message)

    def test_same_package_and_invalid_selection(self):
        self.args[3] = "Changed_Pkg"
        self.result("incomplete", "must be distinct")
        self.args[3] = "../peer"
        self.result("incomplete", "Valid plain distribution name required")

    def test_cli_no_network_or_report_mutation(self):
        paths = [self.base, self.head, self.release]
        before = [p.read_bytes() for p in paths]
        out = StringIO()
        with (patch("upgradepilot.cli.investigate_public_pull_request", side_effect=AssertionError),
              patch("upgradepilot.cli.AcquisitionSession", side_effect=AssertionError),
              patch("upgradepilot.cli.read_report", side_effect=AssertionError),
              patch("upgradepilot.cli.save_report", side_effect=AssertionError),
              patch("upgradepilot.cli.CheckpointStore.open", side_effect=AssertionError),
              patch("socket.socket.connect", side_effect=AssertionError),
              redirect_stdout(out)):
            self.assertEqual(main(["--experimental-peer-pin", *self.args]), 0)
        self.assertEqual(before, [p.read_bytes() for p in paths])
        self.assertIn("Declared constraint relation: conflicts", out.getvalue())
        self.assertIn("existing admission and abstention unchanged", out.getvalue())
        self.release.unlink()
        with redirect_stdout(out):
            self.assertEqual(main(["--experimental-peer-pin", *self.args]), 6)
        self.assertIn("Declared constraint relation: incomplete", out.getvalue())

    def test_cli_rejects_mode_mixing_and_repetition(self):
        command = ["--experimental-peer-pin", *self.args]
        for suffix in (["--open-report", "report.json"], ["org/repo", "1"],
                       ["--github-auth", "anonymous"], command):
            with self.subTest(suffix=suffix), redirect_stderr(StringIO()):
                with self.assertRaises(SystemExit) as error:
                    main(command + suffix)
                self.assertEqual(error.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
