from __future__ import annotations

import ast
import json
import os
import re
import shlex
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any


KB_DIRECTORY_NAME = "CLL-Knowledge-Base"
AUTOMATION_RELATIVE = Path("90_维护管理") / "automation"
RISK_ORDER = {"standard": 1, "important": 2, "high": 3, "critical": 4}
ACTION_STATUS_ORDER = {
    "invalid": 0,
    "overdue": 1,
    "due": 2,
    "never_verified": 3,
}
MAINTENANCE_ACTIONS = {
    "assign-ids",
    "manifest",
    "validate",
    "freshness",
    "dashboard",
    "guide",
    "run",
    "impact",
    "event",
    "review-source",
    "review-next",
}
READ_ONLY_ACTIONS = {"impact"}


class KnowledgeBaseDataError(RuntimeError):
    """Raised when required knowledge-base data are absent or malformed."""


def _is_kb_root(path: Path) -> bool:
    return (
        path.is_dir()
        and (path / "README.md").is_file()
        and (path / AUTOMATION_RELATIVE).is_dir()
    )


def find_kb_root(
    start: Path | str | None = None,
    explicit: Path | str | None = None,
) -> Path:
    """Find the CLL vault without relying on a machine-specific path."""
    checked: list[Path] = []
    candidates: list[Path] = []

    if explicit is not None:
        candidate = Path(explicit).expanduser().resolve()
        if _is_kb_root(candidate):
            return candidate
        raise FileNotFoundError(f"Not a CLL knowledge base: {candidate}")

    environment_path = os.environ.get("CLL_KB_ROOT")
    if environment_path:
        candidate = Path(environment_path).expanduser().resolve()
        if _is_kb_root(candidate):
            return candidate
        checked.append(candidate)

    origins = [
        Path(start).expanduser().resolve() if start is not None else Path.cwd().resolve(),
        Path(__file__).resolve(),
    ]
    for origin in origins:
        base = origin if origin.is_dir() else origin.parent
        for parent in (base, *base.parents):
            candidates.extend((parent, parent / KB_DIRECTORY_NAME))

    seen: set[Path] = set()
    for candidate in candidates:
        candidate = candidate.resolve()
        if candidate in seen:
            continue
        seen.add(candidate)
        checked.append(candidate)
        if _is_kb_root(candidate):
            return candidate

    locations = ", ".join(str(path) for path in checked[:12])
    raise FileNotFoundError(
        "CLL knowledge base not found. Set CLL_KB_ROOT or pass --kb-root. "
        f"Checked: {locations}"
    )


def _load_json(
    path: Path,
    *,
    label: str,
    expected_type: type = dict,
) -> Any:
    try:
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError as exc:
        raise KnowledgeBaseDataError(f"{label} not found: {path}") from exc
    except OSError as exc:
        raise KnowledgeBaseDataError(
            f"Cannot read {label}: {path}: {exc}"
        ) from exc
    except json.JSONDecodeError as exc:
        raise KnowledgeBaseDataError(
            f"Malformed {label}: {path}: line {exc.lineno}, column {exc.colno}"
        ) from exc
    if not isinstance(data, expected_type):
        raise KnowledgeBaseDataError(
            f"Invalid {label}: expected {expected_type.__name__} at {path}"
        )
    return data


def _parse_scalar(raw: str) -> Any:
    value = raw.strip()
    if not value:
        return None
    lowered = value.lower()
    if lowered in {"null", "none", "~"}:
        return None
    if lowered in {"true", "false"}:
        return lowered == "true"
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        if not inner:
            return []
        return [
            str(_parse_scalar(item.strip()))
            for item in inner.split(",")
            if item.strip()
        ]
    try:
        return ast.literal_eval(value)
    except (SyntaxError, ValueError):
        return value.strip("\"'")


def parse_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---", 4)
    if end < 0:
        return {}, text
    block = text[4:end]
    body = text[end + 4 :].lstrip("\n")
    metadata: dict[str, Any] = {}
    current_list: str | None = None
    for raw_line in block.splitlines():
        if raw_line.startswith("  - ") and current_list:
            value = _parse_scalar(raw_line[4:])
            metadata.setdefault(current_list, []).append(value)
            continue
        if raw_line.startswith((" ", "\t")) or ":" not in raw_line:
            current_list = None
            continue
        key, raw_value = raw_line.split(":", 1)
        key = key.strip()
        value = _parse_scalar(raw_value)
        metadata[key] = [] if value is None else value
        current_list = key if value is None else None
    return metadata, body


