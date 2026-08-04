---
schema_version: "1.0"
page_id: page_cb596b8f8a02
content_version: "0.3.0"
title: CLL知识库Skill使用说明
audience:
  - patient
  - caregiver
  - clinician
  - editor
status: active
risk_class: standard
source_ids: []
claim_ids: []
last_updated: 2026-07-31
review_cycle_days: 180
---

# CLL知识库Skill使用说明

`cll-kb-copilot`是本知识库的自然语言控制层。它不会复制医学正文，而是定位本地知识库、检索相关页面、追溯`page_id → claim_id → source_id`，并调用现有维护流程。

Skill源码位于工作区：

```text
skills/cll-kb-copilot/
```

可分发包位于：

```text
skills/dist/cll-kb-copilot.skill
```

个人安装目录为：

```text
~/.codex/skills/cll-kb-copilot/
```

## 可以怎样使用

如果只调用Skill而没有提出具体问题，例如：

```text
使用 $cll-kb-copilot
```

Skill会直接展示功能列表，并为每项功能提供一个简短示例。功能菜单包括CLL基础知识、个人情况与复诊准备、个人病例与原始报告、医生参考、证据追溯、最新信息核验和知识库维护。这个欢迎流程不会搜索知识库正文、读取个人病例、联网检查状态或写入任何文件。

安装后可以显式调用：

```text
使用 $cll-kb-copilot：
我处于观察等待期，最近检查有变化，帮我整理复诊问题。
```

也可以直接询问CLL、SLL、慢淋、个人复诊准备、医生证据或知识库维护问题；Skill的描述包含这些自动触发场景。

常见示例：

- “我刚确诊CLL，应该先了解什么？”
- “这次淋巴细胞升高是否等于需要治疗？”
- “医生模式：请按治疗指征、TP53、合并症和中国落地整理决策框架。”
- “这条结论对应哪个页面、claim和source？”
- “今天应该优先核验哪个来源？”
- “更新知识库。”（执行一次完整周更并生成报告）
- “发现指南变化后，怎样建立候选事件但不发布正文？”
- “把这次血常规、症状和用药记录到个人病例，并生成复诊摘要。”
- “保留这份原始报告并建立本地附件索引。”

## 确定性工具

从项目根目录运行：

```bash
python3 "skills/cll-kb-copilot/scripts/cll_kb.py" locate
python3 "skills/cll-kb-copilot/scripts/cll_kb.py" search "观察等待 治疗指征" --audience patient
python3 "skills/cll-kb-copilot/scripts/cll_kb.py" trace CLL-TREAT-START-001
python3 "skills/cll-kb-copilot/scripts/cll_kb.py" status
python3 "skills/cll-kb-copilot/scripts/cll_kb.py" weekly-update-plan
```

普通检索会在读取正文前排除`personal_data: true`页面。只有用户明确要求分析自己的情况或准备复诊时，才使用：

```bash
python3 "skills/cll-kb-copilot/scripts/cll_kb.py" \
  search "复诊问题" \
  --audience patient \
  --include-personal
```

## 个人病例数据

结构化个人病例不再写入医学知识库，而是默认保存到知识库同级目录：

```text
CLL-Patient-Data/
```

其中包括：

```text
profile.json
records/labs.ndjson
records/symptoms.ndjson
records/medications.ndjson
records/events.ndjson
documents/index.ndjson
documents/originals/
derived/timeline.md
derived/visit-summary.md
```

先预览初始化：

```bash
python3 "skills/cll-kb-copilot/scripts/cll_kb.py" case-init
```

确认后才写入：

```bash
python3 "skills/cll-kb-copilot/scripts/cll_kb.py" case-init --apply
```

检查、症状、用药、临床事件、原始报告索引和派生摘要均遵循相同规则：默认只预览，用户明确核对后才增加`--apply`。原始报告按SHA-256复制、复核和索引，不改写或删除输入文件。

如果用户明确禁止创建个人病例目录，只运行`case-init`预览。此时仍需展示拟规范化记录和初始化后可使用的准确`case-add-*`命令，但不得执行该命令，也不能为了演示记录预览而隐式初始化目录。

附件预览会返回`expected_sha256_for_apply`；正式保存时必须将它作为`--expected-sha256`传回。若文件在预览后变化，工具会拒绝写入并要求重新预览。

已有病例目录会在初始化预览中列出权限差异；`--apply`只会在完整Schema、四类记录、附件索引和目录白名单通过深度校验后，将目录收紧为`0700`、文件收紧为`0600`。

个人数据目录不能放在`CLL-Knowledge-Base/`内。病例值不会进入医学来源注册表、主张、候选更新事件或Skill评测。

完整命令和字段约束见：

```text
skills/cll-kb-copilot/references/personal-case-workflow.md
```

工具默认只读。维护命令预览会明确标记是否写状态：

```bash
python3 "skills/cll-kb-copilot/scripts/cll_kb.py" \
  maintenance-command impact \
  --source-id ema_medicines
```

## 交互边界

- 患者问题优先输出简明结论、仍缺信息、下一步和就诊问题。
- 医生参考输出适用条件、国际证据、中国落地、主张与来源追溯。
- 个人情况卡只用于资料整理和复诊准备，不自动诊断、分期或选方案。
- 结构化个人病例、原始附件与医学知识分域保存；时间线和复诊摘要是可重建派生物，不替代医院原始病历。
- 当前页面元数据优先于可能滞后的内容清单；清单、注册表或页面损坏时工具会失败关闭，不会把异常解释成“零问题”。
- 页面为`scaffold`或等待临床审核时，Skill必须显式说明。
- “最新、获批、剂量、安全警示、医保”等问题需要核验当前官方来源。
- 变化事件固定为`candidate_only: true`和`auto_publish: false`，不会直接发布医学正文。
- `unreachable`和`deferred`不会更新来源的`last_verified_at`。

## 当前验证

第一轮评测覆盖：

1. 观察等待期复诊准备；
2. 医生模式的治疗决策边界；
3. 来源维护与候选事件隔离。

有Skill版本通过15/15项断言；无Skill基线通过14/15项，主要遗漏是未完整说明失败或延后复核不能刷新来源核验时钟。

最初发布版有20项确定性单元测试，并完成过Critical 0、Important 0的终审、打包和安装验证。

当前工作区共有58项Skill测试，全部通过；覆盖个人病例数据隔离与预览门禁、证据检索、药物分层状态、空调用功能菜单，以及“更新知识库”周更执行契约和只读计划。知识库自动化37项亦全部通过。

个人病例新增3个对照场景、15项断言：新版通过15/15，旧版通过2/15。最终独立复审为Critical 0、Important 0。

当前版本已重新打包为`skills/dist/cll-kb-copilot.skill`并同步到个人安装目录；安装版58项测试、Skill官方结构校验、周更计划、只预览不建目录和源码一致性均已验证通过。

详细评测产物保存在工作区`skills/cll-kb-copilot-workspace/`，不放入Obsidian库，避免污染医学页面清单。
