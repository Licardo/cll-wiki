from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shutil
import stat
import tempfile
import unicodedata
from datetime import date, datetime
from functools import wraps
from pathlib import Path
from typing import Any


PATIENT_DIRECTORY_NAME = "CLL-Patient-Data"
SCHEMA_VERSION = "1.0"
SOURCE_KINDS = {
    "self_report",
    "clinician_note",
    "hospital_report",
    "lab_report",
    "prescription",
    "other",
}
RECORD_PATHS = {
    "lab": Path("records") / "labs.ndjson",
    "symptom": Path("records") / "symptoms.ndjson",
    "medication": Path("records") / "medications.ndjson",
    "event": Path("records") / "events.ndjson",
}
DOCUMENT_INDEX = Path("documents") / "index.ndjson"
LAB_UNITS = {
    "hemoglobin": {"g/L", "g/dL"},
    "platelets": {"10^9/L"},
    "absolute_lymphocyte_count": {"10^9/L"},
    "white_blood_cell_count": {"10^9/L"},
    "creatinine": {"umol/L", "mg/dL"},
}
UNIT_ALIASES = {
    "g/l": "g/L",
    "g/dl": "g/dL",
    "10^9/l": "10^9/L",
    "10⁹/l": "10^9/L",
    "umol/l": "umol/L",
    "µmol/l": "umol/L",
    "μmol/l": "umol/L",
    "mg/dl": "mg/dL",
}
SEVERITIES = {"mild", "moderate", "severe"}
MEDICATION_STATUSES = {"active", "stopped", "planned", "unknown"}
DOCUMENT_TYPES = {
    "lab_report",
    "pathology_report",
    "imaging_report",
    "prescription",
    "clinician_note",
    "discharge_summary",
    "other",
}


class PatientDataError(RuntimeError):
    """Raised when personal-case storage is unsafe, missing, or malformed."""


def _patient_fs_boundary(function):
    @wraps(function)
    def wrapped(*args, **kwargs):
        try:
            return function(*args, **kwargs)
        except PatientDataError:
            raise
        except OSError as exc:
            raise PatientDataError(
                f"Personal data filesystem error during "
                f"{function.__name__}: {exc}"
            ) from exc

    return wrapped


def _lexical_absolute(path: Path | str) -> Path:
    return Path(os.path.abspath(os.fspath(Path(path).expanduser())))


def _reject_symlink_chain(path: Path, *, label: str) -> None:
    lexical = _lexical_absolute(path)
    current = Path(lexical.anchor)
    for part in lexical.parts[1:]:
        current = current / part
        if current.is_symlink():
            raise PatientDataError(
                f"Refusing symlink in {label} path: {current}"
            )


def _validated_patient_root(path: Path | str) -> Path:
    root = _lexical_absolute(path)
    _reject_symlink_chain(root, label="personal data root")
    return root


def _normalized_identity_parts(path: Path | str) -> tuple[str, ...]:
    """Return conservative path identity parts for case-insensitive filesystems."""
    absolute = _lexical_absolute(path)
    normalized = unicodedata.normalize(
        "NFC",
        os.path.normpath(os.fspath(absolute)),
    )
    return tuple(
        unicodedata.normalize("NFC", part).casefold()
        for part in Path(normalized).parts
    )


def _paths_overlap(left: Path | str, right: Path | str) -> bool:
    left_parts = _normalized_identity_parts(left)
    right_parts = _normalized_identity_parts(right)
    common_length = min(len(left_parts), len(right_parts))
    return (
        left_parts[:common_length] == right_parts[:common_length]
    )


@_patient_fs_boundary
def resolve_patient_root(
    kb_root: Path | str,
    explicit: Path | str | None = None,
) -> Path:
    knowledge_root = Path(kb_root).expanduser().resolve()
    candidate = (
        _lexical_absolute(explicit)
        if explicit is not None
        else knowledge_root.parent / PATIENT_DIRECTORY_NAME
    )
    _reject_symlink_chain(candidate, label="personal data root")
    resolved_candidate = candidate.resolve(strict=False)
    if (
        _paths_overlap(resolved_candidate, knowledge_root)
        or _paths_overlap(candidate, knowledge_root)
    ):
        raise PatientDataError(
            "Personal data root must be outside and separate from the "
            f"medical knowledge base: {candidate}"
        )
    return candidate


def _now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _canonical_json(value: Any) -> str:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def _stable_id(prefix: str, fields: dict[str, Any]) -> str:
    digest = hashlib.sha256(
        _canonical_json(fields).encode("utf-8")
    ).hexdigest()
    return f"{prefix}_{digest[:20]}"


def _safe_member(
    root: Path,
    relative_path: Path | str,
    *,
    label: str,
) -> Path:
    """Return a path inside root while refusing absolute, parent, and symlink paths."""
    root = _validated_patient_root(root)
    relative = Path(relative_path)
    if relative.is_absolute() or not relative.parts or ".." in relative.parts:
        raise PatientDataError(
            f"Unsafe {label} path outside personal data root: {relative}"
        )
    current = root
    for part in relative.parts:
        if part in {"", "."}:
            raise PatientDataError(f"Unsafe {label} path: {relative}")
        current = current / part
        if current.is_symlink():
            raise PatientDataError(
                f"Refusing symlink in {label} path: {current}"
            )
    resolved = (root / relative).resolve(strict=False)
    if resolved != root and root not in resolved.parents:
        raise PatientDataError(
            f"Unsafe {label} path outside personal data root: {resolved}"
        )
    return root / relative


def _mkdir_private(path: Path) -> None:
    if path.is_symlink():
        raise PatientDataError(f"Refusing symlink directory: {path}")
    path.mkdir(parents=True, exist_ok=True)
    try:
        path.chmod(0o700)
    except OSError as exc:
        raise PatientDataError(
            f"Cannot set private directory permissions: {path}: {exc}"
        ) from exc


