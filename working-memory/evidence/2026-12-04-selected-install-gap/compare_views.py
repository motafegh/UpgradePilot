"""Compare two actual installed retained-input deliveries; no acquisition or projection."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import sys

from upgradepilot.report_file import read_report


def compare(old_dir: Path, new_dir: Path) -> None:
    old = read_report(old_dir / "selected.json")
    new = read_report(new_dir / "selected.json")
    assert replace(old, report_id=new.report_id, generated_at=new.generated_at) == new
    assert old.action == new.action and new.action.state == "abstain"
    for directory in (old_dir, new_dir):
        report = (directory / "current-reader.report.txt").read_text()
        workspace = (directory / "current-reader.workspace.txt").read_text()
        assert report == workspace.split("Selected workflow source:", 1)[0]
        assert "Selected install evidence gap" in report
        assert "Recorded CI assessment (PR-wide): no_successful_ci / no_exact_head_workflows." in report
        assert "Missing or unresolved link: No exact-head run/attempt/job install-step witness" in report
        assert "Maintainer action: abstain" in report
        source = (directory / "current-reader.source.txt").read_text().split(
            "BEGIN LITERAL SOURCE TEXT\n", 1
        )[1].split("\nEND LITERAL SOURCE TEXT", 1)[0]
        assert sha256(source.encode()).hexdigest() == "baec3671cc892965e23d270dd3458bdf087eeda067c0b2219f0a01854b3c74f7"
        predecessor = (directory / "current-reader.predecessor.txt").read_text()
        assert "Selected install evidence gap" in predecessor
        assert "retained ordinary report/action absent" in predecessor
        assert "Maintainer action:" not in predecessor
    ordinary = (new_dir / "selected.out").read_text().split("Workspace lineage:", 1)[0]
    assert ordinary.replace("Mode: new investigation report", "Mode: saved report; no live refresh") == (
        new_dir / "current-reader.report.txt"
    ).read_text()
    assert "Selected install evidence gap" not in (old_dir / "old-reader.report.txt").read_text()
    assert "Selected install evidence gap" not in (old_dir / "selected.out").read_text()
    print("PASS: presentation only; identical historical evidence/action, exact source digest, earlier revision without action.")


if __name__ == "__main__":
    compare(Path(sys.argv[1]), Path(sys.argv[2]))
