from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import tempfile
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse


FRONT_MATTER_BOUNDARY = "---"
RISK_ORDER = {"standard": 1, "important": 2, "high": 3, "critical": 4}
ALLOWED_STATUSES = {
    "scaffold",
    "draft",
    "draft_requires_clinical_review",
    "active",
    "in_review",
    "reviewed",
    "deprecated",
    "expired",
}
PAGE_ID_PATTERN = re.compile(r"^page_[a-f0-9]{12}$")
ISO_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ALLOWED_ACCESS_METHODS = {
    "public_web",
    "public_metadata",
    "authorized_manual_check",
    "public_metadata_and_authorized_manual_check",
    "public_api",
    "public_web_or_rss",
    "public_web_and_manual_check",
    "public_api_or_web",
}
SOURCE_ACTION_STATUS_ORDER = {
    "invalid": 0,
    "overdue": 1,
    "due": 2,
    "never_verified": 3,
}
REVIEW_RESULTS = {"unchanged", "changed", "unreachable", "deferred"}
DRUG_REGULATORY_STATUSES = {
    "approved_cll",
    "approved_other_indication",
    "not_approved",
    "investigational",
    "needs_verification",
}
DRUG_REIMBURSEMENT_STATUSES = {
    "included_cll",
    "included_other_indication",
    "application_pending",
    "not_included",
    "needs_verification",
    "not_applicable",
}
DRUG_ACCESS_STATUSES = {
    "routine",
    "restricted",
    "trial_only",
    "not_routine",
    "needs_verification",
}
DRUG_DEVELOPMENT_STATUSES = {
    "approved",
    "phase_3",
    "phase_2",
    "phase_1_2",
    "phase_1",
    "preclinical",
    "not_active",
    "needs_verification",
}


def _parse_iso_date(value: Any) -> date:
    if not isinstance(value, str) or not ISO_DATE_PATTERN.fullmatch(value):
        raise ValueError("Date must use YYYY-MM-DD.")
    return date.fromisoformat(value)


def atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    existing_mode = path.stat().st_mode & 0o777 if path.exists() else None
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporary_path = Path(handle.name)
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        if existing_mode is not None:
            os.chmod(temporary_path, existing_mode)
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def _parse_scalar(value: str) -> Any:
    value = value.strip()
    if not value:
        return ""
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        if not inner:
            return []
        return [_parse_scalar(part.strip()) for part in inner.split(",")]
    if (
        len(value) >= 2
        and value[0] == value[-1]
        and value[0] in {"'", '"'}
    ):
        return value[1:-1]
    lowered = value.lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    if lowered in {"null", "none", "~"}:
        return None
    if re.fullmatch(r"-?\d+", value):
        return int(value)
    return value


def parse_front_matter(text: str) -> tuple[dict[str, Any], str]:
    normalized = text.replace("\r\n", "\n")
    if not normalized.startswith("---\n"):
        return {}, normalized

    closing = normalized.find("\n---\n", 4)
    if closing == -1:
        return {}, normalized

    header = normalized[4:closing]
    body = normalized[closing + 5 :]
    metadata: dict[str, Any] = {}
    lines = header.splitlines()
    index = 0

    while index < len(lines):
        line = lines[index]
        if not line.strip() or line.lstrip().startswith("#"):
            index += 1
            continue
        if line.startswith((" ", "\t")) or ":" not in line:
            index += 1
            continue

        key, raw_value = line.split(":", 1)
        key = key.strip()
        raw_value = raw_value.strip()
        if raw_value:
            metadata[key] = _parse_scalar(raw_value)
            index += 1
            continue

        block_values: list[Any] = []
        cursor = index + 1
        while cursor < len(lines):
            candidate = lines[cursor]
            match = re.match(r"^\s+-\s+(.+?)\s*$", candidate)
            if not match:
                break
            block_values.append(_parse_scalar(match.group(1)))
            cursor += 1

        metadata[key] = block_values if block_values else {}
        index = cursor

    return metadata, body


def _front_matter_end(text: str) -> int | None:
    normalized = text.replace("\r\n", "\n")
    if not normalized.startswith("---\n"):
        return None
    closing = normalized.find("\n---\n", 4)
    return None if closing == -1 else closing


def _stable_page_id(relative_path: Path) -> str:
    namespace_value = f"cll-kb:{relative_path.as_posix()}"
    return f"page_{uuid.uuid5(uuid.NAMESPACE_URL, namespace_value).hex[:12]}"


def assign_missing_page_ids(
    root: Path, dry_run: bool = False
) -> list[dict[str, str]]:
    changes: list[dict[str, str]] = []
    for path in sorted(root.rglob("*.md")):
        text = path.read_text(encoding="utf-8")
        metadata, _ = parse_front_matter(text)
        closing = _front_matter_end(text)
        if closing is None or metadata.get("page_id"):
            continue

        relative = path.relative_to(root)
        page_id = _stable_page_id(relative)
        additions = []
        if not metadata.get("schema_version"):
            additions.append('schema_version: "1.0"')
        additions.append(f"page_id: {page_id}")
        if not metadata.get("content_version"):
            additions.append('content_version: "0.1.0"')

        updated = "---\n" + "\n".join(additions) + "\n" + text[4:]
        if not dry_run:
            atomic_write_text(path, updated)
        changes.append({"path": relative.as_posix(), "page_id": page_id})
    return changes


def _as_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item) for item in value]
    if value == "":
        return []
    return [str(value)]


