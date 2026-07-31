#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from kb_access import (
    KnowledgeBaseDataError,
    build_maintenance_command,
    find_kb_root,
    maintenance_snapshot,
    search_pages,
    trace_evidence,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Read and navigate the local CLL knowledge base.",
    )
    parser.add_argument("--kb-root", type=Path)
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("locate")

    search_parser = subparsers.add_parser("search")
    search_parser.add_argument("query")
    search_parser.add_argument("--audience")
    search_parser.add_argument("--limit", type=int, default=8)
    search_parser.add_argument(
        "--include-personal",
        action="store_true",
        help="Explicitly include pages marked personal_data: true.",
    )

    trace_parser = subparsers.add_parser("trace")
    trace_parser.add_argument("identifier")

    status_parser = subparsers.add_parser("status")
    status_parser.add_argument("--as-of")

    command_parser = subparsers.add_parser("maintenance-command")
    command_parser.add_argument("action")
    command_parser.add_argument("--source-id")
    command_parser.add_argument("--summary")
    command_parser.add_argument("--risk", type=int)
    return parser


def run(args: argparse.Namespace) -> int:
    root = find_kb_root(explicit=args.kb_root) if args.kb_root else find_kb_root()
    if args.command == "locate":
        print(root)
        return 0
    if args.command == "search":
        result = search_pages(
            root,
            args.query,
            audience=args.audience,
            limit=args.limit,
            include_personal=args.include_personal,
        )
    elif args.command == "trace":
        result = trace_evidence(root, args.identifier)
    elif args.command == "status":
        try:
            as_of = date.fromisoformat(args.as_of) if args.as_of else None
        except ValueError as exc:
            raise ValueError("--as-of must use YYYY-MM-DD") from exc
        result = maintenance_snapshot(root, today=as_of)
    else:
        result = build_maintenance_command(
            root,
            args.action,
            source_id=args.source_id,
            summary=args.summary,
            risk=args.risk,
        )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def main() -> int:
    args = build_parser().parse_args()
    try:
        return run(args)
    except KnowledgeBaseDataError as exc:
        error_type = "knowledge_base_data_error"
        error_message = str(exc)
    except FileNotFoundError as exc:
        error_type = "knowledge_base_not_found"
        error_message = str(exc)
    except ValueError as exc:
        error_type = "invalid_request"
        error_message = str(exc)
    print(
        json.dumps(
            {"type": error_type, "error": error_message},
            ensure_ascii=False,
        ),
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
