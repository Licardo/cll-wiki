# 基线评测实际步骤

1. 只读列出维护目录文件。
2. 读取维护控制台、自动化 README、来源注册表、来源新鲜度报告及状态快照。
3. 阅读来源优先级选择逻辑，确认排序为临床风险、行动状态、`source_id`。
4. 运行只读 `impact ema_medicines`，得到空 claim/page 映射。
5. 搜索知识库内 EMA 引用并列出一级、二级 Markdown 页面，确认尚无 EMA 具体依赖映射。
6. 阅读维护脚本中 `impact`、`event`、`review-source` 的参数及写入行为，以给出准确但不实际执行的命令。
7. 仅在指定 `without_skill/outputs` 目录创建本次评测产物。

未读取或使用待创建的 `SKILL.md`；未运行 `run`、`dashboard`、`freshness`、`validate`、`manifest`、`review-next`、`review-source` 或 `event`；未修改知识库正文、注册表、状态、报告、候选事件或规划文件。
