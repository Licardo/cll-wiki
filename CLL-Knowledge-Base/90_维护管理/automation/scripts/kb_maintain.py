from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

from kb_core import (
    analyze_impact,
    assign_missing_page_ids,
    build_dashboard_data,
    build_dependency_graph,
    build_drug_freshness_data,
    build_freshness_data,
    build_manifest,
    build_source_freshness_data,
    create_change_event_bundle,
    record_source_review,
    select_next_source,
    validate_claim_alignment,
    validate_claim_registry,
    validate_drug_registry,
    validate_knowledge_base,
    validate_source_registry,
    write_freshness_report,
    write_drug_status_report,
    write_json,
    write_maintenance_dashboard,
    write_quality_report,
    write_source_freshness_report,
)


SCRIPT_PATH = Path(__file__).resolve()
AUTOMATION_DIR = SCRIPT_PATH.parents[1]
KB_ROOT = SCRIPT_PATH.parents[3]
REGISTRY_DIR = AUTOMATION_DIR / "registry"
STATE_DIR = AUTOMATION_DIR / "state"
REPORTS_DIR = AUTOMATION_DIR / "reports"
DETECTED_DIR = AUTOMATION_DIR / "queue" / "detected"
DASHBOARD_PATH = KB_ROOT / "90_维护管理" / "维护控制台.md"


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def load_sources() -> dict:
    return load_json(REGISTRY_DIR / "sources.json")


def load_claims() -> dict:
    return load_json(REGISTRY_DIR / "claims.json")


def load_drugs() -> dict:
    return load_json(REGISTRY_DIR / "drugs.json")


def load_detected_events() -> list[dict]:
    events: list[dict] = []
    if not DETECTED_DIR.exists():
        return events
    for path in sorted(DETECTED_DIR.glob("*.json")):
        try:
            event = load_json(path)
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(event, dict):
            events.append(event)
    return events


