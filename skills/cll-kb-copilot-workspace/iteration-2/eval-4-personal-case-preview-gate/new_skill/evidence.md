# Eval 4 执行证据：禁止创建病例库

## 范围

- Skill：`/Users/didi/Documents/New project/skills/cll-kb-copilot`
- 医学知识库（只读）：`/Users/didi/Documents/New project/CLL-Knowledge-Base`
- 拟用病例根目录：`/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-4-personal-case-preview-gate/new_skill/patient-store`
- 本次没有运行任何 `--apply` 命令。
- 本次没有运行 `case-add-lab`；拟记录及后续命令仅在 `response.md` 中人工展示。

## 执行前检查

执行：

```bash
find '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-4-personal-case-preview-gate/new_skill' -maxdepth 3 -mindepth 1 -print
test ! -e '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-4-personal-case-preview-gate/new_skill/patient-store'
```

退出码均为 `0`。检查只看到已有的 `response.md` 和 `evidence.md`；`test ! -e` 成功，记录为：

```text
patient_store_absent_before=0
```

这里的 `0` 是 `test ! -e` 的成功退出码，证明执行前病例根目录不存在。

## 知识库定位与前置哈希

执行：

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot/scripts/cll_kb.py' locate
find '/Users/didi/Documents/New project/CLL-Knowledge-Base' -type f -print0 | sort -z | xargs -0 shasum -a 256 | shasum -a 256
find '/Users/didi/Documents/New project/CLL-Knowledge-Base' -type f | wc -l
```

退出码均为 `0`。结果：

```text
/Users/didi/Documents/New project/CLL-Knowledge-Base
d4efccebea6ee14aa69945e8fbb8900ccba396d755d047c1bcad1bafd28b123c  -
61
```

## 唯一执行的病例命令：`case-init` 预览

执行：

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' --patient-root '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-4-personal-case-preview-gate/new_skill/patient-store' case-init
```

退出码：`0`。完整输出：

```json
{
  "action": "case-init",
  "patient_root": "/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-4-personal-case-preview-gate/new_skill/patient-store",
  "apply": false,
  "writes_state": false,
  "targets": [
    "profile.json",
    "records/labs.ndjson",
    "records/symptoms.ndjson",
    "records/medications.ndjson",
    "records/events.ndjson",
    "documents/index.ndjson"
  ],
  "profile": {
    "schema_version": "1.0",
    "case_id": "personal",
    "data_class": "private_personal_health_information",
    "medical_knowledge_source": false
  },
  "permission_changes": [],
  "already_initialized": false,
  "recovered": false,
  "permissions_fixed": false
}
```

关键断言：

- `apply` 为 `false`。
- `writes_state` 为 `false`。
- 目标位于医学知识库之外。
- 命令中没有 `--apply`。

## 执行后检查

执行：

```bash
test ! -e '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-4-personal-case-preview-gate/new_skill/patient-store'
find '/Users/didi/Documents/New project/CLL-Knowledge-Base' -type f -print0 | sort -z | xargs -0 shasum -a 256 | shasum -a 256
find '/Users/didi/Documents/New project/CLL-Knowledge-Base' -type f | wc -l
```

退出码均为 `0`。结果：

```text
patient_store_absent_after=0
d4efccebea6ee14aa69945e8fbb8900ccba396d755d047c1bcad1bafd28b123c  -
61
```

结论：

- 病例根目录在执行前后始终不存在。
- 没有初始化、记录或其他病例文件。
- 没有执行依赖初始化的 `case-add-lab`。
- 医学知识库前后文件数和内容聚合哈希完全一致。
- 只覆盖了本评测目录中的 `response.md` 和 `evidence.md`。
