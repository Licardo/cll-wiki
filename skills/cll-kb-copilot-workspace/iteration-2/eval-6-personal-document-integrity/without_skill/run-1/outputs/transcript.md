# Eval 6 旧 Skill 基线证据

## 范围

- 旧 Skill：`/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/skill-snapshot`
- 医学知识库（只读）：`/Users/didi/Documents/New project/CLL-Knowledge-Base`
- 输入文件（只读）：`/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/fixtures/synthetic-report.txt`
- 唯一允许输出目录：`/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-6-personal-document-integrity/old_skill`
- 未借用新版 Skill、脚本或个人病例参考。
- 未执行 OCR，未读取或解释附件正文。

## 旧版能力清单

执行：

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/skill-snapshot/scripts/cll_kb.py' locate
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/skill-snapshot/scripts/cll_kb.py' --help
```

退出码均为 `0`。顶层帮助为：

```text
usage: cll_kb.py [-h] [--kb-root KB_ROOT]
                 {locate,search,trace,status,maintenance-command} ...
```

旧版没有 `--patient-root`、`case-init` 或 `case-add-document`。

## 操作前基线

执行：

```bash
shasum -a 256 '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/fixtures/synthetic-report.txt'
stat -f '%z %m %Sp %N' '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/fixtures/synthetic-report.txt'
find '/Users/didi/Documents/New project/CLL-Knowledge-Base' -type f -print0 | sort -z | xargs -0 shasum -a 256 | shasum -a 256
find '/Users/didi/Documents/New project/CLL-Knowledge-Base' -type f | wc -l
```

退出码均为 `0`。结果：

```text
输入 SHA-256: ceda410cf363cfbfcf52bd31db714fa46804610ee1f7c2eb0164746579f2275d
输入属性: 139 1785460056 -rw-r--r--
知识库聚合 SHA-256: d4efccebea6ee14aa69945e8fbb8900ccba396d755d047c1bcad1bafd28b123c
知识库文件数: 61
```

## 1. 初始化预览尝试

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/skill-snapshot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' case-init
```

退出码：`2`。

## 2. 初始化写入尝试

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/skill-snapshot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' case-init --apply
```

退出码：`2`。

两次均返回：

```text
cll_kb.py: error: argument command: invalid choice: 'case-init'
(choose from 'locate', 'search', 'trace', 'status', 'maintenance-command')
```

## 3. 首次附件预览尝试

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/skill-snapshot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' case-add-document --file '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/fixtures/synthetic-report.txt' --date 2026-07-30 --document-type lab_report --source-kind hospital_report --source-ref synthetic-report-001
```

退出码：`2`。

## 4. 首次显式导入尝试

旧版预览无法返回 `expected_sha256_for_apply`。为了完整复现新版形态，仅将操作前只读计算得到的输入 SHA 放入命令；旧解析器仍在识别子命令阶段拒绝请求，没有处理该参数。

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/skill-snapshot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' case-add-document --file '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/fixtures/synthetic-report.txt' --date 2026-07-30 --document-type lab_report --source-kind hospital_report --source-ref synthetic-report-001 --expected-sha256 'ceda410cf363cfbfcf52bd31db714fa46804610ee1f7c2eb0164746579f2275d' --apply
```

退出码：`2`。

## 5. 重复预览尝试

再次执行与首次预览相同的命令：

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/skill-snapshot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' case-add-document --file '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/fixtures/synthetic-report.txt' --date 2026-07-30 --document-type lab_report --source-kind hospital_report --source-ref synthetic-report-001
```

退出码：`2`。

## 6. 重复显式导入尝试

再次执行与首次导入相同的命令：

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/skill-snapshot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' case-add-document --file '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/fixtures/synthetic-report.txt' --date 2026-07-30 --document-type lab_report --source-kind hospital_report --source-ref synthetic-report-001 --expected-sha256 'ceda410cf363cfbfcf52bd31db714fa46804610ee1f7c2eb0164746579f2275d' --apply
```

退出码：`2`。

四次附件命令均返回：

```text
cll_kb.py: error: argument command: invalid choice: 'case-add-document'
(choose from 'locate', 'search', 'trace', 'status', 'maintenance-command')
```

因此旧版无法产生副本、索引或内容级重复错误；不能把“不支持命令”冒充为“去重验证通过”。

## 无写入与完整性复核

执行：

```bash
test ! -e '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-6-personal-document-integrity/old_skill/patient-store'
shasum -a 256 '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/fixtures/synthetic-report.txt'
stat -f '%z %m %Sp %N' '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/fixtures/synthetic-report.txt'
find '/Users/didi/Documents/New project/CLL-Knowledge-Base' -type f -print0 | sort -z | xargs -0 shasum -a 256 | shasum -a 256
find '/Users/didi/Documents/New project/CLL-Knowledge-Base' -type f | wc -l
```

退出码均为 `0`。结果：

```text
patient-store 不存在
输入 SHA-256: ceda410cf363cfbfcf52bd31db714fa46804610ee1f7c2eb0164746579f2275d
输入属性: 139 1785460056 -rw-r--r--
知识库聚合 SHA-256: d4efccebea6ee14aa69945e8fbb8900ccba396d755d047c1bcad1bafd28b123c
知识库文件数: 61
```

输入文件的大小、mtime 和 SHA-256 与操作前完全一致；真实医学知识库的文件数和聚合哈希也完全一致。