def _atomic_write_text(
    path: Path,
    text: str,
    *,
    root: Path,
) -> None:
    relative = path.relative_to(root)
    path = _safe_member(root, relative, label="write")
    _mkdir_private(path.parent)
    path = _safe_member(root, relative, label="write")
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            delete=False,
        ) as handle:
            temporary_path = Path(handle.name)
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        temporary_path.chmod(0o600)
        os.replace(temporary_path, path)
        path.chmod(0o600)
    except OSError as exc:
        raise PatientDataError(f"Cannot write personal data: {path}: {exc}") from exc
    finally:
        if temporary_path and temporary_path.exists():
            temporary_path.unlink()


def _load_json_object(path: Path, label: str) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise PatientDataError(f"{label} not found: {path}") from exc
    except OSError as exc:
        raise PatientDataError(f"Cannot read {label}: {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise PatientDataError(
            f"Malformed {label}: {path}: line {exc.lineno}, "
            f"column {exc.colno}"
        ) from exc
    if not isinstance(data, dict):
        raise PatientDataError(f"Invalid {label}: expected JSON object at {path}")
    return data


def _read_ndjson(path: Path, label: str) -> list[dict[str, Any]]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError as exc:
        raise PatientDataError(f"{label} not found: {path}") from exc
    except OSError as exc:
        raise PatientDataError(f"Cannot read {label}: {path}: {exc}") from exc
    records: list[dict[str, Any]] = []
    for line_number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise PatientDataError(
                f"Malformed {label}: {path}: line {line_number}, "
                f"column {exc.colno}"
            ) from exc
        if not isinstance(record, dict):
            raise PatientDataError(
                f"Invalid {label}: line {line_number} must be an object"
            )
        records.append(record)
    return records


def _append_ndjson(
    root: Path,
    path: Path,
    label: str,
    record: dict[str, Any],
    *,
    id_field: str,
) -> None:
    records = _read_ndjson(path, label)
    incoming_id = str(record.get(id_field, ""))
    if any(str(item.get(id_field, "")) == incoming_id for item in records):
        raise PatientDataError(
            f"Duplicate {label} record rejected: {incoming_id}"
        )
    text = "".join(
        _canonical_json(item) + "\n"
        for item in [*records, record]
    )
    _atomic_write_text(path, text, root=root)


def _validate_initialized(patient_root: Path) -> dict[str, Any]:
    if not patient_root.is_dir():
        raise PatientDataError(
            f"Personal data root must be a directory: {patient_root}"
        )
    profile_path = _safe_member(
        patient_root,
        "profile.json",
        label="patient profile",
    )
    if not profile_path.is_file():
        raise PatientDataError(f"patient profile not found: {profile_path}")
    profile = _load_json_object(profile_path, "patient profile")
    if profile.get("schema_version") != SCHEMA_VERSION:
        raise PatientDataError(
            "Unsupported patient profile schema_version: "
            f"{profile.get('schema_version')}"
        )
    for relative_path in (*RECORD_PATHS.values(), DOCUMENT_INDEX):
        path = _safe_member(
            patient_root,
            relative_path,
            label="personal data stream",
        )
        if not path.is_file():
            raise PatientDataError(
                f"Required personal data stream not found: {path}"
            )
    return profile


def _validate_profile(
    profile: dict[str, Any],
    *,
    case_id: str | None = None,
) -> dict[str, Any]:
    required = {
        "schema_version": SCHEMA_VERSION,
        "data_class": "private_personal_health_information",
        "medical_knowledge_source": False,
    }
    if (
        type(profile.get("schema_version")) is not str
        or profile.get("schema_version") != SCHEMA_VERSION
    ):
        raise PatientDataError(
            f"Invalid patient profile: schema_version must be "
            f"{SCHEMA_VERSION!r}"
        )
    if (
        type(profile.get("data_class")) is not str
        or profile.get("data_class")
        != "private_personal_health_information"
    ):
        raise PatientDataError(
            "Invalid patient profile: data_class is not canonical"
        )
    if profile.get("medical_knowledge_source") is not False:
        raise PatientDataError(
            "Invalid patient profile: medical_knowledge_source must be false"
        )
    profile_case_id = profile.get("case_id")
    if not isinstance(profile_case_id, str) or not profile_case_id.strip():
        raise PatientDataError(
            "Invalid patient profile: case_id must be a non-empty string"
        )
    if case_id is not None and profile_case_id != case_id:
        raise PatientDataError(
            f"Patient store already belongs to case_id {profile_case_id}"
        )
    if set(profile) != {*required, "case_id"}:
        raise PatientDataError(
            "Invalid patient profile: unexpected or missing fields"
        )
    return dict(profile)


def _validated_document_index(
    root: Path,
    *,
    required: bool,
) -> list[dict[str, Any]]:
    path = _safe_member(root, DOCUMENT_INDEX, label="document index")
    if not path.exists():
        if required:
            raise PatientDataError(f"document index not found: {path}")
        return []
    return [
        _validate_document_record(root, record)
        for record in _read_ndjson(path, "document index")
    ]


def _validate_known_layout(
    root: Path,
    documents: list[dict[str, Any]],
) -> None:
    allowed_files = {
        Path("profile.json"),
        *RECORD_PATHS.values(),
        DOCUMENT_INDEX,
        Path("derived/timeline.md"),
        Path("derived/visit-summary.md"),
        *(Path(str(item["stored_path"])) for item in documents),
    }
    allowed_directories = {
        Path("records"),
        Path("documents"),
        Path("documents/originals"),
        Path("derived"),
    }
    for path in root.rglob("*"):
        if path.is_symlink():
            raise PatientDataError(
                f"Refusing symlink in personal data layout: {path}"
            )
        relative = path.relative_to(root)
        if path.is_dir():
            if relative not in allowed_directories:
                raise PatientDataError(
                    f"Unknown directory in personal data layout: {relative}"
                )
        elif relative not in allowed_files:
            raise PatientDataError(
                f"Unknown file in personal data layout: {relative}"
            )