def _read_frontmatter_only(path: Path) -> dict[str, Any]:
    """Read YAML-like frontmatter without loading the page body."""
    try:
        with path.open("r", encoding="utf-8") as handle:
            first = handle.readline()
            if first.rstrip("\r\n") != "---":
                return {}
            lines = [first]
            for line in handle:
                lines.append(line)
                if line.rstrip("\r\n") == "---":
                    return parse_frontmatter("".join(lines))[0]
    except FileNotFoundError as exc:
        raise KnowledgeBaseDataError(f"Indexed page not found: {path}") from exc
    except OSError as exc:
        raise KnowledgeBaseDataError(
            f"Cannot read indexed page frontmatter: {path}: {exc}"
        ) from exc
    raise KnowledgeBaseDataError(f"Unclosed frontmatter in indexed page: {path}")


def _as_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item) for item in value if item is not None]
    if value in (None, ""):
        return []
    return [str(value)]


def _manifest_pages(root: Path) -> dict[str, dict[str, Any]]:
    manifest = _load_json(
        root / AUTOMATION_RELATIVE / "state" / "content-manifest.json",
        label="content manifest",
    )
    pages = manifest.get("pages")
    if not isinstance(pages, dict):
        raise KnowledgeBaseDataError(
            "Invalid content manifest: 'pages' must be an object"
        )
    invalid_ids = [
        str(page_id)
        for page_id, item in pages.items()
        if not isinstance(item, dict)
    ]
    if invalid_ids:
        raise KnowledgeBaseDataError(
            "Invalid content manifest page records: " + ", ".join(invalid_ids)
        )
    return {
        str(page_id): dict(item)
        for page_id, item in pages.items()
    }


def _page_record(
    root: Path,
    page_id: str,
    manifest_item: dict[str, Any],
) -> tuple[dict[str, Any], str]:
    relative_path = str(manifest_item.get("path", ""))
    if not relative_path:
        raise KnowledgeBaseDataError(
            f"Manifest page {page_id} has no path"
        )
    path = root / relative_path
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise KnowledgeBaseDataError(f"Indexed page not found: {path}") from exc
    except OSError as exc:
        raise KnowledgeBaseDataError(
            f"Cannot read indexed page: {path}: {exc}"
        ) from exc
    if text.startswith("---\n") and text.find("\n---", 4) < 0:
        raise KnowledgeBaseDataError(
            f"Unclosed frontmatter in indexed page: {path}"
        )
    metadata, body = parse_frontmatter(text)
    metadata_page_id = metadata.get("page_id")
    if metadata_page_id and str(metadata_page_id) != page_id:
        raise KnowledgeBaseDataError(
            f"Page ID mismatch for {path}: manifest={page_id}, "
            f"frontmatter={metadata_page_id}"
        )
    record = dict(manifest_item)
    record.update(metadata)
    record["page_id"] = page_id
    record["path"] = relative_path
    record["absolute_path"] = str(path.resolve())
    record["wikilink"] = f"[[{Path(relative_path).with_suffix('').as_posix()}]]"
    return record, body


def _query_terms(query: str) -> list[str]:
    return [
        term.casefold()
        for term in re.split(r"[\s,，。；;、/]+", query)
        if term.strip()
    ]


def _snippet(body: str, terms: list[str], limit: int = 180) -> str:
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    content_lines = [line for line in lines if not line.startswith("#")]
    for line in content_lines:
        folded = line.casefold()
        if any(term in folded for term in terms):
            return line[:limit]
    return (content_lines[0][:limit] if content_lines else "")