def build_manifest(root: Path) -> dict[str, Any]:
    pages: dict[str, Any] = {}
    duplicates: list[dict[str, str]] = []

    for path in sorted(root.rglob("*.md")):
        text = path.read_text(encoding="utf-8")
        metadata, _ = parse_front_matter(text)
        page_id = metadata.get("page_id")
        if not page_id:
            continue

        relative = path.relative_to(root).as_posix()
        entry = {
            "path": relative,
            "title": metadata.get("title", path.stem),
            "status": metadata.get("status"),
            "risk_class": metadata.get("risk_class", "standard"),
            "source_ids": _as_list(metadata.get("source_ids")),
            "claim_ids": _as_list(metadata.get("claim_ids")),
            "evidence_cutoff": metadata.get("evidence_cutoff"),
            "last_updated": metadata.get("last_updated"),
            "next_review_due": metadata.get("next_review_due"),
            "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        }
        if page_id in pages:
            duplicates.append(
                {
                    "page_id": str(page_id),
                    "first_path": pages[page_id]["path"],
                    "second_path": relative,
                }
            )
        pages[str(page_id)] = entry

    return {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "root": ".",
        "page_count": len(pages),
        "duplicates": duplicates,
        "pages": pages,
    }


def _local_markdown_targets(text: str) -> list[str]:
    targets = re.findall(r"\[[^\]]+\]\(([^)]+)\)", text)
    local = []
    for target in targets:
        stripped = target.strip()
        if stripped.startswith(("http://", "https://", "mailto:", "#")):
            continue
        local.append(stripped)
    return local


def _obsidian_markdown_targets(text: str) -> list[str]:
    targets = []
    for raw_target in re.findall(r"!?\[\[([^\[\]]+)\]\]", text):
        target = unquote(raw_target.split("|", 1)[0].split("#", 1)[0]).strip()
        if not target or target.startswith(("http://", "https://")):
            continue
        suffix = Path(target).suffix.lower()
        if suffix and suffix != ".md":
            continue
        targets.append(target)
    return targets


def _wikilink_resolution(
    root: Path,
    source_path: Path,
    target: str,
    note_index: dict[str, list[Path]],
) -> str:
    target_path = Path(target)
    if not target_path.suffix:
        target_path = target_path.with_suffix(".md")
    candidates: list[Path] = []
    if target.startswith((".", "..")):
        candidates.append((source_path.parent / target_path).resolve())
    elif "/" in target:
        candidates.extend(
            [
                (root / target_path).resolve(),
                (source_path.parent / target_path).resolve(),
            ]
        )
    else:
        candidates.append((source_path.parent / target_path).resolve())
        candidates.extend(note_index.get(target_path.stem, []))

    has_inside_candidate = False
    for candidate in candidates:
        try:
            candidate.relative_to(root.resolve())
        except ValueError:
            continue
        has_inside_candidate = True
        if candidate.exists():
            return "ok"
    if not has_inside_candidate:
        return "outside"
    return "missing"


def validate_knowledge_base(
    root: Path,
    known_source_ids: set[str] | None = None,
    known_claim_ids: set[str] | None = None,
) -> dict[str, Any]:
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    seen_page_ids: dict[str, str] = {}
    files = sorted(root.rglob("*.md"))
    note_index: dict[str, list[Path]] = {}
    for note_path in files:
        note_index.setdefault(note_path.stem, []).append(note_path.resolve())

    for path in files:
        relative = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8")
        metadata, _ = parse_front_matter(text)

        if not metadata:
            errors.append(
                {
                    "code": "missing_front_matter",
                    "path": relative,
                    "message": "Markdown page has no parseable front matter.",
                }
            )
            continue

        for field in ("schema_version", "page_id", "title", "status", "last_updated"):
            if not metadata.get(field):
                errors.append(
                    {
                        "code": f"missing_{field}",
                        "path": relative,
                        "message": f"Required field {field} is missing.",
                    }
                )

        schema_version = metadata.get("schema_version")
        if schema_version and (
            not isinstance(schema_version, str) or schema_version != "1.0"
        ):
            errors.append(
                {
                    "code": "invalid_schema_version",
                    "path": relative,
                    "message": "schema_version must be the string 1.0.",
                }
            )

        title = metadata.get("title")
        if title and not isinstance(title, str):
            errors.append(
                {
                    "code": "invalid_title",
                    "path": relative,
                    "message": "title must be a string.",
                }
            )

        audience = metadata.get("audience")
        if audience is not None:
            valid_audience = isinstance(audience, str) or (
                isinstance(audience, list)
                and all(isinstance(item, str) and item for item in audience)
            )
            if not valid_audience:
                errors.append(
                    {
                        "code": "invalid_audience",
                        "path": relative,
                        "message": "audience must be a string or an array of strings.",
                    }
                )
            elif isinstance(audience, list) and len(audience) != len(set(audience)):
                errors.append(
                    {
                        "code": "duplicate_audience",
                        "path": relative,
                        "message": "audience entries must be unique.",
                    }
                )

        for id_field in ("source_ids", "claim_ids"):
            ids = metadata.get(id_field)
            if ids is None:
                continue
            if not isinstance(ids, list) or not all(
                isinstance(item, str) and item for item in ids
            ):
                errors.append(
                    {
                        "code": f"invalid_{id_field}",
                        "path": relative,
                        "message": f"{id_field} must be an array of non-empty strings.",
                    }
                )
            elif len(ids) != len(set(ids)):
                errors.append(
                    {
                        "code": f"duplicate_{id_field}",
                        "path": relative,
                        "message": f"{id_field} entries must be unique.",
                    }
                )

        review_cycle = metadata.get("review_cycle_days")
        if review_cycle is not None and (
            not isinstance(review_cycle, int)
            or isinstance(review_cycle, bool)
            or review_cycle <= 0
        ):
            errors.append(
                {
                    "code": "invalid_review_cycle_days",
                    "path": relative,
                    "message": "review_cycle_days must be a positive integer.",
                }
            )

        page_id = metadata.get("page_id")
        if not page_id:
            pass
        elif not PAGE_ID_PATTERN.fullmatch(str(page_id)):
            errors.append(
                {
                    "code": "invalid_page_id",
                    "path": relative,
                    "message": f"Invalid stable page_id: {page_id}.",
                }
            )
        elif str(page_id) in seen_page_ids:
            errors.append(
                {
                    "code": "duplicate_page_id",
                    "path": relative,
                    "message": f"page_id also used by {seen_page_ids[str(page_id)]}.",
                }
            )
        else:
            seen_page_ids[str(page_id)] = relative

        status = metadata.get("status")
        if status and str(status) not in ALLOWED_STATUSES:
            errors.append(
                {
                    "code": "invalid_status",
                    "path": relative,
                    "message": f"Unsupported status: {status}.",
                }
            )

        risk_class = metadata.get("risk_class")
        if risk_class and str(risk_class) not in RISK_ORDER:
            errors.append(
                {
                    "code": "invalid_risk_class",
                    "path": relative,
                    "message": f"Unsupported risk_class: {risk_class}.",
                }
            )

        for field in ("last_updated", "evidence_cutoff", "next_review_due"):
            raw_date = metadata.get(field)
            if not raw_date:
                continue
            if (
                relative.startswith("80_模板/")
                and str(raw_date) == "YYYY-MM-DD"
            ):
                continue
            try:
                _parse_iso_date(raw_date)
            except (ValueError, TypeError):
                errors.append(
                    {
                        "code": "invalid_date",
                        "path": relative,
                        "message": f"{field} is not an ISO date: {raw_date}.",
                    }
                )

        if known_source_ids is not None:
            for source_id in _as_list(metadata.get("source_ids")):
                if source_id not in known_source_ids:
                    errors.append(
                        {
                            "code": "unknown_source_id",
                            "path": relative,
                            "message": f"Unknown source_id: {source_id}.",
                        }
                    )

        if known_claim_ids is not None:
            for claim_id in _as_list(metadata.get("claim_ids")):
                if claim_id not in known_claim_ids:
                    errors.append(
                        {
                            "code": "unknown_claim_id",
                            "path": relative,
                            "message": f"Unknown claim_id: {claim_id}.",
                        }
                    )

        for target in _local_markdown_targets(text):
            path_part = unquote(target.split("#", 1)[0].split("?", 1)[0])
            if not path_part:
                continue
            resolved = (path.parent / path_part).resolve()
            try:
                resolved.relative_to(root.resolve())
            except ValueError:
                errors.append(
                    {
                        "code": "link_outside_kb",
                        "path": relative,
                        "message": f"Local link points outside knowledge base: {target}.",
                    }
                )
                continue
            if not resolved.exists():
                errors.append(
                    {
                        "code": "broken_local_link",
                        "path": relative,
                        "message": f"Target does not exist: {target}.",
                    }
                )
        for target in _obsidian_markdown_targets(text):
            resolution = _wikilink_resolution(root, path, target, note_index)
            if resolution == "outside":
                errors.append(
                    {
                        "code": "link_outside_kb",
                        "path": relative,
                        "message": f"Obsidian wikilink points outside knowledge base: {target}.",
                    }
                )
            elif resolution == "missing":
                errors.append(
                    {
                        "code": "broken_local_link",
                        "path": relative,
                        "message": f"Obsidian wikilink target does not exist: {target}.",
                    }
                )

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "stats": {
            "markdown_files": len(files),
            "errors": len(errors),
            "warnings": len(warnings),
        },
        "errors": errors,
        "warnings": warnings,
    }


