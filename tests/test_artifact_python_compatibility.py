"""Protect the release-wide scope of a declared Python exclusion."""

import unittest
from dataclasses import replace

from test_investigation import _package

from upgradepilot.impact.artifact_python_compatibility import (
    DeclaredPythonReleaseCompatibility,
    evaluate_release_python_compatibility,
)
from upgradepilot.pypi.release import DistributionFile, PublishedFileRequiresPython


class ArtifactPythonCompatibilityTests(unittest.TestCase):
    def test_complete_file_observations_are_required_to_exclude_the_line(self):
        release = _package("1.1", wheel_filename="demo-1.1-py3-none-any.whl")
        source = DistributionFile("demo-1.1.tar.gz", "https://example.org/demo.tar.gz", "1" * 64, "sdist")
        release = replace(release, distribution_files=(*release.distribution_files, source))
        wheel = PublishedFileRequiresPython(release.distribution_files[0].filename, "0" * 64, ">=3.11", False)
        sdist = PublishedFileRequiresPython(source.filename, source.sha256, ">=3.10", False)

        for label, declarations, expected in (
            ("mixed constraints exclude", (wheel, sdist), "excludes"),
            ("missing source constraint", (wheel, replace(sdist, requires_python=None)), "unresolved"),
            ("malformed constraint", (wheel, replace(sdist, requires_python="invalid")), "unresolved"),
            ("unsatisfiable constraint", (wheel, replace(sdist, requires_python=">=3.11,<3.11")), "unresolved"),
            ("later patch admitted", (wheel, replace(sdist, requires_python=">=3.9.7")), "overlaps"),
            ("yanked source with overlap", (wheel, replace(sdist, requires_python=">=3.9.7", yanked=True)), "overlaps"),
            ("omitted source", (wheel,), "unresolved"),
            ("duplicate row", (wheel, sdist, sdist), "unresolved"),
            ("wrong digest", (wheel, replace(sdist, sha256="2" * 64)), "unresolved"),
        ):
            with self.subTest(label=label):
                result = evaluate_release_python_compatibility("3.9", release, declarations)
                self.assertEqual(result.state, expected)
                self.assertEqual(result.file_count, 2)
                self.assertEqual(result.source_distribution_count, 1)

        for line in ("3.9.0", "3." + "9" * 5000):
            self.assertEqual(evaluate_release_python_compatibility(line, release, (wheel, sdist)).state, "unresolved")
        oversized = replace(release, distribution_files=tuple(
            replace(source, filename=f"demo-{index}.tar.gz") for index in range(129)
        ))
        self.assertEqual(evaluate_release_python_compatibility("3.9", oversized, ()).state, "unresolved")

    def test_distribution_family_keeps_mixed_constraints_and_missing_metadata_separate(self):
        release = _package("1.1", wheel_filename="demo-1.1-py3-none-any.whl")
        wheel = release.distribution_files[0]
        other = replace(wheel, filename="demo-1.1-1-py3-none-any.whl", sha256="2"*64)
        source = DistributionFile("demo-1.1.tar.gz", "https://example.org/demo.tar.gz", "1"*64, "sdist")
        release = replace(release, distribution_files=(wheel, other, source))
        rows = (
            PublishedFileRequiresPython(wheel.filename, wheel.sha256, ">=3.11", False),
            PublishedFileRequiresPython(other.filename, other.sha256, ">=3.9.7", False),
            PublishedFileRequiresPython(source.filename, source.sha256, None, False),
        )
        result = evaluate_release_python_compatibility("3.9", release, rows)
        wheels, sdist = result.families
        self.assertEqual((wheels.state, wheels.overlapping_files, wheels.excluding_files), ("overlaps", 1, 1))
        self.assertEqual((sdist.state, sdist.unresolved_files), ("unresolved", 1))
        self.assertEqual({g.constraint: g.state for g in wheels.groups}, {">=3.11": "excludes", ">=3.9.7": "overlaps"})
        for value in (">=3.11", ">=3.9.8", "invalid", ">=3.11,<3.11"):
            with self.subTest(value=value):
                changed = (*rows[:2], replace(rows[-1], requires_python=value))
                family = evaluate_release_python_compatibility("3.9", release, changed).families[1]
                self.assertEqual(family.state, {
                    ">=3.11": "excludes", ">=3.9.8": "overlaps",
                    "invalid": "unresolved", ">=3.11,<3.11": "unresolved",
                }[value])
        for bad in (rows[:2], rows + (replace(rows[0], requires_python=">=3.9"),),
                    (replace(rows[0], sha256="3"*64), *rows[1:]), None):
            with self.subTest(bad=bad):
                self.assertIsNone(evaluate_release_python_compatibility("3.9", release, bad).families)
        self.assertIsNone(evaluate_release_python_compatibility("3.9", None, None).families)
        only_wheel = replace(release, distribution_files=(wheel,))
        self.assertEqual(evaluate_release_python_compatibility("3.9", only_wheel, rows[:1]).families[1].state, "absent")
        unknown_line = evaluate_release_python_compatibility("3.9.7", release, rows)
        self.assertEqual(tuple(f.state for f in unknown_line.families), ("unresolved", "unresolved"))

    def test_proposed_exclusion_survives_missing_old_release_without_transition_claim(self):
        release = _package("1.1", wheel_filename="demo-1.1-py3-none-any.whl")
        file, = release.distribution_files
        proposed = evaluate_release_python_compatibility(
            "3.9", release, (PublishedFileRequiresPython(file.filename, file.sha256, ">=3.11", False),),
        )
        old = evaluate_release_python_compatibility("3.9", None, None)
        self.assertEqual(DeclaredPythonReleaseCompatibility("3.9", old, proposed).state, "proposed_excluded")
        self.assertEqual(DeclaredPythonReleaseCompatibility("3.9", proposed, proposed).state, "both_excluded")
