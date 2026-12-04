# Retained-input selected workflow Workspace demonstration

Use the installed product revision recorded in the [delivery receipt](../../2026-12-04_selected-workflow-workspace-delivery.md), an owner-only scratch directory outside Git, and the previous exact saved selected image-bootstrap report (ID and SHA-256 in the receipt). The source is recovered from the report; no target or package code is executed. Raw provider responses are not retained, so the script explicitly uses a reconstructed minimal transition patch and a controlled unavailable release input. It will refuse a different prior report digest. The actual normal product CLI and Workspace publication run inside an isolated network namespace.

```bash
umask 077
unshare -Urn env -i PATH=/usr/bin:/bin HOME="$PWD" PYTHONDONTWRITEBYTECODE=1 \\
  /absolute/venv/bin/python -I retained_demo.py /absolute/prior/after.json
unshare -Urn env -i PATH=/usr/bin:/bin HOME="$PWD" /absolute/venv/bin/upgradepilot \\
  --open-workspace "$PWD/selected-workspace" --revision "$(cat revision.txt)"
unshare -Urn env -i PATH=/usr/bin:/bin HOME="$PWD" /absolute/venv/bin/upgradepilot \\
  --open-workspace "$PWD/selected-workspace" --revision "$(cat revision.txt)" --show-source source-6
unshare -Urn env -i PATH=/usr/bin:/bin HOME="$PWD" /absolute/venv/bin/upgradepilot \\
  --open-workspace "$PWD/selected-workspace" --revision "$(cat predecessor.txt)" --show-source source-1
```

All inputs are prior public evidence or explicitly identified harmless controlled inputs. No network reads, target execution, automatic peer acquisition or new report generation during reopen. Source IDs belong to the selected revision's displayed report/view, not a global ID. Fresh scratch paths required; do not overwrite existing reports. Use the archived AV-Tracer compatibility procedure in [examples](../../../examples/av-tracer/README.md) to compare historical output under both installed readers.
