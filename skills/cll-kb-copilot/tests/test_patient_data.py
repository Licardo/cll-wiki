from __future__ import annotations

import hashlib
import json
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


SKILL_ROOT = Path(__file__).resolve().parents[1]
CLI = SKILL_ROOT / "scripts" / "cll_kb.py"
SCRIPT_DIR = SKILL_ROOT / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

from patient_data import (  # noqa: E402
    PatientDataError,
    initialize_patient_store,
    store_record,
)


class PersonalCaseCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.workspace = Path(self.tempdir.name).resolve()
        self.kb_root = self.workspace / "CLL-Knowledge-Base"
        self.patient_root = self.workspace / "CLL-Patient-Data"
        (self.kb_root / "90_维护管理" / "automation").mkdir(parents=True)
        (self.kb_root / "README.md").write_text("# CLL\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def run_cli(
        self,
        *args: str,
        patient_root: Path | None = None,
        expect: int = 0,
    ) -> tuple[dict[str, object], subprocess.CompletedProcess[str]]:
        command = [
            sys.executable,
            str(CLI),
            "--kb-root",
            str(self.kb_root),
        ]
        if patient_root is not None:
            command.extend(["--patient-root", str(patient_root)])
        command.extend(args)
        completed = subprocess.run(
            command,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(
            completed.returncode,
            expect,
            msg=f"stdout={completed.stdout}\nstderr={completed.stderr}",
        )
        stream = completed.stdout if expect == 0 else completed.stderr
        try:
            result = json.loads(stream)
        except json.JSONDecodeError:
            result = {"type": "unstructured_error", "error": stream}
        return result, completed

    def init_case(self) -> dict[str, object]:
        result, _ = self.run_cli(
            "case-init",
            "--apply",
            patient_root=self.patient_root,
        )
        return result

    def test_case_init_defaults_to_sibling_and_preview_does_not_write(self) -> None:
        result, _ = self.run_cli("case-init")

        self.assertEqual(
            Path(str(result["patient_root"])),
            (self.workspace / "CLL-Patient-Data").resolve(),
        )
        self.assertFalse(result["apply"])
        self.assertFalse((self.workspace / "CLL-Patient-Data").exists())

    def test_case_init_apply_creates_complete_private_layout(self) -> None:
        result = self.init_case()

        self.assertTrue(result["apply"])
        self.assertEqual(
            {
                path.relative_to(self.patient_root).as_posix()
                for path in self.patient_root.rglob("*")
                if path.is_file()
            },
            {
                "profile.json",
                "records/labs.ndjson",
                "records/symptoms.ndjson",
                "records/medications.ndjson",
                "records/events.ndjson",
                "documents/index.ndjson",
            },
        )
        profile = json.loads(
            (self.patient_root / "profile.json").read_text(encoding="utf-8")
        )
        self.assertEqual(profile["schema_version"], "1.0")
        self.assertEqual(profile["case_id"], "personal")
        self.assertNotIn("name", profile)
        self.assertEqual(
            stat.S_IMODE(self.patient_root.stat().st_mode),
            0o700,
        )
        self.assertEqual(
            stat.S_IMODE(
                (self.patient_root / "profile.json").stat().st_mode
            ),
            0o600,
        )

    def test_case_root_inside_medical_knowledge_base_is_rejected(self) -> None:
        result, completed = self.run_cli(
            "case-init",
            "--apply",
            patient_root=self.kb_root / "private",
            expect=2,
        )

        self.assertEqual(result["type"], "patient_data_error")
        self.assertIn("outside", str(result["error"]).lower())
        self.assertNotIn("Traceback", completed.stderr)

    def test_case_insensitive_knowledge_base_alias_is_rejected(self) -> None:
        case_variant = (
            self.kb_root.parent
            / self.kb_root.name.swapcase()
            / "private-case"
        )

        result, completed = self.run_cli(
            "case-init",
            patient_root=case_variant,
            expect=2,
        )

        self.assertEqual(result["type"], "patient_data_error")
        self.assertIn("knowledge base", str(result["error"]).lower())
        self.assertNotIn("Traceback", completed.stderr)

    def test_case_root_or_parent_symlink_is_rejected_lexically(self) -> None:
        real_root = self.workspace / "real-patient"
        link_root = self.workspace / "patient-link"
        link_root.symlink_to(real_root, target_is_directory=True)

        linked, completed = self.run_cli(
            "case-init",
            "--apply",
            patient_root=link_root,
            expect=2,
        )

        self.assertEqual(linked["type"], "patient_data_error")
        self.assertIn("symlink", str(linked["error"]).lower())
        self.assertFalse((real_root / "profile.json").exists())
        self.assertNotIn("Traceback", completed.stderr)

        real_parent = self.workspace / "real-parent"
        real_parent.mkdir()
        linked_parent = self.workspace / "linked-parent"
        linked_parent.symlink_to(real_parent, target_is_directory=True)
        parent_result, _ = self.run_cli(
            "case-init",
            "--apply",
            patient_root=linked_parent / "case",
            expect=2,
        )
        self.assertEqual(parent_result["type"], "patient_data_error")
        self.assertIn("symlink", str(parent_result["error"]).lower())

    def test_case_init_rejects_file_root_with_structured_error(self) -> None:
        file_root = self.workspace / "patient-data-file"
        file_root.write_text("not a directory", encoding="utf-8")

        result, completed = self.run_cli(
            "case-init",
            "--apply",
            patient_root=file_root,
            expect=2,
        )

        self.assertEqual(result["type"], "patient_data_error")
        self.assertIn("directory", str(result["error"]).lower())
        self.assertNotIn("Traceback", completed.stderr)

    def test_case_init_recovers_only_a_recognized_partial_layout(self) -> None:
        (self.patient_root / "records").mkdir(parents=True)
        (self.patient_root / "profile.json").write_text(
            json.dumps(
                {
                    "schema_version": "1.0",
                    "case_id": "personal",
                    "data_class": "private_personal_health_information",
                    "medical_knowledge_source": False,
                }
            )
            + "\n",
            encoding="utf-8",
        )
        (self.patient_root / "records" / "labs.ndjson").write_text(
            "",
            encoding="utf-8",
        )

        result, _ = self.run_cli(
            "case-init",
            "--apply",
            patient_root=self.patient_root,
        )

        self.assertTrue(result["recovered"])
        self.assertTrue(
            (self.patient_root / "documents" / "index.ndjson").is_file()
        )
        self.assertTrue(
            (self.patient_root / "records" / "events.ndjson").is_file()
        )

    def test_case_init_deep_validates_complete_and_partial_layouts(self) -> None:
        self.init_case()
        invalid = {
            "schema_version": "1.0",
            "record_id": "lab_forged",
            "record_type": "lab",
            "date": "2026-07-30",
            "test": "platelets",
            "value": 150.0,
            "unit": "g/L",
            "source": {"kind": "lab_report", "reference": "report"},
            "created_at": "2026-07-30T10:00:00+08:00",
        }
        labs = self.patient_root / "records" / "labs.ndjson"
        labs.write_text(
            json.dumps(invalid, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

        complete, _ = self.run_cli(
            "case-init",
            "--apply",
            patient_root=self.patient_root,
            expect=2,
        )
        self.assertEqual(complete["type"], "patient_data_error")
        self.assertIn("unit", str(complete["error"]).lower())

        partial_root = self.workspace / "partial-patient"
        (partial_root / "records").mkdir(parents=True)
        (partial_root / "profile.json").write_text(
            json.dumps(
                {
                    "schema_version": "1.0",
                    "case_id": "personal",
                    "data_class": "private_personal_health_information",
                    "medical_knowledge_source": False,
                }
            )
            + "\n",
            encoding="utf-8",
        )
        (partial_root / "records" / "labs.ndjson").write_text(
            json.dumps(invalid, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        partial, _ = self.run_cli(
            "case-init",
            "--apply",
            patient_root=partial_root,
            expect=2,
        )
        self.assertEqual(partial["type"], "patient_data_error")
        self.assertIn("unit", str(partial["error"]).lower())

    def test_case_init_rejects_unknown_files_and_repairs_permissions(self) -> None:
        self.init_case()
        unknown = self.patient_root / "unknown.txt"
        unknown.write_text("unexpected", encoding="utf-8")

        rejected, _ = self.run_cli(
            "case-init",
            "--apply",
            patient_root=self.patient_root,
            expect=2,
        )
        self.assertEqual(rejected["type"], "patient_data_error")
        self.assertIn("unknown", str(rejected["error"]).lower())
        unknown.unlink()

        self.patient_root.chmod(0o755)
        (self.patient_root / "records").chmod(0o755)
        (self.patient_root / "profile.json").chmod(0o644)
        preview, _ = self.run_cli(
            "case-init",
            patient_root=self.patient_root,
        )
        self.assertGreaterEqual(len(preview["permission_changes"]), 3)
        self.assertEqual(
            stat.S_IMODE(self.patient_root.stat().st_mode),
            0o755,
        )

        applied, _ = self.run_cli(
            "case-init",
            "--apply",
            patient_root=self.patient_root,
        )
        self.assertTrue(applied["permissions_fixed"])
        self.assertEqual(
            stat.S_IMODE(self.patient_root.stat().st_mode),
            0o700,
        )
        self.assertEqual(
            stat.S_IMODE(
                (self.patient_root / "profile.json").stat().st_mode
            ),
            0o600,
        )

    def test_store_record_rejects_forged_public_input(self) -> None:
        self.init_case()
        forged = {
            "schema_version": "1.0",
            "record_id": "lab_forged",
            "record_type": "lab",
            "date": "2026-07-30",
            "test": "platelets",
            "value": 150.0,
            "unit": "g/L",
            "source": {"kind": "lab_report", "reference": "report"},
            "created_at": "2026-07-30T10:00:00+08:00",
        }

        with self.assertRaises(PatientDataError):
            store_record(self.patient_root, forged, apply=True)

        self.assertEqual(
            (self.patient_root / "records" / "labs.ndjson").read_text(
                encoding="utf-8"
            ),
            "",
        )

    def test_patient_filesystem_oserror_is_wrapped(self) -> None:
        root = self.workspace / "oserror-patient"
        root.mkdir()
        original_iterdir = Path.iterdir

        def failing_iterdir(path: Path):
            if path == root:
                raise OSError("synthetic filesystem failure")
            return original_iterdir(path)

        with patch.object(Path, "iterdir", failing_iterdir):
            try:
                initialize_patient_store(root, apply=True)
            except PatientDataError as exc:
                error = exc
            except OSError as exc:
                self.fail(f"raw OSError escaped patient layer: {exc}")
            else:
                self.fail("expected PatientDataError")

        self.assertIn("filesystem", str(error).lower())

    def test_lab_preview_apply_unit_validation_and_duplicate_rejection(self) -> None:
        self.init_case()
        args = (
            "case-add-lab",
            "--date",
            "2026-07-30",
            "--test",
            "hemoglobin",
            "--value",
            "118",
            "--unit",
            "g/L",
            "--reference-low",
            "120",
            "--reference-high",
            "160",
            "--source-kind",
            "lab_report",
            "--source-ref",
            "report-20260730",
        )

        preview, _ = self.run_cli(*args, patient_root=self.patient_root)
        self.assertFalse(preview["apply"])
        self.assertEqual(
            (self.patient_root / "records" / "labs.ndjson").read_text(
                encoding="utf-8"
            ),
            "",
        )

        applied, _ = self.run_cli(
            *args,
            "--apply",
            patient_root=self.patient_root,
        )
        record = applied["record"]
        self.assertEqual(record["test"], "hemoglobin")
        self.assertEqual(record["unit"], "g/L")
        self.assertEqual(record["value"], 118.0)
        self.assertTrue(str(record["record_id"]).startswith("lab_"))

        duplicate, _ = self.run_cli(
            *args,
            "--apply",
            patient_root=self.patient_root,
            expect=2,
        )
        self.assertEqual(duplicate["type"], "patient_data_error")
        self.assertIn("duplicate", str(duplicate["error"]).lower())

        invalid, _ = self.run_cli(
            "case-add-lab",
            "--date",
            "2026-07-30",
            "--test",
            "hemoglobin",
            "--value",
            "118",
            "--unit",
            "10^9/L",
            "--source-kind",
            "lab_report",
            "--source-ref",
            "bad-unit",
            patient_root=self.patient_root,
            expect=2,
        )
        self.assertEqual(invalid["type"], "invalid_request")
        self.assertIn("unit", str(invalid["error"]).lower())

    def test_lab_rejects_invalid_date_nonfinite_value_and_empty_source(self) -> None:
        self.init_case()
        base = [
            "case-add-lab",
            "--test",
            "platelets",
            "--unit",
            "10^9/L",
            "--source-kind",
            "lab_report",
        ]
        for extra, expected_text in (
            (
                [
                    "--date",
                    "2026-02-30",
                    "--value",
                    "150",
                    "--source-ref",
                    "x",
                ],
                "YYYY-MM-DD",
            ),
            (
                [
                    "--date",
                    "20260730",
                    "--value",
                    "150",
                    "--source-ref",
                    "x",
                ],
                "YYYY-MM-DD",
            ),
            (
                [
                    "--date",
                    "2026-W31-4",
                    "--value",
                    "150",
                    "--source-ref",
                    "x",
                ],
                "YYYY-MM-DD",
            ),
            (
                [
                    "--date",
                    "2026-07-30",
                    "--value",
                    "nan",
                    "--source-ref",
                    "x",
                ],
                "finite",
            ),
            (
                [
                    "--date",
                    "2026-07-30",
                    "--value",
                    "150",
                    "--source-ref",
                    "   ",
                ],
                "reference",
            ),
        ):
            result, _ = self.run_cli(
                *(base + extra),
                patient_root=self.patient_root,
                expect=2,
            )
            self.assertIn(
                expected_text.casefold(),
                str(result["error"]).casefold(),
            )

    def test_symptom_medication_and_event_are_written_to_separate_streams(
        self,
    ) -> None:
        self.init_case()
        commands = (
            (
                "case-add-symptom",
                (
                    "--date",
                    "2026-07-28",
                    "--symptom",
                    "fatigue",
                    "--severity",
                    "moderate",
                    "--note",
                    "下午明显",
                    "--source-kind",
                    "self_report",
                    "--source-ref",
                    "daily-note-20260728",
                ),
                "records/symptoms.ndjson",
                "symptom",
            ),
            (
                "case-add-medication",
                (
                    "--date",
                    "2026-07-20",
                    "--name",
                    "示例药物",
                    "--dose",
                    "示例剂量",
                    "--frequency",
                    "每日一次",
                    "--status",
                    "active",
                    "--source-kind",
                    "prescription",
                    "--source-ref",
                    "rx-20260720",
                ),
                "records/medications.ndjson",
                "medication",
            ),
            (
                "case-add-event",
                (
                    "--date",
                    "2026-07-25",
                    "--event-type",
                    "clinic_visit",
                    "--summary",
                    "门诊复查",
                    "--source-kind",
                    "clinician_note",
                    "--source-ref",
                    "visit-20260725",
                ),
                "records/events.ndjson",
                "event",
            ),
        )

        for command, args, target, record_type in commands:
            result, _ = self.run_cli(
                command,
                *args,
                "--apply",
                patient_root=self.patient_root,
            )
            self.assertEqual(result["record"]["record_type"], record_type)
            lines = (
                (self.patient_root / target)
                .read_text(encoding="utf-8")
                .splitlines()
            )
            self.assertEqual(len(lines), 1)

    def test_event_accepts_year_only_date_without_inventing_month_or_day(
        self,
    ) -> None:
        self.init_case()
        result, _ = self.run_cli(
            "case-add-event",
            "--date",
            "2019",
            "--event-type",
            "treatment_course",
            "--summary",
            "开始一线治疗，具体月日未知",
            "--source-kind",
            "self_report",
            "--source-ref",
            "history-20260731",
            "--apply",
            patient_root=self.patient_root,
        )

        self.assertEqual(result["record"]["date"], "2019")
        self.assertEqual(result["record"]["date_precision"], "year")
        timeline, _ = self.run_cli(
            "case-timeline",
            "--as-of",
            "2019-01-01",
            patient_root=self.patient_root,
        )
        self.assertEqual(len(timeline["entries"]), 1)
        summary, _ = self.run_cli(
            "case-summary",
            "--as-of",
            "2019-12-31",
            patient_root=self.patient_root,
        )
        self.assertIn("2019（仅年份）", str(summary["markdown"]))

    def test_event_rejects_invalid_partial_date(self) -> None:
        self.init_case()
        result, _ = self.run_cli(
            "case-add-event",
            "--date",
            "2019-07",
            "--event-type",
            "treatment_course",
            "--summary",
            "日期不完整",
            "--source-kind",
            "self_report",
            "--source-ref",
            "history-20260731",
            patient_root=self.patient_root,
            expect=2,
        )

        self.assertEqual(result["type"], "invalid_request")
        self.assertIn("YYYY-MM-DD, YYYY, or unknown", str(result["error"]))

    def test_event_accepts_unknown_date_and_uses_created_date_for_cutoff(
        self,
    ) -> None:
        self.init_case()
        result, _ = self.run_cli(
            "case-add-event",
            "--date",
            "unknown",
            "--event-type",
            "molecular_result",
            "--summary",
            "患者报告分子检测结果，检测日期未知",
            "--source-kind",
            "self_report",
            "--source-ref",
            "history-20260731",
            "--apply",
            patient_root=self.patient_root,
        )

        self.assertEqual(result["record"]["date"], "unknown")
        self.assertEqual(result["record"]["date_precision"], "unknown")
        created_date = str(result["record"]["created_at"])[:10]
        timeline, _ = self.run_cli(
            "case-timeline",
            "--as-of",
            created_date,
            patient_root=self.patient_root,
        )
        self.assertEqual(len(timeline["entries"]), 1)
        summary, _ = self.run_cli(
            "case-summary",
            "--as-of",
            created_date,
            patient_root=self.patient_root,
        )
        self.assertIn("日期未知", str(summary["markdown"]))

    def test_medication_end_date_cannot_precede_start_date(self) -> None:
        self.init_case()
        result, _ = self.run_cli(
            "case-add-medication",
            "--date",
            "2026-07-30",
            "--end-date",
            "2026-07-01",
            "--name",
            "示例药物",
            "--dose",
            "示例剂量",
            "--frequency",
            "每日一次",
            "--status",
            "stopped",
            "--source-kind",
            "prescription",
            "--source-ref",
            "rx",
            patient_root=self.patient_root,
            expect=2,
        )

        self.assertEqual(result["type"], "invalid_request")
        self.assertIn("end", str(result["error"]).lower())

    def test_visit_summary_uses_latest_status_for_current_medication(self) -> None:
        self.init_case()
        for record_date, status, source_ref in (
            ("2026-07-01", "active", "rx-start"),
            ("2026-07-20", "stopped", "rx-stop"),
        ):
            self.run_cli(
                "case-add-medication",
                "--date",
                record_date,
                "--name",
                "示例药物",
                "--dose",
                "示例剂量",
                "--frequency",
                "每日一次",
                "--status",
                status,
                "--source-kind",
                "prescription",
                "--source-ref",
                source_ref,
                "--apply",
                patient_root=self.patient_root,
            )

        summary, _ = self.run_cli(
            "case-summary",
            "--as-of",
            "2026-07-31",
            patient_root=self.patient_root,
        )

        markdown = str(summary["markdown"])
        self.assertIn("## 当前用药", markdown)
        current_section = markdown.split("## 当前用药", 1)[1].split("##", 1)[0]
        self.assertNotIn("示例药物", current_section)
        self.assertIn("最新记录显示无活动用药", current_section)

    def test_same_day_conflicting_medications_are_left_for_confirmation(
        self,
    ) -> None:
        self.init_case()
        for status, dose, source_ref in (
            ("active", "一片", "rx-a"),
            ("stopped", "两片", "rx-b"),
        ):
            self.run_cli(
                "case-add-medication",
                "--date",
                "2026-07-20",
                "--name",
                "冲突示例药",
                "--dose",
                dose,
                "--frequency",
                "每日一次",
                "--status",
                status,
                "--source-kind",
                "prescription",
                "--source-ref",
                source_ref,
                "--apply",
                patient_root=self.patient_root,
            )

        summary, _ = self.run_cli(
            "case-summary",
            "--as-of",
            "2026-07-31",
            patient_root=self.patient_root,
        )
        markdown = str(summary["markdown"])
        current_section = markdown.split("## 当前用药", 1)[1].split("##", 1)[0]
        self.assertIn("## 用药状态待核对", markdown)
        uncertain_section = markdown.split(
            "## 用药状态待核对",
            1,
        )[1].split("##", 1)[0]
        self.assertNotIn("冲突示例药", current_section)
        self.assertIn("冲突示例药", uncertain_section)

    def test_same_day_end_date_conflict_is_left_for_confirmation(self) -> None:
        self.init_case()
        common = (
            "case-add-medication",
            "--date",
            "2026-07-20",
            "--name",
            "结束日期冲突药",
            "--dose",
            "一片",
            "--frequency",
            "每日一次",
            "--status",
            "active",
            "--source-kind",
            "prescription",
            "--source-ref",
            "rx-same-source",
        )
        self.run_cli(
            *common,
            "--apply",
            patient_root=self.patient_root,
        )
        self.run_cli(
            *common,
            "--end-date",
            "2026-07-25",
            "--apply",
            patient_root=self.patient_root,
        )

        summary, _ = self.run_cli(
            "case-summary",
            "--as-of",
            "2026-07-31",
            patient_root=self.patient_root,
        )
        markdown = str(summary["markdown"])
        current_section = markdown.split("## 当前用药", 1)[1].split("##", 1)[0]
        self.assertIn("## 用药状态待核对", markdown)
        uncertain_section = markdown.split(
            "## 用药状态待核对",
            1,
        )[1].split("##", 1)[0]
        self.assertNotIn("结束日期冲突药", current_section)
        self.assertIn("结束日期冲突药", uncertain_section)

    def test_no_store_mode_contract_forbids_hidden_initialization(self) -> None:
        skill_text = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        workflow_text = (
            SKILL_ROOT / "references" / "personal-case-workflow.md"
        ).read_text(encoding="utf-8")

        for text in (skill_text, workflow_text):
            self.assertIn(
                "When the user explicitly forbids creating a patient store",
                text,
            )
            self.assertIn("proposed normalized record", text)
            self.assertIn("exact `case-add-*` command", text)
            self.assertIn("must not implicitly initialize", text)

    def test_document_preview_and_apply_preserve_original_bytes_and_index(
        self,
    ) -> None:
        self.init_case()
        source = self.workspace / "report sample.pdf"
        source.write_bytes(b"%PDF-1.4\nsynthetic report\n")
        before = hashlib.sha256(source.read_bytes()).hexdigest()
        args = (
            "case-add-document",
            "--file",
            str(source),
            "--date",
            "2026-07-30",
            "--document-type",
            "lab_report",
            "--source-kind",
            "hospital_report",
            "--source-ref",
            "hospital-portal-20260730",
        )

        preview, _ = self.run_cli(*args, patient_root=self.patient_root)
        self.assertFalse(preview["apply"])
        self.assertIn("expected_sha256_for_apply", preview)
        self.assertEqual(preview["expected_sha256_for_apply"], before)
        self.assertFalse(
            (self.patient_root / "documents" / "originals").exists()
        )
        missing_hash, _ = self.run_cli(
            *args,
            "--apply",
            patient_root=self.patient_root,
            expect=2,
        )
        self.assertEqual(missing_hash["type"], "invalid_request")

        applied, _ = self.run_cli(
            *args,
            "--expected-sha256",
            before,
            "--apply",
            patient_root=self.patient_root,
        )
        document = applied["document"]
        stored = self.patient_root / str(document["stored_path"])
        self.assertTrue(stored.is_file())
        self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), before)
        self.assertEqual(hashlib.sha256(stored.read_bytes()).hexdigest(), before)
        self.assertEqual(document["sha256"], before)
        self.assertFalse(Path(str(document["stored_path"])).is_absolute())
        index = [
            json.loads(line)
            for line in (
                self.patient_root / "documents" / "index.ndjson"
            ).read_text(encoding="utf-8").splitlines()
        ]
        self.assertEqual(index[0]["document_id"], document["document_id"])

    def test_document_duplicate_and_corrupt_index_fail_closed(self) -> None:
        self.init_case()
        source = self.workspace / "report.txt"
        source.write_text("synthetic report", encoding="utf-8")
        args = (
            "case-add-document",
            "--file",
            str(source),
            "--date",
            "2026-07-30",
            "--document-type",
            "other",
            "--source-kind",
            "other",
            "--source-ref",
            "local-file",
            "--expected-sha256",
            hashlib.sha256(source.read_bytes()).hexdigest(),
            "--apply",
        )
        self.run_cli(*args, patient_root=self.patient_root)

        duplicate, _ = self.run_cli(
            *args,
            patient_root=self.patient_root,
            expect=2,
        )
        self.assertIn("duplicate", str(duplicate["error"]).lower())

        index = self.patient_root / "documents" / "index.ndjson"
        index.write_text("{not-json}\n", encoding="utf-8")
        corrupt, completed = self.run_cli(
            "case-add-document",
            "--file",
            str(self.workspace / "report.txt"),
            "--date",
            "2026-07-31",
            "--document-type",
            "other",
            "--source-kind",
            "other",
            "--source-ref",
            "local-file-2",
            patient_root=self.patient_root,
            expect=2,
        )
        self.assertEqual(corrupt["type"], "patient_data_error")
        self.assertIn("malformed", str(corrupt["error"]).lower())
        self.assertNotIn("Traceback", completed.stderr)

    def test_document_apply_is_bound_to_preview_sha256(self) -> None:
        self.init_case()
        source = self.workspace / "changing-report.txt"
        source.write_text("version one", encoding="utf-8")
        args = (
            "case-add-document",
            "--file",
            str(source),
            "--date",
            "2026-07-30",
            "--document-type",
            "other",
            "--source-kind",
            "other",
            "--source-ref",
            "local-file",
        )
        preview, _ = self.run_cli(*args, patient_root=self.patient_root)
        self.assertIn("expected_sha256_for_apply", preview)
        preview_hash = str(preview["expected_sha256_for_apply"])
        source.write_text("version two", encoding="utf-8")

        result, completed = self.run_cli(
            *args,
            "--expected-sha256",
            preview_hash,
            "--apply",
            patient_root=self.patient_root,
            expect=2,
        )

        self.assertEqual(result["type"], "patient_data_error")
        self.assertIn("sha-256", str(result["error"]).lower())
        self.assertEqual(
            (self.patient_root / "documents" / "index.ndjson").read_text(
                encoding="utf-8"
            ),
            "",
        )
        self.assertFalse(
            (self.patient_root / "documents" / "originals").exists()
        )
        self.assertNotIn("Traceback", completed.stderr)

    def test_missing_preserved_document_fails_closed(self) -> None:
        self.init_case()
        source = self.workspace / "report.txt"
        source.write_text("synthetic report", encoding="utf-8")
        applied, _ = self.run_cli(
            "case-add-document",
            "--file",
            str(source),
            "--date",
            "2026-07-30",
            "--document-type",
            "other",
            "--source-kind",
            "other",
            "--source-ref",
            "local-file",
            "--expected-sha256",
            hashlib.sha256(source.read_bytes()).hexdigest(),
            "--apply",
            patient_root=self.patient_root,
        )
        stored = self.patient_root / str(applied["document"]["stored_path"])
        stored.unlink()

        result, completed = self.run_cli(
            "case-timeline",
            patient_root=self.patient_root,
            expect=2,
        )

        self.assertEqual(result["type"], "patient_data_error")
        self.assertIn("document", str(result["error"]).lower())
        self.assertNotIn("Traceback", completed.stderr)

    def test_document_path_escape_and_hash_mismatch_fail_closed(self) -> None:
        self.init_case()
        source = self.workspace / "report.txt"
        source.write_text("synthetic report", encoding="utf-8")
        applied, _ = self.run_cli(
            "case-add-document",
            "--file",
            str(source),
            "--date",
            "2026-07-30",
            "--document-type",
            "other",
            "--source-kind",
            "other",
            "--source-ref",
            "local-file",
            "--expected-sha256",
            hashlib.sha256(source.read_bytes()).hexdigest(),
            "--apply",
            patient_root=self.patient_root,
        )
        index_path = self.patient_root / "documents" / "index.ndjson"
        document = json.loads(index_path.read_text(encoding="utf-8"))
        original_stored_path = str(document["stored_path"])
        document["stored_path"] = "../outside.txt"
        index_path.write_text(
            json.dumps(document, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

        escaped, _ = self.run_cli(
            "case-timeline",
            patient_root=self.patient_root,
            expect=2,
        )
        self.assertEqual(escaped["type"], "patient_data_error")
        self.assertIn("stored_path", str(escaped["error"]))

        document["stored_path"] = original_stored_path
        index_path.write_text(
            json.dumps(document, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        stored = self.patient_root / original_stored_path
        stored.write_text("tampered", encoding="utf-8")
        tampered, _ = self.run_cli(
            "case-timeline",
            patient_root=self.patient_root,
            expect=2,
        )
        self.assertEqual(tampered["type"], "patient_data_error")
        self.assertTrue(
            "size mismatch" in str(tampered["error"]).lower()
            or "sha-256 mismatch" in str(tampered["error"]).lower()
        )

    def test_document_size_bytes_rejects_float_and_boolean(self) -> None:
        for bad_size in (1.0, True):
            with self.subTest(bad_size=bad_size):
                self.tearDown()
                self.setUp()
                self.init_case()
                source = self.workspace / "one-byte.txt"
                source.write_bytes(b"x")
                file_hash = hashlib.sha256(source.read_bytes()).hexdigest()
                self.run_cli(
                    "case-add-document",
                    "--file",
                    str(source),
                    "--date",
                    "2026-07-30",
                    "--document-type",
                    "other",
                    "--source-kind",
                    "other",
                    "--source-ref",
                    "local-file",
                    "--expected-sha256",
                    file_hash,
                    "--apply",
                    patient_root=self.patient_root,
                )
                index = self.patient_root / "documents" / "index.ndjson"
                document = json.loads(index.read_text(encoding="utf-8"))
                document["size_bytes"] = bad_size
                index.write_text(
                    json.dumps(document, ensure_ascii=False) + "\n",
                    encoding="utf-8",
                )

                result, _ = self.run_cli(
                    "case-timeline",
                    patient_root=self.patient_root,
                    expect=2,
                )
                self.assertEqual(result["type"], "patient_data_error")
                self.assertIn("size_bytes", str(result["error"]))

    def test_record_stream_symlink_is_rejected_before_read_or_write(self) -> None:
        self.init_case()
        outside = self.kb_root / "must-not-change.ndjson"
        outside.write_text("medical-vault-sentinel\n", encoding="utf-8")
        labs = self.patient_root / "records" / "labs.ndjson"
        labs.unlink()
        labs.symlink_to(outside)

        result, completed = self.run_cli(
            "case-add-lab",
            "--date",
            "2026-07-30",
            "--test",
            "platelets",
            "--value",
            "150",
            "--unit",
            "10^9/L",
            "--source-kind",
            "lab_report",
            "--source-ref",
            "report",
            "--apply",
            patient_root=self.patient_root,
            expect=2,
        )

        self.assertEqual(result["type"], "patient_data_error")
        self.assertIn("symlink", str(result["error"]).lower())
        self.assertEqual(
            outside.read_text(encoding="utf-8"),
            "medical-vault-sentinel\n",
        )
        self.assertNotIn("Traceback", completed.stderr)

    def test_timeline_summary_and_build_are_factual_and_rebuildable(self) -> None:
        self.init_case()
        self.run_cli(
            "case-add-event",
            "--date",
            "2026-07-25",
            "--event-type",
            "clinic_visit",
            "--summary",
            "门诊复查",
            "--source-kind",
            "clinician_note",
            "--source-ref",
            "visit-1",
            "--apply",
            patient_root=self.patient_root,
        )
        self.run_cli(
            "case-add-lab",
            "--date",
            "2026-07-30",
            "--test",
            "platelets",
            "--value",
            "150",
            "--unit",
            "10^9/L",
            "--source-kind",
            "lab_report",
            "--source-ref",
            "lab-1",
            "--apply",
            patient_root=self.patient_root,
        )
        self.run_cli(
            "case-add-symptom",
            "--date",
            "2026-07-28",
            "--symptom",
            "fatigue",
            "--severity",
            "mild",
            "--source-kind",
            "self_report",
            "--source-ref",
            "diary-1",
            "--apply",
            patient_root=self.patient_root,
        )

        timeline, _ = self.run_cli(
            "case-timeline",
            patient_root=self.patient_root,
        )
        self.assertEqual(
            [entry["date"] for entry in timeline["entries"]],
            ["2026-07-25", "2026-07-28", "2026-07-30"],
        )
        self.assertTrue(
            all(entry["source"]["reference"] for entry in timeline["entries"])
        )

        summary, _ = self.run_cli(
            "case-summary",
            "--as-of",
            "2026-07-31",
            patient_root=self.patient_root,
        )
        markdown = str(summary["markdown"])
        self.assertIn("数据截止日期：2026-07-31", markdown)
        self.assertIn("platelets", markdown)
        self.assertIn("fatigue", markdown)
        self.assertIn("需要医生判断", markdown)
        self.assertNotIn("诊断为CLL", markdown)
        self.assertNotIn("Rai分期为", markdown)
        self.assertNotIn("建议开始治疗", markdown)

        preview, _ = self.run_cli(
            "case-build",
            "--as-of",
            "2026-07-31",
            patient_root=self.patient_root,
        )
        self.assertFalse(preview["apply"])
        self.assertFalse((self.patient_root / "derived").exists())

        applied, _ = self.run_cli(
            "case-build",
            "--as-of",
            "2026-07-31",
            "--apply",
            patient_root=self.patient_root,
        )
        self.assertTrue(applied["apply"])
        self.assertEqual(
            {
                path.name
                for path in (self.patient_root / "derived").iterdir()
            },
            {"timeline.md", "visit-summary.md"},
        )
        first = (
            self.patient_root / "derived" / "visit-summary.md"
        ).read_text(encoding="utf-8")
        self.run_cli(
            "case-build",
            "--as-of",
            "2026-07-31",
            "--apply",
            patient_root=self.patient_root,
        )
        second = (
            self.patient_root / "derived" / "visit-summary.md"
        ).read_text(encoding="utf-8")
        self.assertEqual(first, second)

    def test_case_build_rejects_symlink_escape_from_patient_root(self) -> None:
        self.init_case()
        (self.patient_root / "derived").symlink_to(
            self.kb_root,
            target_is_directory=True,
        )

        result, completed = self.run_cli(
            "case-build",
            "--as-of",
            "2026-07-31",
            "--apply",
            patient_root=self.patient_root,
            expect=2,
        )

        self.assertEqual(result["type"], "patient_data_error")
        self.assertIn("symlink", str(result["error"]).lower())
        self.assertFalse((self.kb_root / "timeline.md").exists())
        self.assertFalse((self.kb_root / "visit-summary.md").exists())
        self.assertNotIn("Traceback", completed.stderr)

    def test_corrupt_record_stream_fails_closed(self) -> None:
        self.init_case()
        (self.patient_root / "records" / "labs.ndjson").write_text(
            "not-json\n",
            encoding="utf-8",
        )

        result, completed = self.run_cli(
            "case-timeline",
            patient_root=self.patient_root,
            expect=2,
        )

        self.assertEqual(result["type"], "patient_data_error")
        self.assertIn("malformed", str(result["error"]).lower())
        self.assertNotIn("Traceback", completed.stderr)

    def test_structurally_invalid_stored_record_fails_closed(self) -> None:
        self.init_case()
        invalid_record = {
            "schema_version": "1.0",
            "record_id": "lab_invalid",
            "record_type": "lab",
            "date": "2026-07-30",
            "test": "platelets",
            "value": 150,
            "unit": "10^9/L",
            "source": "not-an-object",
        }
        (self.patient_root / "records" / "labs.ndjson").write_text(
            json.dumps(invalid_record, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

        result, completed = self.run_cli(
            "case-summary",
            patient_root=self.patient_root,
            expect=2,
        )

        self.assertEqual(result["type"], "patient_data_error")
        self.assertIn("source", str(result["error"]).lower())
        self.assertNotIn("Traceback", completed.stderr)

    def test_semantically_invalid_stored_lab_unit_fails_closed(self) -> None:
        self.init_case()
        invalid_record = {
            "schema_version": "1.0",
            "record_id": "lab_invalid",
            "record_type": "lab",
            "date": "2026-07-30",
            "test": "platelets",
            "value": 150.0,
            "unit": "g/L",
            "source": {"kind": "lab_report", "reference": "report"},
            "created_at": "2026-07-30T10:00:00+08:00",
        }
        (self.patient_root / "records" / "labs.ndjson").write_text(
            json.dumps(invalid_record, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

        result, completed = self.run_cli(
            "case-timeline",
            patient_root=self.patient_root,
            expect=2,
        )

        self.assertEqual(result["type"], "patient_data_error")
        self.assertIn("unit", str(result["error"]).lower())
        self.assertNotIn("Traceback", completed.stderr)


if __name__ == "__main__":
    unittest.main()
