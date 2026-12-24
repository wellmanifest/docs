# Ticket 028: Track documentation gaps and their evidence through closing and reopening

- **ID**: ticket-028
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-24

## Goal and scope

Scope task `wellmanifest/docs/docs-gap-01`: extend the documentation standard with gap and
evidence records (`docs/gaps`, `docs/evidence`), reusing URG identifiers, scope addresses and
time notation without changing URG, and state one version in POLICY.md, policy.json and VERSION.

## Acceptance criteria

- [x] AC-01: One gap, scope and context for each file, with a stable identifier.
- [x] AC-02: Open, resolved and reopened states follow from an append-only history with evidence.
- [x] AC-03: The checker refuses evidence of another context, revision or digest, repeated events,
  changed history and removed records; negative fixtures cover each rule.
- [x] AC-04: Repositories without such records get the same findings as before.
- [x] AC-05: POLICY.md, policy.json and VERSION state 0.7.0.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.