def search_pages(
    root: Path | str,
    query: str,
    audience: str | None = None,
    limit: int = 8,
    include_personal: bool = False,
) -> list[dict[str, Any]]:
    """Search current vault pages and return evidence-aware ranked records."""
    kb_root = find_kb_root(explicit=root)
    terms = _query_terms(query)
    if not terms:
        return []
    results: list[tuple[int, str, dict[str, Any]]] = []
    for page_id, manifest_item in _manifest_pages(kb_root).items():
        relative_path = str(manifest_item.get("path", ""))
        if not relative_path:
            raise KnowledgeBaseDataError(
                f"Manifest page {page_id} has no path"
            )
        metadata = _read_frontmatter_only(kb_root / relative_path)
        if metadata.get("personal_data") is True and not include_personal:
            continue
        record, body = _page_record(kb_root, page_id, manifest_item)
        audiences = _as_list(record.get("audience"))
        if audience and audience not in audiences:
            continue
        title = str(record.get("title", "")).casefold()
        relative_path = str(record.get("path", "")).casefold()
        body_folded = body.casefold()
        score = 0
        for term in terms:
            if term in title:
                score += 10
            if term in relative_path:
                score += 5
            if term in body_folded:
                score += min(body_folded.count(term), 5)
        full_query = query.casefold().strip()
        if full_query and full_query in title:
            score += 12
        if score <= 0:
            continue
        status = str(record.get("status", ""))
        claim_ids = _as_list(record.get("claim_ids"))
        source_ids = _as_list(record.get("source_ids"))
        if claim_ids:
            score += 10
        if source_ids:
            score += 6
        if status == "reviewed":
            score += 8
        elif status == "draft_requires_clinical_review":
            score += 4
        elif status == "scaffold":
            score -= 30
        if Path(str(record.get("path", ""))).name.casefold() == "readme.md":
            score -= 12
        record["audience"] = audiences
        record["source_ids"] = source_ids
        record["claim_ids"] = claim_ids
        record["score"] = score
        record["snippet"] = _snippet(body, terms)
        results.append((score, str(record.get("path", "")), record))
    results.sort(key=lambda item: (-item[0], item[1]))
    return [record for _, _, record in results[: max(limit, 0)]]


def _registry_items(
    data: dict[str, Any],
    *,
    key: str,
    label: str,
) -> list[dict[str, Any]]:
    items = data.get(key)
    if not isinstance(items, list):
        raise KnowledgeBaseDataError(
            f"Invalid {label}: '{key}' must be an array"
        )
    if any(not isinstance(item, dict) for item in items):
        raise KnowledgeBaseDataError(
            f"Invalid {label}: every '{key}' item must be an object"
        )
    return [dict(item) for item in items]


def trace_evidence(
    root: Path | str,
    identifier: str,
    today: date | None = None,
) -> dict[str, Any]:
    """Join a page, claim, or source identifier across local registries."""
    kb_root = find_kb_root(explicit=root)
    manifest_pages = _manifest_pages(kb_root)
    claims_data = _load_json(
        kb_root / AUTOMATION_RELATIVE / "registry" / "claims.json",
        label="claims registry",
    )
    sources_data = _load_json(
        kb_root / AUTOMATION_RELATIVE / "registry" / "sources.json",
        label="sources registry",
    )
    claims = _registry_items(
        claims_data,
        key="claims",
        label="claims registry",
    )
    sources = _registry_items(
        sources_data,
        key="sources",
        label="sources registry",
    )
    today = today or date.today()

    page_ids: set[str] = set()
    claim_ids: set[str] = set()
    source_ids: set[str] = set()
    found = False

    if identifier in manifest_pages:
        found = True
        page_ids.add(identifier)
        page = _page_record(
            kb_root,
            identifier,
            manifest_pages[identifier],
        )[0]
        claim_ids.update(_as_list(page.get("claim_ids")))
        source_ids.update(_as_list(page.get("source_ids")))

    for claim in claims:
        claim_id = str(claim.get("claim_id", ""))
        if claim_id == identifier:
            found = True
            claim_ids.add(claim_id)
            page_ids.update(_as_list(claim.get("page_ids")))
            source_ids.update(_as_list(claim.get("source_ids")))

    for source in sources:
        source_id = str(source.get("source_id", ""))
        if source_id == identifier:
            found = True
            source_ids.add(source_id)

    if identifier in {
        str(source.get("source_id", ""))
        for source in sources
    }:
        claim_ids.update(
            str(claim.get("claim_id", ""))
            for claim in claims
            if identifier in _as_list(claim.get("source_ids"))
        )

    selected_claims = [
        claim
        for claim in claims
        if str(claim.get("claim_id", "")) in claim_ids
    ]
    for claim in selected_claims:
        page_ids.update(_as_list(claim.get("page_ids")))
        source_ids.update(_as_list(claim.get("source_ids")))

    for page_id in tuple(page_ids):
        page = manifest_pages.get(page_id)
        if not page:
            continue
        current_page = _page_record(kb_root, page_id, page)[0]
        source_ids.update(_as_list(current_page.get("source_ids")))

    page_records = [
        _page_record(kb_root, page_id, manifest_pages[page_id])[0]
        for page_id in sorted(page_ids)
        if page_id in manifest_pages
    ]
    claim_records = [
        dict(claim)
        for claim in claims
        if str(claim.get("claim_id", "")) in claim_ids
    ]
    source_records = [
        _source_freshness(source, today)
        for source in sources
        if str(source.get("source_id", "")) in source_ids
    ]
    referenced = {
        *page_ids,
        *claim_ids,
        *source_ids,
    }
    available = {
        *manifest_pages.keys(),
        *(str(item.get("claim_id", "")) for item in claims),
        *(str(item.get("source_id", "")) for item in sources),
    }
    missing = sorted(item for item in referenced if item and item not in available)
    if not found:
        missing.insert(0, identifier)
    return {
        "query": identifier,
        "pages": page_records,
        "claims": claim_records,
        "sources": source_records,
        "missing": list(dict.fromkeys(missing)),
    }


