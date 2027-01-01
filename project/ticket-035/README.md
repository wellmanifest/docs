# Ticket 035: Validate the shapes of the read-only Docs results (PLF-44678)

- **ID**: ticket-035
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Created**: 2027-01-01

## Goal and scope

While validating #39, the two closed result schemas declared managed_copies_verified as a boolean. The checker returns a list of path and digest records. Verify the actual results, inputs and failure shapes against the operation catalog. Keep external source pins restricted to trusted callers. Do not grant execution or publication authority. Coordinate with #39 before landing optional source evidence.

SESSION_EXECUTION_AUTHORIZATION under the owner request to repair ServiceRadar URI dependencies and submit the scoped revision for independent validation. PLF-44678 owns only the read-only operation catalog and its contract tests. No change to execution grants or trusted caller access.

## Acceptance criteria

- [x] AC-01: Validate actual audit, prepare and complete return values against their DockURI schemas including the verified copy lists and optional revision evidence. Validate real minimal failure shapes as well.
- [x] AC-02: Reject mutated data types, unknown evidence fields and claims of execution authority. Keep previous valid invocations working and clarify the trusted input boundary.
- [x] AC-03: Run the existing seven read-only operations and the standard suite against the adopted revision. No change to deployment, review or caller permissions.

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
