import json
import os
import sys
import tempfile
import unittest
import copy
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import kb_core  # noqa: E402
import kb_maintain  # noqa: E402

from kb_core import (  # noqa: E402
    analyze_impact,
    atomic_write_text,
    assign_missing_page_ids,
    build_manifest,
    build_drug_freshness_data,
    build_source_freshness_data,
    create_change_event,
    freshness_for_page,
    parse_front_matter,
    validate_claim_registry,
    validate_drug_registry,
    validate_claim_alignment,
    validate_knowledge_base,
    validate_source_registry,
    write_freshness_report,
    write_quality_report,
)


class FrontMatterTests(unittest.TestCase):
    def test_parses_scalars_inline_lists_and_block_lists(self):
        text = """---
title: 测试页面
status: draft
audience: [patient, clinician]
source_ids:
  - iwcll_2018
  - china_cll_2025
---

# 正文
"""

        metadata, body = parse_front_matter(text)

        self.assertEqual(metadata["title"], "测试页面")
        self.assertEqual(metadata["status"], "draft")
        self.assertEqual(metadata["audience"], ["patient", "clinician"])
        self.assertEqual(
            metadata["source_ids"], ["iwcll_2018", "china_cll_2025"]
        )
        self.assertIn("# 正文", body)


class PageIdTests(unittest.TestCase):
    def test_assigns_stable_page_ids_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            page = root / "页面.md"
            page.write_text(
                "---\ntitle: 页面\nstatus: draft\n---\n\n# 页面\n",
                encoding="utf-8",
            )

            first_changes = assign_missing_page_ids(root)
            first_text = page.read_text(encoding="utf-8")
            first_meta, _ = parse_front_matter(first_text)

            second_changes = assign_missing_page_ids(root)
            second_text = page.read_text(encoding="utf-8")
            second_meta, _ = parse_front_matter(second_text)

            self.assertEqual(len(first_changes), 1)
            self.assertTrue(first_meta["page_id"].startswith("page_"))
            self.assertEqual(first_meta["page_id"], second_meta["page_id"])
            self.assertEqual(first_text, second_text)
            self.assertEqual(second_changes, [])

    def test_dry_run_reports_assignment_without_modifying_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            page = root / "页面.md"
            original = "---\ntitle: 页面\nstatus: draft\n---\n\n# 页面\n"
            page.write_text(original, encoding="utf-8")

            changes = assign_missing_page_ids(root, dry_run=True)

            self.assertEqual(len(changes), 1)
            self.assertEqual(page.read_text(encoding="utf-8"), original)