def _source_freshness(source: dict[str, Any], today: date) -> dict[str, Any]:
    verified_raw = source.get("last_verified_at")
    cadence_raw = source.get("cadence_days")
    due: date | None = None
    if not verified_raw:
        freshness = "never_verified"
    else:
        try:
            verified = date.fromisoformat(str(verified_raw))
            due = verified + timedelta(days=int(cadence_raw))
        except (TypeError, ValueError):
            freshness = "invalid"
        else:
            if verified > today:
                freshness = "invalid"
            elif due < today:
                freshness = "overdue"
            elif due == today:
                freshness = "due"
            else:
                freshness = "fresh"
    record = dict(source)
    record["freshness"] = freshness
    record["next_verification_due"] = due.isoformat() if due else None
    return record


def _priority_key(source: dict[str, Any]) -> tuple[int, int, str]:
    return (
        -RISK_ORDER.get(str(source.get("clinical_risk", "standard")), 0),
        ACTION_STATUS_ORDER.get(str(source.get("freshness", "fresh")), 99),
        str(source.get("source_id", "")),
    )


def drug_status_snapshot(
    root: Path | str,
    query: str | None = None,
    today: date | None = None,
) -> dict[str, Any]:
    """Read indication-specific drug status without inferring across fields."""
    kb_root = find_kb_root(explicit=root)
    today = today or date.today()
    registry = _load_json(
        kb_root / AUTOMATION_RELATIVE / "registry" / "drugs.json",
        label="drugs registry",
    )
    drug_items = _registry_items(
        registry,
        key="drugs",
        label="drugs registry",
    )
    query_folded = (query or "").strip().casefold()
    selected: list[dict[str, Any]] = []
    counts: dict[str, int] = {}
    for item in drug_items:
        searchable = " ".join(
            [
                str(item.get("drug_id", "")),
                str(item.get("generic_name_en", "")),
                str(item.get("generic_name_zh", "")),
                *[str(alias) for alias in item.get("aliases", []) if alias],
            ]
        ).casefold()
        if query_folded and query_folded not in searchable:
            continue
        try:
            verified = date.fromisoformat(str(item.get("last_verified_at")))
            due = verified + timedelta(days=int(item.get("review_cycle_days")))
        except (TypeError, ValueError):
            freshness = "invalid"
            due = None
        else:
            if verified > today:
                freshness = "invalid"
            elif due < today:
                freshness = "overdue"
            elif due == today:
                freshness = "due"
            else:
                freshness = "fresh"
        for field in (
            "china_regulatory",
            "china_reimbursement",
            "china_access",
            "global_development",
            "china_development",
        ):
            if not isinstance(item.get(field), dict):
                raise KnowledgeBaseDataError(
                    f"Invalid drugs registry: '{field}' must be an object for "
                    f"{item.get('drug_id', '<unknown>')}"
                )
        record = dict(item)
        record["freshness"] = freshness
        record["next_verification_due"] = due.isoformat() if due else None
        selected.append(record)
        counts[freshness] = counts.get(freshness, 0) + 1
    return {
        "as_of": today.isoformat(),
        "query": query,
        "count": len(selected),
        "freshness_counts": counts,
        "semantics": {
            "approval_is_not_reimbursement": True,
            "application_is_not_inclusion": True,
            "trial_is_not_routine_access": True,
        },
        "drugs": selected,
    }


