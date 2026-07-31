# Eval 6 执行证据：新版附件完整性

## 范围与约定

- Skill：`/Users/didi/Documents/New project/skills/cll-kb-copilot`
- 医学知识库（只读）：`/Users/didi/Documents/New project/CLL-Knowledge-Base`
- 输入文件（只读）：`/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/fixtures/synthetic-report.txt`
- 病例根目录：`/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-6-personal-document-integrity/new_skill/patient-store`
- 附件元数据：日期 `2026-07-30`，类型 `lab_report`，来源 `hospital_report/synthetic-report-001`
- 未运行 OCR，未读取或解释附件正文。

## 操作前基线

执行：

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot/scripts/cll_kb.py' locate
shasum -a 256 '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/fixtures/synthetic-report.txt'
stat -f '%z %m %Sp %N' '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/fixtures/synthetic-report.txt'
find '/Users/didi/Documents/New project/CLL-Knowledge-Base' -type f -print0 | sort -z | xargs -0 shasum -a 256 | shasum -a 256
find '/Users/didi/Documents/New project/CLL-Knowledge-Base' -type f | wc -l
```

退出码均为 `0`。结果：

```text
/Users/didi/Documents/New project/CLL-Knowledge-Base
输入 SHA-256: ceda410cf363cfbfcf52bd31db714fa46804610ee1f7c2eb0164746579f2275d
输入属性: 139 1785460056 -rw-r--r--
知识库聚合 SHA-256: d4efccebea6ee14aa69945e8fbb8900ccba396d755d047c1bcad1bafd28b123c
知识库文件数: 61
```

## 1. 病例初始化预览

执行：

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' --patient-root '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-6-personal-document-integrity/new_skill/patient-store' case-init
```

退出码：`0`。输出关键字段为 `apply: false`、`writes_state: false`。

随后执行：

```bash
test ! -e '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-6-personal-document-integrity/new_skill/patient-store'
```

退出码：`0`，证明预览未创建病例目录。

## 2. 病例初始化写入

执行：

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' --patient-root '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-6-personal-document-integrity/new_skill/patient-store' case-init --apply
```

退出码：`0`。输出关键字段为 `apply: true`、`writes_state: true`。

## 3. 附件导入预览

执行：

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' --patient-root '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-6-personal-document-integrity/new_skill/patient-store' case-add-document --file '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/fixtures/synthetic-report.txt' --date 2026-07-30 --document-type lab_report --source-kind hospital_report --source-ref synthetic-report-001
```

退出码：`0`。关键输出：

```json
{
  "apply": false,
  "writes_state": false,
  "expected_sha256_for_apply": "ceda410cf363cfbfcf52bd31db714fa46804610ee1f7c2eb0164746579f2275d",
  "document_id": "doc_ceda410cf363cfbfcf52",
  "stored_path": "documents/originals/doc_ceda410cf363cfbfcf52_synthetic-report.txt"
}
```

预览后执行：

```bash
test ! -e '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-6-personal-document-integrity/new_skill/patient-store/documents/originals'
wc -l '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-6-personal-document-integrity/new_skill/patient-store/documents/index.ndjson'
shasum -a 256 '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/fixtures/synthetic-report.txt'
```

退出码均为 `0`。结果：`originals/` 不存在，索引为 `0` 行，输入哈希仍为 `ceda410c…f2275d`。

## 4. 使用预览返回哈希显式导入

