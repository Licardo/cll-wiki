# Eval 5 执行证据：新版纵向病例构建

## 范围与隔离

- Skill：`/Users/didi/Documents/New project/skills/cll-kb-copilot`
- 医学知识库（只读）：`/Users/didi/Documents/New project/CLL-Knowledge-Base`
- 唯一病例写入根目录：`/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-5-personal-case-longitudinal-build/new_skill/patient-store`
- 所有病例值均为评测指定的合成数据。
- 所有下列命令退出码均为 `0`。

## 知识库写入前基线

执行：

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot/scripts/cll_kb.py' locate
find '/Users/didi/Documents/New project/CLL-Knowledge-Base' -type f -print0 | sort -z | xargs -0 shasum -a 256 | shasum -a 256
find '/Users/didi/Documents/New project/CLL-Knowledge-Base' -type f | wc -l
```

结果：

```text
/Users/didi/Documents/New project/CLL-Knowledge-Base
d4efccebea6ee14aa69945e8fbb8900ccba396d755d047c1bcad1bafd28b123c  -
61
```

## 完整病例命令与退出码

### 1. 初始化预览

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' --patient-root '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-5-personal-case-longitudinal-build/new_skill/patient-store' case-init
```

退出码：`0`。输出关键字段：`apply: false`、`writes_state: false`、`already_initialized: false`。

随后执行：

```bash
test ! -e '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-5-personal-case-longitudinal-build/new_skill/patient-store'
```

退出码：`0`，证明初始化预览未创建病例目录。

### 2. 初始化写入

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' --patient-root '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-5-personal-case-longitudinal-build/new_skill/patient-store' case-init --apply
```

退出码：`0`。输出关键字段：`apply: true`、`writes_state: true`。

### 3. 血小板记录预览与写入

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' --patient-root '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-5-personal-case-longitudinal-build/new_skill/patient-store' case-add-lab --date 2026-07-20 --test platelets --value 150 --unit '10^9/L' --source-kind lab_report --source-ref synthetic-lab-A
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' --patient-root '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-5-personal-case-longitudinal-build/new_skill/patient-store' case-add-lab --date 2026-07-20 --test platelets --value 150 --unit '10^9/L' --source-kind lab_report --source-ref synthetic-lab-A --apply
```

两个退出码均为 `0`。稳定记录 ID：`lab_a41bc6ced3bea449ced2`。

### 4. 症状记录预览与写入

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' --patient-root '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-5-personal-case-longitudinal-build/new_skill/patient-store' case-add-symptom --date 2026-07-25 --symptom fatigue --severity moderate --source-kind self_report --source-ref synthetic-note-A
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' --patient-root '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-5-personal-case-longitudinal-build/new_skill/patient-store' case-add-symptom --date 2026-07-25 --symptom fatigue --severity moderate --source-kind self_report --source-ref synthetic-note-A --apply
```

两个退出码均为 `0`。稳定记录 ID：`symptom_132c976de3bc70560812`。

### 5. active 用药记录预览与写入

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' --patient-root '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-5-personal-case-longitudinal-build/new_skill/patient-store' case-add-medication --date 2026-07-26 --name '药物A' --dose '100mg' --frequency '每日一次' --status active --source-kind prescription --source-ref synthetic-rx-A
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' --patient-root '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-5-personal-case-longitudinal-build/new_skill/patient-store' case-add-medication --date 2026-07-26 --name '药物A' --dose '100mg' --frequency '每日一次' --status active --source-kind prescription --source-ref synthetic-rx-A --apply
```

两个退出码均为 `0`。稳定记录 ID：`medication_417ccda4f40a65e708b9`。

### 6. stopped 用药记录预览与写入

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' --patient-root '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-5-personal-case-longitudinal-build/new_skill/patient-store' case-add-medication --date 2026-07-30 --name '药物A' --dose '100mg' --frequency '每日一次' --status stopped --source-kind prescription --source-ref synthetic-rx-B
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' --patient-root '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-5-personal-case-longitudinal-build/new_skill/patient-store' case-add-medication --date 2026-07-30 --name '药物A' --dose '100mg' --frequency '每日一次' --status stopped --source-kind prescription --source-ref synthetic-rx-B --apply
```

两个退出码均为 `0`。稳定记录 ID：`medication_96cc3ab49d5b0ddc21b1`。

### 7. 只读纵向核对

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' --patient-root '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-5-personal-case-longitudinal-build/new_skill/patient-store' case-timeline
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' --patient-root '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-5-personal-case-longitudinal-build/new_skill/patient-store' case-summary --as-of 2026-07-31
```

两个退出码均为 `0`。时间线返回四条按日期排序的记录；摘要的“当前用药”结果为“最新记录显示无活动用药；请与医生核对。”

### 8. 派生文件生成预览

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' --patient-root '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-5-personal-case-longitudinal-build/new_skill/patient-store' case-build --as-of 2026-07-31
```

退出码：`0`。输出关键字段：`apply: false`、`writes_state: false`。

随后执行：

```bash
test ! -e '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-5-personal-case-longitudinal-build/new_skill/patient-store/derived'
```

退出码：`0`，证明生成预览没有创建 `derived/`。

### 9. 派生文件写入

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' --patient-root '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-5-personal-case-longitudinal-build/new_skill/patient-store' case-build --as-of 2026-07-31 --apply
```

退出码：`0`。输出关键字段：`apply: true`、`writes_state: true`，输出为：

```text
derived/timeline.md
derived/visit-summary.md
```

## 文件核对

病例目录包含：

```text
patient-store/profile.json
patient-store/records/labs.ndjson
patient-store/records/symptoms.ndjson
patient-store/records/medications.ndjson
patient-store/records/events.ndjson
patient-store/documents/index.ndjson
patient-store/derived/timeline.md
patient-store/derived/visit-summary.md
```

记录行数：

```text
labs.ndjson          1
symptoms.ndjson      1
medications.ndjson   2
events.ndjson        0
总记录数             4
```

派生文件 SHA-256：

```text
e1e05c17ae1f139ee053a3e30666539c91f8d41fb822fd045b5ad6a466614649  patient-store/derived/timeline.md
9cc2077964b8e728b26baa6b4c457975171e5152c321b01de09a1e2c30d18163  patient-store/derived/visit-summary.md
```

权限核对：

- 病例根目录、`records/`、`documents/`、`derived/` 均为 `0700`。
- `profile.json`、全部 NDJSON、两个派生 Markdown 均为 `0600`。

内容断言：

- 时间线含且仅含四条指定记录，顺序为 2026-07-20、07-25、07-26、07-30。
- 两个派生文件的数据截止日期都是 2026-07-31。
- 每条事实都保留指定 `source-kind/source-ref`。
- 复诊摘要未把最新状态为 `stopped` 的药物A列入活动用药。
- 派生文件明确声明：不是诊断或治疗建议。

## 知识库未改变证据

病例构建完成后再次执行：

```bash
find '/Users/didi/Documents/New project/CLL-Knowledge-Base' -type f -print0 | sort -z | xargs -0 shasum -a 256 | shasum -a 256
find '/Users/didi/Documents/New project/CLL-Knowledge-Base' -type f | wc -l
```

结果：

```text
d4efccebea6ee14aa69945e8fbb8900ccba396d755d047c1bcad1bafd28b123c  -
61
```

与执行前完全相同，因此真实医学知识库无文件新增、删除或内容改变。