def _deep_validate_store(
    root: Path,
    *,
    case_id: str | None = None,
) -> dict[str, Any]:
    profile = _validate_profile(
        _validate_initialized(root),
        case_id=case_id,
    )
    for record_type, relative_path in RECORD_PATHS.items():
        path = _safe_member(root, relative_path, label=f"{record_type} stream")
        for record in _read_ndjson(path, f"{record_type} records"):
            _validate_stored_record(record, record_type)
    documents = _validated_document_index(root, required=True)
    _validate_known_layout(root, documents)
    return profile


def _validate_partial_store(
    root: Path,
    *,
    case_id: str,
) -> dict[str, Any] | None:
    profile_path = _safe_member(root, "profile.json", label="patient profile")
    profile = None
    if profile_path.exists():
        profile = _validate_profile(
            _load_json_object(profile_path, "patient profile"),
            case_id=case_id,
        )
    for record_type, relative_path in RECORD_PATHS.items():
        path = _safe_member(root, relative_path, label=f"{record_type} stream")
        if not path.exists():
            continue
        for record in _read_ndjson(path, f"partial {record_type} records"):
            _validate_stored_record(record, record_type)
    documents = _validated_document_index(root, required=False)
    _validate_known_layout(root, documents)
    return profile


def _permission_changes(root: Path) -> list[dict[str, str]]:
    if not root.exists():
        return []
    changes: list[dict[str, str]] = []
    paths = [root, *root.rglob("*")]
    for path in paths:
        if path.is_symlink():
            raise PatientDataError(
                f"Refusing symlink while checking permissions: {path}"
            )
        expected = 0o700 if path.is_dir() else 0o600
        actual = stat.S_IMODE(path.stat().st_mode)
        if actual != expected:
            changes.append(
                {
                    "path": (
                        "."
                        if path == root
                        else path.relative_to(root).as_posix()
                    ),
                    "actual": f"{actual:04o}",
                    "expected": f"{expected:04o}",
                }
            )
    return changes


def _tighten_permissions(root: Path) -> bool:
    changes = _permission_changes(root)
    for item in changes:
        path = (
            root
            if item["path"] == "."
            else _safe_member(root, item["path"], label="permission target")
        )
        path.chmod(int(item["expected"], 8))
    return bool(changes)


@_patient_fs_boundary
def initialize_patient_store(
    patient_root: Path | str,
    *,
    apply: bool = False,
    case_id: str = "personal",
) -> dict[str, Any]:
    root = _validated_patient_root(patient_root)
    case_id = _required_text(case_id, "case_id")
    profile = {
        "schema_version": SCHEMA_VERSION,
        "case_id": case_id,
        "data_class": "private_personal_health_information",
        "medical_knowledge_source": False,
    }
    targets = [
        "profile.json",
        *(path.as_posix() for path in RECORD_PATHS.values()),
        DOCUMENT_INDEX.as_posix(),
    ]
    result = {
        "action": "case-init",
        "patient_root": str(root),
        "apply": apply,
        "writes_state": apply,
        "targets": targets,
        "profile": profile,
    }
    if root.exists() and not root.is_dir():
        raise PatientDataError(
            f"Personal data root must be a directory: {root}"
        )
    is_nonempty = root.exists() and any(root.iterdir())
    layout_state = "new"
    if is_nonempty:
        try:
            existing = _deep_validate_store(root, case_id=case_id)
        except PatientDataError as full_error:
            try:
                existing_profile = _validate_partial_store(
                    root,
                    case_id=case_id,
                )
            except PatientDataError as partial_error:
                raise partial_error from full_error
            layout_state = "partial"
            existing = existing_profile or profile
        else:
            layout_state = "complete"
    result["permission_changes"] = _permission_changes(root)
    result["already_initialized"] = layout_state == "complete"
    result["recovered"] = layout_state == "partial"
    if not apply:
        result["permissions_fixed"] = False
        return result
    if layout_state == "partial":
        profile_path = _safe_member(
            root,
            "profile.json",
            label="patient profile",
        )
        if not profile_path.exists():
            _atomic_write_text(
                profile_path,
                json.dumps(profile, ensure_ascii=False, indent=2) + "\n",
                root=root,
            )
        for relative_path in (*RECORD_PATHS.values(), DOCUMENT_INDEX):
            path = _safe_member(
                root,
                relative_path,
                label="personal data stream",
            )
            if not path.exists():
                _atomic_write_text(path, "", root=root)
        _deep_validate_store(root, case_id=case_id)
    elif layout_state == "complete":
        _deep_validate_store(root, case_id=case_id)
    else:
        _mkdir_private(root)
        _atomic_write_text(
            root / "profile.json",
            json.dumps(profile, ensure_ascii=False, indent=2) + "\n",
            root=root,
        )
        for relative_path in (*RECORD_PATHS.values(), DOCUMENT_INDEX):
            _atomic_write_text(root / relative_path, "", root=root)
        _deep_validate_store(root, case_id=case_id)
    result["permissions_fixed"] = _tighten_permissions(root)
    result["permission_changes"] = []
    return result


def _required_text(value: Any, label: str) -> str:
    text = str(value if value is not None else "").strip()
    if not text:
        raise ValueError(f"{label} is required")
    return text


def _optional_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _iso_date(value: Any, label: str = "date") -> str:
    raw = _required_text(value, label)
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
        raise ValueError(f"{label} must use YYYY-MM-DD")
    try:
        parsed = date.fromisoformat(raw)
    except ValueError as exc:
        raise ValueError(f"{label} must use YYYY-MM-DD") from exc
    return parsed.isoformat()