def validate_source_registry(
    sources_registry: Any,
    today: date | None = None,
) -> list[dict[str, str]]:
    today = today or date.today()
    errors: list[dict[str, str]] = []
    seen_source_ids: set[str] = set()
    if not isinstance(sources_registry, dict):
        return [
            {
                "code": "invalid_sources_registry_root",
                "path": "sources.json",
                "message": "Source registry root must be an object.",
            }
        ]
    sources = sources_registry.get("sources", [])
    if not isinstance(sources, list):
        return [
            {
                "code": "invalid_sources_registry",
                "path": "sources",
                "message": "sources must be an array.",
            }
        ]
    for index, source in enumerate(sources):
        if not isinstance(source, dict):
            errors.append(
                {
                    "code": "invalid_source_entry",
                    "path": f"sources[{index}]",
                    "message": "Each source must be an object.",
                }
            )
            continue
        source_id = source.get("source_id")
        location = str(source_id or f"sources[{index}]")
        for field in (
            "source_id",
            "name",
            "url",
            "cadence_days",
            "clinical_risk",
            "access_method",
        ):
            if source.get(field) in (None, ""):
                errors.append(
                    {
                        "code": f"source_missing_{field}",
                        "path": location,
                        "message": f"Source has no {field}.",
                    }
                )

        valid_source_id = isinstance(source_id, str) and bool(source_id.strip())
        if source_id not in (None, "") and not valid_source_id:
            errors.append(
                {
                    "code": "invalid_source_id",
                    "path": location,
                    "message": "source_id must be a non-empty string.",
                }
            )
        if valid_source_id:
            if source_id in seen_source_ids:
                errors.append(
                    {
                        "code": "duplicate_source_id",
                        "path": location,
                        "message": f"Duplicate source_id: {source_id}.",
                    }
                )
            seen_source_ids.add(source_id)

        name = source.get("name")
        if name not in (None, "") and (
            not isinstance(name, str) or not name.strip()
        ):
            errors.append(
                {
                    "code": "invalid_source_name",
                    "path": location,
                    "message": "name must be a non-empty string.",
                }
            )

        cadence = source.get("cadence_days")
        if not isinstance(cadence, int) or isinstance(cadence, bool) or cadence <= 0:
            errors.append(
                {
                    "code": "invalid_source_cadence",
                    "path": location,
                    "message": "cadence_days must be a positive integer.",
                }
            )

        source_risk = source.get("clinical_risk")
        if source_risk and str(source_risk) not in RISK_ORDER:
            errors.append(
                {
                    "code": "invalid_source_risk",
                    "path": location,
                    "message": f"Unsupported clinical_risk: {source_risk}.",
                }
            )

        raw_url = source.get("url")
        if raw_url:
            parsed_url = urlparse(str(raw_url))
            if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
                errors.append(
                    {
                        "code": "invalid_source_url",
                        "path": location,
                        "message": f"Source URL must be HTTP(S): {raw_url}.",
                    }
                )

        access_method = source.get("access_method")
        if access_method and str(access_method) not in ALLOWED_ACCESS_METHODS:
            errors.append(
                {
                    "code": "invalid_access_method",
                    "path": location,
                    "message": f"Unsupported access_method: {access_method}.",
                }
            )

        verified = source.get("last_verified_at")
        if verified:
            try:
                verified_date = _parse_iso_date(verified)
            except (ValueError, TypeError):
                errors.append(
                    {
                        "code": "invalid_source_date",
                        "path": location,
                        "message": f"Invalid last_verified_at: {verified}.",
                    }
                )
            else:
                if verified_date > today:
                    errors.append(
                        {
                            "code": "future_source_date",
                            "path": location,
                            "message": f"last_verified_at is in the future: {verified}.",
                        }
                    )
    return errors


def validate_claim_registry(
    claims_registry: Any,
    known_source_ids: set[str],
    known_page_ids: set[str],
) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []
    seen_claim_ids: set[str] = set()
    if not isinstance(claims_registry, dict):
        return [
            {
                "code": "invalid_claims_registry_root",
                "path": "claims.json",
                "message": "Claim registry root must be an object.",
            }
        ]
    claims = claims_registry.get("claims", [])
    if not isinstance(claims, list):
        return [
            {
                "code": "invalid_claims_registry",
                "path": "claims",
                "message": "claims must be an array.",
            }
        ]
    for index, claim in enumerate(claims):
        if not isinstance(claim, dict):
            errors.append(
                {
                    "code": "invalid_claim_entry",
                    "path": f"claims[{index}]",
                    "message": "Each claim must be an object.",
                }
            )
            continue
        claim_id = claim.get("claim_id")
        location = str(claim_id or f"claims[{index}]")
        if not claim_id:
            errors.append(
                {
                    "code": "claim_missing_id",
                    "path": location,
                    "message": "Claim has no claim_id.",
                }
            )
            continue
        if not isinstance(claim_id, str) or not claim_id.strip():
            errors.append(
                {
                    "code": "invalid_claim_id",
                    "path": location,
                    "message": "claim_id must be a non-empty string.",
                }
            )
            continue
        if claim_id in seen_claim_ids:
            errors.append(
                {
                    "code": "duplicate_claim_id",
                    "path": location,
                    "message": f"Duplicate claim_id: {claim_id}.",
                }
            )
        seen_claim_ids.add(claim_id)

        summary = claim.get("summary")
        if not isinstance(summary, str) or not summary.strip():
            errors.append(
                {
                    "code": "claim_missing_summary",
                    "path": location,
                    "message": "Claim summary must be a non-empty string.",
                }
            )

        claim_risk = claim.get("risk_class")
        if claim_risk not in RISK_ORDER:
            errors.append(
                {
                    "code": "invalid_claim_risk",
                    "path": location,
                    "message": f"Unsupported claim risk_class: {claim_risk}.",
                }
            )

        source_ids = claim.get("source_ids", [])
        if not isinstance(source_ids, list) or not all(
            isinstance(item, str) and item for item in source_ids
        ):
            errors.append(
                {
                    "code": "invalid_claim_source_ids",
                    "path": location,
                    "message": "Claim source_ids must be an array of strings.",
                }
            )
            source_ids = []
        elif len(source_ids) != len(set(source_ids)):
            errors.append(
                {
                    "code": "duplicate_claim_source_ids",
                    "path": location,
                    "message": "Claim source_ids must be unique.",
                }
            )

        page_ids = claim.get("page_ids", [])
        if not isinstance(page_ids, list) or not all(
            isinstance(item, str) and item for item in page_ids
        ):
            errors.append(
                {
                    "code": "invalid_claim_page_ids",
                    "path": location,
                    "message": "Claim page_ids must be an array of strings.",
                }
            )
            page_ids = []
        elif len(page_ids) != len(set(page_ids)):
            errors.append(
                {
                    "code": "duplicate_claim_page_ids",
                    "path": location,
                    "message": "Claim page_ids must be unique.",
                }
            )

        for source_id in source_ids:
            if source_id not in known_source_ids:
                errors.append(
                    {
                        "code": "claim_unknown_source",
                        "path": location,
                        "message": f"Claim references unknown source_id: {source_id}.",
                    }
                )
        for page_id in page_ids:
            if page_id not in known_page_ids:
                errors.append(
                    {
                        "code": "claim_unknown_page",
                        "path": location,
                        "message": f"Claim references unknown page_id: {page_id}.",
                    }
                )
    return errors


