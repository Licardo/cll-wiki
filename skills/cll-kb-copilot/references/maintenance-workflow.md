# Maintenance workflow

For an explicit whole-knowledge-base update such as `更新知识库`, also read `references/weekly-update-workflow.md` and execute that workflow. For a single-source check or maintenance question, continue with the rules below.

## Read-only first

Run:

```bash
python3 "<skill-directory>/scripts/cll_kb.py" status
```

This calculates live source freshness without writing the vault. Use the returned `next_source`, validation summary, event count and review-clock rule.

Use evidence impact as the default first command:

```bash
python3 "<skill-directory>/scripts/cll_kb.py" maintenance-command impact --source-id <source_id>
```

The helper returns the exact underlying command and whether it writes state.

## Explicit write boundary

Only execute the underlying maintenance CLI when the user explicitly asks to run or record the action.

| Action | Writes state? | Meaning |
|---|---:|---|
| `impact` | No | Show mapped claims and pages |
| `guide` | Potentially | Interactive entry; may run writing actions |
| `validate`/`freshness`/`dashboard`/`run` | Yes | Regenerate state or reports |
| `review-source` | Yes | Record a review attempt/result |
| `event` | Yes | Create candidate JSON and Markdown card |

`weekly-update-plan` is a separate read-only Skill command. It builds the session queue, discovery lanes, authorization boundary, completion gate, report path, and automation-learning fields; it does not fetch the internet or write state.

## Review semantics

- `unchanged`: source was successfully checked; update `last_verified_at`.
- `changed`: source was successfully checked and a possible change was found; update `last_verified_at` and create a candidate change card.
- `unreachable`: record the attempt; do not update `last_verified_at`.
- `deferred`: record the attempt; do not update `last_verified_at`.

## Change handling

```text
verify original source
→ summarize exact change
→ run impact
→ create candidate event
→ inspect affected claims/pages
→ compare international and China context
→ manually decide whether a content candidate is warranted
```

Every event remains:

```json
{
  "candidate_only": true,
  "auto_publish": false
}
```

Event risk is an integer from `1` to `5`; it is not a symbolic value such as `critical`. Choose the number from the verified change itself rather than copying the source risk mechanically.

Do not interpret zero mapped pages as zero clinical impact. Report a dependency-mapping gap and add manual review targets.
