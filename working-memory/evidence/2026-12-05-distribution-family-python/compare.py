"""Compare two owned CLI replay directories for this scoped delivery."""
import json
from pathlib import Path
import sys
from hashlib import sha256

old_dir, new_dir = map(Path, sys.argv[1:])
old, new = [json.loads((p / "report.json").read_bytes())["report"]
            for p in (old_dir, new_dir)]
a, b = [{v["assessment_id"]: v for v in r["assessments"]} for r in (old, new)]
assert a.keys() == b.keys()
allowed = {"artifact-environment-1", "artifact-python-compatibility-1"}
for key in a:
    if key not in allowed:
        assert a[key] == b[key], key
        continue
    for field in a[key]:
        if field == "facts":
            assert all(fact in b[key][field] for fact in a[key][field])
        else:
            assert a[key][field] == b[key][field], (key, field)
for field in ("identity", "findings", "unknowns", "action",
              "production_limits", "preservation_limits"):
    assert old[field] == new[field], field
assert new["action"]["state"] == "abstain"
assert (old_dir / "reopened.txt").read_bytes() == (old_dir / "new-reader.txt").read_bytes()
assert (new_dir / "ordinary.txt").read_text().rsplit("Saved report:", 1)[0].replace(
    "Mode: new investigation report", "Mode: saved report; no live refresh"
) == (new_dir / "reopened.txt").read_text()
for p, r in ((old_dir, old), (new_dir, new)):
    print(p.name, r["report_id"], sha256((p / "report.json").read_bytes()).hexdigest())
print("Aggregate, non-family assessments, findings, unknowns, action and reopen parity: verified")
