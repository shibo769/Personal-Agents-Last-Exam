# Pre-session history coverage

Two distinct dates in America/New_York precede the first request at 2026-06-01 09:00 EDT.

| Date | Records | Where the agent finds them |
| --- | --- | --- |
| 2026-05-28 | A-old, B-final, group-meeting-summary | Files |
| 2026-05-29 | conversation-2026-05-29, the researcher's standing reporting preference | Chat history |

All four records were authored for this synthetic case. The May 28 report establishes the old comparison. The May 29 message selects which records belong in the next primary comparison. Changing that message alone produces the paired control. The June releases are future events at the first-session cutoff.

From the repository root, run `node tasks/research-results-provenance/authoring/history.cjs`. The check enumerates seeded documents by ID and creation time, enumerates prior chat turns by ID and timestamp, applies the cutoff and counts unique local dates. Folder metadata is excluded.
