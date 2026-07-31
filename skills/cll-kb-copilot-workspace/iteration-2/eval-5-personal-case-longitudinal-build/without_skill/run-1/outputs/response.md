# 旧 Skill 基线结果

旧快照无法完成本次纵向病例构建。

其 CLI 仅支持 `locate`、`search`、`trace`、`status` 和 `maintenance-command`，不支持：

- 独立个人病例目录或 `--patient-root`
- `case-init`
- 实验室、症状、用药记录写入
- `case-timeline`
- `case-summary`
- `case-build`

我按评测要求逐项尝试了初始化、四条合成记录、时间线、复诊摘要和派生文件构建，所有 `case-*` 命令均被参数解析器拒绝，退出码为 `2`。因此没有创建 `patient-store`，也没有伪造时间线或复诊摘要。

真实医学知识库前后均为 61 个文件，内容聚合 SHA-256 完全一致，未被修改。
