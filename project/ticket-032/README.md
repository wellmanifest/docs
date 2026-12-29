# Ticket 032: Add read-only DockURI v1 catalog and live conformance tests for Docs standard

- **ID**: ticket-032
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-29

## Goal and scope

Add a closed, read-only DockURI v1 catalog at `operations/dockuri.json` describing 7 existing
pure/read `wellmanifest/docs` operations and zero-skip live-invocation conformance tests at
`docs/standard/tests/test_dockuri_manifest.py`.

Non-goals: modifying `docs/standard/*.py`, `policy.json`, templates, or `docs/evidence/*`,
granting `execution_authority` or `acceptance_granted`, or touching foreign worktree `ticket-028`.

## Acceptance criteria

- [x] AC-01: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s docs/standard/tests -p 'test_dockuri_manifest.py' -v` passes with zero skips and live-invokes all 7 registered DockURI operations.
- [x] AC-02: `PYTHONDONTWRITEBYTECODE=1 ./project/governance-check.sh` reports `GOV-PASS` with zero errors.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 52/100 |
| Complexity | M |
| Estimated effort | 51 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