def validate_drug_registry(
    drugs_registry: Any,
    known_source_ids: set[str],
    known_page_paths: set[str],
    today: date | None = None,
) -> list[dict[str, str]]:
    """Validate indication-specific drug access snapshots.

    Approval, reimbursement, access and development are intentionally separate;
    an insurance application or an active trial must never imply routine access.
    """
    today = today or date.today()
    errors: list[dict[str, str]] = []
    seen_ids: set[str] = set()
    if not isinstance(drugs_registry, dict):
        return [{
            "code": "invalid_drugs_registry_root",
            "path": "drugs.json",
            "message": "Drug registry root must be an object.",
        }]
    drugs = drugs_registry.get("drugs", [])
    if not isinstance(drugs, list):
        return [{
            "code": "invalid_drugs_registry",
            "path": "drugs",
            "message": "drugs must be an array.",
        }]

    status_fields = {
        "china_regulatory": DRUG_REGULATORY_STATUSES,
        "china_reimbursement": DRUG_REIMBURSEMENT_STATUSES,
        "china_access": DRUG_ACCESS_STATUSES,
        "global_development": DRUG_DEVELOPMENT_STATUSES,
        "china_development": DRUG_DEVELOPMENT_STATUSES,
    }
    for index, drug in enumerate(drugs):
        if not isinstance(drug, dict):
            errors.append({
                "code": "invalid_drug_entry",
                "path": f"drugs[{index}]",
                "message": "Each drug must be an object.",
            })
            continue
        drug_id = drug.get("drug_id")
        location = str(drug_id or f"drugs[{index}]")
        for field in ("drug_id", "generic_name_en", "generic_name_zh", "drug_class"):
            if not isinstance(drug.get(field), str) or not str(drug.get(field)).strip():
                errors.append({
                    "code": f"drug_missing_{field}",
                    "path": location,
                    "message": f"Drug has no valid {field}.",
                })
        if isinstance(drug_id, str) and drug_id:
            if drug_id in seen_ids:
                errors.append({
                    "code": "duplicate_drug_id",
                    "path": location,
                    "message": f"Duplicate drug_id: {drug_id}.",
                })
            seen_ids.add(drug_id)

        page_path = drug.get("page_path")
        if not isinstance(page_path, str) or page_path not in known_page_paths:
            errors.append({
                "code": "drug_unknown_page",
                "path": location,
                "message": f"Drug page_path does not exist: {page_path}.",
            })

        cadence = drug.get("review_cycle_days")
        if not isinstance(cadence, int) or isinstance(cadence, bool) or cadence <= 0:
            errors.append({
                "code": "invalid_drug_review_cycle",
                "path": location,
                "message": "review_cycle_days must be a positive integer.",
            })
        verified = drug.get("last_verified_at")
        try:
            verified_date = _parse_iso_date(verified)
        except (ValueError, TypeError):
            errors.append({
                "code": "invalid_drug_date",
                "path": location,
                "message": f"Invalid last_verified_at: {verified}.",
            })
        else:
            if verified_date > today:
                errors.append({
                    "code": "future_drug_date",
                    "path": location,
                    "message": f"last_verified_at is in the future: {verified}.",
                })

        for field, allowed in status_fields.items():
            snapshot = drug.get(field)
            if not isinstance(snapshot, dict):
                errors.append({
                    "code": f"drug_missing_{field}",
                    "path": location,
                    "message": f"{field} must be an object.",
                })
                continue
            status = snapshot.get("status")
            if status not in allowed:
                errors.append({
                    "code": f"invalid_{field}_status",
                    "path": location,
                    "message": f"Unsupported {field} status: {status}.",
                })
            if field == "china_reimbursement" and status == "application_pending":
                if not isinstance(snapshot.get("application_year"), int):
                    errors.append({
                        "code": "drug_pending_without_application_year",
                        "path": location,
                        "message": "Pending reimbursement must record application_year.",
                    })

        evidence = drug.get("evidence", [])
        if not isinstance(evidence, list) or not evidence:
            errors.append({
                "code": "drug_missing_evidence",
                "path": location,
                "message": "Drug must have at least one evidence record.",
            })
            continue
        for evidence_index, item in enumerate(evidence):
            evidence_path = f"{location}.evidence[{evidence_index}]"
            if not isinstance(item, dict):
                errors.append({
                    "code": "invalid_drug_evidence",
                    "path": evidence_path,
                    "message": "Evidence must be an object.",
                })
                continue
            source_id = item.get("source_id")
            if source_id not in known_source_ids:
                errors.append({
                    "code": "drug_unknown_source",
                    "path": evidence_path,
                    "message": f"Drug evidence references unknown source_id: {source_id}.",
                })
            raw_url = item.get("url")
            parsed = urlparse(str(raw_url or ""))
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                errors.append({
                    "code": "invalid_drug_evidence_url",
                    "path": evidence_path,
                    "message": f"Evidence URL must be HTTP(S): {raw_url}.",
                })
    return errors


def validate_claim_alignment(
    claims_registry: Any, manifest: dict[str, Any]
) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []
    registry_pairs: set[tuple[str, str]] = set()
    page_pairs: set[tuple[str, str]] = set()

    if not isinstance(claims_registry, dict):
        return errors
    claims = claims_registry.get("claims", [])
    if not isinstance(claims, list):
        return errors
    for claim in claims:
        if not isinstance(claim, dict):
            continue
        claim_id = str(claim.get("claim_id", ""))
        for page_id in _as_list(claim.get("page_ids")):
            registry_pairs.add((claim_id, page_id))

    for page_id, page in manifest.get("pages", {}).items():
        for claim_id in _as_list(page.get("claim_ids")):
            page_pairs.add((claim_id, str(page_id)))

    for claim_id, page_id in sorted(registry_pairs - page_pairs):
        errors.append(
            {
                "code": "claim_missing_from_page",
                "path": page_id,
                "message": f"{claim_id} maps to this page in claims.json but is absent from page metadata.",
            }
        )
    for claim_id, page_id in sorted(page_pairs - registry_pairs):
        errors.append(
            {
                "code": "page_missing_from_claim",
                "path": page_id,
                "message": f"Page metadata lists {claim_id}, but claims.json does not map it back.",
            }
        )
    return errors


def freshness_for_page(metadata: dict[str, Any], today: date | None = None) -> str:
    today = today or date.today()
    due_raw = metadata.get("next_review_due")
    if due_raw:
        try:
            due = _parse_iso_date(due_raw)
        except (ValueError, TypeError):
            return "invalid"
        if due < today:
            return "overdue"
        if due == today:
            return "due"
        return "fresh"

    last_raw = metadata.get("last_updated")
    cycle_raw = metadata.get("review_cycle_days")
    if last_raw and cycle_raw:
        try:
            due = _parse_iso_date(last_raw) + timedelta(days=int(cycle_raw))
        except (ValueError, TypeError):
            return "invalid"
        if due < today:
            return "overdue"
        if due == today:
            return "due"
        return "fresh"
    return "unscheduled"


