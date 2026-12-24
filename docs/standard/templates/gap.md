---
{
  "schema": "wellmanifest.docs/gap/v1",
  "id": "urn:uritime:gap:{{gap_id}}",
  "owner": "{{organization}}/{{repository}}",
  "scope": "scope://github.com/{{organization}}/{{repository}}",
  "context": "{{one_context}}",
  "title": "{{what_is_missing}}",
  "version": 1,
  "state": "open",
  "closes_when": "{{criterion}}",
  "source_revision": "{{full_commit_sha}}",
  "created_at": null,
  "first_observed_at": "urt:v1:instant:{{utc_time}}",
  "resolved_at": null,
  "reviewed_at": "urt:v1:instant:{{utc_time}}",
  "history": [
    {
      "event": "opened",
      "at": "urt:v1:instant:{{utc_time}}",
      "source_revision": "{{full_commit_sha}}",
      "reason": "{{how_it_was_noticed}}",
      "evidence": []
    }
  ]
}
---
# {{what_is_missing}}

{{description}}
