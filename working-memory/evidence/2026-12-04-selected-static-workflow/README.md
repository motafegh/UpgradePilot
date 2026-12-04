# Bounded installed workflow declaration comparison

These are the two scratch diagnostics actually used for the December 4 proof, not product runtime code or target workflows. Run only with an installed UpgradePilot from the recorded revision in an isolated scratch directory. The scripts use an anonymous HTTPS GET allowlist, finite request/body budgets and an explicit PR base/head; they do not execute external source or invoke a model. Do not run any source text they inspect.

Materialize the two public workflow texts as inert `image-bootstrap.yml` and `tautulli.yml` in the scratch directory using the exact revision locators in the [delivery record](../../2026-12-04_selected-static-workflow-delivery.md), and check their SHA-256 and Git blob IDs against that record (for example `sha256sum` and `git hash-object`). No workflow content is stored here.

Copy `installed_comparison.py` and `live_selected.py` into that scratch directory, then use an absolute installed venv Python path with a cleared environment, e.g.:

```bash
timeout --kill-after=3s 100s env -i PATH=/usr/bin:/bin HOME="$PWD" PYTHONDONTWRITEBYTECODE=1 /absolute/venv/bin/python -I installed_comparison.py
timeout --kill-after=3s 45s env -i PATH=/usr/bin:/bin HOME="$PWD" PYTHONDONTWRITEBYTECODE=1 /absolute/venv/bin/python -I live_selected.py
```

The first script compares ordinary live inputs and a retained-input replay with one reconstructed workflow contents response; the second reads the exact workflow through the actual provider and compares its body with the qualified blob. The scripts save distinct report names; use a fresh directory, never overwrite a previous report. Public metadata availability and bytes can change. Actual observed receipt and limitations are in the dated delivery record. Offline reopen is separately demonstrated by `unshare -Urn env -i PATH=/usr/bin:/bin HOME="$PWD" /absolute/venv/bin/upgradepilot --open-report "$PWD/after.json"`, with `--show-source source-6` for the verified positive report.