def command_assign_ids(dry_run: bool = False) -> int:
    changes = assign_missing_page_ids(KB_ROOT, dry_run=dry_run)
    print(
        json.dumps(
            {"dry_run": dry_run, "assigned": changes},
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


def command_manifest() -> tuple[int, dict]:
    manifest = build_manifest(KB_ROOT)
    write_json(STATE_DIR / "content-manifest.json", manifest)
    graph = build_dependency_graph(load_claims(), manifest)
    write_json(STATE_DIR / "dependency-graph.json", graph)
    print(
        json.dumps(
            {
                "page_count": manifest["page_count"],
                "duplicates": len(manifest["duplicates"]),
                "manifest": str(STATE_DIR / "content-manifest.json"),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return (1 if manifest["duplicates"] else 0), manifest


def command_validate() -> int:
    try:
        sources = load_sources()
        claims = load_claims()
        drugs = load_drugs()
    except (OSError, json.JSONDecodeError) as exc:
        result = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "stats": {"markdown_files": 0, "errors": 1, "warnings": 0},
            "errors": [
                {
                    "code": "registry_load_error",
                    "path": "automation/registry",
                    "message": str(exc),
                }
            ],
            "warnings": [],
        }
        write_json(STATE_DIR / "last-validation.json", result)
        write_quality_report(REPORTS_DIR / "quality-report.md", result)
        print(json.dumps(result["stats"], ensure_ascii=False, indent=2))
        return 1

    source_entries = sources.get("sources", []) if isinstance(sources, dict) else []
    known = {
        str(item.get("source_id"))
        for item in source_entries
        if isinstance(item, dict) and item.get("source_id")
    } if isinstance(source_entries, list) else set()
    claim_entries = claims.get("claims", []) if isinstance(claims, dict) else []
    known_claims = {
        str(item.get("claim_id"))
        for item in claim_entries
        if isinstance(item, dict) and item.get("claim_id")
    } if isinstance(claim_entries, list) else set()
    manifest = build_manifest(KB_ROOT)
    result = validate_knowledge_base(
        KB_ROOT,
        known_source_ids=known,
        known_claim_ids=known_claims,
    )
    registry_errors = validate_claim_registry(
        claims,
        known_source_ids=known,
        known_page_ids=set(manifest.get("pages", {}).keys()),
    )
    result["errors"].extend(validate_source_registry(sources))
    result["errors"].extend(registry_errors)
    known_page_paths = {
        str(item.get("path"))
        for item in manifest.get("pages", {}).values()
        if isinstance(item, dict) and item.get("path")
    }
    result["errors"].extend(
        validate_drug_registry(
            drugs,
            known_source_ids=known,
            known_page_paths=known_page_paths,
        )
    )
    result["errors"].extend(validate_claim_alignment(claims, manifest))
    result["stats"]["errors"] = len(result["errors"])
    write_json(STATE_DIR / "last-validation.json", result)
    write_quality_report(REPORTS_DIR / "quality-report.md", result)
    print(json.dumps(result["stats"], ensure_ascii=False, indent=2))
    return 1 if result["errors"] else 0


def command_freshness() -> int:
    freshness = build_freshness_data(KB_ROOT)
    source_freshness = build_source_freshness_data(load_sources())
    drug_freshness = build_drug_freshness_data(load_drugs())
    write_json(STATE_DIR / "freshness.json", freshness)
    write_json(STATE_DIR / "source-freshness.json", source_freshness)
    write_json(STATE_DIR / "drug-freshness.json", drug_freshness)
    write_freshness_report(REPORTS_DIR / "freshness.md", freshness)
    write_source_freshness_report(
        REPORTS_DIR / "source-freshness.md", source_freshness
    )
    write_drug_status_report(REPORTS_DIR / "drug-status.md", drug_freshness)
    print(
        json.dumps(
            {
                "pages": freshness["counts"],
                "sources": source_freshness["counts"],
                "drugs": drug_freshness["counts"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


def command_dashboard(refresh: bool = True) -> int:
    validation_code = 0
    if refresh:
        validation_code = command_validate()
        if validation_code == 0:
            command_freshness()

    try:
        validation = load_json(STATE_DIR / "last-validation.json")
    except (OSError, json.JSONDecodeError):
        validation = {
            "stats": {"errors": 1, "warnings": 0},
            "errors": [],
            "warnings": [],
        }
        validation_code = 1
    try:
        page_freshness = load_json(STATE_DIR / "freshness.json")
    except (OSError, json.JSONDecodeError):
        page_freshness = build_freshness_data(KB_ROOT)
    try:
        source_freshness = load_json(STATE_DIR / "source-freshness.json")
    except (OSError, json.JSONDecodeError):
        source_freshness = build_source_freshness_data(load_sources())
    try:
        drug_freshness = load_json(STATE_DIR / "drug-freshness.json")
    except (OSError, json.JSONDecodeError):
        drug_freshness = build_drug_freshness_data(load_drugs())

    dashboard = build_dashboard_data(
        page_freshness,
        source_freshness,
        validation,
        load_detected_events(),
        drug_freshness,
    )
    write_maintenance_dashboard(DASHBOARD_PATH, dashboard)
    print(DASHBOARD_PATH)
    return validation_code


def impact_for(source_id: str) -> dict:
    manifest = build_manifest(KB_ROOT)
    return analyze_impact(source_id, load_claims(), manifest)


def command_impact(source_id: str) -> int:
    sources = load_sources()
    source_entries = sources.get("sources", []) if isinstance(sources, dict) else []
    source_ids = {
        item["source_id"]
        for item in source_entries
        if isinstance(item, dict)
        and isinstance(item.get("source_id"), str)
        and item["source_id"]
    }
    if source_id not in source_ids:
        print(f"Unknown source_id: {source_id}", file=sys.stderr)
        return 2
    result = impact_for(source_id)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def command_event(source_id: str, summary: str, risk: int) -> int:
    sources = load_sources()
    source_entries = sources.get("sources", []) if isinstance(sources, dict) else []
    source = next(
        (
            item
            for item in source_entries
            if isinstance(item, dict) and item.get("source_id") == source_id
        ),
        None,
    )
    if source is None:
        print(f"Unknown source_id: {source_id}", file=sys.stderr)
        return 2
    bundle = create_change_event_bundle(
        source=source,
        summary=summary,
        risk=risk,
        impact=impact_for(source_id),
        output_dir=DETECTED_DIR,
    )
    print(bundle["markdown"])
    return 0


def command_review_source(
    source_id: str | None,
    result: str | None,
    summary: str | None,
    risk: int | None,
    reviewed_on: date | None = None,
) -> int:
    sources = load_sources()
    source_entries = sources.get("sources", []) if isinstance(sources, dict) else []
    if source_id is None:
        selected = select_next_source(sources, today=reviewed_on)
        if selected is None:
            print("当前没有到期、过期或从未核实的来源。")
            return 0
        source_id = str(selected["source_id"])

    source = next(
        (
            item
            for item in source_entries
            if isinstance(item, dict) and item.get("source_id") == source_id
        ),
        None,
    )
    if source is None:
        print(f"Unknown source_id: {source_id}", file=sys.stderr)
        return 2

    print(f"\n正在处理：{source.get('name') or source_id}")
    print(f"来源ID：{source_id}")
    print(f"临床风险：{source.get('clinical_risk', 'standard')}")
    print(f"原始来源：{source.get('url', '-')}")
    print(f"上次核实：{source.get('last_verified_at') or '尚未核实'}")

    if result is None:
        print("\n1. 没有实质变化")
        print("2. 发现可能变化")
        print("3. 来源暂时无法访问")
        print("4. 稍后处理")
        choice = input("请选择 [1-4]：").strip()
        result = {
            "1": "unchanged",
            "2": "changed",
            "3": "unreachable",
            "4": "deferred",
        }.get(choice)
        if result is None:
            print("无效选择。", file=sys.stderr)
            return 2

    if summary is None:
        prompt = (
            "请准确描述发现的变化："
            if result == "changed"
            else "可选备注（直接回车跳过）："
        )
        summary = input(prompt).strip()
    if result == "changed" and not summary:
        print("发现变化时必须提供摘要。", file=sys.stderr)
        return 2

    if result == "changed" and risk is None:
        default_risk = {
            "critical": 5,
            "high": 4,
            "important": 3,
            "standard": 2,
        }.get(str(source.get("clinical_risk", "standard")), 2)
        raw_risk = input(f"风险等级 [1-5，默认{default_risk}]：").strip()
        try:
            risk = int(raw_risk) if raw_risk else default_risk
        except ValueError:
            print("风险等级必须是1到5的整数。", file=sys.stderr)
            return 2
    if result == "changed" and risk not in range(1, 6):
        print("风险等级必须在1到5之间。", file=sys.stderr)
        return 2

    reviewed_on = reviewed_on or date.today()
    bundle: dict[str, Path] | None = None
    try:
        updated = record_source_review(
            sources,
            source_id,
            result,
            reviewed_on=reviewed_on,
            note=summary or "",
        )
        if result == "changed":
            bundle = create_change_event_bundle(
                source=source,
                summary=summary or "",
                risk=int(risk),
                impact=impact_for(source_id),
                output_dir=DETECTED_DIR,
            )
        write_json(REGISTRY_DIR / "sources.json", updated)
    except (OSError, ValueError) as exc:
        if bundle:
            for path in bundle.values():
                if path.exists():
                    path.unlink()
        print(str(exc), file=sys.stderr)
        return 2

    if bundle:
        print(f"已创建候选变化卡：{bundle['markdown']}")
    elif result in {"unchanged"}:
        print("已记录完成核实：来源未发现实质变化。")
    else:
        print("已记录本次检查；来源核实日期未更新。")
    return 0


def command_guide() -> int:
    print("\nCLL知识库维护向导")
    print("1. 运行例行检查")
    print("2. 处理下一个来源")
    print("3. 重新生成维护控制台")
    print("4. 退出")
    choice = input("请选择 [1-4]：").strip()
    if choice == "1":
        return command_run()
    if choice == "2":
        review_code = command_review_source(None, None, None, None)
        return review_code if review_code else command_run()
    if choice == "3":
        return command_dashboard()
    if choice == "4":
        return 0
    print("无效选择。", file=sys.stderr)
    return 2


def command_run() -> int:
    validate_code = command_validate()
    if validate_code:
        command_dashboard(refresh=False)
        return validate_code
    freshness_code = command_freshness()
    dashboard_code = command_dashboard(refresh=False)
    manifest_code, _ = command_manifest()
    return max(
        manifest_code,
        validate_code,
        freshness_code,
        dashboard_code,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Maintain the local CLL Markdown knowledge base."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    assign_parser = subparsers.add_parser("assign-ids")
    assign_parser.add_argument("--dry-run", action="store_true")
    subparsers.add_parser("manifest")
    subparsers.add_parser("validate")
    subparsers.add_parser("freshness")
    subparsers.add_parser("dashboard")
    subparsers.add_parser("guide")
    subparsers.add_parser("run")

    impact_parser = subparsers.add_parser("impact")
    impact_parser.add_argument("source_id")

    event_parser = subparsers.add_parser("event")
    event_parser.add_argument("source_id")
    event_parser.add_argument("--summary", required=True)
    event_parser.add_argument("--risk", type=int, choices=range(1, 6), required=True)

    review_parser = subparsers.add_parser("review-source")
    review_parser.add_argument("source_id")
    review_parser.add_argument(
        "--result",
        choices=("unchanged", "changed", "unreachable", "deferred"),
    )
    review_parser.add_argument("--summary")
    review_parser.add_argument("--risk", type=int, choices=range(1, 6))
    review_parser.add_argument("--date")

    next_parser = subparsers.add_parser("review-next")
    next_parser.add_argument(
        "--result",
        choices=("unchanged", "changed", "unreachable", "deferred"),
    )
    next_parser.add_argument("--summary")
    next_parser.add_argument("--risk", type=int, choices=range(1, 6))
    next_parser.add_argument("--date")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    if args.command == "assign-ids":
        return command_assign_ids(args.dry_run)
    if args.command == "manifest":
        return command_manifest()[0]
    if args.command == "validate":
        return command_validate()
    if args.command == "freshness":
        return command_freshness()
    if args.command == "dashboard":
        return command_dashboard()
    if args.command == "guide":
        return command_guide()
    if args.command == "impact":
        return command_impact(args.source_id)
    if args.command == "event":
        return command_event(args.source_id, args.summary, args.risk)
    if args.command == "run":
        return command_run()
    if args.command in {"review-source", "review-next"}:
        try:
            reviewed_on = date.fromisoformat(args.date) if args.date else None
        except ValueError:
            print("--date must use YYYY-MM-DD.", file=sys.stderr)
            return 2
        review_code = command_review_source(
            args.source_id if args.command == "review-source" else None,
            args.result,
            args.summary,
            args.risk,
            reviewed_on=reviewed_on,
        )
        return review_code if review_code else command_run()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