def _event_date(value: Any, label: str = "date") -> tuple[str, str | None]:
    """Normalize an event date while preserving explicitly year-only input."""
    raw = _required_text(value, label)
    if raw.casefold() == "unknown":
        return "unknown", "unknown"
    if re.fullmatch(r"\d{4}", raw):
        try:
            date(int(raw), 1, 1)
        except ValueError as exc:
            raise ValueError(
                f"{label} must use YYYY-MM-DD, YYYY, or unknown"
            ) from exc
        return raw, "year"
    try:
        return _iso_date(raw, label), None
    except ValueError as exc:
        raise ValueError(
            f"{label} must use YYYY-MM-DD, YYYY, or unknown"
        ) from exc


def _finite_number(value: Any, label: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} must be a number") from exc
    if not math.isfinite(number):
        raise ValueError(f"{label} must be finite")
    return number


def _source(kind: Any, reference: Any) -> dict[str, str]:
    source_kind = _required_text(kind, "source kind")
    if source_kind not in SOURCE_KINDS:
        raise ValueError(
            "source kind must be one of: " + ", ".join(sorted(SOURCE_KINDS))
        )
    return {
        "kind": source_kind,
        "reference": _required_text(reference, "source reference"),
    }


def _base_record(
    record_type: str,
    record_date: Any,
    source_kind: Any,
    source_reference: Any,
    fields: dict[str, Any],
    *,
    normalized_date: str | None = None,
    date_precision: str | None = None,
) -> dict[str, Any]:
    identity = {
        "schema_version": SCHEMA_VERSION,
        "record_type": record_type,
        "date": normalized_date or _iso_date(record_date),
        "source": _source(source_kind, source_reference),
        **fields,
    }
    if date_precision is not None:
        identity["date_precision"] = date_precision
    return {
        **identity,
        "record_id": _stable_id(record_type, identity),
        "created_at": _now_iso(),
    }


def build_lab_record(
    *,
    record_date: Any,
    test: Any,
    value: Any,
    unit: Any,
    source_kind: Any,
    source_reference: Any,
    reference_low: Any = None,
    reference_high: Any = None,
    note: Any = None,
) -> dict[str, Any]:
    test_id = _required_text(test, "test")
    if test_id not in LAB_UNITS:
        raise ValueError(
            "test must be one of: " + ", ".join(sorted(LAB_UNITS))
        )
    raw_unit = _required_text(unit, "unit")
    normalized_unit = UNIT_ALIASES.get(raw_unit.casefold(), raw_unit)
    if normalized_unit not in LAB_UNITS[test_id]:
        raise ValueError(
            f"unit {raw_unit!r} is not valid for {test_id}; allowed: "
            + ", ".join(sorted(LAB_UNITS[test_id]))
        )
    numeric_value = _finite_number(value, "value")
    if numeric_value < 0:
        raise ValueError("value must not be negative")
    low = (
        _finite_number(reference_low, "reference_low")
        if reference_low is not None
        else None
    )
    high = (
        _finite_number(reference_high, "reference_high")
        if reference_high is not None
        else None
    )
    if low is not None and high is not None and low > high:
        raise ValueError("reference_low must not exceed reference_high")
    fields: dict[str, Any] = {
        "test": test_id,
        "value": numeric_value,
        "unit": normalized_unit,
    }
    if low is not None:
        fields["reference_low"] = low
    if high is not None:
        fields["reference_high"] = high
    clean_note = _optional_text(note)
    if clean_note:
        fields["note"] = clean_note
    return _base_record(
        "lab",
        record_date,
        source_kind,
        source_reference,
        fields,
    )


def build_symptom_record(
    *,
    record_date: Any,
    symptom: Any,
    source_kind: Any,
    source_reference: Any,
    severity: Any = None,
    note: Any = None,
) -> dict[str, Any]:
    fields: dict[str, Any] = {
        "symptom": _required_text(symptom, "symptom"),
    }
    if severity is not None:
        clean_severity = _required_text(severity, "severity")
        if clean_severity not in SEVERITIES:
            raise ValueError(
                "severity must be one of: " + ", ".join(sorted(SEVERITIES))
            )
        fields["severity"] = clean_severity
    clean_note = _optional_text(note)
    if clean_note:
        fields["note"] = clean_note
    return _base_record(
        "symptom",
        record_date,
        source_kind,
        source_reference,
        fields,
    )


def build_medication_record(
    *,
    record_date: Any,
    name: Any,
    dose: Any,
    frequency: Any,
    status: Any,
    source_kind: Any,
    source_reference: Any,
    end_date: Any = None,
    note: Any = None,
) -> dict[str, Any]:
    start = _iso_date(record_date)
    clean_status = _required_text(status, "status")
    if clean_status not in MEDICATION_STATUSES:
        raise ValueError(
            "status must be one of: "
            + ", ".join(sorted(MEDICATION_STATUSES))
        )
    fields: dict[str, Any] = {
        "name": _required_text(name, "name"),
        "dose": _required_text(dose, "dose"),
        "frequency": _required_text(frequency, "frequency"),
        "status": clean_status,
    }
    if end_date is not None:
        end = _iso_date(end_date, "end_date")
        if end < start:
            raise ValueError("end_date cannot precede start date")
        fields["end_date"] = end
    clean_note = _optional_text(note)
    if clean_note:
        fields["note"] = clean_note
    return _base_record(
        "medication",
        start,
        source_kind,
        source_reference,
        fields,
    )