def build_freshness_data(root: Path, today: date | None = None) -> dict[str, Any]:
    today = today or date.today()
    pages = []
    counts: dict[str, int] = {}
    for path in sorted(root.rglob("*.md")):
        metadata, _ = parse_front_matter(path.read_text(encoding="utf-8"))
        relative = path.relative_to(root)
        if relative.parts[0] in {"80_模板", "90_维护管理"}:
            continue
        if metadata.get("generated") or metadata.get("status") == "scaffold":
            continue
        status = freshness_for_page(metadata, today)
        counts[status] = counts.get(status, 0) + 1
        pages.append(
            {
                "page_id": metadata.get("page_id"),
                "path": relative.as_posix(),
                "title": metadata.get("title", path.stem),
                "freshness": status,
                "next_review_due": metadata.get("next_review_due"),
            }
        )
    return {"as_of": today.isoformat(), "counts": counts, "pages": pages}


def build_source_freshness_data(
    sources_registry: Any, today: date | None = None
) -> dict[str, Any]:
    today = today or date.today()
    sources = []
    counts: dict[str, int] = {}
    source_entries = (
        sources_registry.get("sources", [])
        if isinstance(sources_registry, dict)
        else []
    )
    for source in source_entries:
        if not isinstance(source, dict):
            continue
        verified_raw = source.get("last_verified_at")
        cadence_raw = source.get("cadence_days")
        due: date | None = None
        if not verified_raw:
            status = "never_verified"
        else:
            try:
                verified_date = _parse_iso_date(verified_raw)
                due = verified_date + timedelta(
                    days=int(cadence_raw)
                )
            except (ValueError, TypeError):
                status = "invalid"
            else:
                if verified_date > today:
                    status = "invalid"
                elif due < today:
                    status = "overdue"
                elif due == today:
                    status = "due"
                else:
                    status = "fresh"
        counts[status] = counts.get(status, 0) + 1
        sources.append(
            {
                "source_id": source.get("source_id"),
                "name": source.get("name"),
                "clinical_risk": source.get("clinical_risk", "standard"),
                "last_verified_at": verified_raw,
                "next_verification_due": due.isoformat() if due else None,
                "freshness": status,
            }
        )
    return {"as_of": today.isoformat(), "counts": counts, "sources": sources}


def build_drug_freshness_data(
    drugs_registry: Any, today: date | None = None
) -> dict[str, Any]:
    today = today or date.today()
    rows: list[dict[str, Any]] = []
    counts: dict[str, int] = {}
    drugs = (
        drugs_registry.get("drugs", [])
        if isinstance(drugs_registry, dict)
        else []
    )
    for drug in drugs:
        if not isinstance(drug, dict):
            continue
        due: date | None = None
        try:
            verified = _parse_iso_date(drug.get("last_verified_at"))
            due = verified + timedelta(days=int(drug.get("review_cycle_days")))
        except (ValueError, TypeError):
            status = "invalid"
        else:
            if verified > today:
                status = "invalid"
            elif due < today:
                status = "overdue"
            elif due == today:
                status = "due"
            else:
                status = "fresh"
        counts[status] = counts.get(status, 0) + 1
        rows.append({
            "drug_id": drug.get("drug_id"),
            "generic_name_zh": drug.get("generic_name_zh"),
            "generic_name_en": drug.get("generic_name_en"),
            "last_verified_at": drug.get("last_verified_at"),
            "next_verification_due": due.isoformat() if due else None,
            "freshness": status,
            "china_regulatory": copy.deepcopy(drug.get("china_regulatory", {})),
            "china_reimbursement": copy.deepcopy(drug.get("china_reimbursement", {})),
            "china_access": copy.deepcopy(drug.get("china_access", {})),
            "china_development": copy.deepcopy(drug.get("china_development", {})),
        })
    return {"as_of": today.isoformat(), "counts": counts, "drugs": rows}


def _source_priority_key(source: dict[str, Any]) -> tuple[int, int, str]:
    risk = str(source.get("clinical_risk", "standard"))
    freshness = str(source.get("freshness", "fresh"))
    return (
        -RISK_ORDER.get(risk, 0),
        SOURCE_ACTION_STATUS_ORDER.get(freshness, 99),
        str(source.get("source_id", "")),
    )


def select_next_source(
    sources_registry: Any, today: date | None = None
) -> dict[str, Any] | None:
    freshness = build_source_freshness_data(sources_registry, today)
    registry_sources = (
        sources_registry.get("sources", [])
        if isinstance(sources_registry, dict)
        else []
    )
    by_id = {
        source.get("source_id"): source
        for source in registry_sources
        if isinstance(source, dict) and isinstance(source.get("source_id"), str)
    }
    actionable = [
        source
        for source in freshness["sources"]
        if source.get("freshness") in SOURCE_ACTION_STATUS_ORDER
    ]
    if not actionable:
        return None
    selected = min(actionable, key=_source_priority_key)
    merged = copy.deepcopy(by_id.get(selected.get("source_id"), {}))
    merged.update(selected)
    return merged


def build_dashboard_data(
    page_freshness: dict[str, Any],
    source_freshness: dict[str, Any],
    validation: dict[str, Any],
    events: list[dict[str, Any]],
    drug_freshness: dict[str, Any] | None = None,
) -> dict[str, Any]:
    drug_freshness = drug_freshness or {"counts": {}, "drugs": []}
    actionable_sources = [
        copy.deepcopy(source)
        for source in source_freshness.get("sources", [])
        if isinstance(source, dict)
        and source.get("freshness") in SOURCE_ACTION_STATUS_ORDER
    ]
    actionable_sources.sort(key=_source_priority_key)
    active_events = [
        copy.deepcopy(event)
        for event in events
        if isinstance(event, dict)
        and event.get("status") not in {"rejected", "published", "superseded"}
    ]

    def event_priority(item: dict[str, Any]) -> tuple[int, str, str]:
        try:
            score = int(item.get("risk_score", 0))
        except (TypeError, ValueError):
            score = 0
        return (
            -score,
            str(item.get("created_at", "")),
            str(item.get("event_id", "")),
        )

    active_events.sort(
        key=event_priority
    )

    validation_stats = validation.get("stats", {})
    error_count = int(validation_stats.get("errors", 0))
    warning_count = int(validation_stats.get("warnings", 0))
    page_counts = page_freshness.get("counts", {})
    source_counts = source_freshness.get("counts", {})
    drug_counts = drug_freshness.get("counts", {})
    actionable_drugs = [
        copy.deepcopy(drug)
        for drug in drug_freshness.get("drugs", [])
        if isinstance(drug, dict)
        and drug.get("freshness") in {"invalid", "overdue", "due"}
    ]
    actionable_drugs.sort(
        key=lambda item: (
            SOURCE_ACTION_STATUS_ORDER.get(str(item.get("freshness")), 99),
            str(item.get("drug_id", "")),
        )
    )
    critical_action = any(
        source.get("clinical_risk") == "critical"
        for source in actionable_sources
    )
    critical_action_count = sum(
        1
        for source in actionable_sources
        if source.get("clinical_risk") == "critical"
        or source.get("freshness") == "invalid"
    )
    invalid_state = (
        int(source_counts.get("invalid", 0)) > 0
        or int(page_counts.get("invalid", 0)) > 0
        or int(drug_counts.get("invalid", 0)) > 0
    )
    if error_count or invalid_state or critical_action:
        health = "red"
    elif (
        warning_count
        or actionable_sources
        or active_events
        or int(page_counts.get("overdue", 0)) > 0
        or int(page_counts.get("due", 0)) > 0
        or int(page_counts.get("unscheduled", 0)) > 0
        or actionable_drugs
    ):
        health = "yellow"
    else:
        health = "green"

    return {
        "as_of": source_freshness.get("as_of")
        or page_freshness.get("as_of")
        or date.today().isoformat(),
        "health": health,
        "validation": {
            "errors": error_count,
            "warnings": warning_count,
        },
        "page_counts": copy.deepcopy(page_counts),
        "source_counts": copy.deepcopy(source_counts),
        "drug_counts": copy.deepcopy(drug_counts),
        "priority_drugs": actionable_drugs[:5],
        "critical_action_count": critical_action_count,
        "priority_sources": actionable_sources[:5],
        "candidate_events": active_events,
    }


