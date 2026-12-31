# Security Policy

evidence-vault is a local, offline record-keeping tool. It makes no network
connections, collects no telemetry, and only reads files you explicitly point
it at.

## What it guarantees

- SHA-256 hashes are computed over the full file contents at log time.
- The ledger is append-only by design and hash-chained; `verify` detects
  edits, deletions, and reordering of past entries, and changes to logged
  files.

## What it does not guarantee

- It cannot prove a file was authentic *before* it was first hashed.
- Timestamps come from the local system clock; they are only as trustworthy
  as that clock. For stronger guarantees, anchor ledger hashes externally
  (for example, email the report to a supervisor after each session).
- Anyone with write access to the case directory can delete the whole case.
  Keep backups under the control of the responsible examiner.

## Reporting issues

If you find a bug that weakens the integrity guarantees above, please open a
GitHub issue describing it. Do not include real case data, personal
information, or evidence files in any report.