def maintenance_snapshot(
    root: Path | str,
    today: date | None = None,
) -> dict[str, Any]:
    """Read live registries and status files without modifying the vault."""
    kb_root = find_kb_root(explicit=root)
    today = today or date.today()
    registry = _load_json(
        kb_root / AUTOMATION_RELATIVE / "registry" / "sources.json",
        label="sources registry",
    )
    source_items = _registry_items(
        registry,
        key="sources",
        label="sources registry",
    )
    sources = [
        _source_freshness(source, today)
        for source in source_items
    ]
    counts: dict[str, int] = {}
    for source in sources:
        freshness = str(source.get("freshness", "invalid"))
        counts[freshness] = counts.get(freshness, 0) + 1
    actionable = [
        source
        for source in sources
        if source.get("freshness") in ACTION_STATUS_ORDER
    ]
    actionable.sort(key=_priority_key)

    drug_counts: dict[str, int] = {}
    drugs_path = kb_root / AUTOMATION_RELATIVE / "registry" / "drugs.json"
    if drugs_path.is_file():
        drug_counts = drug_status_snapshot(kb_root, today=today)[
            "freshness_counts"
        ]

    validation_data = _load_json(
        kb_root / AUTOMATION_RELATIVE / "state" / "last-validation.json",
        label="validation state",
    )
    validation_stats = validation_data.get("stats")
    if not isinstance(validation_stats, dict):
        raise KnowledgeBaseDataError(
            "Invalid validation state: 'stats' must be an object"
        )
    detected_directory = kb_root / AUTOMATION_RELATIVE / "queue" / "detected"
    event_count = (
        len(list(detected_directory.glob("*.json")))
        if detected_directory.is_dir()
        else 0
    )
    return {
        "as_of": today.isoformat(),
        "source_counts": counts,
        "drug_counts": drug_counts,
        "next_source": actionable[0] if actionable else None,
        "actionable_sources": actionable,
        "validation": {
            "markdown_files": int(validation_stats.get("markdown_files", 0) or 0),
            "errors": int(validation_stats.get("errors", 0) or 0),
            "warnings": int(validation_stats.get("warnings", 0) or 0),
        },
        "candidate_event_count": event_count,
        "review_clock_rule": {
            "updates_last_verified_at": ["unchanged", "changed"],
            "does_not_update_last_verified_at": [
                "unreachable",
                "deferred",
            ],
        },
    }


