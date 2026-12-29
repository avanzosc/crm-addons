# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in
this repository.

## What this repository is

AvanzOSC's `crm-addons` repository for **Odoo 18.0**: a flat collection of independent
Odoo addons, one per top-level directory, with no shared Python package. Most extend
claims (`crm_claim_*`); the rest extend leads and partners (`crm_lead_*`,
`crm_last_dates`, `crm_extended_address`, `crm_campaign_configuration`).

Manifests use `version` `18.0.x.y.z`, normally `license` AGPL-3 and `author` "AvanzOSC".
The `README.rst` at the addon root is written by hand (no addon has OCA-style `readme/`
fragments, so the `oca-gen-addon-readme` hook does not generate it): edit it directly
when the addon's behaviour changes. Python files start with
`# Copyright <year> <Name> - AvanzOSC` and the AGPL-3 license line.

## Architecture

The base models are not in this repo: `crm.claim` comes from OCA `crm_claim`, its `code`
from OCA `crm_claim_code` and `claim_type` / `crm.claim.type` from OCA `crm_claim_type`
(all in OCA/crm). Many addons here inherit `crm.claim` separately, so an addon can only
rely on fields provided by its own `depends`.

- **Bridge addons**: when two addons need to interact but should not depend on each
  other, the glue goes in a small third addon depending on both, usually with
  `auto_install: True` (`crm_claim_usability_code`, `crm_claim_usability_type`,
  `crm_claim_timesheet_sheet`, `crm_lead_payment_repair`; `crm_claim_extra_ref_report`
  is a bridge that must be installed by hand).
- **Claim form**: `crm_claim_usability` rearranges the OCA form in
  `crm_claim_usability_view_form` (priority 100), replacing many of the original fields
  and groups. Addons that depend on it should place header fields by inheriting that
  view (as `crm_claim_department` and `crm_claim_extra_ref` do), since anchors in
  `crm_claim.crm_case_claims_form_view` may have been replaced. For fields that another
  addon already adds to the OCA form, the bridges hide the original and add it again in
  the usability form.
- **Claim PDF**: `crm_claim_report.report_crmclaim_document` is the shared QWeb
  template; `crm_claim_corrective`, `crm_claim_non_conformity` and
  `crm_claim_extra_ref_report` extend it by inheritance, using its
  `<span t-field="...">` nodes as anchors. Changing those nodes can break the other
  addons.
- **Claim numbering**: `crm_claim_type_sequence` sets `code` in `create()` from the
  claim type's sequence before `crm_claim_code` assigns its default one.
- **Non-conformities** are ordinary claims with `non_conformity=True`; the
  `non_conformity` context key sets the defaults for that flag and the claim type.

Dependencies come from Odoo core, OCA addons (installed from PyPI as
`odoo-addon-<name>`) and AvanzOSC's other repos (`odoo-addons`, `sale-addons`,
`mrp-addons`, `hr-addons`, `project-addons`, `mrp-repair-addons`).

## Lint and format

CI runs pre-commit on every PR; locally it only runs on `git commit` after
`pre-commit install`. It follows the OCA setup (`.pre-commit-config.yaml`): ruff (lint
and format, config in `.ruff.toml`, py310, isort sections `odoo` / `odoo.addons`),
pylint-odoo (`.pylintrc` optional checks, `.pylintrc-mandatory` blocking), prettier with
the XML plugin, eslint, the OCA module and `.po` checks, and whool (generates each
addon's `pyproject.toml`).

```bash
pre-commit run --files <addon>/path/to/file.py   # lint specific files
pre-commit run --all-files                       # whole repo (slow)
```

If ruff-format or prettier rewrite files during `git commit`, the commit is aborted:
review the changes, `git add` them again and recommit. `en.po` files are forbidden;
translations go in `i18n/<lang>.po` plus the regenerated `i18n/<addon>.pot`.

## Tests

Tests are Odoo `TransactionCase` classes in `<addon>/tests/`, run through Odoo itself;
there is no standalone test runner. For addons without tests, installing or updating the
addon is still the minimum check, as it validates views and data:

```bash
# Install the addon with its tests in a scratch database
odoo -c <odoo.conf> -d <test_db> -i <addon> --test-enable --stop-after-init
# Single test class or method (Odoo test tags)
odoo -c <odoo.conf> -d <test_db> -u <addon> --test-tags /<addon>:TestClass.test_method --stop-after-init
```

The `addons_path` must include this repo, the OCA dependencies and the sibling AvanzOSC
repos. `odoo` is `odoo-bin` when running from a source checkout.

CI (`.github/workflows/test.yml`) runs against both Odoo and OCB 18.0 (`oca-ci` py3.10
containers) on PRs to `18.0*` and pushes to `18.0`, and **only tests the addons
changed** in the diff. `.github/scripts/ci_prepare_addons.py` resolves dependencies
(this repo → cloned sibling AvanzOSC repos → Odoo core → OCA wheels via pip), skips
addons whose dependencies cannot be found (Enterprise/private) and exports `TEST_ADDONS`
/ `DEP_ADDONS`. The run fails on any `ERROR` or `CRITICAL` line in the Odoo log, not
only on failing tests, so even an addon without tests gets an install check. To run it
for specific addons, use the workflow's manual `workflow_dispatch` with a
comma-separated `addons` list.

## Git conventions

- Work for one addon happens on a branch named `18.0-<addon>`, pushed to a personal
  fork; PRs target `18.0` (the remote's default branch is `16.0`, so set the base
  explicitly).
- Commit subjects are `[TAG] <addon>: <summary>`, with `TAG` one of `ADD`, `IMP`, `FIX`,
  `MIG`, `REF`, and **no** `[18.0]` version prefix, even though older commits in the
  history use `[18.0][TAG]`. Use `ci` as the scope for workflow changes.
- PR titles **do** carry the target version: `[18.0][TAG] <addon>: <summary>`.
- When a change needs data migration, bump the manifest `version` and add
  `migrations/<version>/pre-migration.py` / `post-migration.py` (usually with
  `openupgradelib`, declared in `external_dependencies`, or plain SQL). Odoo only runs
  scripts for versions above the installed one.
