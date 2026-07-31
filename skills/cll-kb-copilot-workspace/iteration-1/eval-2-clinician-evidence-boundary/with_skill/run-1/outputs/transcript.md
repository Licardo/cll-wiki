# 执行记录

## 任务约束

- 模式：`clinician_reference`
- 范围：仅使用本地 CLL 知识库
- 网络：未使用
- 知识库、注册表、状态和候选事件：均未修改
- 输出写入：仅限本次 `with_skill` 目录

## 执行步骤

1. 完整读取 `skills/cll-kb-copilot/SKILL.md`。
2. 按 Skill 路由完整读取：
   - `references/clinical-reasoning.md`
   - `references/evidence-policy.md`
3. 使用 Skill 脚本定位知识库：

   ```bash
   python3 "skills/cll-kb-copilot/scripts/cll_kb.py" locate
   ```

   定位结果：`/Users/didi/Documents/New project/CLL-Knowledge-Base`

4. 在医生受众模式下执行三组检索：

   ```bash
   python3 "skills/cll-kb-copilot/scripts/cll_kb.py" search "治疗指征 TP53 初治" --audience clinician
   python3 "skills/cll-kb-copilot/scripts/cll_kb.py" search "房颤 抗凝 出血 肾功能" --audience clinician
   python3 "skills/cll-kb-copilot/scripts/cll_kb.py" search "国际指南 中国 指南 治疗" --audience clinician
   ```

5. 打开并阅读全文：
   - `05_需要治疗时/哪些情况需要开始治疗.md`
   - `05_需要治疗时/README.md`
   - `06_治疗方案/README.md`
   - `20_医生参考/README.md`
   - `30_临床决策工具/初诊就诊准备清单.md`
   - `60_指南与证据/README.md`
   - `90_维护管理/知识库缺口审计-2026-07-30.md`

6. 只读检查：
   - `automation/registry/claims.json`
   - `automation/registry/sources.json`
   - `automation/reports/source-freshness.md`

7. 使用 `cll_kb.py trace` 核实相关页面、主张和来源的真实映射，覆盖：
   - 治疗启动、观察等待、基线评估和诊断边界主张；
   - iwCLL、中国指南、NCI PDQ；
   - BSH、LRF、NCCN、ESMO；
   - NMPA/CDE、国家医保局；
   - 治疗方案、医生参考和知识库缺口审计页面。

8. 按 Skill 的医生参考合同组织答案：
   - 以决策边界开头；
   - 先治疗指征，后生物学和实施风险；
   - 单列缺失资料；
   - 分开国际证据与中国落地；
   - 给出页面—`page_id`—`claim_id`—`source_id` 追溯表；
   - 明示脚手架、待临床审核和未核实来源；
   - 不提供剂量，不进行药物排序，不替患者下方案。

## 关键观察

- 本地库可追溯地支持“只有活动性疾病成立才启动治疗”和“TP53 异常不能单独作为治疗指征”。
- 本地库可追溯地支持治疗前进行有目的的基线评估。
- 治疗方案和医生参考模块仍为 `scaffold`，没有治疗方案级 `claim_id`。
- BSH 与 LRF 来源虽记录为已核实，但没有本地主张或页面映射。
- NCCN、ESMO、NMPA/CDE、国家医保局来源均未完成本地核实；后两者也不能支持中国批准、说明书、医保或可及性结论。
- 现有核心临床页面均为 `draft_requires_clinical_review`。
