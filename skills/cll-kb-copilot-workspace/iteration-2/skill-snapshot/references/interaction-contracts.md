# Interaction contracts

## Patient explanation

Use this compact order:

1. `先说结论`
2. `为什么`
3. `结合你目前提供的信息`
4. `还缺什么`
5. `下一步`
6. `可以问医生`
7. `何时需要及时就医` when relevant
8. `本次使用的知识库页面`

Prefer short paragraphs and concrete questions. Avoid dumping all iwCLL thresholds unless the user asks for the professional detail.

## Personal visit preparation

Produce:

```markdown
## 一句话目的
## 已知事实
## 最近变化
## 仍缺资料
## 明天最值得问的5个问题
## 需要提前联系医生的条件
```

Do not turn the summary into a diagnosis. Preserve the user's wording for uncertain units, dates, symptoms, and medications.

## Clinician reference

Use:

```markdown
## Decision boundary
## Known variables
## Missing variables
## Decision sequence
## International evidence
## China implementation
## Evidence trace
## Current knowledge-base gaps
```

Professional detail is welcome, but unsupported specificity is not.

## Answering an incomplete knowledge base

Say exactly which layer is missing:

- no page;
- scaffold only;
- page awaiting clinical review;
- no claim mapping;
- source never verified or stale;
- China approval/access layer absent.

Then provide the safest useful output: a question list, comparison dimensions, or a verification plan.