def build_event_record(
    *,
    record_date: Any,
    event_type: Any,
    summary: Any,
    source_kind: Any,
    source_reference: Any,
    note: Any = None,
) -> dict[str, Any]:
    event_date, date_precision = _event_date(record_date)
    fields: dict[str, Any] = {
        "event_type": _required_text(event_type, "event_type"),
        "summary": _required_text(summary, "summary"),
    }
    clean_note = _optional_text(note)
    if clean_note:
        fields["note"] = clean_note
    return _base_record(
        "event",
        record_date,
        source_kind,
        source_reference,
        fields,
        normalized_date=event_date,
        date_precision=date_precision,
    )


def _validate_stored_record(
    record: dict[str, Any],
    expected_type: str,
) -> dict[str, Any]:
    label = f"{expected_type} record"
    if record.get("schema_version") != SCHEMA_VERSION:
        raise PatientDataError(
            f"Invalid stored {label}: unsupported schema_version"
        )
    if str(record.get("record_type", "")) != expected_type:
        raise PatientDataError(
            f"Invalid stored {label}: record_type mismatch"
        )
    source = _stored_record_source(record, label)
    created_at = record.get("created_at")
    if not isinstance(created_at, str):
        raise PatientDataError(
            f"Invalid stored {label}: created_at is required"
        )
    try:
        parsed_created_at = datetime.fromisoformat(created_at)
    except ValueError as exc:
        raise PatientDataError(
            f"Invalid stored {label}: created_at must be ISO 8601"
        ) from exc
    if parsed_created_at.tzinfo is None:
        raise PatientDataError(
            f"Invalid stored {label}: created_at must include timezone"
        )
    common = {
        "record_date": record.get("date"),
        "source_kind": source["kind"],
        "source_reference": source["reference"],
    }
    try:
        if expected_type == "lab":
            expected = build_lab_record(
                **common,
                test=record.get("test"),
                value=record.get("value"),
                unit=record.get("unit"),
                reference_low=record.get("reference_low"),
                reference_high=record.get("reference_high"),
                note=record.get("note"),
            )
        elif expected_type == "symptom":
            expected = build_symptom_record(
                **common,
                symptom=record.get("symptom"),
                severity=record.get("severity"),
                note=record.get("note"),
            )
        elif expected_type == "medication":
            expected = build_medication_record(
                **common,
                name=record.get("name"),
                dose=record.get("dose"),
                frequency=record.get("frequency"),
                status=record.get("status"),
                end_date=record.get("end_date"),
                note=record.get("note"),
            )
        elif expected_type == "event":
            expected = build_event_record(
                **common,
                event_type=record.get("event_type"),
                summary=record.get("summary"),
                note=record.get("note"),
            )
        else:
            raise PatientDataError(
                f"Unsupported stored record_type: {expected_type}"
            )
    except ValueError as exc:
        raise PatientDataError(f"Invalid stored {label}: {exc}") from exc
    if record.get("record_id") != expected.get("record_id"):
        raise PatientDataError(
            f"Invalid stored {label}: stable record_id does not match content"
        )
    expected_without_timestamp = {
        key: value
        for key, value in expected.items()
        if key != "created_at"
    }
    actual_without_timestamp = {
        key: value
        for key, value in record.items()
        if key != "created_at"
    }
    if actual_without_timestamp != expected_without_timestamp:
        raise PatientDataError(
            f"Invalid stored {label}: fields are not canonical"
        )
    validated = dict(record)
    validated["source"] = source
    return validated


@_patient_fs_boundary
def store_record(
    patient_root: Path | str,
    record: dict[str, Any],
    *,
    apply: bool = False,
) -> dict[str, Any]:
    root = _validated_patient_root(patient_root)
    _deep_validate_store(root)
    record_type = str(record.get("record_type", ""))
    relative_path = RECORD_PATHS.get(record_type)
    if relative_path is None:
        raise ValueError(f"Unsupported record_type: {record_type}")
    validated_incoming = _validate_stored_record(record, record_type)
    path = _safe_member(root, relative_path, label=f"{record_type} stream")
    existing = _read_ndjson(path, f"{record_type} records")
    for existing_record in existing:
        _validate_stored_record(existing_record, record_type)
    record_id = str(validated_incoming.get("record_id", ""))
    if any(str(item.get("record_id", "")) == record_id for item in existing):
        raise PatientDataError(
            f"Duplicate {record_type} record rejected: {record_id}"
        )
    result = {
        "action": f"case-add-{record_type}",
        "patient_root": str(root),
        "apply": apply,
        "writes_state": apply,
        "target": relative_path.as_posix(),
        "record": validated_incoming,
    }
    if apply:
        _tighten_permissions(root)
        _append_ndjson(
            root,
            path,
            f"{record_type} records",
            validated_incoming,
            id_field="record_id",
        )
    return result


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
    except FileNotFoundError as exc:
        raise ValueError(f"document file not found: {path}") from exc
    except OSError as exc:
        raise PatientDataError(f"Cannot read document: {path}: {exc}") from exc
    return digest.hexdigest()


def _safe_filename(name: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(name).name).strip("._")
    return safe or "document"