class AtomicWriteTests(unittest.TestCase):
    def test_atomic_write_replaces_content_without_temp_file_left_behind(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "state.json"

            atomic_write_text(path, "first\n")
            atomic_write_text(path, "second\n")

            self.assertEqual(path.read_text(encoding="utf-8"), "second\n")
            self.assertEqual(list(Path(temp_dir).glob(".state.json.*.tmp")), [])

    def test_atomic_write_preserves_existing_permissions(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "page.md"
            path.write_text("first\n", encoding="utf-8")
            os.chmod(path, 0o644)

            atomic_write_text(path, "second\n")

            self.assertEqual(path.stat().st_mode & 0o777, 0o644)


class ManifestTests(unittest.TestCase):
    def test_manifest_uses_content_fingerprint_and_metadata(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            page = root / "a.md"
            page.write_text(
                "---\n"
                "page_id: page_a\n"
                "title: A\n"
                "status: draft\n"
                "source_ids: [source_1]\n"
                "claim_ids: [claim_1]\n"
                "---\n\n"
                "# A\n",
                encoding="utf-8",
            )

            first = build_manifest(root)
            page.write_text(page.read_text(encoding="utf-8") + "\n变化\n", encoding="utf-8")
            second = build_manifest(root)

            self.assertEqual(first["pages"]["page_a"]["path"], "a.md")
            self.assertEqual(first["pages"]["page_a"]["source_ids"], ["source_1"])
            self.assertNotEqual(
                first["pages"]["page_a"]["sha256"],
                second["pages"]["page_a"]["sha256"],
            )


class ValidationTests(unittest.TestCase):
    def test_reports_missing_page_id_unknown_source_and_broken_link(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "a.md").write_text(
                "---\n"
                "title: A\n"
                "status: draft\n"
                "source_ids: [unknown_source]\n"
                "---\n\n"
                "[缺失](missing.md)\n",
                encoding="utf-8",
            )

            result = validate_knowledge_base(
                root,
                known_source_ids={"known_source"},
                known_claim_ids={"known_claim"},
            )

            codes = {item["code"] for item in result["errors"]}
            self.assertIn("missing_page_id", codes)
            self.assertIn("unknown_source_id", codes)
            self.assertIn("broken_local_link", codes)

    def test_reports_unknown_claim_id(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "a.md").write_text(
                "---\n"
                "page_id: page_a\n"
                "title: A\n"
                "status: draft\n"
                "last_updated: 2026-07-30\n"
                "claim_ids: [unknown_claim]\n"
                "---\n\n"
                "# A\n",
                encoding="utf-8",
            )

            result = validate_knowledge_base(
                root, known_claim_ids={"known_claim"}
            )

            codes = {item["code"] for item in result["errors"]}
            self.assertIn("unknown_claim_id", codes)

    def test_validates_obsidian_wikilinks_with_aliases_and_vault_paths(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            folder = root / "folder"
            folder.mkdir()
            (folder / "target.md").write_text(
                "---\n"
                'schema_version: "1.0"\n'
                "page_id: page_bbbbbbbbbbbb\n"
                "title: Target\n"
                "status: active\n"
                "last_updated: 2026-07-30\n"
                "---\n\n"
                "# Target\n",
                encoding="utf-8",
            )
            (root / "a.md").write_text(
                "---\n"
                'schema_version: "1.0"\n'
                "page_id: page_aaaaaaaaaaaa\n"
                "title: A\n"
                "status: active\n"
                "last_updated: 2026-07-30\n"
                "---\n\n"
                "[[folder/target|有效链接]]\n"
                "[[Missing Note#Heading|缺失链接]]\n",
                encoding="utf-8",
            )

            result = validate_knowledge_base(root)

            broken = [
                item
                for item in result["errors"]
                if item["code"] == "broken_local_link"
            ]
            self.assertEqual(len(broken), 1)
            self.assertIn("Missing Note", broken[0]["message"])

    def test_rejects_invalid_schema_values(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "a.md").write_text(
                "---\n"
                "schema_version: 1.0\n"
                "page_id: NOT_VALID\n"
                "title: A\n"
                "status: nonsense\n"
                "risk_class: fatal\n"
                "last_updated: tomorrow\n"
                "---\n\n"
                "# A\n",
                encoding="utf-8",
            )

            result = validate_knowledge_base(root)

            codes = {item["code"] for item in result["errors"]}
            self.assertIn("invalid_page_id", codes)
            self.assertIn("invalid_status", codes)
            self.assertIn("invalid_risk_class", codes)
            self.assertIn("invalid_date", codes)

    def test_rejects_invalid_array_and_review_cycle_values(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "a.md").write_text(
                "---\n"
                'schema_version: "2.0"\n'
                "page_id: page_aaaaaaaaaaaa\n"
                "title: A\n"
                "status: draft\n"
                "last_updated: 2026-07-30\n"
                "source_ids: source_scalar\n"
                "claim_ids: [claim_1, claim_1]\n"
                "review_cycle_days: 0\n"
                "---\n\n"
                "# A\n",
                encoding="utf-8",
            )

            result = validate_knowledge_base(root)

            codes = {item["code"] for item in result["errors"]}
            self.assertIn("invalid_schema_version", codes)
            self.assertIn("invalid_source_ids", codes)
            self.assertIn("duplicate_claim_ids", codes)
            self.assertIn("invalid_review_cycle_days", codes)

    def test_rejects_compact_date_that_is_not_schema_format(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "a.md").write_text(
                "---\n"
                'schema_version: "1.0"\n'
                "page_id: page_aaaaaaaaaaaa\n"
                "title: A\n"
                "status: draft\n"
                "last_updated: 20260730\n"
                "---\n\n"
                "# A\n",
                encoding="utf-8",
            )

            result = validate_knowledge_base(root)

            codes = {item["code"] for item in result["errors"]}
            self.assertIn("invalid_date", codes)

    def test_scaffold_template_allows_date_placeholders(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            template_dir = root / "80_模板"
            template_dir.mkdir()
            (template_dir / "template.md").write_text(
                "---\n"
                'schema_version: "1.0"\n'
                "page_id: page_aaaaaaaaaaaa\n"
                "title: Template\n"
                "status: scaffold\n"
                "last_updated: YYYY-MM-DD\n"
                "evidence_cutoff: YYYY-MM-DD\n"
                "---\n\n"
                "# Template\n",
                encoding="utf-8",
            )

            result = validate_knowledge_base(root)

            codes = {item["code"] for item in result["errors"]}
            self.assertNotIn("invalid_date", codes)

    def test_claim_registry_reports_unknown_sources_and_pages(self):
        result = validate_claim_registry(
            {
                "claims": [
                    {
                        "claim_id": "CLL-X-001",
                        "source_ids": ["missing_source"],
                        "page_ids": ["missing_page"],
                    }
                ]
            },
            known_source_ids={"known_source"},
            known_page_ids={"known_page"},
        )

        codes = {item["code"] for item in result}
        self.assertIn("claim_unknown_source", codes)
        self.assertIn("claim_unknown_page", codes)

    def test_detects_bidirectional_claim_page_drift(self):
        claims = {
            "claims": [
                {
                    "claim_id": "CLL-X-001",
                    "source_ids": ["source"],
                    "page_ids": ["page_aaaaaaaaaaaa"],
                }
            ]
        }
        manifest = {
            "pages": {
                "page_aaaaaaaaaaaa": {
                    "path": "a.md",
                    "claim_ids": [],
                },
                "page_bbbbbbbbbbbb": {
                    "path": "b.md",
                    "claim_ids": ["CLL-X-001"],
                },
            }
        }

        result = validate_claim_alignment(claims, manifest)

        codes = {item["code"] for item in result}
        self.assertIn("claim_missing_from_page", codes)
        self.assertIn("page_missing_from_claim", codes)

    def test_source_registry_rejects_duplicates_and_invalid_fields(self):
        registry = {
            "sources": [
                {
                    "source_id": "duplicate",
                    "name": "A",
                    "url": "https://example.com/a",
                    "cadence_days": 0,
                    "clinical_risk": "fatal",
                    "access_method": "public_web",
                    "last_verified_at": "tomorrow",
                },
                {
                    "source_id": "duplicate",
                    "name": "B",
                    "url": "https://example.com/b",
                    "cadence_days": 7,
                    "clinical_risk": "standard",
                    "access_method": "public_web",
                    "last_verified_at": None,
                },
            ]
        }

        result = validate_source_registry(registry)

        codes = {item["code"] for item in result}
        self.assertIn("duplicate_source_id", codes)
        self.assertIn("invalid_source_cadence", codes)
        self.assertIn("invalid_source_risk", codes)
        self.assertIn("invalid_source_date", codes)

    def test_source_registry_rejects_url_access_method_and_future_date(self):
        registry = {
            "sources": [
                {
                    "source_id": "bad",
                    "name": "Bad",
                    "url": "javascript:alert(1)",
                    "cadence_days": 7,
                    "clinical_risk": "standard",
                    "access_method": "magic",
                    "last_verified_at": "2099-01-01",
                }
            ]
        }

        result = validate_source_registry(
            registry, today=date(2026, 7, 30)
        )

        codes = {item["code"] for item in result}
        self.assertIn("invalid_source_url", codes)
        self.assertIn("invalid_access_method", codes)
        self.assertIn("future_source_date", codes)

    def test_registries_reject_non_object_roots_and_non_string_ids(self):
        source_root_errors = validate_source_registry([])
        claim_root_errors = validate_claim_registry([], set(), set())
        source_id_errors = validate_source_registry(
            {
                "sources": [
                    {
                        "source_id": 123,
                        "name": "A",
                        "url": "https://example.com",
                        "cadence_days": 7,
                        "clinical_risk": "standard",
                        "access_method": "public_web",
                        "last_verified_at": None,
                    }
                ]
            }
        )
        claim_id_errors = validate_claim_registry(
            {
                "claims": [
                    {
                        "claim_id": 123,
                        "summary": "A",
                        "risk_class": "standard",
                        "source_ids": [],
                        "page_ids": [],
                    }
                ]
            },
            set(),
            set(),
        )

        self.assertEqual(
            source_root_errors[0]["code"], "invalid_sources_registry_root"
        )
        self.assertEqual(
            claim_root_errors[0]["code"], "invalid_claims_registry_root"
        )
        self.assertIn(
            "invalid_source_id", {item["code"] for item in source_id_errors}
        )
        self.assertIn(
            "invalid_claim_id", {item["code"] for item in claim_id_errors}
        )

    def test_generated_quality_report_has_valid_front_matter(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "quality.md"
            write_quality_report(
                path,
                {
                    "generated_at": "2026-07-30T12:00:00+00:00",
                    "stats": {"markdown_files": 1, "errors": 0, "warnings": 0},
                    "errors": [],
                    "warnings": [],
                },
            )

            metadata, _ = parse_front_matter(path.read_text(encoding="utf-8"))

            self.assertEqual(metadata["status"], "active")
            self.assertTrue(metadata["page_id"].startswith("page_"))


class FreshnessTests(unittest.TestCase):
    def test_uses_next_review_due_when_present(self):
        today = date(2026, 7, 30)

        self.assertEqual(
            freshness_for_page({"next_review_due": "2026-07-29"}, today), "overdue"
        )
        self.assertEqual(
            freshness_for_page({"next_review_due": "2026-07-30"}, today), "due"
        )
        self.assertEqual(
            freshness_for_page({"next_review_due": "2026-08-30"}, today), "fresh"
        )
        self.assertEqual(freshness_for_page({}, today), "unscheduled")

    def test_generated_freshness_report_has_valid_front_matter(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "freshness.md"
            write_freshness_report(
                path,
                {
                    "as_of": "2026-07-30",
                    "counts": {"fresh": 1},
                    "pages": [
                        {
                            "page_id": "page_a",
                            "path": "a.md",
                            "title": "A",
                            "freshness": "fresh",
                            "next_review_due": "2026-08-30",
                        }
                    ],
                },
            )

            metadata, _ = parse_front_matter(path.read_text(encoding="utf-8"))

            self.assertEqual(metadata["status"], "active")
            self.assertTrue(metadata["page_id"].startswith("page_"))

    def test_source_freshness_uses_verification_date_and_cadence(self):
        registry = {
            "sources": [
                {
                    "source_id": "never",
                    "last_verified_at": None,
                    "cadence_days": 7,
                    "clinical_risk": "critical",
                },
                {
                    "source_id": "overdue",
                    "last_verified_at": "2026-07-01",
                    "cadence_days": 7,
                    "clinical_risk": "important",
                },
                {
                    "source_id": "fresh",
                    "last_verified_at": "2026-07-29",
                    "cadence_days": 7,
                    "clinical_risk": "standard",
                },
            ]
        }

        result = build_source_freshness_data(registry, date(2026, 7, 30))

        self.assertEqual(result["counts"]["never_verified"], 1)
        self.assertEqual(result["counts"]["overdue"], 1)
        self.assertEqual(result["counts"]["fresh"], 1)

    def test_source_freshness_rejects_future_verification_date(self):
        registry = {
            "sources": [
                {
                    "source_id": "future",
                    "last_verified_at": "2099-01-01",
                    "cadence_days": 7,
                    "clinical_risk": "critical",
                }
            ]
        }

        result = build_source_freshness_data(
            registry, date(2026, 7, 30)
        )

        self.assertEqual(result["counts"]["invalid"], 1)

    def test_drug_freshness_uses_drug_review_cycle(self):
        registry = {
            "drugs": [
                {
                    "drug_id": "fresh",
                    "last_verified_at": "2026-07-29",
                    "review_cycle_days": 7,
                },
                {
                    "drug_id": "overdue",
                    "last_verified_at": "2026-07-01",
                    "review_cycle_days": 7,
                },
            ]
        }

        result = build_drug_freshness_data(registry, date(2026, 7, 30))

        self.assertEqual(result["counts"]["fresh"], 1)
        self.assertEqual(result["counts"]["overdue"], 1)


class DrugRegistryTests(unittest.TestCase):
    def test_drug_registry_separates_pending_application_from_inclusion(self):
        registry = {
            "drugs": [
                {
                    "drug_id": "test_drug",
                    "generic_name_en": "Test",
                    "generic_name_zh": "测试药",
                    "drug_class": "test",
                    "page_path": "drug.md",
                    "review_cycle_days": 14,
                    "last_verified_at": "2026-07-30",
                    "china_regulatory": {"status": "approved_cll"},
                    "china_reimbursement": {
                        "status": "application_pending"
                    },
                    "china_access": {"status": "restricted"},
                    "global_development": {"status": "approved"},
                    "china_development": {"status": "approved"},
                    "evidence": [
                        {
                            "source_id": "nhsa_policy",
                            "url": "https://example.com/source",
                        }
                    ],
                }
            ]
        }

        result = validate_drug_registry(
            registry,
            known_source_ids={"nhsa_policy"},
            known_page_paths={"drug.md"},
            today=date(2026, 7, 30),
        )

        self.assertIn(
            "drug_pending_without_application_year",
            {item["code"] for item in result},
        )

    def test_drug_registry_rejects_duplicate_unknown_source_and_future_date(self):
        base = {
            "drug_id": "duplicate",
            "generic_name_en": "Test",
            "generic_name_zh": "测试药",
            "drug_class": "test",
            "page_path": "missing.md",
            "review_cycle_days": 0,
            "last_verified_at": "2099-01-01",
            "china_regulatory": {"status": "wrong"},
            "china_reimbursement": {"status": "not_included"},
            "china_access": {"status": "not_routine"},
            "global_development": {"status": "phase_1"},
            "china_development": {"status": "phase_1"},
            "evidence": [
                {"source_id": "missing", "url": "javascript:bad"}
            ],
        }

        result = validate_drug_registry(
            {"drugs": [base, copy.deepcopy(base)]},
            known_source_ids={"known"},
            known_page_paths={"drug.md"},
            today=date(2026, 7, 30),
        )
        codes = {item["code"] for item in result}

        self.assertIn("duplicate_drug_id", codes)
        self.assertIn("drug_unknown_page", codes)
        self.assertIn("invalid_drug_review_cycle", codes)
        self.assertIn("future_drug_date", codes)
        self.assertIn("invalid_china_regulatory_status", codes)
        self.assertIn("drug_unknown_source", codes)
        self.assertIn("invalid_drug_evidence_url", codes)


class ImpactTests(unittest.TestCase):
    def test_maps_source_to_claims_and_pages(self):
        claims = {
            "claims": [
                {
                    "claim_id": "CLL-TREAT-START-001",
                    "source_ids": ["iwcll_2018"],
                    "page_ids": ["page_treatment", "page_observation"],
                    "risk_class": "critical",
                },
                {
                    "claim_id": "CLL-OTHER-001",
                    "source_ids": ["other"],
                    "page_ids": ["page_other"],
                    "risk_class": "standard",
                },
            ]
        }
        manifest = {
            "pages": {
                "page_treatment": {"path": "05/治疗.md", "title": "治疗"},
                "page_observation": {"path": "04/观察.md", "title": "观察"},
                "page_other": {"path": "x.md", "title": "其他"},
            }
        }

        result = analyze_impact("iwcll_2018", claims, manifest)

        self.assertEqual(result["claim_ids"], ["CLL-TREAT-START-001"])
        self.assertEqual(
            {page["page_id"] for page in result["pages"]},
            {"page_treatment", "page_observation"},
        )
        self.assertEqual(result["highest_risk"], "critical")

    def test_change_event_is_candidate_only_and_auditable(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            impact = {
                "source_id": "iwcll_2018",
                "claim_ids": ["CLL-TREAT-START-001"],
                "pages": [{"page_id": "page_treatment", "path": "05/治疗.md"}],
                "highest_risk": "critical",
            }
            now = datetime(2026, 7, 30, 12, 0, tzinfo=timezone.utc)

            event_path = create_change_event(
                source_id="iwcll_2018",
                summary="测试事件，不代表真实指南变化",
                risk=5,
                impact=impact,
                output_dir=Path(temp_dir),
                now=now,
            )
            data = json.loads(event_path.read_text(encoding="utf-8"))

            self.assertEqual(data["status"], "detected")
            self.assertTrue(data["candidate_only"])
            self.assertFalse(data["auto_publish"])
            self.assertEqual(data["source_id"], "iwcll_2018")
            self.assertEqual(data["impact"]["claim_ids"], ["CLL-TREAT-START-001"])

    def test_events_created_in_same_second_do_not_overwrite(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            impact = {
                "source_id": "iwcll_2018",
                "claim_ids": [],
                "pages": [],
                "highest_risk": "standard",
            }
            now = datetime(2026, 7, 30, 12, 0, tzinfo=timezone.utc)

            first = create_change_event(
                "iwcll_2018", "first", 1, impact, Path(temp_dir), now
            )
            second = create_change_event(
                "iwcll_2018", "second", 1, impact, Path(temp_dir), now
            )

            self.assertNotEqual(first, second)
            self.assertEqual(len(list(Path(temp_dir).glob("*.json"))), 2)

    def test_event_uuid_collision_retries_without_overwrite(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            impact = {
                "source_id": "iwcll_2018",
                "claim_ids": [],
                "pages": [],
                "highest_risk": "standard",
            }
            now = datetime(2026, 7, 30, 12, 0, tzinfo=timezone.utc)
            uuids = [
                SimpleNamespace(hex="a" * 32),
                SimpleNamespace(hex="a" * 32),
                SimpleNamespace(hex="b" * 32),
            ]

            with patch("kb_core.uuid.uuid4", side_effect=uuids):
                first = create_change_event(
                    "iwcll_2018", "first", 1, impact, Path(temp_dir), now
                )
                second = create_change_event(
                    "iwcll_2018", "second", 1, impact, Path(temp_dir), now
                )

            self.assertNotEqual(first, second)
            self.assertEqual(
                json.loads(first.read_text(encoding="utf-8"))["summary"], "first"
            )
            self.assertEqual(
                json.loads(second.read_text(encoding="utf-8"))["summary"], "second"
            )


class InteractionTests(unittest.TestCase):
    def test_next_source_prioritizes_clinical_risk_then_freshness(self):
        registry = {
            "sources": [
                {
                    "source_id": "standard_overdue",
                    "name": "Standard overdue",
                    "cadence_days": 7,
                    "clinical_risk": "standard",
                    "last_verified_at": "2026-07-01",
                },
                {
                    "source_id": "critical_never",
                    "name": "Critical never",
                    "cadence_days": 30,
                    "clinical_risk": "critical",
                    "last_verified_at": None,
                },
                {
                    "source_id": "critical_fresh",
                    "name": "Critical fresh",
                    "cadence_days": 30,
                    "clinical_risk": "critical",
                    "last_verified_at": "2026-07-29",
                },
            ]
        }

        selected = kb_core.select_next_source(
            registry, today=date(2026, 7, 30)
        )

        self.assertEqual(selected["source_id"], "critical_never")
        self.assertEqual(selected["freshness"], "never_verified")

    def test_dashboard_surfaces_next_actions_and_candidate_events(self):
        source_freshness = {
            "as_of": "2026-07-30",
            "counts": {"never_verified": 2, "fresh": 1},
            "sources": [
                {
                    "source_id": "critical_never",
                    "name": "Critical source",
                    "clinical_risk": "critical",
                    "freshness": "never_verified",
                    "last_verified_at": None,
                    "next_verification_due": None,
                },
                {
                    "source_id": "standard_never",
                    "name": "Standard source",
                    "clinical_risk": "standard",
                    "freshness": "never_verified",
                    "last_verified_at": None,
                    "next_verification_due": None,
                },
            ],
        }
        page_freshness = {
            "as_of": "2026-07-30",
            "counts": {"overdue": 1, "fresh": 3},
            "pages": [],
        }
        validation = {
            "stats": {"errors": 0, "warnings": 0},
            "errors": [],
            "warnings": [],
        }
        events = [
            {
                "event_id": "evt_1",
                "source_id": "critical_never",
                "summary": "测试变化",
                "risk_score": 4,
                "status": "detected",
            },
            {
                "event_id": "evt_malformed",
                "source_id": "critical_never",
                "summary": "风险字段被手工损坏",
                "risk_score": "not-a-number",
                "status": "detected",
            },
        ]
        for index in range(5):
            source_freshness["sources"].append(
                {
                    "source_id": f"z_critical_{index}",
                    "name": f"Extra critical {index}",
                    "clinical_risk": "critical",
                    "freshness": "never_verified",
                    "last_verified_at": None,
                    "next_verification_due": None,
                }
            )

        dashboard = kb_core.build_dashboard_data(
            page_freshness, source_freshness, validation, events
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "维护控制台.md"
            kb_core.write_maintenance_dashboard(path, dashboard)
            text = path.read_text(encoding="utf-8")

        self.assertEqual(dashboard["health"], "red")
        self.assertEqual(
            dashboard["priority_sources"][0]["source_id"], "critical_never"
        )
        self.assertIn("Critical source", text)
        self.assertEqual(dashboard["critical_action_count"], 6)
        self.assertIn("高风险或无效来源待办：6", text)
        self.assertIn("候选变化事件：2", text)
        self.assertIn("review-next", text)

    def test_record_source_review_updates_only_verified_results(self):
        registry = {
            "schema_version": "1.0",
            "sources": [
                {
                    "source_id": "source_1",
                    "name": "Source 1",
                    "last_verified_at": None,
                }
            ],
        }
        original = copy.deepcopy(registry)

        unreachable = kb_core.record_source_review(
            registry,
            "source_1",
            "unreachable",
            reviewed_on=date(2026, 7, 30),
            note="网站暂时无法访问",
        )
        unchanged = kb_core.record_source_review(
            registry,
            "source_1",
            "unchanged",
            reviewed_on=date(2026, 7, 30),
            note="已核对原文",
        )

        self.assertEqual(registry, original)
        self.assertIsNone(unreachable["sources"][0]["last_verified_at"])
        self.assertEqual(
            unreachable["sources"][0]["last_check_result"], "unreachable"
        )
        self.assertEqual(
            unchanged["sources"][0]["last_verified_at"], "2026-07-30"
        )
        with self.assertRaises(ValueError):
            kb_core.record_source_review(
                registry,
                "source_1",
                "published",
                reviewed_on=date(2026, 7, 30),
            )

    def test_change_event_bundle_writes_json_and_readable_markdown_card(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            output_dir = Path(temp_dir)
            impact = {
                "source_id": "iwcll_2018",
                "claim_ids": ["CLL-TREAT-START-001"],
                "pages": [
                    {
                        "page_id": "page_treatment",
                        "path": "05_需要治疗时/哪些情况需要开始治疗.md",
                        "title": "哪些情况需要开始治疗",
                        "status": "draft",
                    }
                ],
                "highest_risk": "critical",
            }
            source = {
                "source_id": "iwcll_2018",
                "name": "iwCLL guideline",
                "url": "https://example.com/iwcll",
            }
            now = datetime(2026, 7, 30, 12, 0, tzinfo=timezone.utc)

            bundle = kb_core.create_change_event_bundle(
                source=source,
                summary="治疗启动标准可能发生变化",
                risk=5,
                impact=impact,
                output_dir=output_dir,
                now=now,
            )
            event = json.loads(bundle["json"].read_text(encoding="utf-8"))
            card = bundle["markdown"].read_text(encoding="utf-8")

            self.assertTrue(bundle["json"].exists())
            self.assertTrue(bundle["markdown"].exists())
            self.assertIn(event["event_id"], card)
            self.assertIn("iwCLL guideline", card)
            self.assertIn("CLL-TREAT-START-001", card)
            self.assertIn(
                "[[05_需要治疗时/哪些情况需要开始治疗|哪些情况需要开始治疗]]",
                card,
            )
            self.assertIn("不得自动发布", card)


class CommandInteractionTests(unittest.TestCase):
    def test_parser_exposes_dashboard_review_and_guide_commands(self):
        parser = kb_maintain.build_parser()

        self.assertEqual(
            parser.parse_args(["dashboard"]).command, "dashboard"
        )
        self.assertEqual(
            parser.parse_args(["guide"]).command, "guide"
        )
        review_args = parser.parse_args(
            [
                "review-source",
                "source_1",
                "--result",
                "unchanged",
                "--summary",
                "已核实原文",
                "--date",
                "2026-07-30",
            ]
        )
        self.assertEqual(review_args.command, "review-source")
        self.assertEqual(review_args.source_id, "source_1")
        self.assertEqual(review_args.result, "unchanged")

    def test_review_source_command_persists_verified_result(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            registry_dir = Path(temp_dir) / "registry"
            registry_dir.mkdir()
            source_path = registry_dir / "sources.json"
            source_path.write_text(
                json.dumps(
                    {
                        "schema_version": "1.0",
                        "last_updated": "2026-07-01",
                        "sources": [
                            {
                                "source_id": "source_1",
                                "name": "Source 1",
                                "url": "https://example.com",
                                "cadence_days": 7,
                                "clinical_risk": "important",
                                "access_method": "public_web",
                                "last_verified_at": None,
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )

            with patch.object(kb_maintain, "REGISTRY_DIR", registry_dir):
                result = kb_maintain.command_review_source(
                    source_id="source_1",
                    result="unchanged",
                    summary="已核实原文，没有实质变化",
                    risk=None,
                    reviewed_on=date(2026, 7, 30),
                )

            updated = json.loads(source_path.read_text(encoding="utf-8"))

        self.assertEqual(result, 0)
        self.assertEqual(
            updated["sources"][0]["last_verified_at"], "2026-07-30"
        )
        self.assertEqual(
            updated["sources"][0]["last_check_result"], "unchanged"
        )


class ReadmeEvidenceContractTests(unittest.TestCase):
    def test_root_readme_explains_source_authority_and_freshness(self):
        root = Path(__file__).resolve().parents[3]
        readme = (root / "README.md").read_text(encoding="utf-8")

        self.assertIn("## 数据来源、可靠性与时效性", readme)
        for source_type in (
            "国际指南",
            "中国指南",
            "监管机构",
            "临床试验",
            "系统评价",
            "患者教育",
        ):
            self.assertIn(source_type, readme)

        for status_term in (
            "evidence_cutoff",
            "last_verified_at",
            "never_verified",
            "scaffold",
            "draft_requires_clinical_review",
        ):
            self.assertIn(status_term, readme)

        self.assertIn("page_id → claim_id → source_id", readme)
        self.assertIn("不能替代血液科医生", readme)
        self.assertIn("cll_kb.py\" status", readme)


if __name__ == "__main__":
    unittest.main()