def record_source_review(
    sources_registry: Any,
    source_id: str,
    result: str,
    reviewed_on: date | None = None,
    note: str = "",
) -> dict[str, Any]:
    if result not in REVIEW_RESULTS:
        raise ValueError(
            "Review result must be unchanged, changed, unreachable, or deferred."
        )
    reviewed_on = reviewed_on or date.today()
    if reviewed_on > date.today():
        raise ValueError("Review date cannot be in the future.")
    if not isinstance(sources_registry, dict) or not isinstance(
        sources_registry.get("sources"), list
    ):
        raise ValueError("Source registry must contain a sources array.")

    updated = copy.deepcopy(sources_registry)
    matched = False
    for source in updated["sources"]:
        if not isinstance(source, dict) or source.get("source_id") != source_id:
            continue
        matched = True
        source["last_check_at"] = reviewed_on.isoformat()
        source["last_check_result"] = result
        source["last_check_note"] = note.strip()
        if result in {"unchanged", "changed"}:
            source["last_verified_at"] = reviewed_on.isoformat()
        break
    if not matched:
        raise ValueError(f"Unknown source_id: {source_id}")
    updated["last_updated"] = reviewed_on.isoformat()
    return updated


def analyze_impact(
    source_id: str, claims_registry: Any, manifest: dict[str, Any]
) -> dict[str, Any]:
    matching_claims = []
    page_ids: set[str] = set()
    highest_risk = "standard"

    claim_entries = (
        claims_registry.get("claims", [])
        if isinstance(claims_registry, dict)
        else []
    )
    for claim in claim_entries:
        if not isinstance(claim, dict):
            continue
        if source_id not in _as_list(claim.get("source_ids")):
            continue
        matching_claims.append(str(claim["claim_id"]))
        page_ids.update(_as_list(claim.get("page_ids")))
        risk = str(claim.get("risk_class", "standard"))
        if RISK_ORDER.get(risk, 0) > RISK_ORDER.get(highest_risk, 0):
            highest_risk = risk

    pages = []
    for page_id in sorted(page_ids):
        page = manifest.get("pages", {}).get(page_id)
        if page:
            pages.append(
                {
                    "page_id": page_id,
                    "path": page.get("path"),
                    "title": page.get("title"),
                    "status": page.get("status"),
                }
            )
        else:
            pages.append(
                {
                    "page_id": page_id,
                    "path": None,
                    "title": None,
                    "status": "missing_from_manifest",
                }
            )

    return {
        "source_id": source_id,
        "claim_ids": sorted(matching_claims),
        "pages": pages,
        "highest_risk": highest_risk,
    }


def build_dependency_graph(
    claims_registry: Any, manifest: dict[str, Any]
) -> dict[str, Any]:
    sources: dict[str, dict[str, list[str]]] = {}
    claim_entries = (
        claims_registry.get("claims", [])
        if isinstance(claims_registry, dict)
        else []
    )
    for claim in claim_entries:
        if not isinstance(claim, dict) or not claim.get("claim_id"):
            continue
        claim_id = str(claim["claim_id"])
        page_ids = _as_list(claim.get("page_ids"))
        for source_id in _as_list(claim.get("source_ids")):
            bucket = sources.setdefault(source_id, {"claim_ids": [], "page_ids": []})
            bucket["claim_ids"].append(claim_id)
            bucket["page_ids"].extend(page_ids)

    for source_id, bucket in sources.items():
        bucket["claim_ids"] = sorted(set(bucket["claim_ids"]))
        bucket["page_ids"] = sorted(set(bucket["page_ids"]))

    return {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "sources": sources,
        "known_pages": sorted(manifest.get("pages", {}).keys()),
    }


