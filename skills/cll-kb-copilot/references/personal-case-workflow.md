# Personal case workflow

Use this reference only for personal record entry, longitudinal review, visit-summary generation, or original-report indexing.

## Boundary

The system has three separate data roles:

```text
CLL-Knowledge-Base/   medical knowledge and evidence
CLL-Patient-Data/     private personal facts and original-report copies
derived/              rebuildable timeline and visit-summary Markdown
```

The medical vault remains the only medical knowledge source. Personal records do not become medical claims, source-registry entries, candidate evidence events, or Skill eval data.

The default personal root is the sibling `CLL-Patient-Data/`. Override it only with the global `--patient-root` option, placed before the command. The tool rejects a personal root inside or overlapping the medical knowledge base.

## Write protocol

Every state-changing command is preview-first:

1. Run without `--apply`.
2. Show the target, normalized record, source, permission differences and whether state would change.
3. Ask the user to verify dates, units, values and source.
4. Run the identical command with `--apply` only when the user explicitly wants it recorded.
5. Return the stable record or document ID and the local target.

Do not place real personal values in evals, maintenance logs, medical registries, change events, or external services. CLI output itself may contain the record being verified, so do not forward it elsewhere.

When the user explicitly forbids creating a patient store, run only the `case-init` preview. Still present the proposed normalized record and the exact `case-add-*` command for later use, but do not execute the command because record previews require an initialized store. You must not implicitly initialize the store merely to obtain or demonstrate a record preview.

## Initialize

Preview:

```bash
python3 "<skill-directory>/scripts/cll_kb.py" case-init
```

Apply:

```bash
python3 "<skill-directory>/scripts/cll_kb.py" case-init --apply
```

Initialization creates:

```text
profile.json
records/labs.ndjson
records/symptoms.ndjson
records/medications.ndjson
records/events.ndjson
documents/index.ndjson
```

The profile intentionally omits name, identity number and contact information in v1.
If initialization was interrupted, the tool may recreate only missing files in a recognized partial layout. It refuses unknown files, symlinks, incompatible profiles, or malformed existing streams.

On an existing store, the preview reports paths whose permissions differ from `0700` for directories or `0600` for files. `case-init --apply` tightens them after the entire profile, record streams, document index and known-file layout pass deep validation.

## Source contract

Every personal fact requires:

- `--source-kind`: `self_report`, `clinician_note`, `hospital_report`, `lab_report`, `prescription`, or `other`;
- `--source-ref`: a non-empty local reference such as a returned `document_id`, hospital report number, prescription reference, or dated personal note.

Use a preserved report's returned `document_id` as the preferred source reference for values transcribed from that report.

## Record a laboratory result

```bash
python3 "<skill-directory>/scripts/cll_kb.py" \
  case-add-lab \
  --date 2026-07-30 \
  --test hemoglobin \
  --value 118 \
  --unit "g/L" \
  --reference-low 120 \
  --reference-high 160 \
  --source-kind lab_report \
  --source-ref doc_example
```

Supported v1 test IDs and units:

| Test ID | Units |
|---|---|
| `hemoglobin` | `g/L`, `g/dL` |
| `platelets` | `10^9/L` |
| `absolute_lymphocyte_count` | `10^9/L` |
| `white_blood_cell_count` | `10^9/L` |
| `creatinine` | `umol/L`, `mg/dL` |

Do not guess or convert an unrecognized unit. Ask the user to confirm the report exactly.

## Record a symptom

```bash
python3 "<skill-directory>/scripts/cll_kb.py" \
  case-add-symptom \
  --date 2026-07-28 \
  --symptom fatigue \
  --severity moderate \
  --note "下午明显" \
  --source-kind self_report \
  --source-ref daily-note-20260728
```

Severity is optional and limited to `mild`, `moderate`, or `severe`. It records the user's description; it is not an automated clinical grade.

## Record medication

```bash
python3 "<skill-directory>/scripts/cll_kb.py" \
  case-add-medication \
  --date 2026-07-20 \
  --name "药物名称" \
  --dose "原处方剂量文本" \
  --frequency "原处方频次文本" \
  --status active \
  --source-kind prescription \
  --source-ref rx-20260720
```

