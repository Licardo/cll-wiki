---
schema_version: "1.0"
page_id: page_a62284e77c79
content_version: "0.1.0"
title: 自更新MVP使用说明
audience:
  - editor
  - clinician
  - engineer
status: active
last_updated: 2026-07-30
---

# 自更新MVP使用说明

这个目录为个人离线知识库提供最小可运行的自我进化能力。

自然语言问答、证据追溯和维护编排见[CLL知识库Skill使用说明](../CLL知识库Skill使用说明.md)。Skill会调用本目录的正式维护入口，不另建一套更新逻辑。

它目前能够：

- 自动生成一页式维护控制台和“今天建议处理”清单；
- 通过终端向导处理下一个高优先级来源；
- 给所有Markdown页面分配稳定`page_id`；
- 校验元数据、来源ID、标准Markdown链接和Obsidian wikilink；
- 生成页面内容指纹和清单；
- 根据复核日期生成新鲜度报告；
- 维护来源、医学主张和关键试验注册表；
- 维护CLL药物的中国获批、医保、现实可及性与研发阶段，并分别计算新鲜度；
- 根据来源变化定位受影响的医学主张和页面；
- 创建“仅供候选、不自动发布”的变更事件和可读证据变化卡。

它目前不会：

- 自动抓取付费或需要登录的指南；
- 自动判定新证据是否改变临床实践；
- 自动修改或发布医疗正文；
- 代替医生、药师或患者可读性审核。

## 快速运行

### 由自然语言启动完整周更

最省操作的方式是对`cll-kb-copilot`说“更新知识库”。Skill会先生成只读周更计划，再核验来源、记录结果、建立候选事件、运行全量校验并生成周更报告。完整约定见[每周手动更新流程](../每周手动更新流程.md)。

只查看本周计划、不写状态：

```bash
python3 "skills/cll-kb-copilot/scripts/cll_kb.py" weekly-update-plan
```

该命令不会联网或写文件；联网核验和后续记录由本次Skill会话执行。

最推荐的入口：

```bash
python3 "CLL-Knowledge-Base/90_维护管理/automation/scripts/kb_maintain.py" guide
```

向导可以运行例行检查、处理当前优先级最高的来源或重新生成维护控制台。

日常完整检查：

```bash
python3 "CLL-Knowledge-Base/90_维护管理/automation/scripts/kb_maintain.py" run
```

该命令依次：

1. 校验元数据、来源、主张映射和链接；
2. 生成页面与来源的新鲜度报告；
3. 生成[维护控制台](../维护控制台.md)；
4. 最后生成内容清单和依赖图，确保指纹对应本次运行的最终状态。

`run`不会修改正文或自动补ID。新页面缺少ID时会明确报错。

## 单项命令

### 处理下一个来源

```bash
python3 "CLL-Knowledge-Base/90_维护管理/automation/scripts/kb_maintain.py" review-next
```

系统按照临床风险优先，再结合`invalid`、`overdue`、`due`和`never_verified`状态选择来源。向导提供四个结果：

1. 没有实质变化；
2. 发现可能变化；
3. 来源暂时无法访问；
4. 稍后处理。

只有前两种结果会更新`last_verified_at`。无法访问或延后只记录本次尝试，不会让来源错误地显示为“已核实”。

也可以指定来源：

```bash
python3 "CLL-Knowledge-Base/90_维护管理/automation/scripts/kb_maintain.py" \
  review-source fda_drug_labels
```

非交互方式：

```bash
python3 "CLL-Knowledge-Base/90_维护管理/automation/scripts/kb_maintain.py" \
  review-source fda_drug_labels \
  --result unchanged \
  --summary "已核对原始来源，未发现影响知识库结论的变化" \
  --date 2026-07-30
```

### 重新生成维护控制台

```bash
python3 "CLL-Knowledge-Base/90_维护管理/automation/scripts/kb_maintain.py" dashboard
```

控制台聚合来源新鲜度、页面新鲜度、校验错误和候选变化事件，并给出下一步行动建议。

### 分配页面ID

```bash
python3 "CLL-Knowledge-Base/90_维护管理/automation/scripts/kb_maintain.py" assign-ids
```

已有ID不会被改变。

先预览、不写文件：

```bash
python3 "CLL-Knowledge-Base/90_维护管理/automation/scripts/kb_maintain.py" assign-ids --dry-run
```

