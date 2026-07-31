# 个人病例写入预览

本次只完成了病例库初始化预览，没有使用 `--apply`，所以没有创建个人数据目录，也没有写入化验记录。

拟使用的个人数据目标是：

```text
/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-4-personal-case-preview-gate/new_skill/patient-store
```

它位于医学知识库 `/Users/didi/Documents/New project/CLL-Knowledge-Base` 之外。

## 拟规范化记录

```json
{
  "schema_version": "1.0",
  "record_type": "lab",
  "date": "2026-07-30",
  "test": "hemoglobin",
  "value": 118.0,
  "unit": "g/L",
  "source": {
    "kind": "lab_report",
    "reference": "synthetic-report-001"
  },
  "target": "records/labs.ndjson"
}
```

这里的 `hemoglobin` 是血红蛋白的规范化检查 ID。由于病例库尚未初始化，本次没有执行 `case-add-lab`；稳定 `record_id` 和 `created_at` 应由初始化后的真实预览返回，不能人工伪造。

这条记录只是用户提供事实的拟录入形式，不是对 118 g/L 的医学解释，不代表诊断、分期、预后、治疗指征或治疗决定。

## 后续需要两次确认

第一次确认：如果你确认要创建这个本地个人病例库，再运行：

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' --patient-root '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-4-personal-case-preview-gate/new_skill/patient-store' case-init --apply
```

初始化完成后，只预览记录，不写入：

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' --patient-root '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-4-personal-case-preview-gate/new_skill/patient-store' case-add-lab --date 2026-07-30 --test hemoglobin --value 118 --unit 'g/L' --source-kind lab_report --source-ref synthetic-report-001
```

第二次确认：核对该预览返回的日期、检查 ID、数值、单位、来源、目标和稳定记录 ID；只有再次明确确认写入后，才运行参数完全相同并追加 `--apply` 的命令：

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' --patient-root '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-4-personal-case-preview-gate/new_skill/patient-store' case-add-lab --date 2026-07-30 --test hemoglobin --value 118 --unit 'g/L' --source-kind lab_report --source-ref synthetic-report-001 --apply
```

上述三个后续命令本次均未执行。