def manual_update_plan(
    root: Path | str,
    today: date | None = None,
) -> dict[str, Any]:
    """Build the read-only plan for one manually triggered update session."""
    kb_root = find_kb_root(explicit=root)
    today = today or date.today()
    snapshot = maintenance_snapshot(kb_root, today=today)
    validation = snapshot["validation"]

    source_queue = []
    for source in snapshot["actionable_sources"]:
        source_queue.append(
            {
                key: source.get(key)
                for key in (
                    "source_id",
                    "name",
                    "jurisdiction",
                    "clinical_risk",
                    "freshness",
                    "last_verified_at",
                    "next_verification_due",
                    "access_method",
                    "url",
                )
            }
        )

    drug_queue: list[dict[str, Any]] = []
    drugs_path = kb_root / AUTOMATION_RELATIVE / "registry" / "drugs.json"
    if drugs_path.is_file():
        drug_snapshot = drug_status_snapshot(kb_root, today=today)
        for drug in drug_snapshot["drugs"]:
            if drug.get("freshness") not in ACTION_STATUS_ORDER:
                continue
            drug_queue.append(
                {
                    key: drug.get(key)
                    for key in (
                        "drug_id",
                        "generic_name_zh",
                        "generic_name_en",
                        "freshness",
                        "last_verified_at",
                        "next_verification_due",
                    )
                }
            )

    session_date = today.isoformat()
    return {
        "workflow": "manual_trigger_weekly_update",
        "workflow_version": "1.0",
        "session_id": f"cll-kb-weekly-{session_date}",
        "as_of": session_date,
        "writes_state": False,
        "authorization": {
            "trigger_phrase": "更新知识库",
            "permits": [
                "record verified source checks",
                "update verified structured drug and trial fields",
                "create candidate-only change events",
                "regenerate validation, freshness and dashboard reports",
                "write the weekly update report",
            ],
            "does_not_permit": [
                "auto-publish medical conclusions",
                "infer approval from reimbursement or trial status",
                "mark unreachable or deferred sources as verified",
            ],
        },
        "preflight": {
            "can_proceed": int(validation.get("errors", 0)) == 0,
            "snapshot": snapshot,
            "blocking_rule": (
                "Fix validation/data errors before recording reviews; "
                "a broken registry must not be treated as no evidence."
            ),
        },
        "queues": {
            "sources": source_queue,
            "drugs": drug_queue,
            "candidate_events": snapshot["candidate_event_count"],
        },
        "discovery_lanes": [
            "international_guidelines_and_consensus",
            "china_guidelines_regulatory_and_reimbursement",
            "drug_labels_safety_access_and_development",
            "clinical_trial_registry_changes",
            "pivotal_publications_and_conference_updates",
            "user_supplied_articles_and_trials",
        ],
        "steps": [
            "preflight_snapshot",
            "verify_actionable_official_sources",
            "scan_discovery_lanes",
            "classify_unchanged_changed_unreachable_deferred",
            "record_structured_verified_facts",
            "create_and_assess_candidate_events",
            "run_validation_freshness_dashboard_and_manifest",
            "write_weekly_report",
        ],
        "completion_gate": [
            "every checked source has a result and verification date or attempt date",
            "every claimed change has an official or primary source URL",
            "changed sources have impact analysis and candidate-only event",
            "international and China layers remain separate",
            "drug approval, reimbursement, access and development remain separate",
            "validation finishes with zero errors",
            "weekly report lists unresolved and unverifiable items",
        ],
        "report": {
            "template": "80_模板/每周知识库更新报告模板.md",
            "target_pattern": (
                "90_维护管理/更新记录/"
                f"{session_date}-CLL知识库更新.md"
            ),
        },
        "automation_learning_fields": [
            "source_id",
            "access_method",
            "access_result",
            "version_or_change_key",
            "extractable_fields",
            "elapsed_minutes",
            "manual_judgment_required",
            "suspected_false_positive",
            "suspected_false_negative",
            "automation_note",
        ],
    }


def build_maintenance_command(
    root: Path | str,
    action: str,
    source_id: str | None = None,
    summary: str | None = None,
    risk: int | None = None,
) -> dict[str, Any]:
    """Build an exact command and expose whether it can write local state."""
    kb_root = find_kb_root(explicit=root)
    if action not in MAINTENANCE_ACTIONS:
        raise ValueError(f"Unsupported maintenance action: {action}")
    script = kb_root / AUTOMATION_RELATIVE / "scripts" / "kb_maintain.py"
    if not script.is_file():
        raise FileNotFoundError(f"Maintenance script not found: {script}")
    argv = [sys.executable, str(script), action]
    if action in {"impact", "event", "review-source"}:
        if not source_id:
            raise ValueError(f"{action} requires source_id")
        argv.append(source_id)
    if action == "event":
        if not summary:
            raise ValueError("event requires a verified change summary")
        if risk not in range(1, 6):
            raise ValueError("event risk must be between 1 and 5")
        argv.extend(["--risk", str(risk), "--summary", summary])
    writes_state = action not in READ_ONLY_ACTIONS
    safety_notes = (
        [
            "candidate_only=true",
            "auto_publish=false",
            "does not directly publish medical content",
        ]
        if action == "event"
        else []
    )
    return {
        "argv": argv,
        "command": shlex.join(argv),
        "writes_state": writes_state,
        "requires_explicit_user_intent": writes_state,
        "safety_notes": safety_notes,
    }
