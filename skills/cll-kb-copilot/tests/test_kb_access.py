from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch


SCRIPT_DIR = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

from kb_access import (  # noqa: E402
    MAINTENANCE_ACTIONS,
    KnowledgeBaseDataError,
    build_maintenance_command,
    drug_status_snapshot,
    find_kb_root,
    manual_update_plan,
    maintenance_snapshot,
    search_pages,
    trace_evidence,
)


class KnowledgeBaseAccessTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tempdir.name) / "CLL-Knowledge-Base"
        self.automation = self.root / "90_维护管理" / "automation"
        (self.automation / "registry").mkdir(parents=True)
        (self.automation / "state").mkdir(parents=True)
        (self.automation / "scripts").mkdir(parents=True)
        (self.root / "README.md").write_text("# CLL知识库\n", encoding="utf-8")
        (self.automation / "scripts" / "kb_maintain.py").write_text(
            "print('placeholder')\n",
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def write_json(self, relative_path: str, data: object) -> None:
        path = self.automation / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def test_find_kb_root_accepts_explicit_path(self) -> None:
        self.assertEqual(find_kb_root(explicit=self.root), self.root.resolve())

    def test_find_kb_root_uses_environment_override(self) -> None:
        with patch.dict(os.environ, {"CLL_KB_ROOT": str(self.root)}):
            self.assertEqual(
                find_kb_root(start=Path(self.tempdir.name)),
                self.root.resolve(),
            )

    def test_find_kb_root_discovers_named_child(self) -> None:
        nested = Path(self.tempdir.name) / "workspace" / "nested"
        nested.mkdir(parents=True)
        discovered = Path(self.tempdir.name) / "workspace" / "CLL-Knowledge-Base"
        discovered.mkdir()
        (discovered / "README.md").write_text("# CLL\n", encoding="utf-8")
        (discovered / "90_维护管理" / "automation").mkdir(parents=True)
        self.assertEqual(find_kb_root(start=nested), discovered.resolve())

    def test_search_pages_ranks_title_and_filters_audience(self) -> None:
        watch_page = self.root / "04_观察等待" / "为什么不马上治疗.md"
        doctor_page = self.root / "20_医生参考" / "治疗选择.md"
        watch_page.parent.mkdir(parents=True)
        doctor_page.parent.mkdir(parents=True)
        watch_page.write_text(
            "# 为什么不马上治疗\n观察等待不是放弃治疗。\n",
            encoding="utf-8",
        )
        doctor_page.write_text("# 治疗选择\n观察等待。\n", encoding="utf-8")
        self.write_json(
            "state/content-manifest.json",
            {
                "pages": {
                    "page_patient": {
                        "path": "04_观察等待/为什么不马上治疗.md",
                        "title": "为什么不马上治疗",
                        "status": "draft_requires_clinical_review",
                        "audience": ["patient", "clinician"],
                        "source_ids": ["iwcll_2018"],
                        "claim_ids": ["CLL-OBS-001"],
                    },
                    "page_doctor": {
                        "path": "20_医生参考/治疗选择.md",
                        "title": "治疗选择",
                        "status": "scaffold",
                        "audience": ["clinician"],
                        "source_ids": [],
                        "claim_ids": [],
                    },
                }
            },
        )

        results = search_pages(
            self.root,
            "为什么 观察等待",
            audience="patient",
            limit=5,
        )

        self.assertEqual([item["page_id"] for item in results], ["page_patient"])
        self.assertEqual(results[0]["status"], "draft_requires_clinical_review")
        self.assertIn("观察等待不是放弃治疗", results[0]["snippet"])

    def test_search_pages_prefers_content_page_over_scaffold(self) -> None:
        scaffold = self.root / "04_观察等待" / "README.md"
        content = self.root / "04_观察等待" / "为什么不马上治疗.md"
        scaffold.parent.mkdir(parents=True)
        scaffold.write_text("# 观察等待\n- [ ] 为什么不马上治疗\n", encoding="utf-8")
        content.write_text(
            "# 为什么不马上治疗\n观察等待是标准管理。\n",
            encoding="utf-8",
        )
        self.write_json(
            "state/content-manifest.json",
            {
                "pages": {
                    "page_scaffold": {
                        "path": "04_观察等待/README.md",
                        "title": "观察等待",
                        "status": "scaffold",
                        "audience": ["patient"],
                    },
                    "page_content": {
                        "path": "04_观察等待/为什么不马上治疗.md",
                        "title": "为什么不马上治疗",
                        "status": "draft_requires_clinical_review",
                        "audience": ["patient"],
                    },
                }
            },
        )

        results = search_pages(self.root, "观察等待", audience="patient")

        self.assertEqual(results[0]["page_id"], "page_content")

    def test_search_pages_uses_current_frontmatter_over_stale_manifest(self) -> None:
        page = self.root / "05_需要治疗时" / "治疗方案.md"
        page.parent.mkdir(parents=True)
        page.write_text(
            "---\n"
            "page_id: page_treatment\n"
            "title: 治疗方案\n"
            "status: scaffold\n"
            "audience: [patient, clinician]\n"
            "source_ids: []\n"
            "claim_ids: []\n"
            "---\n"
            "# 治疗方案\n"
            "TP53相关内容尚待完善。\n",
            encoding="utf-8",
        )
        self.write_json(
            "state/content-manifest.json",
            {
                "pages": {
                    "page_treatment": {
                        "path": "05_需要治疗时/治疗方案.md",
                        "title": "旧标题",
                        "status": "reviewed",
                        "audience": ["patient"],
                        "source_ids": ["stale_source"],
                        "claim_ids": ["STALE-CLAIM"],
                    }
                }
            },
        )

        result = search_pages(self.root, "TP53", audience="patient")[0]

        self.assertEqual(result["title"], "治疗方案")
        self.assertEqual(result["status"], "scaffold")
        self.assertEqual(result["source_ids"], [])
        self.assertEqual(result["claim_ids"], [])

    def test_search_pages_excludes_personal_data_without_reading_body(self) -> None:
        public_page = self.root / "01_初识CLL" / "定义.md"
        personal_page = self.root / "00_导航" / "我的CLL情况.md"
        public_page.parent.mkdir(parents=True)
        personal_page.parent.mkdir(parents=True)
        public_page.write_text(
            "---\npage_id: page_public\ntitle: CLL定义\n"
            "audience: [patient]\npersonal_data: false\n---\n"
            "# CLL定义\n公开内容。\n",
            encoding="utf-8",
        )
        personal_page.write_text(
            "---\npage_id: page_personal\ntitle: 我的CLL情况\n"
            "audience: [patient]\npersonal_data: true\n---\n"
            "# 我的CLL情况\nUNIQUE_PRIVATE_TOKEN\n",
            encoding="utf-8",
        )
        self.write_json(
            "state/content-manifest.json",
            {
                "pages": {
                    "page_public": {
                        "path": "01_初识CLL/定义.md",
                        "title": "CLL定义",
                    },
                    "page_personal": {
                        "path": "00_导航/我的CLL情况.md",
                        "title": "我的CLL情况",
                    },
                }
            },
        )
        original_read_text = Path.read_text

        def guarded_read_text(path: Path, *args: object, **kwargs: object) -> str:
            if path == personal_page:
                raise AssertionError("ordinary search read the personal body")
            return original_read_text(path, *args, **kwargs)

        with patch.object(Path, "read_text", guarded_read_text):
            results = search_pages(self.root, "UNIQUE_PRIVATE_TOKEN")

        self.assertEqual(results, [])

    def test_search_pages_includes_personal_data_only_when_explicit(self) -> None:
        personal_page = self.root / "00_导航" / "我的CLL情况.md"
        personal_page.parent.mkdir(parents=True)
        personal_page.write_text(
            "---\npage_id: page_personal\ntitle: 我的CLL情况\n"
            "audience: [patient]\npersonal_data: true\n---\n"
            "# 我的CLL情况\nUNIQUE_PRIVATE_TOKEN\n",
            encoding="utf-8",
        )
        self.write_json(
            "state/content-manifest.json",
            {
                "pages": {
                    "page_personal": {
                        "path": "00_导航/我的CLL情况.md",
                        "title": "我的CLL情况",
                    }
                }
            },
        )

        results = search_pages(
            self.root,
            "UNIQUE_PRIVATE_TOKEN",
            include_personal=True,
        )

        self.assertEqual([item["page_id"] for item in results], ["page_personal"])

    def test_search_pages_prefers_evidence_mapped_clinical_page(self) -> None:
        navigation = self.root / "README.md"
        clinical = self.root / "05_需要治疗时" / "TP53治疗框架.md"
        clinical.parent.mkdir(parents=True)
        navigation.write_text(
            "---\npage_id: page_nav\ntitle: TP53治疗方案导航\n"
            "status: active\naudience: [clinician]\n---\n"
            "# TP53治疗方案导航\nTP53治疗方案。\n",
            encoding="utf-8",
        )
        clinical.write_text(
            "---\npage_id: page_clinical\ntitle: TP53治疗框架\n"
            "status: draft_requires_clinical_review\n"
            "audience: [clinician]\n"
            "source_ids: [source_guideline]\n"
            "claim_ids: [CLL-TP53-001]\n---\n"
            "# TP53治疗框架\nTP53治疗方案需要结合治疗指征。\n",
            encoding="utf-8",
        )
        self.write_json(
            "state/content-manifest.json",
            {
                "pages": {
                    "page_nav": {
                        "path": "README.md",
                        "title": "TP53治疗方案导航",
                    },
                    "page_clinical": {
                        "path": "05_需要治疗时/TP53治疗框架.md",
                        "title": "TP53治疗框架",
                    },
                }
            },
        )

        results = search_pages(self.root, "TP53 治疗方案", audience="clinician")

        self.assertEqual(results[0]["page_id"], "page_clinical")

    def test_trace_evidence_joins_page_claim_and_source(self) -> None:
        page = self.root / "05_需要治疗时" / "哪些情况需要开始治疗.md"
        page.parent.mkdir(parents=True)
        page.write_text(
            "---\npage_id: page_x\ntitle: 哪些情况需要开始治疗\n"
            "status: draft_requires_clinical_review\n"
            "source_ids: [iwcll_2018]\n"
            "claim_ids: [CLL-TREAT-START-001]\n---\n"
            "# 哪些情况需要开始治疗\n",
            encoding="utf-8",
        )
        self.write_json(
            "state/content-manifest.json",
            {
                "pages": {
                    "page_x": {
                        "path": "05_需要治疗时/哪些情况需要开始治疗.md",
                        "title": "哪些情况需要开始治疗",
                        "status": "draft_requires_clinical_review",
                        "source_ids": ["iwcll_2018"],
                        "claim_ids": ["CLL-TREAT-START-001"],
                    }
                }
            },
        )
        self.write_json(
            "registry/claims.json",
            {
                "claims": [
                    {
                        "claim_id": "CLL-TREAT-START-001",
                        "summary": "Only treat active disease.",
                        "source_ids": ["iwcll_2018"],
                        "page_ids": ["page_x"],
                    }
                ]
            },
        )
        self.write_json(
            "registry/sources.json",
            {
                "sources": [
                    {
                        "source_id": "iwcll_2018",
                        "name": "iwCLL",
                        "clinical_risk": "critical",
                        "last_verified_at": "2026-07-30",
                        "cadence_days": 30,
                    }
                ]
            },
        )

        result = trace_evidence(
            self.root,
            "page_x",
            today=date(2026, 7, 30),
        )

        self.assertEqual(result["pages"][0]["page_id"], "page_x")
        self.assertEqual(
            result["claims"][0]["claim_id"],
            "CLL-TREAT-START-001",
        )
        self.assertEqual(result["sources"][0]["source_id"], "iwcll_2018")
        self.assertEqual(result["sources"][0]["freshness"], "fresh")
        self.assertEqual(
            result["sources"][0]["next_verification_due"],
            "2026-08-29",
        )
        self.assertEqual(result["missing"], [])

    def test_trace_evidence_does_not_expand_through_shared_source(self) -> None:
        self.write_json(
            "state/content-manifest.json",
            {
                "pages": {
                    "page_treatment": {
                        "path": "05_需要治疗时/治疗指征.md",
                        "title": "治疗指征",
                        "source_ids": ["iwcll_2018"],
                        "claim_ids": ["CLL-TREAT-START-001"],
                    },
                    "page_definition": {
                        "path": "01_初识CLL/定义.md",
                        "title": "定义",
                        "source_ids": ["iwcll_2018"],
                        "claim_ids": ["CLL-DEF-001"],
                    },
                }
            },
        )
        for relative in ("05_需要治疗时/治疗指征.md", "01_初识CLL/定义.md"):
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"# {path.stem}\n", encoding="utf-8")
        self.write_json(
            "registry/claims.json",
            {
                "claims": [
                    {
                        "claim_id": "CLL-TREAT-START-001",
                        "source_ids": ["iwcll_2018"],
                        "page_ids": ["page_treatment"],
                    },
                    {
                        "claim_id": "CLL-DEF-001",
                        "source_ids": ["iwcll_2018"],
                        "page_ids": ["page_definition"],
                    },
                ]
            },
        )
        self.write_json(
            "registry/sources.json",
            {
                "sources": [
                    {"source_id": "iwcll_2018", "name": "iwCLL"}
                ]
            },
        )

        result = trace_evidence(self.root, "CLL-TREAT-START-001")

        self.assertEqual(
            [item["claim_id"] for item in result["claims"]],
            ["CLL-TREAT-START-001"],
        )
        self.assertEqual(
            [item["page_id"] for item in result["pages"]],
            ["page_treatment"],
        )

    def test_trace_evidence_uses_current_page_mappings_over_manifest(self) -> None:
        page = self.root / "05_需要治疗时" / "当前映射.md"
        page.parent.mkdir(parents=True)
        page.write_text(
            "---\npage_id: page_current\ntitle: 当前映射\n"
            "source_ids: [source_current]\n"
            "claim_ids: [CLAIM-CURRENT]\n---\n"
            "# 当前映射\n",
            encoding="utf-8",
        )
        self.write_json(
            "state/content-manifest.json",
            {
                "pages": {
                    "page_current": {
                        "path": "05_需要治疗时/当前映射.md",
                        "title": "旧映射",
                        "source_ids": ["source_stale"],
                        "claim_ids": ["CLAIM-STALE"],
                    }
                }
            },
        )
        self.write_json(
            "registry/claims.json",
            {
                "claims": [
                    {
                        "claim_id": "CLAIM-CURRENT",
                        "source_ids": ["source_current"],
                        "page_ids": ["page_current"],
                    },
                    {
                        "claim_id": "CLAIM-STALE",
                        "source_ids": ["source_stale"],
                        "page_ids": ["page_current"],
                    },
                ]
            },
        )
        self.write_json(
            "registry/sources.json",
            {
                "sources": [
                    {
                        "source_id": "source_current",
                        "cadence_days": 30,
                        "last_verified_at": "2026-07-01",
                    },
                    {
                        "source_id": "source_stale",
                        "cadence_days": 30,
                        "last_verified_at": "2026-07-01",
                    },
                ]
            },
        )

        result = trace_evidence(
            self.root,
            "page_current",
            today=date(2026, 7, 30),
        )

        self.assertEqual(
            [item["claim_id"] for item in result["claims"]],
            ["CLAIM-CURRENT"],
        )
        self.assertEqual(
            [item["source_id"] for item in result["sources"]],
            ["source_current"],
        )

    def test_maintenance_snapshot_selects_risk_first_source(self) -> None:
        self.write_json(
            "registry/sources.json",
            {
                "sources": [
                    {
                        "source_id": "standard_overdue",
                        "name": "Standard",
                        "clinical_risk": "standard",
                        "cadence_days": 7,
                        "last_verified_at": "2026-07-01",
                    },
                    {
                        "source_id": "ema_medicines",
                        "name": "EMA",
                        "clinical_risk": "critical",
                        "cadence_days": 7,
                        "last_verified_at": None,
                    },
                    {
                        "source_id": "fda_drug_labels",
                        "name": "FDA",
                        "clinical_risk": "critical",
                        "cadence_days": 7,
                        "last_verified_at": None,
                    },
                ]
            },
        )
        self.write_json(
            "state/last-validation.json",
            {"stats": {"markdown_files": 44, "errors": 0, "warnings": 0}},
        )

        snapshot = maintenance_snapshot(self.root, today=date(2026, 7, 30))

        self.assertEqual(snapshot["next_source"]["source_id"], "ema_medicines")
        self.assertEqual(snapshot["next_source"]["freshness"], "never_verified")
        self.assertEqual(snapshot["validation"]["errors"], 0)
        self.assertEqual(
            snapshot["review_clock_rule"],
            {
                "updates_last_verified_at": ["unchanged", "changed"],
                "does_not_update_last_verified_at": [
                    "unreachable",
                    "deferred",
                ],
            },
        )

    def test_drug_status_keeps_approval_reimbursement_and_access_separate(self) -> None:
        self.write_json(
            "registry/drugs.json",
            {
                "drugs": [
                    {
                        "drug_id": "pirtobrutinib",
                        "generic_name_en": "Pirtobrutinib",
                        "generic_name_zh": "匹妥布替尼",
                        "aliases": ["LOXO-305"],
                        "last_verified_at": "2026-07-30",
                        "review_cycle_days": 14,
                        "china_regulatory": {"status": "approved_cll"},
                        "china_reimbursement": {
                            "status": "application_pending"
                        },
                        "china_access": {"status": "restricted"},
                        "global_development": {"status": "approved"},
                        "china_development": {"status": "approved"},
                    }
                ]
            },
        )

        result = drug_status_snapshot(
            self.root, "LOXO-305", today=date(2026, 7, 30)
        )

        self.assertEqual(result["count"], 1)
        drug = result["drugs"][0]
        self.assertEqual(drug["china_regulatory"]["status"], "approved_cll")
        self.assertEqual(
            drug["china_reimbursement"]["status"], "application_pending"
        )
        self.assertTrue(result["semantics"]["application_is_not_inclusion"])

    def test_manual_update_plan_is_read_only_and_has_completion_gate(self) -> None:
        self.write_json(
            "registry/sources.json",
            {
                "sources": [
                    {
                        "source_id": "ema_medicines",
                        "name": "EMA",
                        "jurisdiction": "EU",
                        "clinical_risk": "critical",
                        "cadence_days": 7,
                        "last_verified_at": None,
                        "access_method": "web",
                        "url": "https://example.test/ema",
                    }
                ]
            },
        )
        self.write_json(
            "registry/drugs.json",
            {
                "drugs": [
                    {
                        "drug_id": "drug_x",
                        "generic_name_en": "Drug X",
                        "generic_name_zh": "药物X",
                        "aliases": [],
                        "last_verified_at": "2026-07-01",
                        "review_cycle_days": 7,
                        "china_regulatory": {"status": "needs_verification"},
                        "china_reimbursement": {"status": "needs_verification"},
                        "china_access": {"status": "needs_verification"},
                        "global_development": {"status": "phase_1"},
                        "china_development": {"status": "phase_1"},
                    }
                ]
            },
        )
        self.write_json(
            "state/last-validation.json",
            {"stats": {"markdown_files": 48, "errors": 0, "warnings": 0}},
        )

        plan = manual_update_plan(self.root, today=date(2026, 8, 4))

        self.assertFalse(plan["writes_state"])
        self.assertTrue(plan["preflight"]["can_proceed"])
        self.assertEqual(
            plan["queues"]["sources"][0]["source_id"],
            "ema_medicines",
        )
        self.assertEqual(plan["queues"]["drugs"][0]["drug_id"], "drug_x")
        self.assertIn(
            "clinical_trial_registry_changes",
            plan["discovery_lanes"],
        )
        self.assertIn(
            "auto-publish medical conclusions",
            plan["authorization"]["does_not_permit"],
        )
        self.assertIn(
            "validation finishes with zero errors",
            plan["completion_gate"],
        )
        self.assertEqual(
            plan["report"]["target_pattern"],
            "90_维护管理/更新记录/2026-08-04-CLL知识库更新.md",
        )
        self.assertIn(
            "manual_judgment_required",
            plan["automation_learning_fields"],
        )

    def test_build_maintenance_command_marks_write_actions(self) -> None:
        read_only = build_maintenance_command(
            self.root,
            "impact",
            source_id="ema_medicines",
        )
        write_action = build_maintenance_command(
            self.root,
            "event",
            source_id="ema_medicines",
            summary="verified change",
            risk=5,
        )

        self.assertFalse(read_only["writes_state"])
        self.assertEqual(read_only["argv"][-2:], ["impact", "ema_medicines"])
        self.assertTrue(write_action["writes_state"])
        self.assertIn("candidate_only=true", write_action["safety_notes"])
        self.assertIn("auto_publish=false", write_action["safety_notes"])

    def test_all_maintenance_actions_have_explicit_write_flags(self) -> None:
        for action in sorted(MAINTENANCE_ACTIONS):
            kwargs: dict[str, object] = {}
            if action in {"impact", "event", "review-source"}:
                kwargs["source_id"] = "source_x"
            if action == "event":
                kwargs["summary"] = "verified change"
                kwargs["risk"] = 3
            result = build_maintenance_command(self.root, action, **kwargs)
            self.assertEqual(result["writes_state"], action != "impact")
            self.assertEqual(
                result["requires_explicit_user_intent"],
                action != "impact",
            )

    def test_missing_manifest_fails_closed(self) -> None:
        with self.assertRaises(KnowledgeBaseDataError):
            search_pages(self.root, "CLL")

    def test_malformed_registry_fails_closed(self) -> None:
        sources_path = self.automation / "registry" / "sources.json"
        sources_path.write_text("{not valid json", encoding="utf-8")
        self.write_json(
            "state/last-validation.json",
            {"stats": {"markdown_files": 1, "errors": 0, "warnings": 0}},
        )

        with self.assertRaises(KnowledgeBaseDataError):
            maintenance_snapshot(self.root)

    def test_trace_fails_closed_when_claims_registry_is_missing(self) -> None:
        self.write_json("state/content-manifest.json", {"pages": {}})
        self.write_json("registry/sources.json", {"sources": []})

        with self.assertRaises(KnowledgeBaseDataError):
            trace_evidence(self.root, "CLL-UNKNOWN")

    def test_trace_fails_closed_for_unclosed_page_frontmatter(self) -> None:
        page = self.root / "05_需要治疗时" / "损坏页面.md"
        page.parent.mkdir(parents=True)
        page.write_text(
            "---\npage_id: page_broken\nstatus: scaffold\n"
            "# 缺少frontmatter闭合标记\n",
            encoding="utf-8",
        )
        self.write_json(
            "state/content-manifest.json",
            {
                "pages": {
                    "page_broken": {
                        "path": "05_需要治疗时/损坏页面.md",
                        "title": "旧清单标题",
                        "status": "reviewed",
                    }
                }
            },
        )
        self.write_json("registry/claims.json", {"claims": []})
        self.write_json("registry/sources.json", {"sources": []})

        with self.assertRaises(KnowledgeBaseDataError):
            trace_evidence(self.root, "page_broken")

    def test_cli_reports_structured_error_and_nonzero_exit(self) -> None:
        (self.automation / "registry" / "sources.json").write_text(
            "{broken",
            encoding="utf-8",
        )
        self.write_json(
            "state/last-validation.json",
            {"stats": {"markdown_files": 1, "errors": 0, "warnings": 0}},
        )
        cli = SCRIPT_DIR / "cll_kb.py"

        completed = subprocess.run(
            [
                sys.executable,
                str(cli),
                "--kb-root",
                str(self.root),
                "status",
            ],
            capture_output=True,
            check=False,
            text=True,
        )

        self.assertEqual(completed.returncode, 2)
        error = json.loads(completed.stderr)
        self.assertEqual(error["type"], "knowledge_base_data_error")
        self.assertIn("sources registry", error["error"])
        self.assertNotIn("Traceback", completed.stderr)


if __name__ == "__main__":
    unittest.main()
