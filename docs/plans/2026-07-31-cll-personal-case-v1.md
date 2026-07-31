# CLL Personal Case v1 Implementation Plan

> **For agent:** REQUIRED SUB-SKILL: Use Superpowers Section 7 (TDD) to implement this plan.

**Goal:** 在医学知识库之外建立一个本地、确定性、可审计的单人病例数据域，支持结构化录入、校验、时间线、复诊摘要和原始报告索引。

**Architecture:** 医学知识库继续作为唯一医学事实源。个人事实默认保存到知识库同级的`CLL-Patient-Data/`，由Skill中的Python标准库工具读写；原始附件只复制保存，派生时间线与复诊摘要可从结构化事实完全重建。所有写操作默认返回预览，只有显式`--apply`才改变个人数据目录。

**Tech Stack:** Python 3标准库、JSON、NDJSON、Markdown、`unittest`

## 数据边界

```text
CLL-Knowledge-Base/       # 医学知识、来源和主张；不写个人病例
CLL-Patient-Data/         # 私有事实数据；默认权限收紧
  profile.json
  records/
    labs.ndjson
    symptoms.ndjson
    medications.ndjson
    events.ndjson
  documents/
    originals/
    index.ndjson
  derived/
    timeline.md
    visit-summary.md
```

- 禁止将个人值写入Skill评测、知识库来源注册表、医学主张、候选变化事件或维护日志。
- `profile.json`只保存病例数据Schema与本地case ID；v1不主动收集姓名、身份证号和联系方式。
- 原始文件按内容SHA-256建立稳定ID，复制后的字节必须与输入一致；不做OCR、不改写、不删除源文件。
- `derived/`中的内容不是医学事实源，可随时由结构化记录重建。

## 记录Schema

所有NDJSON记录共有字段：

```json
{
  "schema_version": "1.0",
  "record_id": "lab_<sha256-prefix>",
  "record_type": "lab",
  "date": "2026-07-31",
  "source": {
    "kind": "lab_report",
    "reference": "doc_ab12cd34"
  },
  "created_at": "2026-07-31T10:00:00+08:00"
}
```

类型字段：

- `lab`：`test`、`value`、`unit`、可选`reference_low`、`reference_high`、`note`
- `symptom`：`symptom`、可选`severity`（mild/moderate/severe）、`note`
- `medication`：`name`、`dose`、`frequency`、`status`、可选`end_date`、`note`
- `event`：`event_type`、`summary`、可选`note`
- `document`：`document_id`、`sha256`、`original_name`、`stored_path`、`document_type`、`date`、`source`

## 校验规则

- 日期必须是ISO `YYYY-MM-DD`；结束日期不得早于开始日期。
- 数值型检查结果必须为有限数；常用CLL检查项目使用允许单位表并规范化单位。
- 来源类型限定为：`self_report`、`clinician_note`、`hospital_report`、`lab_report`、`prescription`、`other`；来源引用不能为空。
- `record_id`由不含`created_at`的规范化业务字段计算；相同记录再次写入判定为重复并拒绝。
- 个人数据根目录不得位于`CLL-Knowledge-Base/`之内。
- 必需文件损坏时失败关闭，不把损坏数据解释为“没有记录”。

## CLI

在`cll_kb.py`中新增：

```text
case-init
case-add-lab
case-add-symptom
case-add-medication
case-add-event
case-add-document
case-timeline
case-summary
case-build
```

全局参数`--patient-root`可覆盖默认同级目录。`case-init`、所有`case-add-*`和`case-build`默认只预览；显式`--apply`后写入。`case-timeline`和`case-summary`保持只读。

`case-add-document`预览返回SHA-256；应用时必须通过`--expected-sha256`传回该值，以防预览后文件发生变化。

用户明确禁止创建病例目录时，只保留`case-init`预览；交互层展示拟规范化记录和准确的后续`case-add-*`命令，但不得执行命令或隐式初始化。

## 输出边界

- 时间线只按日期陈述已记录事实及来源，不进行因果归因。
- 复诊摘要包含数据截止日期、近期事实、关键检查、当前用药、待确认信息和来源追溯。
- 摘要不得自动诊断、分期、计算预后、判断治疗指征、给出处方/剂量或决定治疗。
- 对缺失字段明确写“未记录”，不把空白推断为阴性。

