# Weekly manual-trigger update

Use this workflow when the user says `更新知识库`, `执行本周更新`, `跑一次周更`, or gives an equivalent explicit instruction. This is an execution request, not a request for an update proposal.

## Start the session

Run the read-only planner first:

```bash
python3 "<skill-directory>/scripts/cll_kb.py" weekly-update-plan
```

Stop before recording reviews if `preflight.can_proceed` is false. Report the data or validation error; never interpret a broken registry as no updates.

The trigger authorizes maintenance-state writes for this session: verified source review results, verified structured drug/trial facts, candidate-only events, generated maintenance reports, and the weekly report. It does not authorize automatic publication of medical conclusions.

## Scope order

1. Process invalid, overdue, due, and never-verified official sources in risk order.
2. Scan every `discovery_lane` even if its registered sources are fresh. A weekly scan may find a new guideline version, safety notice, trial record, publication, or new source not represented by the freshness clock.
3. Include user-supplied articles or trials when present.
4. Reassess open candidate events and dependency-mapping gaps.

Prefer official guidelines, regulators, payers, trial registries, journal records, and primary publications. Do not bypass login or paywall. Treat search results and summaries as discovery aids, not proof of unchanged content.

## Decide and record each check

For every checked registered source, record exactly one result:

- `unchanged`: official source checked successfully; update `last_verified_at`.
- `changed`: official or primary source checked successfully; update `last_verified_at`, run impact analysis, and create a candidate-only event.
- `unreachable`: access failed; record the attempt without refreshing `last_verified_at`.
- `deferred`: verification remains incomplete; record the attempt without refreshing `last_verified_at`.

For a discovered source that is not registered, add it only after confirming authority, jurisdiction, URL, cadence, access method, and clinical risk. Do not label a search hit as verified evidence.

For drug and trial updates, preserve indication, population, line of therapy, jurisdiction, source URL, record/version date, and verification date. Keep approval, reimbursement, routine access, China development, and global development separate.

## Handle content changes

Use this sequence:

```text
verified source change
→ exact before/after summary
→ source-to-claim-to-page impact
→ candidate-only event
→ international/China comparison
→ proposed medical-page change in the weekly report
```

Do not directly publish a treatment, dose, contraindication, safety, eligibility, or sequencing conclusion. The user may later approve a separate content edit.

## Close the session

Run the maintenance `run` command, then require zero validation errors. Write the report from `80_模板/每周知识库更新报告模板.md` to:

```text
90_维护管理/更新记录/YYYY-MM-DD-CLL知识库更新.md
```

The report must distinguish:

- confirmed changes;
- confirmed unchanged checks;
- unreachable or deferred checks;
- drug/regulatory/reimbursement/access changes;
- trial and publication discoveries;
- affected claims/pages and candidate events;
- unresolved items and next verification date;
- automation-learning observations.

Do not report the session as complete if a claimed change lacks a primary URL, a changed source lacks impact analysis, or validation has errors.

## Capture future-automation evidence

For each lane, record where practical: `access_method`, `access_result`, `version_or_change_key`, `extractable_fields`, `elapsed_minutes`, `manual_judgment_required`, possible false-positive/false-negative signals, and an automation note. These observations determine which source should be automated first; they are not medical evidence.
