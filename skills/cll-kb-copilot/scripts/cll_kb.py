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
    drug_status_snapshot,
    find_kb_root,
    manual_update_plan,
    maintenance_snapshot,
    search_pages,
    trace_evidence,
)
from patient_data import (
    PatientDataError,
    add_document,
    build_derived_files,
    build_event_record,
    build_lab_record,
    build_medication_record,
    build_symptom_record,
    initialize_patient_store,
    load_timeline,
    patient_summary,
    resolve_patient_root,
    store_record,
)


CASE_COMMANDS = {
    "case-init",
    "case-add-lab",
    "case-add-symptom",
    "case-add-medication",
    "case-add-event",
    "case-add-document",
    "case-timeline",
    "case-summary",
    "case-build",
}


def _add_source_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--source-kind", required=True)
    parser.add_argument("--source-ref", required=True)


def _add_apply_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply the previewed write to the local personal data store.",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Read and navigate the local CLL knowledge base.",
    )
    parser.add_argument("--kb-root", type=Path)
    parser.add_argument("--patient-root", type=Path)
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

    weekly_parser = subparsers.add_parser("weekly-update-plan")
    weekly_parser.add_argument("--as-of")

    drugs_parser = subparsers.add_parser("drugs")
    drugs_parser.add_argument("query", nargs="?")
    drugs_parser.add_argument("--as-of")

    command_parser = subparsers.add_parser("maintenance-command")
    command_parser.add_argument("action")
    command_parser.add_argument("--source-id")
    command_parser.add_argument("--summary")
    command_parser.add_argument("--risk", type=int)

    init_parser = subparsers.add_parser("case-init")
    init_parser.add_argument("--case-id", default="personal")
    _add_apply_argument(init_parser)

    lab_parser = subparsers.add_parser("case-add-lab")
    lab_parser.add_argument("--date", required=True)
    lab_parser.add_argument("--test", required=True)
    lab_parser.add_argument("--value", required=True)
    lab_parser.add_argument("--unit", required=True)
    lab_parser.add_argument("--reference-low")
    lab_parser.add_argument("--reference-high")
    lab_parser.add_argument("--note")
    _add_source_arguments(lab_parser)
    _add_apply_argument(lab_parser)

    symptom_parser = subparsers.add_parser("case-add-symptom")
    symptom_parser.add_argument("--date", required=True)
    symptom_parser.add_argument("--symptom", required=True)
    symptom_parser.add_argument("--severity")
    symptom_parser.add_argument("--note")
    _add_source_arguments(symptom_parser)
    _add_apply_argument(symptom_parser)

    medication_parser = subparsers.add_parser("case-add-medication")
    medication_parser.add_argument("--date", required=True)
    medication_parser.add_argument("--end-date")
    medication_parser.add_argument("--name", required=True)
    medication_parser.add_argument("--dose", required=True)
    medication_parser.add_argument("--frequency", required=True)
    medication_parser.add_argument("--status", required=True)
    medication_parser.add_argument("--note")
    _add_source_arguments(medication_parser)
    _add_apply_argument(medication_parser)

    event_parser = subparsers.add_parser("case-add-event")
    event_parser.add_argument(
        "--date",
        required=True,
        help=(
            "Clinical event date as YYYY-MM-DD, YYYY when only the year is "
            "known, or unknown when no event year is available."
        ),
    )
    event_parser.add_argument("--event-type", required=True)
    event_parser.add_argument("--summary", required=True)
    event_parser.add_argument("--note")
    _add_source_arguments(event_parser)
    _add_apply_argument(event_parser)

    document_parser = subparsers.add_parser("case-add-document")
    document_parser.add_argument("--file", type=Path, required=True)
    document_parser.add_argument("--date", required=True)
    document_parser.add_argument("--document-type", required=True)
    document_parser.add_argument(
        "--expected-sha256",
        help="SHA-256 returned by the preview; required with --apply.",
    )
    _add_source_arguments(document_parser)
    _add_apply_argument(document_parser)

    subparsers.add_parser("case-timeline").add_argument("--as-of")

    summary_parser = subparsers.add_parser("case-summary")
    summary_parser.add_argument("--as-of")

    build_parser = subparsers.add_parser("case-build")
    build_parser.add_argument("--as-of")
    _add_apply_argument(build_parser)
    return parser


def _run_case_command(
    args: argparse.Namespace,
    kb_root: Path,
) -> dict[str, object]:
    patient_root = resolve_patient_root(kb_root, args.patient_root)
    if args.command == "case-init":
        return initialize_patient_store(
            patient_root,
            apply=args.apply,
            case_id=args.case_id,
        )
    if args.command == "case-add-lab":
        record = build_lab_record(
            record_date=args.date,
            test=args.test,
            value=args.value,
            unit=args.unit,
            reference_low=args.reference_low,
            reference_high=args.reference_high,
            note=args.note,
            source_kind=args.source_kind,
            source_reference=args.source_ref,
        )
        return store_record(patient_root, record, apply=args.apply)
    if args.command == "case-add-symptom":
        record = build_symptom_record(
            record_date=args.date,
            symptom=args.symptom,
            severity=args.severity,
            note=args.note,
            source_kind=args.source_kind,
            source_reference=args.source_ref,
        )
        return store_record(patient_root, record, apply=args.apply)
    if args.command == "case-add-medication":
        record = build_medication_record(
            record_date=args.date,
            end_date=args.end_date,
            name=args.name,
            dose=args.dose,
            frequency=args.frequency,
            status=args.status,
            note=args.note,
            source_kind=args.source_kind,
            source_reference=args.source_ref,
        )
        return store_record(patient_root, record, apply=args.apply)
    if args.command == "case-add-event":
        record = build_event_record(
            record_date=args.date,
            event_type=args.event_type,
            summary=args.summary,
            note=args.note,
            source_kind=args.source_kind,
            source_reference=args.source_ref,
        )
        return store_record(patient_root, record, apply=args.apply)
    if args.command == "case-add-document":
        return add_document(
            patient_root,
            args.file,
            record_date=args.date,
            document_type=args.document_type,
            source_kind=args.source_kind,
            source_reference=args.source_ref,
            expected_sha256=args.expected_sha256,
            apply=args.apply,
        )
    if args.command == "case-timeline":
        return load_timeline(patient_root, as_of=args.as_of)
    if args.command == "case-summary":
        return patient_summary(patient_root, as_of=args.as_of)
    return build_derived_files(
        patient_root,
        as_of=args.as_of,
        apply=args.apply,
    )


def run(args: argparse.Namespace) -> int:
    root = find_kb_root(explicit=args.kb_root) if args.kb_root else find_kb_root()
    if args.command in CASE_COMMANDS:
        result = _run_case_command(args, root)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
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
    elif args.command == "weekly-update-plan":
        try:
            as_of = date.fromisoformat(args.as_of) if args.as_of else None
        except ValueError as exc:
            raise ValueError("--as-of must use YYYY-MM-DD") from exc
        result = manual_update_plan(root, today=as_of)
    elif args.command == "drugs":
        try:
            as_of = date.fromisoformat(args.as_of) if args.as_of else None
        except ValueError as exc:
            raise ValueError("--as-of must use YYYY-MM-DD") from exc
        result = drug_status_snapshot(root, query=args.query, today=as_of)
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
    except PatientDataError as exc:
        error_type = "patient_data_error"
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
