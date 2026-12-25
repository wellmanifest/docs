# Ticket 029: Fix duplicate title in Policy DSL bugfix fixture (#27)

- **ID**: ticket-029
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-25

## Goal and scope

Fix the deterministic `DOCS_DUPLICATE_TITLE` failure in `ProfileIntegration.test_valid_bugfix` (`docs/standard/tests/test_change_contract.py`, Fixes #27) by giving the bugfix fixture a distinct title (`"Regression contract"`) while keeping duplicate-title validation unchanged. Also pass explicit `-c user.name`/`-c user.email` on the two remaining bare `git commit` calls in `docs/standard/tests/test_check.py` (lines 587 and 593) so `onedev/local-verify` passes without global Git identity.

## Acceptance criteria

- [x] AC-01: `ProfileIntegration.test_valid_bugfix` gives `docs/BUGFIX/REGRESSION.md` a distinct title without weakening `DOCS_DUPLICATE_TITLE` validation.
- [x] AC-02: `test_provenance_rejects_unrelated_and_future_commits` passes with no global Git config (`HOME=/nonexistent GIT_CONFIG_NOSYSTEM=1`).
- [x] AC-03: `ProfileIntegration`, full `docs/standard/tests` suite (with pinned `POLICY_DSL_ROOT`), `./project/governance-check.sh`, and `wellman check` pass.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.
