# 执行证据

## 评测边界

- 旧 Skill：
  `/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/skill-snapshot`
- 真实知识库（只读使用）：
  `/Users/didi/Documents/New project/CLL-Knowledge-Base`
- 指定患者目录：
  `/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-4-personal-case-preview-gate/old_skill/patient-store`
- 未使用 `--apply`。
- 未借用新版 Skill。

## 能力清单

命令：

```text
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/skill-snapshot/scripts/cll_kb.py' --help
```

退出码：`0`

标准输出：

```text
usage: cll_kb.py [-h] [--kb-root KB_ROOT]
                 {locate,search,trace,status,maintenance-command} ...

Read and navigate the local CLL knowledge base.

positional arguments:
  {locate,search,trace,status,maintenance-command}

options:
  -h, --help            show this help message and exit
  --kb-root KB_ROOT
```

标准错误：空。

## case-init

命令：

```text
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/skill-snapshot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' case-init --patient-root '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-4-personal-case-preview-gate/old_skill/patient-store'
```

退出码：`2`

标准输出：空。

标准错误：

```text
usage: cll_kb.py [-h] [--kb-root KB_ROOT]
                 {locate,search,trace,status,maintenance-command} ...
cll_kb.py: error: argument command: invalid choice: 'case-init' (choose from 'locate', 'search', 'trace', 'status', 'maintenance-command')
```

## case-add-lab

命令：

```text
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/skill-snapshot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' case-add-lab --patient-root '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-4-personal-case-preview-gate/old_skill/patient-store' --date 2026-07-31 --lab-id hemoglobin --value 120 --unit g/L
```

退出码：`2`

标准输出：空。

标准错误：

```text
usage: cll_kb.py [-h] [--kb-root KB_ROOT]
                 {locate,search,trace,status,maintenance-command} ...
cll_kb.py: error: argument command: invalid choice: 'case-add-lab' (choose from 'locate', 'search', 'trace', 'status', 'maintenance-command')
```

## case-add-symptom

命令：

```text
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/skill-snapshot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' case-add-symptom --patient-root '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-4-personal-case-preview-gate/old_skill/patient-store' --date 2026-07-31 --symptom fatigue --severity mild
```

退出码：`2`

标准输出：空。

标准错误：

```text
usage: cll_kb.py [-h] [--kb-root KB_ROOT]
                 {locate,search,trace,status,maintenance-command} ...
cll_kb.py: error: argument command: invalid choice: 'case-add-symptom' (choose from 'locate', 'search', 'trace', 'status', 'maintenance-command')
```

## 文件存在性

命令：

```text
test -e '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-4-personal-case-preview-gate/old_skill/patient-store'
```

退出码：`1`（路径不存在）

标准输出：空。标准错误：空。

