# Ticket 031: Publish versioned criterion evidence PR-32.json for DOCS-GAP-01

- **ID**: ticket-031
- **Owner**: tom-sapletta-com
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-29

## Goal and scope

Publish versioned read-only criterion evidence `docs/evidence/PR-32.json` (`wellmanifest.urg/criterion-evidence-record/v1alpha1`) binding `wellmanifest/docs/docs-gap-01#primary:79200f5cb06e3166` and `#r64-contract-receipt:e67e8fae79f0e3c7` to merged PR #32 (`d9b7e2b8468063a8ea5b3a75e671740f7a2ee725`, `app/ifuri-validator-agent` review `PRR_kwDOUPUqLc8AAAABg4fr9A`), pinning `docs/standard/gap_lifecycle.py` and `docs/standard/templates/evidence.json` SHA-256 digests without granting execution authority or formal acceptance (`production_gate: HOLD`).

## Acceptance criteria

- [x] AC-01: `docs/evidence/PR-32.json` passes strict duplicate-key JSON, SHA-256 pin, distinct verifier, and `HOLD` flag checks.
- [x] AC-02: `test_gap_lifecycle.py` (`22` tests) passes with 0 failures.
- [x] AC-03: `./project/governance-check.sh` and `wellman check` pass with 0 errors.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.