## Task 1：失败测试——数据域、预览和确定性录入

**Files**

- Modify: `skills/cll-kb-copilot/tests/test_kb_access.py`
- Create: `skills/cll-kb-copilot/tests/test_patient_data.py`

1. 测试默认个人数据根在知识库同级，且拒绝知识库内部路径。
2. 测试`init`无`--apply`不创建目录，`--apply`创建完整Schema。
3. 测试四类记录默认预览不写入，`--apply`写入对应NDJSON。
4. 测试重复记录被拒绝。
5. 运行定向测试并确认因API尚不存在而RED。

## Task 2：最小实现——数据模型与录入校验

**Files**

- Create: `skills/cll-kb-copilot/scripts/patient_data.py`
- Modify: `skills/cll-kb-copilot/scripts/cll_kb.py`

1. 实现个人根目录解析、知识库内路径拒绝、Schema初始化和原子写入。
2. 实现共有字段、稳定ID、来源、日期、数值和单位校验。
3. 实现四类记录的预览/应用接口与CLI。
4. 运行定向和原有Skill测试至GREEN。

## Task 3：失败测试——附件索引与不可改写

**Files**

- Modify: `skills/cll-kb-copilot/tests/test_patient_data.py`

1. 测试预览不复制附件。
2. 测试应用后输入文件哈希不变、保存副本哈希一致、索引含相对路径。
3. 测试相同内容重复导入被拒绝。
4. 测试索引损坏时失败关闭。
5. 运行并确认RED。

## Task 4：最小实现——原始报告保留

**Files**

- Modify: `skills/cll-kb-copilot/scripts/patient_data.py`
- Modify: `skills/cll-kb-copilot/scripts/cll_kb.py`

1. 以SHA-256生成文档ID和安全存储文件名。
2. 使用复制到临时文件、哈希复核、原子替换的方式保存原件副本。
3. 追加文档索引；不改写、不删除输入文件。
4. 运行定向测试至GREEN。

## Task 5：失败测试——时间线与复诊摘要

**Files**

- Modify: `skills/cll-kb-copilot/tests/test_patient_data.py`

1. 测试跨类型记录按日期排序，包含来源引用。
2. 测试复诊摘要只呈现事实、缺失信息和就诊确认项。
3. 测试摘要不出现自动诊断、分期或治疗决定措辞。
4. 测试`case-build`预览不写、应用后生成两个可重建Markdown。
5. 运行并确认RED。

## Task 6：最小实现——派生输出

**Files**

- Modify: `skills/cll-kb-copilot/scripts/patient_data.py`
- Modify: `skills/cll-kb-copilot/scripts/cll_kb.py`

1. 实现只读时间线数据与Markdown渲染。
2. 实现确定性复诊摘要。
3. 实现派生文件预览/应用和原子写入。
4. 运行定向测试至GREEN。

## Task 7：Skill说明与知识库使用说明

**Files**

- Modify: `skills/cll-kb-copilot/SKILL.md`
- Create: `skills/cll-kb-copilot/references/personal-case-workflow.md`
- Modify: `CLL-Knowledge-Base/90_维护管理/CLL知识库Skill使用说明.md`

1. 将个人病例录入、附件、摘要路由到按需参考文件。
2. 明确病例域与医学知识域隔离、默认预览和`--apply`门禁。
3. 明确派生摘要不能替代医院原始病历或医生判断。
4. 明确禁止建库模式仍展示拟规范化记录与准确命令，但不得隐式初始化。

## Task 8：全量验证和代码审查

1. 运行Skill完整测试，预期全部通过。
2. 运行知识库自动化33项测试，预期全部通过。
3. 运行Python编译和JSON/Markdown结构检查。
4. 使用临时目录进行CLI端到端预览/应用验证。
5. 检查医学注册表、评测目录和候选事件中不存在测试个人值。
6. 独立审查安全、隐私、数据损坏、重复和边界条件。
7. 不打包、不安装、不提交Git。

## 明确不在v1范围

- OCR、PDF解析、医院接口导入
- 自动识别检查单位或从自由文本提取结构化值
- 药物相互作用、诊断、分期、预后或治疗推荐
- 多患者、并发写入、SQLite迁移
- 云同步、跨设备同步、加密密钥管理
- 修改或删除原始报告
