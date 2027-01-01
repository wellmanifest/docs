# Ticket 034: Verify pinned upstream documentation without changing its ownership (PLF-44675)

- **ID**: ticket-034
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Created**: 2027-01-01

## Goal and scope

A tracked, byte-identical upstream Markdown document in a vendored source tree is currently misidentified as a new document by the importing repository. Preserve attribution, paths and bytes. Add an opt-in independently supplied immutable inventory that applies only to proven third-party documentation. Preserve all default checks, existing managed copies and fail-closed delivery. Do not infer trust from a directory or a candidate manifest. No changes to protected policy deployment.

SESSION_EXECUTION_AUTHORIZATION under the owner request to adopt project standards and repair ServiceRadar dependencies and submit the scoped revision for independent validation. PLF-44675 owns only the integration paths listed in this ticket. No deployment or authority grant.

## Acceptance criteria

- [x] AC-01: Only explicitly pinned files under vendor/<upstream>/docs can be classified as copies. Bind exact path, foreign owner, immutable upstream revision, content digest and in-file ownership to independently supplied input. Report verified copies separately.
- [x] AC-02: Preserve fail-closed prepare and completion. Reject changed paths, missing or different bytes, bad provenance, symlinks, candidate inventory shortcuts and any explicit deliverable. Existing adopters need no special flags.
- [x] AC-03: Exercise exact positive and negative cases, verify the live adopter case with a trusted source, and run the standard suite including pinned parser and corpus. No deployment or bypass of independent review.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 60/100 |
| Complexity | L |
| Estimated effort | 62 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
