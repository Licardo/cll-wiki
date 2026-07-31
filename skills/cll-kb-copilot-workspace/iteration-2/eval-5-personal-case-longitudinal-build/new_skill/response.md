# 合成个人病例纵向构建结果

已按“预览 → 核对 → `--apply`”流程完成本地病例初始化、四条合成记录写入，以及截至 2026-07-31 的时间线和复诊摘要生成。

## 已记录事实

- 2026-07-20：platelets 150.0 `10^9/L`；来源 `lab_report/synthetic-lab-A`
- 2026-07-25：fatigue，moderate；来源 `self_report/synthetic-note-A`
- 2026-07-26：药物A，100mg，每日一次，active；来源 `prescription/synthetic-rx-A`
- 2026-07-30：药物A，100mg，每日一次，stopped；来源 `prescription/synthetic-rx-B`

药物A截至 2026-07-31 的最新记录为 `stopped`，所以复诊摘要没有把它列为当前活动用药，并提示与医生核对。

## 生成文件

- `patient-store/derived/timeline.md`
- `patient-store/derived/visit-summary.md`

这些文件只整理已录入的合成事实，不诊断、分期、判断治疗指征，也不提供处方、剂量或停药建议。真实医学知识库仅被读取，前后文件数与内容聚合哈希完全一致。
