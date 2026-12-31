# evidence-vault

A small, dependency-free Python CLI for **file hashing and chain-of-custody
logging**. It records what digital evidence you received, when, from whom, and
its SHA-256 hash — in an append-only ledger where every entry is chained to
the previous entry's hash, so any later edit to the record is detectable.

## Why this exists

In digital forensics and cybercrime work, a file is only useful as evidence
if you can prove it has not changed since the moment it was collected, and
show an unbroken record of who handled it. That proof rests on two things:

1. **A cryptographic hash (SHA-256)** taken at collection time. Re-hash the
   file later; if the digest matches, the file is bit-for-bit identical.
2. **A chain of custody** — a chronological, tamper-evident log of every
   item and every hand-off.

evidence-vault does both with nothing but the Python standard library, so it
runs anywhere Python 3.10+ runs, with no installation step.

## How tamper-evidence works

Each ledger entry contains `prev_hash`: the SHA-256 of the previous entry's
canonical JSON. Editing, deleting, or reordering any past entry breaks every
link after it. `verify` recomputes the whole chain and re-hashes every
logged file, so it catches three distinct failures:

- a logged file whose contents changed,
- a logged file that is missing,
- a ledger that was edited after the fact.

## Quickstart

```bash
git clone https://github.com/dwijmistry266-ship-it/evidence-vault.git
cd evidence-vault

# 1. Open a case
python3 -m evidence_vault init case-001 \
  --case-id CASE-001 --title "Demo fraud complaint" --examiner "D. Mistry"

# 2. Log a file (hash is computed and recorded immediately)
python3 -m evidence_vault add case-001 chat-export.txt \
  --examiner "D. Mistry" --note "exhibit A, received from complainant"

# 3. Record a custody hand-off
python3 -m evidence_vault note case-001 \
  --examiner "D. Mistry" --note "sealed and handed to lab"

# 4. Verify chain + files at any later date
python3 -m evidence_vault verify case-001

# 5. Export a custody report
python3 -m evidence_vault report case-001 --out custody-report.md
```

Example output:

```
Case CASE-001 created at case-001
Logged #2 chat-export.txt
SHA-256: 3de5f8e3ce2fe19a56d5bbf63587aa462ff184add124babe35c64dd8864ad4bb
Size: 17 bytes
OK: 2 entries, chain intact, files unchanged.
```

## Commands

| Command | What it does |
|---|---|
| `init <dir> --case-id --title --examiner` | Create a case directory with metadata + empty ledger |
| `add <dir> <file> --examiner [--note]` | SHA-256 hash a file and append it to the ledger |
| `note <dir> --examiner --note` | Append a custody note (hand-off, sealing, transfer) |
| `verify <dir> [--ledger-only]` | Recompute the hash chain and re-hash logged files |
| `list <dir>` | List all ledger entries |
| `search <dir> <term>` | Search entries by name, note, examiner, hash… |
| `report <dir> [--out file]` | Export a markdown chain-of-custody report |

A case directory contains just two files — `case.json` (metadata) and
`ledger.jsonl` (one JSON object per entry) — so a case can be copied,
archived, or handed over as-is.

## Tests

```bash
python3 -m pytest tests/ -q
```

16 tests cover hashing, chain linking, and detection of file tampering,
missing files, ledger edits, and deleted entries.

## Scope and lawful use

This is a **record-keeping aid for supervised, lawful work** — for example a
student intern assisting a cyber cell, a lab assistant documenting exhibits,
or anyone who needs to prove a file has not changed. It does not collect,
access, or analyse anyone's data, and it is not a substitute for official
forensic procedures, write-blockers, or court-admissible tooling. Use it only
on material you are authorised to handle, under the direction of the
responsible officer or examiner.

## Licence

MIT — see [LICENSE](LICENSE).
