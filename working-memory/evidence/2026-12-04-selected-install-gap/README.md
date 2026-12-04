# Selected install gap comparison

Reproduce the installed baseline and new product using the existing [retained-input script](../2026-12-04-selected-workflow-workspace/retained_demo.py) and the original saved image-bootstrap report (digest in [delivery receipt](../../2026-12-04_selected-install-gap-delivery.md)). Use two fresh private directories outside Git and installed versions `42f54492` and `db66c7e9` respectively. The prior inputs include a reconstructed minimal change patch and explicitly unavailable raw release evidence. No target execution, live providers, or new acquisition.

From each scratch directory, set `BIN` to that version's installed venv bin directory; `DEMO` and `PRIOR` to absolute paths to the retained script and input.

```bash
umask 077
unshare -Urn env -i PATH=/usr/bin:/bin HOME="$PWD" PYTHONDONTWRITEBYTECODE=1 \
  "$BIN/python" -I "$DEMO" "$PRIOR" > receipt.log
```

Open both generated selected reports and both Workspace revisions with the new installed reader (and additionally the baseline report/Workspace with the old reader). Use the explicit revision IDs from each run. Each command is network-disabled:

```bash
unshare -Urn env -i PATH=/usr/bin:/bin HOME="$PWD" "$NEW_BIN/upgradepilot" \
  --open-report "$PWD/selected.json" > current-reader.report.txt
unshare -Urn env -i PATH=/usr/bin:/bin HOME="$PWD" "$NEW_BIN/upgradepilot" \
  --open-workspace "$PWD/selected-workspace" --revision "$(cat revision.txt)" > current-reader.workspace.txt
unshare -Urn env -i PATH=/usr/bin:/bin HOME="$PWD" "$NEW_BIN/upgradepilot" \
  --open-workspace "$PWD/selected-workspace" --revision "$(cat predecessor.txt)" > current-reader.predecessor.txt
unshare -Urn env -i PATH=/usr/bin:/bin HOME="$PWD" "$NEW_BIN/upgradepilot" \
  --open-workspace "$PWD/selected-workspace" --revision "$(cat revision.txt)" --show-source source-6 > current-reader.source.txt
```

In the old directory also open `selected.json` with the old reader into `old-reader.report.txt`. Run the following comparison using the new installed Python, with the old and new directories as arguments:

```bash
"$NEW_BIN/python" -I compare_views.py /absolute/old-demo /absolute/new-demo
```

The comparison proves presentation-only change, exact unchanged assessment/action records, persisted source parity and no action in the earlier native-only revision. The prior Pydantic unselected saved-report parity check uses only `--open-report` with both installed readers and `cmp`. Neither comparison proves a runtime input witness.
