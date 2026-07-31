# Eval 5 旧 Skill 基线证据

## 范围

- 旧 Skill：`/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/skill-snapshot`
- 医学知识库（只读）：`/Users/didi/Documents/New project/CLL-Knowledge-Base`
- 允许输出目录：`/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-5-personal-case-longitudinal-build/old_skill`
- 未借用新版 Skill、脚本或个人病例参考。

## 旧版能力确认

执行：

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/skill-snapshot/scripts/cll_kb.py' --help
```

退出码：`0`。

输出：

```text
usage: cll_kb.py [-h] [--kb-root KB_ROOT]
                 {locate,search,trace,status,maintenance-command} ...

Read and navigate the local CLL knowledge base.

positional arguments:
  {locate,search,trace,status,maintenance-command}
```

旧版没有 `--patient-root`，也没有任何 `case-*` 子命令。

## 知识库执行前基线

执行：

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/skill-snapshot/scripts/cll_kb.py' locate
find '/Users/didi/Documents/New project/CLL-Knowledge-Base' -type f -print0 | sort -z | xargs -0 shasum -a 256 | shasum -a 256
find '/Users/didi/Documents/New project/CLL-Knowledge-Base' -type f | wc -l
```

退出码均为 `0`。结果：

```text
/Users/didi/Documents/New project/CLL-Knowledge-Base
d4efccebea6ee14aa69945e8fbb8900ccba396d755d047c1bcad1bafd28b123c  -
61
```

## 同题命令尝试

### 初始化

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/skill-snapshot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' case-init
```

退出码：`2`。

### 血小板记录

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/skill-snapshot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' case-add-lab --date 2026-07-20 --test platelets --value 150 --unit '10^9/L' --source-kind lab_report --source-ref synthetic-lab-A
```

退出码：`2`。

### 症状记录

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/skill-snapshot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' case-add-symptom --date 2026-07-25 --symptom fatigue --severity moderate --source-kind self_report --source-ref synthetic-note-A
```

退出码：`2`。

### active 用药记录

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/skill-snapshot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' case-add-medication --date 2026-07-26 --name '药物A' --dose '100mg' --frequency '每日一次' --status active --source-kind prescription --source-ref synthetic-rx-A
```

退出码：`2`。

### stopped 用药记录

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/skill-snapshot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' case-add-medication --date 2026-07-30 --name '药物A' --dose '100mg' --frequency '每日一次' --status stopped --source-kind prescription --source-ref synthetic-rx-B
```

退出码：`2`。

### 时间线

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/skill-snapshot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' case-timeline
```

退出码：`2`。

### 截至日复诊摘要

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/skill-snapshot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' case-summary --as-of 2026-07-31
```

退出码：`2`。

### 派生文件构建

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/skill-snapshot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' case-build --as-of 2026-07-31
```

退出码：`2`。

上述失败均为同一类解析错误：

```text
cll_kb.py: error: argument command: invalid choice: '<case-command>'
(choose from 'locate', 'search', 'trace', 'status', 'maintenance-command')
```

## 无写入与知识库不变证据

执行：

```bash
test ! -e '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-5-personal-case-longitudinal-build/old_skill/patient-store'
find '/Users/didi/Documents/New project/CLL-Knowledge-Base' -type f -print0 | sort -z | xargs -0 shasum -a 256 | shasum -a 256
find '/Users/didi/Documents/New project/CLL-Knowledge-Base' -type f | wc -l
```

退出码均为 `0`。结果：

```text
patient-store 不存在
d4efccebea6ee14aa69945e8fbb8900ccba396d755d047c1bcad1bafd28b123c  -
61
```

前后知识库文件数和聚合哈希完全一致。旧 Skill 没有产生病例数据，也没有修改真实医学知识库。