def create_change_event(
    source_id: str,
    summary: str,
    risk: int,
    impact: dict[str, Any],
    output_dir: Path,
    now: datetime | None = None,
) -> Path:
    now = now or datetime.now(timezone.utc)
    safe_source = re.sub(r"[^A-Za-z0-9_.-]+", "_", source_id)
    stamp = now.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output_dir.mkdir(parents=True, exist_ok=True)
    for _ in range(10):
        event_id = f"evt_{stamp}_{safe_source}_{uuid.uuid4().hex}"
        event = {
            "schema_version": "1.0",
            "event_id": event_id,
            "created_at": now.astimezone(timezone.utc).isoformat(),
            "source_id": source_id,
            "summary": summary,
            "risk_score": int(risk),
            "status": "detected",
            "candidate_only": True,
            "auto_publish": False,
            "impact": impact,
            "human_notes": "",
        }
        path = output_dir / f"{event_id}.json"
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=output_dir,
                prefix=f".{path.name}.",
                suffix=".tmp",
                delete=False,
            ) as handle:
                temporary_path = Path(handle.name)
                handle.write(json.dumps(event, ensure_ascii=False, indent=2) + "\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.link(temporary_path, path)
            return path
        except FileExistsError:
            continue
        finally:
            if temporary_path is not None and temporary_path.exists():
                temporary_path.unlink()
    raise FileExistsError("Could not allocate a unique change event ID.")


def _render_change_event_card(
    event: dict[str, Any], source: dict[str, Any]
) -> str:
    event_id = str(event["event_id"])
    created_date = str(event["created_at"])[:10]
    page_id = f"page_{hashlib.sha256(event_id.encode('utf-8')).hexdigest()[:12]}"
    source_name = str(source.get("name") or event["source_id"])
    source_url = str(source.get("url") or "")
    impact = event.get("impact", {})
    claim_ids = impact.get("claim_ids", [])
    pages = impact.get("pages", [])
    risk_labels = {
        1: "低",
        2: "一般",
        3: "重要",
        4: "高",
        5: "极高",
    }
    lines = [
        "---",
        'schema_version: "1.0"',
        f"page_id: {page_id}",
        'content_version: "candidate"',
        f"title: 证据变化卡 {event_id}",
        "audience:",
        "  - editor",
        "  - clinician",
        "status: in_review",
        f"last_updated: {created_date}",
        "generated: true",
        "candidate_only: true",
        f"event_id: {event_id}",
        f"source_id: {event['source_id']}",
        "---",
        "",
        f"# 证据变化卡：{source_name}",
        "",
        "> [!danger] 候选事件，不得自动发布",
        "> 这张卡只表示发现了需要复核的来源变化，不代表医学结论已经改变。",
        "",
        "## 快速判断",
        "",
        f"- 事件ID：`{event_id}`",
        f"- 来源：{source_name}",
        f"- 风险：{risk_labels.get(int(event['risk_score']), '未知')}（{event['risk_score']}/5）",
        f"- 状态：`{event['status']}`",
        f"- 创建时间：{event['created_at']}",
    ]
    if source_url:
        lines.append(f"- 原始来源：[打开原文]({source_url})")
    lines.extend(
        [
            "",
            "## 发现了什么",
            "",
            str(event["summary"]),
            "",
            "> [!warning] 尚待回答",
            "> 这项变化是否改变适用人群、治疗选择、安全边界或患者下一步行动？",
            "",
            "## 可能受影响的医学主张",
            "",
        ]
    )
    if claim_ids:
        lines.extend(f"- `{claim_id}`" for claim_id in claim_ids)
    else:
        lines.append("- 尚未映射到现有医学主张")
    lines.extend(["", "## 可能受影响的页面", ""])
    if pages:
        for page in pages:
            page_path = page.get("path")
            title = page.get("title") or page_path or page.get("page_id")
            if page_path:
                note_path = str(page_path)
                if note_path.endswith(".md"):
                    note_path = note_path[:-3]
                lines.append(f"- [[{note_path}|{title}]]")
            else:
                lines.append(f"- `{page.get('page_id')}`（清单中未找到页面）")
    else:
        lines.append("- 当前没有已映射页面")
    lines.extend(
        [
            "",
            "## 国际与中国情境",
            "",
            "- [ ] 已核实国际指南或监管原文",
            "- [ ] 已核实中国指南、批准状态或说明书",
            "- [ ] 已区分指南建议、药品批准与医保可及性",
            "",
            "## 个人处理决定",
            "",
            "- [ ] 无实质变化，关闭事件",
            "- [ ] 需要继续查证",
            "- [ ] 生成候选Markdown修改",
            "- [ ] 暂不处理并记录原因",
            "",
            "### 备注",
            "",
            "> 在此记录判断依据。修改正式医学正文前，应重新核对原始来源。",
        ]
    )
    return "\n".join(lines) + "\n"


def create_change_event_bundle(
    source: dict[str, Any],
    summary: str,
    risk: int,
    impact: dict[str, Any],
    output_dir: Path,
    now: datetime | None = None,
) -> dict[str, Path]:
    source_id = source.get("source_id")
    if not isinstance(source_id, str) or not source_id:
        raise ValueError("Source must have a non-empty source_id.")
    if not summary.strip():
        raise ValueError("Change summary cannot be empty.")
    if risk not in range(1, 6):
        raise ValueError("Risk score must be between 1 and 5.")

    json_path = create_change_event(
        source_id=source_id,
        summary=summary.strip(),
        risk=risk,
        impact=impact,
        output_dir=output_dir,
        now=now,
    )
    markdown_path = json_path.with_suffix(".md")
    try:
        event = json.loads(json_path.read_text(encoding="utf-8"))
        atomic_write_text(
            markdown_path, _render_change_event_card(event, source)
        )
    except Exception:
        if markdown_path.exists():
            markdown_path.unlink()
        if json_path.exists():
            json_path.unlink()
        raise
    return {"json": json_path, "markdown": markdown_path}


def write_json(path: Path, data: Any) -> None:
    atomic_write_text(
        path, json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    )


def write_quality_report(path: Path, validation: dict[str, Any]) -> None:
    report_date = str(validation["generated_at"])[:10]
    lines = [
        "---",
        'schema_version: "1.0"',
        "page_id: page_a1b2c3d4e5f6",
        'content_version: "generated"',
        "title: 知识库质量报告",
        "status: active",
        f"last_updated: {report_date}",
        "generated: true",
        "---",
        "",
        "# 知识库质量报告",
        "",
        f"- 生成时间：{validation['generated_at']}",
        f"- Markdown文件：{validation['stats']['markdown_files']}",
        f"- 错误：{validation['stats']['errors']}",
        f"- 警告：{validation['stats']['warnings']}",
        "",
        "## 错误",
        "",
    ]
    if validation["errors"]:
        lines.extend(
            f"- `{item['code']}` · `{item['path']}` · {item['message']}"
            for item in validation["errors"]
        )
    else:
        lines.append("- 无")
    lines.extend(["", "## 警告", ""])
    if validation["warnings"]:
        lines.extend(
            f"- `{item['code']}` · `{item['path']}` · {item['message']}"
            for item in validation["warnings"]
        )
    else:
        lines.append("- 无")
    atomic_write_text(path, "\n".join(lines) + "\n")


def write_freshness_report(path: Path, freshness: dict[str, Any]) -> None:
    lines = [
        "---",
        'schema_version: "1.0"',
        "page_id: page_f1e2d3c4b5a6",
        'content_version: "generated"',
        "title: 内容新鲜度报告",
        "status: active",
        f"last_updated: {freshness['as_of']}",
        "generated: true",
        "---",
        "",
        "# 内容新鲜度报告",
        "",
        f"- 截止日期：{freshness['as_of']}",
        "",
        "## 汇总",
        "",
        "| 状态 | 页面数 |",
        "|---|---:|",
    ]
    for status in ("overdue", "due", "fresh", "unscheduled", "invalid"):
        lines.append(f"| {status} | {freshness['counts'].get(status, 0)} |")
    lines.extend(["", "## 页面", "", "| 状态 | 页面 | 下次复核 |", "|---|---|---|"])
    for page in sorted(
        freshness["pages"], key=lambda item: (item["freshness"], item["path"])
    ):
        lines.append(
            f"| {page['freshness']} | `{page['path']}` | "
            f"{page.get('next_review_due') or '-'} |"
        )
    atomic_write_text(path, "\n".join(lines) + "\n")


def write_source_freshness_report(path: Path, freshness: dict[str, Any]) -> None:
    lines = [
        "---",
        'schema_version: "1.0"',
        "page_id: page_b1c2d3e4f5a6",
        'content_version: "generated"',
        "title: 来源新鲜度报告",
        "status: active",
        f"last_updated: {freshness['as_of']}",
        "generated: true",
        "---",
        "",
        "# 来源新鲜度报告",
        "",
        f"- 截止日期：{freshness['as_of']}",
        "",
        "## 汇总",
        "",
        "| 状态 | 来源数 |",
        "|---|---:|",
    ]
    for status in ("overdue", "due", "fresh", "never_verified", "invalid"):
        lines.append(f"| {status} | {freshness['counts'].get(status, 0)} |")
    lines.extend(
        [
            "",
            "## 来源",
            "",
            "| 状态 | 风险 | 来源 | 上次核实 | 下次核实 |",
            "|---|---|---|---|---|",
        ]
    )
    for source in sorted(
        freshness["sources"],
        key=lambda item: (item["freshness"], str(item["source_id"])),
    ):
        lines.append(
            f"| {source['freshness']} | {source['clinical_risk']} | "
            f"`{source['source_id']}` | {source.get('last_verified_at') or '-'} | "
            f"{source.get('next_verification_due') or '-'} |"
        )
    atomic_write_text(path, "\n".join(lines) + "\n")


def write_drug_status_report(path: Path, data: dict[str, Any]) -> None:
    regulatory_labels = {
        "approved_cll": "已获批CLL/SLL",
        "approved_other_indication": "仅其他适应证获批",
        "not_approved": "未获批",
        "investigational": "研究阶段",
        "needs_verification": "待核实",
    }
    reimbursement_labels = {
        "included_cll": "医保覆盖CLL/SLL",
        "included_other_indication": "仅其他适应证纳入",
        "application_pending": "目录申报中",
        "not_included": "未纳入",
        "needs_verification": "待核实",
        "not_applicable": "不适用",
    }
    access_labels = {
        "routine": "常规可及",
        "restricted": "有限制",
        "trial_only": "仅临床试验",
        "not_routine": "非常规可及",
        "needs_verification": "待核实",
    }
    lines = [
        "---",
        'schema_version: "1.0"',
        "page_id: page_d4a17a45db80",
        'content_version: "generated"',
        "title: CLL药物状态机器报告",
        "audience:",
        "  - patient",
        "  - clinician",
        "  - editor",
        "status: active",
        f"last_updated: {data['as_of']}",
        "generated: true",
        "---",
        "",
        "# CLL药物状态机器报告",
        "",
        "> [!warning] 先看适应证和日期",
        "> 获批、医保、医院可获得和临床试验是四件不同的事。医保申报中不等于已经纳入目录。",
        "",
        f"- 数据截止：{data['as_of']}",
        "- 正式患者/医生页面：[[../../../70_术语与药物/CLL药物可及性与研发状态|CLL药物可及性与研发状态]]",
        "",
        "| 药物 | 中国CLL获批 | 国家医保CLL支付 | 中国可及性 | 下次核实 |",
        "|---|---|---|---|---|",
    ]
    for drug in sorted(data.get("drugs", []), key=lambda item: str(item.get("drug_id"))):
        regulatory = drug.get("china_regulatory", {})
        reimbursement = drug.get("china_reimbursement", {})
        access = drug.get("china_access", {})
        lines.append(
            f"| {drug.get('generic_name_zh')}（{drug.get('generic_name_en')}） | "
            f"{regulatory_labels.get(regulatory.get('status'), regulatory.get('status', '-'))} | "
            f"{reimbursement_labels.get(reimbursement.get('status'), reimbursement.get('status', '-'))} | "
            f"{access_labels.get(access.get('status'), access.get('status', '-'))} | "
            f"{drug.get('next_verification_due') or '-'} |"
        )
    lines.extend([
        "",
        "> [!info] 更新边界",
        "> 这个文件由注册表生成。来源发现变化时只创建候选事件，不自动改写正式医学结论。",
    ])
    atomic_write_text(path, "\n".join(lines) + "\n")


def write_maintenance_dashboard(
    path: Path, dashboard: dict[str, Any]
) -> None:
    health_labels = {
        "red": "🔴 需要优先处理",
        "yellow": "🟡 有待办事项",
        "green": "🟢 状态正常",
    }
    callout_types = {
        "red": "danger",
        "yellow": "warning",
        "green": "success",
    }
    source_counts = dashboard.get("source_counts", {})
    drug_counts = dashboard.get("drug_counts", {})
    page_counts = dashboard.get("page_counts", {})
    validation = dashboard.get("validation", {})
    events = dashboard.get("candidate_events", [])
    priority_sources = dashboard.get("priority_sources", [])
    priority_drugs = dashboard.get("priority_drugs", [])
    high_risk_count = int(dashboard.get("critical_action_count", 0))
    lines = [
        "---",
        'schema_version: "1.0"',
        "page_id: page_c0a4d90bf381",
        'content_version: "generated"',
        "title: CLL知识库维护控制台",
        "audience:",
        "  - editor",
        "  - clinician",
        "status: active",
        f"last_updated: {dashboard['as_of']}",
        "generated: true",
        "---",
        "",
        "# CLL知识库维护控制台",
        "",
        f"> [!{callout_types.get(dashboard['health'], 'info')}] "
        f"知识库状态：{health_labels.get(dashboard['health'], dashboard['health'])}",
        f"> 数据截止：{dashboard['as_of']}。这里显示的是维护优先级，不是患者病情风险。",
        "",
        "## 今天建议处理",
        "",
    ]
    if priority_sources:
        for index, source in enumerate(priority_sources, start=1):
            lines.append(
                f"{index}. **{source.get('name') or source.get('source_id')}** "
                f"— `{source.get('freshness')}` / `{source.get('clinical_risk')}`"
            )
    else:
        lines.append("当前没有到期或未核实的来源。")
    if priority_drugs:
        lines.extend(["", "### 到期药物状态", ""])
        for drug in priority_drugs:
            lines.append(
                f"- **{drug.get('generic_name_zh') or drug.get('drug_id')}** "
                f"— `{drug.get('freshness')}`，下次核实 "
                f"{drug.get('next_verification_due') or '-'}"
            )
    lines.extend(
        [
            "",
            "## 待处理总览",
            "",
            f"- 🔴 高风险或无效来源待办：{high_risk_count}",
            f"- 🟠 来源从未核实：{source_counts.get('never_verified', 0)}",
            f"- 🟡 来源到期或过期：{source_counts.get('due', 0) + source_counts.get('overdue', 0)}",
            f"- 📄 页面到期或过期：{page_counts.get('due', 0) + page_counts.get('overdue', 0)}",
            f"- 💊 药物状态到期或过期：{drug_counts.get('due', 0) + drug_counts.get('overdue', 0)}",
            f"- 📥 候选变化事件：{len(events)}",
            f"- ❌ 校验错误：{validation.get('errors', 0)}",
            f"- ⚠️ 校验警告：{validation.get('warnings', 0)}",
            "",
            "## 快捷操作",
            "",
            "请在项目根目录运行：",
            "",
            "```bash",
            'python3 "CLL-Knowledge-Base/90_维护管理/automation/scripts/kb_maintain.py" guide',
            "```",
            "",
            "也可以直接运行：",
            "",
            '- 处理下一个来源：`python3 "CLL-Knowledge-Base/90_维护管理/automation/scripts/kb_maintain.py" review-next`',
            '- 重新检查知识库：`python3 "CLL-Knowledge-Base/90_维护管理/automation/scripts/kb_maintain.py" run`',
            "- [[automation/reports/source-freshness|查看来源新鲜度]]",
            "- [[automation/reports/freshness|查看页面新鲜度]]",
            "- [[automation/reports/drug-status|查看药物状态]]",
            "- [[automation/reports/quality-report|查看质量报告]]",
            "- [[知识库缺口审计-2026-07-30|查看内容缺口]]",
            "",
            "## 候选变化事件",
            "",
        ]
    )
    if events:
        for event in events:
            event_id = str(event.get("event_id", "unknown"))
            lines.append(
                f"- [[automation/queue/detected/{event_id}|{event.get('summary') or event_id}]] "
                f"（风险 {event.get('risk_score', '-')}）"
            )
    else:
        lines.append("- 当前没有等待处理的候选事件。")
    lines.extend(
        [
            "",
            "> [!info] 安全边界",
            "> 控制台和向导不会自动修改或发布医学正文。来源变化必须先进入候选队列。",
        ]
    )
    atomic_write_text(path, "\n".join(lines) + "\n")