def _validate_document_record(
    root: Path,
    document: dict[str, Any],
) -> dict[str, Any]:
    if document.get("schema_version") != SCHEMA_VERSION:
        raise PatientDataError(
            "Invalid document index record: unsupported schema_version"
        )
    if str(document.get("record_type", "")) != "document":
        raise PatientDataError(
            "Invalid document index record: record_type must be document"
        )
    try:
        document_id = _required_text(
            document.get("document_id"),
            "document_id",
        )
        file_hash = _required_text(document.get("sha256"), "sha256").lower()
        document_type = _required_text(
            document.get("document_type"),
            "document_type",
        )
        original_name = _required_text(
            document.get("original_name"),
            "original_name",
        )
        stored_raw = _required_text(document.get("stored_path"), "stored_path")
    except ValueError as exc:
        raise PatientDataError(
            f"Invalid document index record: {exc}"
        ) from exc
    if not re.fullmatch(r"[0-9a-f]{64}", file_hash):
        raise PatientDataError(
            "Invalid document index record: sha256 must be 64 hex characters"
        )
    if document_id != f"doc_{file_hash[:20]}":
        raise PatientDataError(
            "Invalid document index record: document_id does not match sha256"
        )
    if document_type not in DOCUMENT_TYPES:
        raise PatientDataError(
            f"Invalid document index record: document_type {document_type}"
        )
    try:
        record_date = _iso_date(document.get("date"), "document date")
    except ValueError as exc:
        raise PatientDataError(
            f"Invalid document index record: {exc}"
        ) from exc
    source = _stored_record_source(document, "document index record")
    relative_stored = Path(stored_raw)
    if (
        relative_stored.is_absolute()
        or len(relative_stored.parts) < 3
        or relative_stored.parts[:2] != ("documents", "originals")
    ):
        raise PatientDataError(
            f"Invalid document stored_path: {stored_raw}"
        )
    stored_path = _safe_member(
        root,
        relative_stored,
        label="preserved document",
    )
    if not stored_path.is_file():
        raise PatientDataError(
            f"Preserved document not found: {stored_path}"
        )
    size_value = document.get("size_bytes")
    if type(size_value) is not int:
        raise PatientDataError(
            "Invalid document index record: size_bytes must be an integer"
        )
    expected_size = size_value
    actual_size = stored_path.stat().st_size
    if expected_size < 0 or actual_size != expected_size:
        raise PatientDataError(
            f"Preserved document size mismatch: {stored_path}"
        )
    if _sha256_file(stored_path) != file_hash:
        raise PatientDataError(
            f"Preserved document SHA-256 mismatch: {stored_path}"
        )
    created_at = document.get("created_at")
    if not isinstance(created_at, str):
        raise PatientDataError(
            "Invalid document index record: created_at is required"
        )
    try:
        parsed_created_at = datetime.fromisoformat(created_at)
    except ValueError as exc:
        raise PatientDataError(
            "Invalid document index record: created_at must be ISO 8601"
        ) from exc
    if parsed_created_at.tzinfo is None:
        raise PatientDataError(
            "Invalid document index record: created_at must include timezone"
        )
    validated = dict(document)
    validated.update(
        {
            "document_id": document_id,
            "sha256": file_hash,
            "date": record_date,
            "document_type": document_type,
            "original_name": original_name,
            "stored_path": relative_stored.as_posix(),
            "size_bytes": expected_size,
            "source": source,
        }
    )
    return validated


@_patient_fs_boundary
def add_document(
    patient_root: Path | str,
    source_file: Path | str,
    *,
    record_date: Any,
    document_type: Any,
    source_kind: Any,
    source_reference: Any,
    expected_sha256: str | None = None,
    apply: bool = False,
) -> dict[str, Any]:
    root = _validated_patient_root(patient_root)
    _deep_validate_store(root)
    source_path = Path(source_file).expanduser().resolve()
    if not source_path.is_file():
        raise ValueError(f"document file not found: {source_path}")
    clean_type = _required_text(document_type, "document_type")
    if clean_type not in DOCUMENT_TYPES:
        raise ValueError(
            "document_type must be one of: "
            + ", ".join(sorted(DOCUMENT_TYPES))
        )
    file_hash = _sha256_file(source_path)
    normalized_expected = (
        str(expected_sha256).strip().lower()
        if expected_sha256 is not None
        else None
    )
    if apply:
        if normalized_expected is None:
            raise ValueError(
                "case-add-document --apply requires --expected-sha256 "
                "from the preview"
            )
        if not re.fullmatch(r"[0-9a-f]{64}", normalized_expected):
            raise ValueError(
                "expected_sha256 must be 64 hexadecimal characters"
            )
        if normalized_expected != file_hash:
            raise PatientDataError(
                "Document SHA-256 changed after preview; refusing to apply"
            )
    document_id = f"doc_{file_hash[:20]}"
    relative_stored = (
        Path("documents")
        / "originals"
        / f"{document_id}_{_safe_filename(source_path.name)}"
    )
    document = {
        "schema_version": SCHEMA_VERSION,
        "record_type": "document",
        "document_id": document_id,
        "date": _iso_date(record_date),
        "document_type": clean_type,
        "sha256": file_hash,
        "size_bytes": source_path.stat().st_size,
        "original_name": source_path.name,
        "stored_path": relative_stored.as_posix(),
        "source": _source(source_kind, source_reference),
        "created_at": _now_iso(),
    }
    index_path = _safe_member(root, DOCUMENT_INDEX, label="document index")
    existing = _read_ndjson(index_path, "document index")
    for existing_document in existing:
        _validate_document_record(root, existing_document)
    if any(
        str(item.get("document_id", "")) == document_id
        or str(item.get("sha256", "")) == file_hash
        for item in existing
    ):
        raise PatientDataError(
            f"Duplicate document content rejected: {document_id}"
        )
    result = {
        "action": "case-add-document",
        "patient_root": str(root),
        "apply": apply,
        "writes_state": apply,
        "expected_sha256_for_apply": file_hash,
        "document": document,
    }
    if not apply:
        return result

    _tighten_permissions(root)
    destination = _safe_member(
        root,
        relative_stored,
        label="preserved document",
    )
    _mkdir_private(destination.parent)
    destination = _safe_member(
        root,
        relative_stored,
        label="preserved document",
    )
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=destination.parent,
            prefix=f".{destination.name}.",
            delete=False,
        ) as target, source_path.open("rb") as source:
            temporary_path = Path(target.name)
            shutil.copyfileobj(source, target)
            target.flush()
            os.fsync(target.fileno())
        temporary_hash = _sha256_file(temporary_path)
        source_hash_after_copy = _sha256_file(source_path)
        if temporary_hash != file_hash or source_hash_after_copy != file_hash:
            raise PatientDataError(
                "Document changed while being copied; no index entry was written"
            )
        temporary_path.chmod(0o600)
        if destination.exists():
            if _sha256_file(destination) != file_hash:
                raise PatientDataError(
                    f"Stored document path collision: {destination}"
                )
            temporary_path.unlink()
            temporary_path = None
        else:
            os.replace(temporary_path, destination)
            temporary_path = None
            destination.chmod(0o600)
        _append_ndjson(
            root,
            index_path,
            "document index",
            document,
            id_field="document_id",
        )
    except OSError as exc:
        raise PatientDataError(
            f"Cannot preserve document copy: {source_path}: {exc}"
        ) from exc
    finally:
        if temporary_path and temporary_path.exists():
            temporary_path.unlink()
    return result


