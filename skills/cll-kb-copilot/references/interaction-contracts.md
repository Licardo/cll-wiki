# Interaction contracts

## Capability overview

Use this contract when the user invokes the Skill without a substantive request. Return a compact Chinese menu in this order:

1. **CLL基础知识**：解释诊断、检查、分期、观察等待、治疗指征和常见术语。  
   示例：“我刚确诊CLL，应该先了解什么？”
2. **个人情况与复诊准备**：整理已知事实、变化趋势、缺失资料和就诊问题，不代替医生下诊断或处方。  
   示例：“结合最近三次血常规，帮我准备复诊问题。”
3. **个人病例与原始报告**：在独立的本地个人数据目录中记录检查、症状、用药和事件，保存原始报告并生成时间线或复诊摘要。  
   示例：“先预览记录这次血常规，不要写入。”
4. **医生参考**：按适用人群、治疗边界、风险因素、国际证据和中国落地组织临床参考。  
   示例：“医生模式：整理TP53异常初治CLL的决策框架。”
5. **证据追溯**：从知识页面追溯到`page_id → claim_id → source_id`，说明审核状态与证据截止日期。  
   示例：“这条治疗指征对应哪些页面和来源？”
6. **药物与最新信息核验**：按中国获批、国家医保、医院可及、国内外研发和临床试验五层核验药物，也可核验最新指南、说明书与安全警示。
   示例：“匹妥布替尼在中国获批了吗、进医保了吗、还有哪些试验？”
7. **知识库维护**：可以执行一次完整周更，或检查来源新鲜度、影响页面和候选变更；候选事件不会自动发布医学正文。
   示例：“更新知识库。”

End with: “你可以直接描述问题、粘贴检查结果或提供文章/报告文件；涉及个人资料时，我会先说明读取或写入边界。”

Do not add medical claims, current source counts, or personalized interpretation to this overview. Do not search the vault, read personal data, browse, or write state.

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
