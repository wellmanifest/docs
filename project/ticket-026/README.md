# Ticket 026: exempt logs error runbooks from base-changed docs discovery

- **ID**: ticket-026
- **Owner**: agent:claude
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-11

## Goal and scope

Fixes wellmanifest/docs#30. POLICY.md puts error procedures in
wellmanifest/logs runbooks under `errors/{CODE}.md`, but `check.py --base`
selected every changed Markdown file outside the organizational list as a
document. A logs runbook has no docs front matter, so it failed with
`DOCS_METADATA` (seen in semcod/uncrash#57). Adopters could not publish a report
together with its runbooks and pass the final check.

- `policy.json/discovery` gains `error_runbook_pattern`
  (`errors/{CODE}.md` or `errors/<dir>/{CODE}.md`, logs code syntax) and
  `error_runbook_fence` (`log-error-dsl`).
- Base-changed discovery skips a page only when it matches the pattern and
  contains the fence. A name alone does not exempt; a file currently or
  previously managed, or named by `--deliverable`, is still checked in full.

This changes `policy_sha256`, so adopters take the new behavior by updating
their pin.

## Acceptance criteria

- [x] AC-01: A code-named runbook with the fence passes `--base` discovery.
- [x] AC-02: A code-named page without the fence, a non-code name and a deeper
  path still fail with `DOCS_METADATA`; an explicit deliverable still fails.
- [x] AC-03: The regression test fails without the change.

## Session authorization

SESSION_EXECUTION_AUTHORIZATION: on 2026-12-10 the user approved reporting
docs#30 and on 2026-12-11 asked to finish the work ("dokończ").

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.