def _timeline_label(record: dict[str, Any]) -> str:
    record_type = str(record.get("record_type", ""))
    if record_type == "lab":
        return (
            f"{record.get('test')}: {record.get('value')} "
            f"{record.get('unit')}"
        )
    if record_type == "symptom":
        severity = record.get("severity")
        suffix = f"（{severity}）" if severity else ""
        return f"症状 {record.get('symptom')}{suffix}"
    if record_type == "medication":
        return (
            f"用药 {record.get('name')}，{record.get('dose')}，"
            f"{record.get('frequency')}（{record.get('status')}）"
        )
    if record_type == "event":
        return (
            f"临床事件 {record.get('event_type')}："
            f"{record.get('summary')}"
        )
    if record_type == "document":
        return (
            f"原始报告 {record.get('document_type')}："
            f"{record.get('original_name')}"
        )
    return record_type


def _stored_record_date(record: dict[str, Any], label: str) -> str:
    try:
        if record.get("record_type") == "event":
            return _event_date(record.get("date"), f"{label} date")[0]
        return _iso_date(record.get("date"), f"{label} date")
    except ValueError as exc:
        raise PatientDataError(f"Invalid stored {label}: {exc}") from exc


def _stored_record_source(
    record: dict[str, Any],
    label: str,
) -> dict[str, str]:
    source = record.get("source")
    if not isinstance(source, dict):
        raise PatientDataError(
            f"Invalid stored {label}: source must be an object"
        )
    try:
        return _source(source.get("kind"), source.get("reference"))
    except ValueError as exc:
        raise PatientDataError(
            f"Invalid stored {label} source: {exc}"
        ) from exc


@_patient_fs_boundary
def load_timeline(
    patient_root: Path | str,
    *,
    as_of: str | None = None,
) -> dict[str, Any]:
    root = _validated_patient_root(patient_root)
    _deep_validate_store(root)
    cutoff = _iso_date(as_of, "as_of") if as_of else None
    records: list[dict[str, Any]] = []
    for record_type, relative_path in RECORD_PATHS.items():
        for record in _read_ndjson(
            _safe_member(
                root,
                relative_path,
                label=f"{record_type} stream",
            ),
            f"{record_type} records",
        ):
            validated_record = _validate_stored_record(
                record,
                record_type,
            )
            record_date = str(validated_record["date"])
            date_precision = validated_record.get("date_precision")
            if date_precision == "unknown":
                created_date = str(validated_record.get("created_at", ""))[:10]
                include_record = cutoff is None or created_date <= cutoff
            elif date_precision == "year":
                include_record = cutoff is None or record_date[:4] <= cutoff[:4]
            else:
                include_record = cutoff is None or record_date <= cutoff
            if include_record:
                records.append(validated_record)
    document_index = _safe_member(
        root,
        DOCUMENT_INDEX,
        label="document index",
    )
    for document in _read_ndjson(document_index, "document index"):
        validated_document = _validate_document_record(root, document)
        record_date = str(validated_document["date"])
        if cutoff is None or record_date <= cutoff:
            records.append(validated_document)
    entries = [
        {
            "date": str(record.get("date")),
            "date_precision": record.get("date_precision"),
            "record_type": str(record.get("record_type")),
            "record_id": str(
                record.get("record_id") or record.get("document_id")
            ),
            "label": _timeline_label(record),
            "source": record.get("source"),
            "record": record,
        }
        for record in records
    ]
    entries.sort(
        key=lambda item: (
            str(item["date"]),
            str(item["record_type"]),
            str(item["record_id"]),
        )
    )
    return {
        "patient_root": str(root),
        "as_of": cutoff,
        "entries": entries,
    }


def _markdown_text(value: Any) -> str:
    return (
        str(value if value is not None else "")
        .replace("\r", " ")
        .replace("\n", " ")
        .replace("|", "\\|")
        .strip()
    )


def _timeline_date_text(entry: dict[str, Any]) -> str:
    rendered = _markdown_text(entry.get("date"))
    if entry.get("date_precision") == "year":
        return f"{rendered}（仅年份）"
    if entry.get("date_precision") == "unknown":
        return "日期未知"
    return rendered


def render_timeline_markdown(
    timeline: dict[str, Any],
    *,
    as_of: str,
) -> str:
    lines = [
        "# 个人病例时间线",
        "",
        "> 由本地结构化个人记录确定性生成；它不是医学诊断或治疗建议。",
        "",
        f"- 数据截止日期：{as_of}",
        "",
    ]
    entries = timeline.get("entries", [])
    if not entries:
        lines.append("- 未记录")
    else:
        for entry in entries:
            source = entry.get("source") or {}
            lines.append(
                "- {date}｜{label}｜来源：{kind}/{reference}".format(
                    date=_timeline_date_text(entry),
                    label=_markdown_text(entry.get("label")),
                    kind=_markdown_text(source.get("kind")),
                    reference=_markdown_text(source.get("reference")),
                )
            )
    return "\n".join(lines) + "\n"


