# CLL Knowledge Base Interaction Implementation Plan
> **For agent:** REQUIRED SUB-SKILL: Use Section 4 to implement this plan.

**Goal:** 为个人离线CLL知识库提供统一维护控制台、来源复核向导、证据变化卡和场景式阅读入口。

**Architecture:** 保留JSON注册表和现有核心库作为事实层；Python标准库生成Markdown交互层。所有来源变化只进入候选队列，正式医学正文不被自动修改。

**Tech Stack:** Python 3标准库、JSON、Obsidian Flavored Markdown、unittest。

### Task 1: 维护控制台

**Files:**
- Modify: `CLL-Knowledge-Base/90_维护管理/automation/scripts/kb_core.py`
- Modify: `CLL-Knowledge-Base/90_维护管理/automation/scripts/kb_maintain.py`
- Test: `CLL-Knowledge-Base/90_维护管理/automation/tests/test_kb_core.py`

1. 先写控制台汇总、优先级排序和Markdown输出测试。
2. 运行测试确认因功能缺失而失败。
3. 实现最小控制台生成逻辑和`dashboard`命令。
4. 将控制台生成接入日常`run`。
5. 运行测试确认通过。

### Task 2: 来源复核向导与证据变化卡

**Files:**
- Modify: `CLL-Knowledge-Base/90_维护管理/automation/scripts/kb_core.py`
- Modify: `CLL-Knowledge-Base/90_维护管理/automation/scripts/kb_maintain.py`
- Test: `CLL-Knowledge-Base/90_维护管理/automation/tests/test_kb_core.py`

1. 先写优先来源选择、复核结果边界和变化卡测试。
2. 运行测试确认因功能缺失而失败。
3. 实现`review-next`、`review-source`及共享事件ID的JSON/Markdown写入。
4. 保证无法访问与延后不会错误更新核实日期。
5. 运行完整测试。

### Task 3: 场景式入口、个人档案与反馈

**Files:**
- Create: `CLL-Knowledge-Base/00_导航/个人首页.md`
- Create: `CLL-Knowledge-Base/00_导航/我的CLL情况.md`
- Create: `CLL-Knowledge-Base/90_维护管理/阅读反馈.md`
- Modify: `CLL-Knowledge-Base/README.md`

1. 创建符合现有元数据规范的Obsidian Markdown页面。
2. 使用wikilink和callout建立场景导航与安全提示。
3. 从知识库首页接入个人入口、维护控制台和反馈页。
4. 运行全库元数据与链接校验。

### Task 4: 文档和全量验证

**Files:**
- Modify: `CLL-Knowledge-Base/90_维护管理/automation/README.md`
- Modify: `CLL-Knowledge-Base/90_维护管理/自更新进化方案.md`

1. 记录控制台、向导和变化卡使用方法。
2. 运行全部单元测试和真实知识库维护命令。
3. 核对生成控制台和所有内容指纹。
4. 运行Python编译与`git diff --check`。
