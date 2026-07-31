# CLL KB Copilot Implementation Plan

> **For agent:** REQUIRED SUB-SKILL: Use Superpowers Section 5 to implement this plan.

**Goal:** 创建、测试并打包个人离线`cll-kb-copilot` Skill。

**Architecture:** Skill负责意图路由、渐进读取、临床表达契约和安全边界；零依赖Python脚本负责确定性定位、检索、状态查询及调用现有维护CLI；现有知识库继续作为唯一医学事实源。

**Tech Stack:** Markdown、Obsidian wikilink、Python 3标准库、unittest、现有`kb_maintain.py`。

### Task 1: 建立RED基线评测

**Files:**
- Create: `skills/cll-kb-copilot/evals/evals.json`
- Create: `skills/cll-kb-copilot-workspace/iteration-1/*/without_skill/outputs/response.md`

1. 定义患者、医生和维护三个压力场景。
2. 在不提供Skill的情况下运行。
3. 记录无法稳定引用本地知识库、区分个人事实和医学推断、使用现有维护接口等失败模式。

### Task 2: 测试并实现知识库访问脚本

**Files:**
- Create: `skills/cll-kb-copilot/tests/test_kb_access.py`
- Create: `skills/cll-kb-copilot/scripts/kb_access.py`
- Create: `skills/cll-kb-copilot/scripts/cll_kb.py`

1. 先为知识库定位、页面搜索、页面元数据、证据追溯和维护命令预览写失败测试。
2. 运行测试确认因功能缺失失败。
3. 实现最小零依赖功能。
4. 运行测试确认通过。

### Task 3: 编写Skill和渐进引用

**Files:**
- Create: `skills/cll-kb-copilot/SKILL.md`
- Create: `skills/cll-kb-copilot/references/*.md`

1. 编写触发条件和五类请求路由。
2. 固化主任医师式分析顺序、患者/医生输出契约、证据政策和安全边界。
3. 引导只读取相关参考文件及知识库页面。
4. 禁止把Skill自身当作医学事实源。

### Task 4: 有Skill评测与修订

**Files:**
- Create: `skills/cll-kb-copilot-workspace/iteration-1/*/with_skill/outputs/response.md`
- Create: `skills/cll-kb-copilot-workspace/iteration-1/benchmark.json`
- Create: `skills/cll-kb-copilot-workspace/iteration-1/review.html`

1. 使用同一批场景运行Skill。
2. 按可验证断言评分。
3. 聚合结果并生成静态评审页。
4. 根据明显缺口进行一次修订并复测。

### Task 5: 集成、验证和打包

**Files:**
- Modify: `CLL-Knowledge-Base/README.md`
- Modify: `CLL-Knowledge-Base/90_维护管理/automation/README.md`
- Create: `skills/dist/cll-kb-copilot.skill`

1. 增加知识库入口和使用说明。
2. 运行Skill单元测试、现有维护测试和真实知识库校验。
3. 检查Markdown链接、JSON、Python语法和包内容。
4. 打包Skill并提供安装路径。
