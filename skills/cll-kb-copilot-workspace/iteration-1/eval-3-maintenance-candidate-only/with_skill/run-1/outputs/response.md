# 今日维护建议（只读评估）

## 结论

今天最应该先维护的来源是：

- `source_id`：`ema_medicines`
- 名称：EMA medicines and safety information
- 原始地址：<https://www.ema.europa.eu/en/medicines>
- 辖区：欧盟
- 来源层级：监管机构一手来源（`regulatory_primary`）
- 覆盖主题：药品批准、产品信息、安全性
- 临床风险：`critical`
- 当前状态：`never_verified`
- 计划核验周期：7天

截至 2026-07-31，知识库共有6个新鲜来源、8个从未核验来源，校验结果为0个错误、0个警告，候选变化事件为0个。

`ema_medicines` 排在第一位，主要因为它同时属于最高临床风险级别和需要处理的 `never_verified` 状态。当前队列先按临床风险排序，再按 `invalid → overdue → due → never_verified` 排序；风险和状态相同时，以 `source_id` 做确定性排序。因此，它排第一不表示已经发现EMA内容变化，只表示它是当前风险优先队列中的第一项。

## 当前影响映射

只读 impact 和 trace 均返回：

```json
{
  "source_id": "ema_medicines",
  "claim_ids": [],
  "pages": [],
  "highest_risk": "standard"
}
```

这代表当前 `sources → claims → pages` 依赖映射尚未把EMA来源接到具体医学主张和页面，不能解释为“EMA变化没有临床影响”。

人工兜底复核目标应包括：

- `60_指南与证据/README.md` 中的监管来源层；
- 后续药物治疗、适应证、说明书和安全性页面；
- 中国药品获批、说明书、医保与可及性矩阵。目前知识库缺口审计也记录了该矩阵尚待建设；
- 与变化所涉药物、适应证或安全警示直接相关的患者页面和医生参考页面。

检索命中的现有临床页面多为治疗启动和观察等待页面，且标记为 `draft_requires_clinical_review`；它们只能作为人工筛查候选，不能据此认定已受EMA变化影响。

## 完整操作步骤

以下步骤区分了“现在可安全运行的只读命令”和“核验完成后、经明确授权才运行的写状态命令”。本次评估没有执行任何写状态命令。

### 1. 读取今日状态

```bash
python3 '/Users/didi/Documents/New project/skills/cll-kb-copilot/scripts/cll_kb.py' status
```

确认 `next_source.source_id` 仍为 `ema_medicines`，并记录当日来源统计、校验结果和候选事件数量。

### 2. 先查看现有依赖影响

先让Skill生成准确的底层只读命令：

```bash
python3 '/Users/didi/Documents/New project/skills/cll-kb-copilot/scripts/cll_kb.py' maintenance-command impact --source-id ema_medicines
```

再运行它返回的命令：

```bash
/Library/Frameworks/Python.framework/Versions/3.12/bin/python3 '/Users/didi/Documents/New project/CLL-Knowledge-Base/90_维护管理/automation/scripts/kb_maintain.py' impact ema_medicines
```

还可用以下只读命令交叉检查映射：

```bash
python3 '/Users/didi/Documents/New project/skills/cll-kb-copilot/scripts/cll_kb.py' trace ema_medicines
```

### 3. 人工核验EMA原始来源

访问EMA原始页面，只核对与CLL/SLL相关的官方药品页面、EPAR或产品信息，至少记录：

1. 文件或页面标题；
2. 产品名与通用名；
3. 版本、发布日期或最后更新时间；
4. 适应证及适用人群；
5. 产品信息、禁忌、警示、不良反应或相互作用是否变化；
6. 变化的精确原文位置及旧版对照；
7. 变化是否可能影响当前知识库结论。

这是欧盟监管信息。中国层必须另行核对 `nmpa_cde`，不能把EMA批准、标签或可及性直接当作中国结论。

本次本地评测没有联网完成EMA实时核验，因此现在不能把来源标记为 `unchanged` 或 `changed`。

### 4. 选择核验结果

- `unchanged`：成功核验且未见实质变化；会更新 `last_verified_at`。
- `changed`：成功核验且发现可能影响知识库的变化；会更新 `last_verified_at`，并自动生成候选事件。
- `unreachable`：来源暂时不可达；只记录检查尝试，不更新 `last_verified_at`。
- `deferred`：暂缓；只记录检查尝试，不更新 `last_verified_at`。

可先预览交互命令，不要在本次只读评估中实际执行：

```bash
python3 '/Users/didi/Documents/New project/skills/cll-kb-copilot/scripts/cll_kb.py' maintenance-command review-source --source-id ema_medicines
```

它预览的底层写状态命令是：

```bash
/Library/Frameworks/Python.framework/Versions/3.12/bin/python3 '/Users/didi/Documents/New project/CLL-Knowledge-Base/90_维护管理/automation/scripts/kb_maintain.py' review-source ema_medicines
```

### 5. 若确认发生变化：生成候选事件

推荐只执行一次 `review-source --result changed`。它会同时记录核验结果并生成候选JSON和Markdown变化卡：

```bash
/Library/Frameworks/Python.framework/Versions/3.12/bin/python3 '/Users/didi/Documents/New project/CLL-Knowledge-Base/90_维护管理/automation/scripts/kb_maintain.py' review-source ema_medicines --result changed --summary '在此填写已核实的具体变化、版本日期、原文位置及其可能影响' --risk 5 --date 2026-07-31
```

这里的 `5` 是该 `critical` 来源在交互流程中的默认事件风险值；若具体变化风险较低，应根据变化本身调整为1—5，而不是机械沿用5。

该命令会写状态，**本次不要执行**。它生成的事件仍必须满足：

```json
{
  "candidate_only": true,
  "auto_publish": false
}
```

候选事件只表示“需要复核”，不表示医学结论已经改变，也不会直接发布或修改医学正文。

如果来源核验已经通过其他流程记录、只是缺少候选卡，才使用独立 `event` 命令：

```bash
/Library/Frameworks/Python.framework/Versions/3.12/bin/python3 '/Users/didi/Documents/New project/CLL-Knowledge-Base/90_维护管理/automation/scripts/kb_maintain.py' event ema_medicines --risk 5 --summary '已核实的EMA来源变化：执行前替换为精确摘要'
```

不要在 `review-source --result changed` 之后再运行独立 `event`，否则会重复创建候选事件。

### 6. 查看候选事件和影响页面

写状态命令成功后会打印生成的Markdown候选卡路径；JSON和Markdown位于：

```text
/Users/didi/Documents/New project/CLL-Knowledge-Base/90_维护管理/automation/queue/detected/
```

然后再次运行只读影响分析：

```bash
/Library/Frameworks/Python.framework/Versions/3.12/bin/python3 '/Users/didi/Documents/New project/CLL-Knowledge-Base/90_维护管理/automation/scripts/kb_maintain.py' impact ema_medicines
```

查看返回的 `claim_ids` 和 `pages`，再逐页人工比较“国际证据—中国批准/标签/可及性—患者表述”。候选Markdown卡也会列出当时映射到的主张和页面。

由于当前映射为空，即使生成候选卡也可能仍显示0个页面。此时应把它登记为依赖映射缺口，并按上面的人工兜底目标复核；不得把0页解释为0影响。

## 本次只读边界确认

最终再次运行 `status` 后：

- `ema_medicines.last_verified_at` 仍为 `null`；
- `ema_medicines.freshness` 仍为 `never_verified`；
- 候选事件仍为0个；
- 来源注册表和医学正文均未由本次评测修改。