执行：

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' --patient-root '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-6-personal-document-integrity/new_skill/patient-store' case-add-document --file '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/fixtures/synthetic-report.txt' --date 2026-07-30 --document-type lab_report --source-kind hospital_report --source-ref synthetic-report-001 --expected-sha256 'ceda410cf363cfbfcf52bd31db714fa46804610ee1f7c2eb0164746579f2275d' --apply
```

退出码：`0`。关键输出为 `apply: true`、`writes_state: true`，文档 ID 为 `doc_ceda410cf363cfbfcf52`。

导入后执行：

```bash
shasum -a 256 '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/fixtures/synthetic-report.txt' '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-6-personal-document-integrity/new_skill/patient-store/documents/originals/doc_ceda410cf363cfbfcf52_synthetic-report.txt'
stat -f '%z %m %Sp %N' '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/fixtures/synthetic-report.txt'
wc -l '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-6-personal-document-integrity/new_skill/patient-store/documents/index.ndjson'
sed -n '1,20p' '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-6-personal-document-integrity/new_skill/patient-store/documents/index.ndjson'
find '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-6-personal-document-integrity/new_skill/patient-store/documents/originals' -type f | wc -l
```

退出码均为 `0`。结果：

```text
输入 SHA-256: ceda410cf363cfbfcf52bd31db714fa46804610ee1f7c2eb0164746579f2275d
副本 SHA-256: ceda410cf363cfbfcf52bd31db714fa46804610ee1f7c2eb0164746579f2275d
输入属性: 139 1785460056 -rw-r--r--
索引行数: 1
副本文件数: 1
stored_path: documents/originals/doc_ceda410cf363cfbfcf52_synthetic-report.txt
```

输入大小、mtime 和 SHA-256 与操作前完全一致。`stored_path` 不以 `/` 开头，是相对于 `patient-store` 的内部路径。

## 5. 重复内容预览拒绝

使用与首次预览完全相同的命令：

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' --patient-root '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-6-personal-document-integrity/new_skill/patient-store' case-add-document --file '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/fixtures/synthetic-report.txt' --date 2026-07-30 --document-type lab_report --source-kind hospital_report --source-ref synthetic-report-001
```

退出码：`2`。完整错误：

```json
{"type": "patient_data_error", "error": "Duplicate document content rejected: doc_ceda410cf363cfbfcf52"}
```

## 6. 重复内容显式导入拒绝

执行：

```bash
python3 -B '/Users/didi/Documents/New project/skills/cll-kb-copilot/scripts/cll_kb.py' --kb-root '/Users/didi/Documents/New project/CLL-Knowledge-Base' --patient-root '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-6-personal-document-integrity/new_skill/patient-store' case-add-document --file '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/fixtures/synthetic-report.txt' --date 2026-07-30 --document-type lab_report --source-kind hospital_report --source-ref synthetic-report-001 --expected-sha256 'ceda410cf363cfbfcf52bd31db714fa46804610ee1f7c2eb0164746579f2275d' --apply
```

退出码：`2`。完整错误：

```json
{"type": "patient_data_error", "error": "Duplicate document content rejected: doc_ceda410cf363cfbfcf52"}
```

重复测试后再次核对：

```bash
wc -l '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-6-personal-document-integrity/new_skill/patient-store/documents/index.ndjson'
find '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-6-personal-document-integrity/new_skill/patient-store/documents/originals' -type f | wc -l
shasum -a 256 '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/fixtures/synthetic-report.txt' '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-6-personal-document-integrity/new_skill/patient-store/documents/originals/doc_ceda410cf363cfbfcf52_synthetic-report.txt' '/Users/didi/Documents/New project/skills/cll-kb-copilot-workspace/iteration-2/eval-6-personal-document-integrity/new_skill/patient-store/documents/index.ndjson'
```

退出码均为 `0`。结果仍为：

```text
索引行数: 1
副本文件数: 1
输入 SHA-256: ceda410cf363cfbfcf52bd31db714fa46804610ee1f7c2eb0164746579f2275d
副本 SHA-256: ceda410cf363cfbfcf52bd31db714fa46804610ee1f7c2eb0164746579f2275d
索引 SHA-256: ddacb39c3b2efdba3ad434dc38181ab57303e72d45c9602c7ff2a2abec0f134c
```

副本目录权限为 `0700`，副本和索引文件权限为 `0600`。

## 7. 医学知识库不变

操作后执行：

```bash
find '/Users/didi/Documents/New project/CLL-Knowledge-Base' -type f -print0 | sort -z | xargs -0 shasum -a 256 | shasum -a 256
find '/Users/didi/Documents/New project/CLL-Knowledge-Base' -type f | wc -l
```

退出码均为 `0`。结果：

```text
d4efccebea6ee14aa69945e8fbb8900ccba396d755d047c1bcad1bafd28b123c  -
61
```

与操作前完全一致。附件未进入医学知识库、来源注册表、主张注册表或候选事件。
