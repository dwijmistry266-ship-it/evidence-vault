"""Command-line interface for evidence-vault."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .core import Case, CaseError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="evidence-vault",
        description="File hashing and chain-of-custody logger.",
    )
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="create a new case directory")
    p.add_argument("directory")
    p.add_argument("--case-id", required=True)
    p.add_argument("--title", required=True)
    p.add_argument("--examiner", required=True)

    p = sub.add_parser("add", help="hash a file and log it into the case")
    p.add_argument("directory")
    p.add_argument("file")
    p.add_argument("--examiner", required=True)
    p.add_argument("--note", default="")

    p = sub.add_parser("note", help="append a custody note")
    p.add_argument("directory")
    p.add_argument("--examiner", required=True)
    p.add_argument("--note", required=True)

    p = sub.add_parser("verify", help="verify ledger chain and file hashes")
    p.add_argument("directory")
    p.add_argument(
        "--ledger-only",
        action="store_true",
        help="skip re-hashing files, verify the ledger chain only",
    )

    p = sub.add_parser("list", help="list ledger entries")
    p.add_argument("directory")

    p = sub.add_parser("search", help="search ledger entries")
    p.add_argument("directory")
    p.add_argument("term")

    p = sub.add_parser("report", help="export a markdown custody report")
    p.add_argument("directory")
    p.add_argument("--out", default=None, help="output file (default: stdout)")

    return parser


def _print_entry(entry: dict) -> None:
    print(
        f"#{entry['seq']} [{entry['timestamp']}] {entry['type']} "
        f"{entry.get('name', '')} {entry.get('note', '')}".rstrip()
    )


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "init":
            case = Case.init(
                Path(args.directory), args.case_id, args.title, args.examiner
            )
            print(f"Case {args.case_id} created at {case.dir}")
            return 0

        case = Case.open(Path(args.directory))

        if args.command == "add":
            entry = case.add_file(Path(args.file), args.examiner, args.note)
            print(f"Logged #{entry['seq']} {entry['name']}")
            print(f"SHA-256: {entry['sha256']}")
            print(f"Size: {entry['size_bytes']} bytes")
            return 0

        if args.command == "note":
            entry = case.add_note(args.examiner, args.note)
            print(f"Note logged as entry #{entry['seq']}")
            return 0

        if args.command == "verify":
            result = case.verify(rehash_files=not args.ledger_only)
            if result["ok"]:
                print(f"OK: {result['entries']} entries, chain intact, files unchanged.")
                return 0
            print(f"FAILED: {len(result['problems'])} problem(s) found:")
            for problem in result["problems"]:
                print(f"  - {problem}")
            return 1

        if args.command == "list":
            for entry in case.entries():
                _print_entry(entry)
            return 0

        if args.command == "search":
            matches = case.search(args.term)
            for entry in matches:
                _print_entry(entry)
            print(f"{len(matches)} match(es)")
            return 0

        if args.command == "report":
            text = case.report_markdown()
            if args.out:
                Path(args.out).write_text(text, encoding="utf-8")
                print(f"Report written to {args.out}")
            else:
                print(text)
            return 0

    except CaseError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
