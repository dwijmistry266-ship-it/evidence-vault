"""Core logic for evidence-vault.

A case is a directory containing:
  case.json    - case metadata (id, title, examiner, created_at)
  ledger.jsonl - append-only chain-of-custody ledger, one JSON object per line

Every ledger entry carries the SHA-256 of the previous entry's canonical
JSON, so editing, deleting, or reordering any past entry breaks the chain
and is detected by `verify`.
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

GENESIS_HASH = "0" * 64
CHUNK = 1024 * 1024


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def hash_file(path: Path) -> str:
    """Return the SHA-256 hex digest of a file, read in chunks."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


def entry_hash(entry: dict) -> str:
    """Hash an entry's canonical JSON (excluding its own entry_hash field)."""
    payload = {k: v for k, v in entry.items() if k != "entry_hash"}
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class CaseError(Exception):
    pass


class Case:
    def __init__(self, directory: Path):
        self.dir = Path(directory)
        self.meta_path = self.dir / "case.json"
        self.ledger_path = self.dir / "ledger.jsonl"

    # -- lifecycle ---------------------------------------------------------
    @classmethod
    def init(cls, directory: Path, case_id: str, title: str, examiner: str) -> "Case":
        case = cls(directory)
        if case.meta_path.exists():
            raise CaseError(f"case already exists at {case.dir}")
        case.dir.mkdir(parents=True, exist_ok=True)
        meta = {
            "case_id": case_id,
            "title": title,
            "examiner": examiner,
            "created_at": utc_now(),
            "tool": "evidence-vault",
            "version": 1,
        }
        case.meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
        case.ledger_path.touch()
        case._append(
            {
                "type": "case_opened",
                "case_id": case_id,
                "title": title,
                "examiner": examiner,
            }
        )
        return case

    @classmethod
    def open(cls, directory: Path) -> "Case":
        case = cls(directory)
        if not case.meta_path.exists():
            raise CaseError(f"no case found at {case.dir} (missing case.json)")
        return case

    @property
    def meta(self) -> dict:
        return json.loads(self.meta_path.read_text(encoding="utf-8"))

    # -- ledger ------------------------------------------------------------
    def entries(self) -> list[dict]:
        if not self.ledger_path.exists():
            return []
        rows = []
        for line in self.ledger_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                rows.append(json.loads(line))
        return rows

    def _append(self, fields: dict) -> dict:
        existing = self.entries()
        prev_hash = existing[-1]["entry_hash"] if existing else GENESIS_HASH
        entry = {
            "seq": len(existing) + 1,
            "timestamp": utc_now(),
            "prev_hash": prev_hash,
            **fields,
        }
        entry["entry_hash"] = entry_hash(entry)
        with open(self.ledger_path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, sort_keys=True) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        return entry

    # -- operations --------------------------------------------------------
    def add_file(self, path: Path, examiner: str, note: str = "") -> dict:
        path = Path(path)
        if not path.is_file():
            raise CaseError(f"not a file: {path}")
        stat = path.stat()
        return self._append(
            {
                "type": "file_added",
                "path": str(path.resolve()),
                "name": path.name,
                "sha256": hash_file(path),
                "size_bytes": stat.st_size,
                "file_mtime": datetime.fromtimestamp(
                    stat.st_mtime, tz=timezone.utc
                ).isoformat(timespec="seconds"),
                "examiner": examiner,
                "note": note,
            }
        )

    def add_note(self, examiner: str, note: str) -> dict:
        return self._append(
            {"type": "custody_note", "examiner": examiner, "note": note}
        )

    def verify(self, rehash_files: bool = True) -> dict:
        """Verify the hash chain and, optionally, that files are unchanged.

        Returns {"ok": bool, "problems": [str, ...], "entries": int}.
        """
        problems: list[str] = []
        entries = self.entries()
        prev_hash = GENESIS_HASH
        for expected_seq, entry in enumerate(entries, start=1):
            seq = entry.get("seq")
            if seq != expected_seq:
                problems.append(
                    f"entry {expected_seq}: sequence gap (found seq={seq})"
                )
            if entry.get("prev_hash") != prev_hash:
                problems.append(
                    f"entry {seq}: prev_hash does not match previous entry "
                    "(ledger edited, deleted from, or reordered)"
                )
            if entry_hash(entry) != entry.get("entry_hash"):
                problems.append(
                    f"entry {seq}: entry_hash mismatch (entry content was modified)"
                )
            prev_hash = entry.get("entry_hash", prev_hash)
            if rehash_files and entry.get("type") == "file_added":
                path = Path(entry["path"])
                if not path.is_file():
                    problems.append(f"entry {seq}: file missing: {path}")
                elif hash_file(path) != entry["sha256"]:
                    problems.append(
                        f"entry {seq}: file changed since it was logged: {path}"
                    )
        return {"ok": not problems, "problems": problems, "entries": len(entries)}

    def search(self, term: str) -> list[dict]:
        term = term.lower()
        return [
            e
            for e in self.entries()
            if term in json.dumps(e, sort_keys=True).lower()
        ]

    def report_markdown(self) -> str:
        meta = self.meta
        result = self.verify(rehash_files=False)
        lines = [
            f"# Chain of Custody Report — {meta['case_id']}",
            "",
            f"- **Title:** {meta['title']}",
            f"- **Examiner:** {meta['examiner']}",
            f"- **Case opened:** {meta['created_at']}",
            f"- **Report generated:** {utc_now()}",
            f"- **Ledger entries:** {result['entries']}",
            f"- **Ledger integrity:** {'OK' if result['ok'] else 'FAILED'}",
            "",
            "| Seq | Timestamp (UTC) | Type | Item | SHA-256 | Examiner | Note |",
            "|---|---|---|---|---|---|---|",
        ]
        for e in self.entries():
            item = e.get("name", "—")
            sha = e.get("sha256", "—")
            if sha != "—":
                sha = sha[:16] + "…"
            note = (e.get("note") or "").replace("|", "\\|")
            lines.append(
                f"| {e['seq']} | {e['timestamp']} | {e['type']} | {item} "
                f"| `{sha}` | {e.get('examiner', '—')} | {note} |"
            )
        if result["problems"]:
            lines += ["", "## Integrity problems", ""]
            lines += [f"- {p}" for p in result["problems"]]
        lines += [
            "",
            "Generated by evidence-vault. Hashes are SHA-256. "
            "Each ledger entry is chained to the previous entry's hash; "
            "any later edit to the ledger breaks verification.",
            "",
        ]
        return "\n".join(lines)