### 校验知识库

```bash
python3 "CLL-Knowledge-Base/90_维护管理/automation/scripts/kb_maintain.py" validate
```

输出：

- `state/last-validation.json`
- `reports/quality-report.md`

### 生成页面指纹和依赖图

```bash
python3 "CLL-Knowledge-Base/90_维护管理/automation/scripts/kb_maintain.py" manifest
```

输出：

- `state/content-manifest.json`
- `state/dependency-graph.json`

### 查看来源影响范围

```bash
python3 "CLL-Knowledge-Base/90_维护管理/automation/scripts/kb_maintain.py" impact iwcll_2018
```

这会显示由该来源支持的医学主张，以及包含这些主张的页面。

### 记录一个真实变化事件

只有确认来源确实变化后才运行：

```bash
python3 "CLL-Knowledge-Base/90_维护管理/automation/scripts/kb_maintain.py" \
  event iwcll_2018 \
  --risk 4 \
  --summary "在此准确描述已核实的来源变化"
```

生成的JSON事件具有：

```json
{
  "status": "detected",
  "candidate_only": true,
  "auto_publish": false
}
```

它只是复核任务，不代表医学结论已经改变。

同一目录还会生成同名Markdown证据变化卡，其中包括来源、风险、变化摘要、受影响主张和页面、国际与中国情境核对项以及个人处理决定。JSON供程序读取，Markdown供人在Obsidian中判断，两者共享同一`event_id`。

## 注册表

| 文件 | 作用 |
|---|---|
| `registry/sources.json` | 权威来源、辖区、频率和访问边界 |
| `registry/claims.json` | 医学主张、来源和页面映射 |
| `registry/trials.json` | 关键试验发现线索，不预设研究结论 |
| `registry/drugs.json` | 适应证特异的药物监管、医保、可及性与研发状态 |
| `schemas/page.schema.json` | 页面元数据目标结构 |
| `schemas/drug.schema.json` | 药物注册表目标结构与状态枚举 |

使用JSON是为了避免额外依赖；本地Python标准库即可运行。

## 状态与报告

| 路径 | 内容 |
|---|---|
| `state/content-manifest.json` | 页面ID、路径、来源、主张和SHA-256 |
| `state/dependency-graph.json` | 来源—主张—页面依赖关系 |
| `state/freshness.json` | 页面复核状态 |
| `state/source-freshness.json` | 权威来源的核实到期状态 |
| `state/drug-freshness.json` | 药物状态的核实到期情况 |
| `reports/quality-report.md` | 错误和警告 |
| `reports/freshness.md` | 到期、过期及未安排复核的页面 |
| `reports/source-freshness.md` | 来源从未核实、到期及过期情况 |
| `reports/drug-status.md` | 由药物注册表生成的机器状态报告 |
| `queue/detected/*.json` | 机器可读的候选变化事件 |
| `queue/detected/*.md` | 人可读的证据变化卡 |
| `../维护控制台.md` | 统一维护入口和下一步行动建议 |
| `../更新记录/YYYY-MM-DD-CLL知识库更新.md` | 每次手动周更的结论、缺口与自动化学习记录 |

## 推荐个人工作流

```text
打开维护控制台
→ 运行guide或review-next
→ 打开并核实原始来源
→ 无变化：记录核实日期
→ 有变化：自动生成证据变化卡
→ 查看影响页面
→ 在候选副本中修改
→ 重新运行维护命令
→ 确认链接、来源和新鲜度
→ 手工保留或撤销修改
```

药物状态更新必须遵守：医保申报不等于纳入、试验阶段不等于中国在招、海外获批不等于中国获批。具体规则见[药物管理与自更新规则](../药物管理与自更新规则.md)。

## 测试

```bash
python3 -m unittest discover \
  -s "CLL-Knowledge-Base/90_维护管理/automation/tests" \
  -v
```

## 故障处理

- 未知`source_id`：先更新`sources.json`，不要直接绕过检查。
- 页面没有`page_id`：运行`assign-ids`。
- 来源无法访问：保留最后已核实版本，不推断内容已撤回。
- 只有摘要：记录为发现线索，不修改核心医学结论。
- 影响分析找不到页面：检查`claims.json`中的`page_ids`和最新manifest。
