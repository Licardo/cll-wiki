# Skill Benchmark: cll-kb-copilot

**Model**: current Codex model (not recorded)
**Date**: 2026-07-30T16:07:40Z
**Evals**: 1, 2, 3 (1 run each per configuration)

## Summary

| Metric | With Skill | Without Skill | Delta |
|--------|------------|---------------|-------|
| Pass Rate | 100% ± 0% | 93% ± 12% | +0.07 |
| Time | 0.0s ± 0.0s | 0.0s ± 0.0s | +0.0s |
| Tokens | 3767 ± 1467 | 3026 ± 1210 | +741 |

## Notes

- 患者和医生场景在两种配置中都通过，主要用于确认Skill不会降低既有医学边界。
- 维护场景是主要差异点：Skill补齐了`unreachable/deferred`不能刷新`last_verified_at`的语义。
- “Tokens”实际是输出字符数代理；本次没有可用的子代理耗时与token遥测，因此不比较速度。
- 医生场景出现重复trace，Skill已修订为复用一次追溯返回的证据簇。
- 维护场景一次误用符号风险值；维护参考已明确事件风险必须为1至5整数。
