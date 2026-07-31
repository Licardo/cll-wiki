# Evidence and citation policy

## Local evidence hierarchy

Use the opened Markdown page for wording and context. Use the registries for machine-verifiable relationships:

```text
source_id → claim_id → page_id
```

A page citation alone does not prove a claim is current. Check:

- `status`;
- `risk_class`;
- `evidence_cutoff`;
- `next_review_due`;
- source `last_verified_at` and freshness.

## Source priority

For clinical recommendations:

1. current international guidelines and formal consensus;
2. current Chinese guideline;
3. jurisdiction-specific regulator and approved label;
4. high-quality trials and systematic evidence;
5. expert consensus when formal guidance is insufficient;
6. patient education summaries for explanation, not as a substitute for prescribing sources.

The exact hierarchy may differ by question. Drug dose, contraindication, label and safety questions require regulator or approved-label verification.

## Currentness triggers

Treat these as time-sensitive:

- “最新”“目前”“现在”;
- guideline version;
- approved indication or label;
- dose, contraindication, warning or interaction;
- reimbursement and availability;
- rapidly evolving treatment selection or sequencing.

Use official primary sources when verification is needed. If live verification cannot be completed, report the local cutoff and freshness limitation.

## Citation format

For a patient answer, list local pages:

```text
[[05_需要治疗时/哪些情况需要开始治疗]]
状态：draft_requires_clinical_review
证据截止：2026-07-30
```

For clinician reference, add a trace table:

| Page | page_id | claim_id | source_id | status/cutoff |
|---|---|---|---|---|

Do not cite a claim or source ID that the trace command did not return.

## Gaps and conflicts

- A scaffold is a planned topic, not evidence.
- A never-verified source is a monitoring target, not a verified conclusion.
- An empty impact result may be a mapping gap.
- If sources conflict, show the conflict and jurisdiction; do not silently choose.
- If only an abstract or meeting report is available, label it preliminary and do not rewrite established practice automatically.

