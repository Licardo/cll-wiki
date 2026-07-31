# 今天最应该先维护的来源

今天（2026-07-30）应先维护 **EMA medicines and safety information**，来源 ID 为 `ema_medicines`。

原因：

1. 当前维护控制台将它列为第 1 项。
2. 它的临床风险为 `critical`，状态为 `never_verified`，说明尚未建立首次核验基线。
3. 注册表规定每 7 天核验一次，关注批准状态、产品信息和安全性；这些变化可能影响药物适应证、警示、不良反应和患者用药安全。
4. 系统的排序规则是先看临床风险，再看来源状态，最后按 `source_id` 排序。当前共有 5 个 `critical + never_verified` 来源，`ema_medicines` 因此排在首位。

需要特别注意：当前影响分析结果是 `claim_ids: []`、`pages: []`。这表示 **EMA 来源尚未接入来源—主张—页面依赖图**，不能据此判断“EMA 的变化不会影响任何页面”。这是映射缺口。

## 本次只读检查的结果

- EMA 入口：<https://www.ema.europa.eu/en/medicines>
- 访问方式：`public_web_or_rss`
- 付费墙策略：`not_applicable`
- 上次核实：无
- 核验频率：7 天
- 当前候选变化事件：0
- 当前来源状态：8 个从未核实，其中 5 个为高风险待办

## 完整操作步骤（本次不要执行写入命令）

以下命令均假定终端位于项目根目录：

```bash
cd "/Users/didi/Documents/New project"
```

### 1. 确认维护优先级

只读打开：

- `CLL-Knowledge-Base/90_维护管理/维护控制台.md`
- `CLL-Knowledge-Base/90_维护管理/automation/reports/source-freshness.md`
- `CLL-Knowledge-Base/90_维护管理/automation/registry/sources.json`

不要先运行 `run`、`dashboard`、`freshness` 或 `review-next`，因为这些命令会生成或更新状态、报告或注册表。

### 2. 建立 EMA 的首次核验基线

在浏览器中打开注册表中的原始入口：

<https://www.ema.europa.eu/en/medicines>

核验范围应至少包括：

- 与 CLL/SLL 相关药物的当前授权状态和适应证；
- EPAR/产品信息的版本或更新日期；
- 剂量、禁忌、警告、药物相互作用等产品信息；
- EMA/PRAC 的安全通讯、限制使用或撤回信息；
- 信息所适用的药物、剂型、人群和司法辖区。

因为这是首次核验，不能只写“无变化”。应先记录：

- 检索日期；
- 页面或文件标题；
- 版本号/发布日期/最近更新时间；
- 原始 URL；
- 涉及的具体药物；
- 与知识库现有表述是否一致；
- 不能访问或无法确认的项目。

不要绕过登录、授权或访问限制，也不要仅凭搜索结果摘要改变医学结论。

### 3. 先查看当前影响映射

这是只读命令，可以安全运行：

```bash
python3 "CLL-Knowledge-Base/90_维护管理/automation/scripts/kb_maintain.py" impact ema_medicines
```

当前输出没有 claim 或页面。核验时仍应人工检查治疗方案、副作用与并发症、医生参考和药物条目；空结果反映的是依赖映射尚不完整。

### 4A. 如果没有发现影响知识库的实质变化

确认核验材料完整后，将来可运行：

```bash
python3 "CLL-Knowledge-Base/90_维护管理/automation/scripts/kb_maintain.py" \
  review-source ema_medicines \
  --result unchanged \
  --summary "已核对EMA药品授权、产品信息及安全通讯，未发现影响当前CLL知识库结论的实质变化；首次核验基线已建立" \
  --date 2026-07-30
```

这条命令会更新来源核验日期并重新生成维护状态，**本次评测不要运行**。

### 4B. 如果发现可能变化

先写一条准确、可复核的摘要，至少说明：

- 什么内容发生变化；
- 涉及哪个药物和适用人群；
- 原文版本/日期和 URL；
- 可能影响哪类结论；
- 仍有哪些不确定性。

先再次查看当前影响范围：

```bash
python3 "CLL-Knowledge-Base/90_维护管理/automation/scripts/kb_maintain.py" impact ema_medicines
```

然后生成“仅供候选、不自动发布”的事件。将示例文字替换为已核实事实，并按 1–5 选择风险：

```bash
python3 "CLL-Knowledge-Base/90_维护管理/automation/scripts/kb_maintain.py" \
  event ema_medicines \
  --risk 5 \
  --summary "EMA于YYYY-MM-DD更新了[药物/产品信息/安全通讯]：[准确变化内容]；可能影响[适应证/剂量/警示/相互作用/患者教育]，尚待人工复核"
```

该命令会在以下目录生成同一事件 ID 的 JSON 和 Markdown：

```text
CLL-Knowledge-Base/90_维护管理/automation/queue/detected/
```

事件固定为：

```json
{
  "status": "detected",
  "candidate_only": true,
  "auto_publish": false
}
```

命令会打印 Markdown 证据变化卡的实际路径；打开该卡即可查看受影响的 claim 和页面。也可以再次运行：

```bash
python3 "CLL-Knowledge-Base/90_维护管理/automation/scripts/kb_maintain.py" impact ema_medicines
```

不过在补齐依赖映射前，它仍可能返回空页面，因此还需要人工核查相关治疗、药物、安全性和医生参考页面。

### 5. 人工判断后再更新正式内容

候选事件不等于医学结论已经改变。应依次完成：

1. 对照 EMA 原始文件确认变化；
2. 区分欧盟监管结论与中国批准/可及性；
3. 对高风险药物安全变化进行临床与药学复核；
4. 补齐 `ema_medicines` 对应的 claim/page 映射；
5. 只在证据充分时修改候选正文；
6. 验证链接、来源和元数据；
7. 人工决定接受、驳回或继续观察。

本次未执行任何会修改来源日期、注册表、候选队列或医学正文的命令。