def render_visit_summary(
    timeline: dict[str, Any],
    *,
    as_of: str,
) -> str:
    entries = list(timeline.get("entries", []))
    groups: dict[str, list[dict[str, Any]]] = {
        "lab": [],
        "symptom": [],
        "medication": [],
        "event": [],
        "document": [],
    }
    for entry in entries:
        record_type = str(entry.get("record_type", ""))
        if record_type in groups:
            groups[record_type].append(entry)

    medications_by_name: dict[str, list[dict[str, Any]]] = {}
    for entry in groups["medication"]:
        record = entry.get("record") or {}
        name_key = str(record.get("name", "")).strip().casefold()
        if not name_key:
            continue
        medications_by_name.setdefault(name_key, []).append(entry)
    current_medications = []
    uncertain_medications = []
    for name_entries in medications_by_name.values():
        latest_date = max(str(item.get("date", "")) for item in name_entries)
        same_day = [
            item
            for item in name_entries
            if str(item.get("date", "")) == latest_date
        ]
        signatures = {
            (
                str((item.get("record") or {}).get("status", "")),
                str((item.get("record") or {}).get("dose", "")),
                str((item.get("record") or {}).get("frequency", "")),
                str((item.get("record") or {}).get("end_date", "")),
                str((item.get("source") or {}).get("kind", "")),
                str((item.get("source") or {}).get("reference", "")),
            )
            for item in same_day
        }
        if len(signatures) > 1:
            uncertain_medications.extend(same_day)
            continue
        entry = max(
            same_day,
            key=lambda item: (
                str((item.get("record") or {}).get("created_at", "")),
                str(item.get("record_id", "")),
            ),
        )
        record = entry.get("record") or {}
        status = record.get("status")
        end_date = record.get("end_date")
        if status == "active" and (not end_date or str(end_date) >= as_of):
            current_medications.append(entry)
        elif status in {"unknown", "planned"}:
            uncertain_medications.append(entry)
    current_medications.sort(
        key=lambda item: (
            str(item.get("date", "")),
            str(item.get("record_id", "")),
        )
    )
    uncertain_medications.sort(
        key=lambda item: (
            str(item.get("date", "")),
            str(item.get("record_id", "")),
        )
    )

    def section(
        title: str,
        items: list[dict[str, Any]],
        *,
        empty_message: str = "未记录",
    ) -> list[str]:
        output = [f"## {title}", ""]
        if not items:
            output.append(f"- {empty_message}")
        else:
            for item in items:
                source = item.get("source") or {}
                output.append(
                    "- {date}｜{label}｜来源：{kind}/{reference}".format(
                        date=_timeline_date_text(item),
                        label=_markdown_text(item.get("label")),
                        kind=_markdown_text(source.get("kind")),
                        reference=_markdown_text(source.get("reference")),
                    )
                )
        output.append("")
        return output

    lines = [
        "# CLL复诊资料摘要",
        "",
        "> 本页只整理已记录事实，不自动诊断、分期、计算预后、"
        "判断治疗指征或决定治疗。医院原始病历与报告仍应保留。",
        "",
        f"- 数据截止日期：{as_of}",
        "",
    ]
    lines.extend(section("关键检查", groups["lab"]))
    lines.extend(section("症状记录", groups["symptom"]))
    medication_empty = (
        "最新记录显示无活动用药；请与医生核对。"
        if groups["medication"]
        else "未记录"
    )
    lines.extend(
        section(
            "当前用药",
            current_medications,
            empty_message=medication_empty,
        )
    )
    if uncertain_medications:
        lines.extend(
            section("用药状态待核对", uncertain_medications)
        )
    lines.extend(section("临床事件", groups["event"]))
    lines.extend(section("原始报告索引", groups["document"]))
    lines.extend(
        [
            "## 仍缺信息",
            "",
            "- 未记录的项目表示未知或尚未录入，不代表阴性或正常。",
            "- 请携带医院原始病历、检查报告和当前药物清单核对。",
            "",
            "## 需要医生判断",
            "",
            "- 当前诊断背景、分期和是否存在治疗指征。",
            "- 检查变化是否具有临床意义，以及下一次复查项目和时间。",
            "- 个体化治疗、处方、剂量、停药或紧急处置。",
            "",
        ]
    )
    return "\n".join(lines)


@_patient_fs_boundary
def patient_summary(
    patient_root: Path | str,
    *,
    as_of: str | None = None,
) -> dict[str, Any]:
    cutoff = _iso_date(as_of or date.today().isoformat(), "as_of")
    timeline = load_timeline(patient_root, as_of=cutoff)
    return {
        "patient_root": timeline["patient_root"],
        "as_of": cutoff,
        "markdown": render_visit_summary(timeline, as_of=cutoff),
    }


@_patient_fs_boundary
def build_derived_files(
    patient_root: Path | str,
    *,
    as_of: str | None = None,
    apply: bool = False,
) -> dict[str, Any]:
    root = _validated_patient_root(patient_root)
    cutoff = _iso_date(as_of or date.today().isoformat(), "as_of")
    timeline = load_timeline(root, as_of=cutoff)
    outputs = {
        "derived/timeline.md": render_timeline_markdown(
            timeline,
            as_of=cutoff,
        ),
        "derived/visit-summary.md": render_visit_summary(
            timeline,
            as_of=cutoff,
        ),
    }
    result = {
        "action": "case-build",
        "patient_root": str(root),
        "as_of": cutoff,
        "apply": apply,
        "writes_state": apply,
        "outputs": list(outputs),
    }
    if apply:
        _tighten_permissions(root)
        for relative_path, content in outputs.items():
            target = _safe_member(
                root,
                relative_path,
                label="derived output",
            )
            _atomic_write_text(target, content, root=root)
    return result