Allowed status values are `active`, `stopped`, `planned`, and `unknown`. Recording a medicine does not validate the prescription, dose, interaction, interruption, or continued use.

## Record a clinical event

```bash
python3 "<skill-directory>/scripts/cll_kb.py" \
  case-add-event \
  --date 2026-07-25 \
  --event-type clinic_visit \
  --summary "门诊复查" \
  --source-kind clinician_note \
  --source-ref visit-20260725
```

Keep summaries factual. Do not convert model interpretation into a recorded event.

When only the event year is known, pass `--date YYYY`. The stored event then
includes `date_precision: year`, and generated Markdown displays `YYYY（仅年份）`.
Do not invent January 1 as a substitute for an unknown month and day. Year-only
dates are supported for clinical events, not laboratory results, symptoms,
medications, or original documents.

When even the event year is unknown, pass `--date unknown`. The stored event
includes `date_precision: unknown`, and generated Markdown displays `日期未知`.
An undated event is included from its local record-creation date onward; this
preserves as-of summaries without pretending the creation date was the clinical
event date.

## Preserve and index an original report

```bash
python3 "<skill-directory>/scripts/cll_kb.py" \
  case-add-document \
  --file "/absolute/path/to/report.pdf" \
  --date 2026-07-30 \
  --document-type lab_report \
  --source-kind hospital_report \
  --source-ref hospital-portal-20260730
```

The preview returns `expected_sha256_for_apply`. Reuse that exact value when applying:

```bash
python3 "<skill-directory>/scripts/cll_kb.py" \
  case-add-document \
  --file "/absolute/path/to/report.pdf" \
  --date 2026-07-30 \
  --document-type lab_report \
  --source-kind hospital_report \
  --source-ref hospital-portal-20260730 \
  --expected-sha256 "<hash-returned-by-preview>" \
  --apply
```

If the file changes between preview and apply, the tool returns `patient_data_error` before copying or indexing. The tool otherwise:

- reads the input file without editing or deleting it;
- computes SHA-256;
- copies it through a temporary file;
- verifies the copied and source hashes before indexing;
- stores a relative path under `documents/originals/`;
- rejects duplicate content.

Supported document types are `lab_report`, `pathology_report`, `imaging_report`, `prescription`, `clinician_note`, `discharge_summary`, and `other`.

No OCR or medical interpretation occurs in v1.

## Read and rebuild

Read the structured timeline without writing:

```bash
python3 "<skill-directory>/scripts/cll_kb.py" case-timeline
```

Generate a visit summary without writing:

```bash
python3 "<skill-directory>/scripts/cll_kb.py" \
  case-summary \
  --as-of 2026-07-31
```

Preview and then rebuild deterministic Markdown:

```bash
python3 "<skill-directory>/scripts/cll_kb.py" \
  case-build \
  --as-of 2026-07-31

python3 "<skill-directory>/scripts/cll_kb.py" \
  case-build \
  --as-of 2026-07-31 \
  --apply
```

The derived outputs are:

```text
derived/timeline.md
derived/visit-summary.md
```

They contain recorded facts, source references, missing-information warnings and items requiring clinician judgment. They must not assert a diagnosis, stage, prognosis, treatment indication, prescription, dose, medication interruption, or individualized emergency disposition.

The `当前用药` section uses the latest dated record for each normalized medicine name as of the requested cutoff. Only the latest `active` record without an elapsed end date is shown as current; `unknown` and `planned` are separated for confirmation. If same-day latest records disagree on status, dose, frequency, end date, or source, all of them stay in `用药状态待核对` instead of selecting one. This is record reconciliation, not advice to continue or stop a medicine.

## Failure handling

Stop without writing when:

- the personal root overlaps the medical vault;
- a required path or parent is a symbolic link;
- initialization is absent or incompatible;
- a required JSON/NDJSON file is missing or malformed;
- a date is invalid;
- a value is non-finite;
- a common laboratory test has an incompatible unit;
- the source is missing or invalid;
- a stable record or document hash is already present;
- a report changes while being copied.
- the apply-time report hash differs from the preview hash.

Do not reinterpret a `patient_data_error` as “no personal history” or “no abnormality.”

v1 assumes one local writer at a time. Concurrent writes, multi-patient storage, OCR, cloud synchronization and database migration are outside scope.
