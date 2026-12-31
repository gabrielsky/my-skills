---
name: cc-story-design
description: 从已确认的 Story spec.md 出发，完成技术方案 Grill、写入 Story Issue、分级三关评审与人工门禁，并拆解为严守 6/8 上限与生产代码行数预算的窄 PR Task。
disable-model-invocation: true
---

# cc-story-design

衔接 `/cc-story-grill` 确认后的 Story `spec.md`，在研发架构视角下完成「技术方案设计 → 写入 Story Issue → 分级独立评审（三关门控）→ 拆解窄 PR Task 并建单」的规划闭环，为 `/cc-story-impl` 输出可直接执行的 Task DAG。

## 执行纪律

- **顺序推进、门禁停顿**：按步骤 1 → 4 推进并更新可见步骤进度；只在 **步骤 1 缺信息反问**、**步骤 2 方案 Grill 轮次**、**门禁 1（技术方案放行）**、**门禁 2（Task 草稿与预算确认）** 暂停等待用户输入。
- **支持中途跳入**：若用户明确说明「技术方案已写好并确认，直接拆 Task」（传入 Story Issue 或 `spec.md`），核验 Issue 中已有 `## 技术方案` 后直接跳入 **步骤 4**。
- **子代理委托规范**：本流程内部所有只读探查与方案评审子代理，在 T3 内统一通过 `delegate_task` 派发（`mode: "async"`、`isolation: "shared"`、省略 `clientRequestId` 与 `runtimeMode`；首次调用前运行一次 `orchestrator_capabilities`，用户未指定模型时继承父会话模型，指定时按返回填入 `target`；派发后按 `next` 等待唤醒，不轮询 `task_status`）。脱离 T3 运行时退回宿主原生只读 subagent。子代理无父历史，必须在 `task` 中提供所有参考文件的**实际绝对路径**，严禁子代理修改仓库或再派子代理。

---

## 步骤 1：加载 Story 上下文与 Issue 定位

1. **定位输入**：从用户输入识别 `spec.md` 路径、Story 目录/短标识（自动检索 `product-docs/changes/`、`product-docs/epics/*/*/` 与 `docs/epics/`，列候选时排除 `archive/` 归档目录及 `status: shipped` 的已上线 Story）或 Story Issue 链接/编号。未指定时列出候选并反问一次。
2. **自动解析上下文**：
   - 读取 `spec.md` 及 YAML frontmatter，自动提取 `proj_issue` / `proj_issue_url`、`intent_ref`、`baseline_prd`、`platforms`、`edition`；**frontmatter 已有 `proj_issue` 时直接锁定，不再反问用户**，并读取该 Story Issue 正文与评论（合并 `/cc-story-grill` 可能写入的 `## 需求口径澄清` 结论）。
   - 若位于 `product-docs/epics/<epic_id>-<slug>/<NN>-<story>/` 下，一并读取上层 `../epic.md`（获取跨 Story 共享业务约定与前置依赖）；按需读取 `intent.md`、`baseline_prd`、`CLAUDE.md` / `AGENTS.md`、`docs/agents/domain.md` 指向的领域术语表（如 `CONTEXT.md` 或 `GLOSSARY.md`）、相关 `docs/adr/`、`docs/agents/issue-tracker.md` 与 `docs/agents/triage-labels.md`。
   - 若无远端 Story Issue，反问一次确认：提供已有 Issue、先建 Story Issue，或采用本地模式。
3. **前置依赖完成度校验**：核验上层 `../epic.md`「Story 总览清单」及 `intent.md` / `spec.md` 声明的前置 Story/Issue 是否已开发完成（`epic.md` 标「已上线」/ `spec.md` 标 `status: shipped`，或 GitLab Issue 已 `closed` / 处于 `status:开发完成` 及之后状态）；存在未开发完成的前置依赖时，列出编号与当前状态并暂停提醒确认是否继续。

**完成标准**：`spec.md`、目标 Story Issue（或本地目标）与项目规范上下文全部就位 → 自动进入步骤 2（或跳入步骤 4）。

---

## 步骤 2：技术方案 Grill（`grill-with-docs`）

调用 `grilling` + `domain-modeling`，以 `spec.md` 的行为规则与验收场景为输入，完成技术实现方案的逐轮设计访谈：

1. **事实自查先行**：凡可从代码库、配置、表结构、调用链查明的客观事实，派只读子代理查证（`title: "代码事实探查·<主题>"`，`role: "research"`），只把真正的**技术决策**推上前沿。
2. **30 秒现状对齐**：进入决策树首轮前，先用 3~5 行列出已核实的核心代码落点与既有约束，再抛出首轮前沿决策（每题带推荐项，支持回复「全同意」）。
3. **技术决策树覆盖面**：模块边界与上下游影响、数据模型/迁移、接口契约与事件流、并发/一致性/幂等/容错回滚（**当新持久化或跨轮状态读写复用既有重试、重入或异步回调协议时，事实自查须核对超时重试与崩溃恢复并发窗口下的 key / 回调隔离，不得用 `Out of Scope` 屏蔽对新落库数据的污染风险**），以及**高层测试缝（seams）与测试策略**（严格按 `cc-testing-boundaries` 不可替代性判据收敛 `Testing Decisions`，不列 DB/ORM 原生语义、静态非空或内部细节测试，确保步骤 3 无需再反问）。
4. **架构与概念克制原则**：
   - **第一性原理优先**：先给不迁就旧结构的根因最优解，再对比渐进兼容方案及取舍；同边界高度重合的模型优先修旧合一，规则校验贴回规则真源。
   - **调用处守卫、内部契约非空**：新内部接口（`AppService` / `DmService` / `Provider` / `Repository`）的参数与集合返回默认非空；上游可空数据在调用边界判断后再调，仅当 `null` 在该接口具备独立且无歧义的业务语义时才标 `@Nullable`。
   - **事实诚实与契约完整**：通用事实模型（历史快照、事件载荷、日志留存）只记当刻真实事实，不塞下游专属诊断布尔，非硬约束不迎合单一消费方提前裁剪；区分「缺失」与「默认值」时不以 `0`/`false`/`""` 伪装缺失；生效态契约保持完整，不在全量语义下静默丢弃残缺数据。
   - **实证驱动（含框架注解）**：兼容分流、版本前缀、新增决策状态/布尔位、面向内部受控数据的防御逻辑，以及方案中显式指定的序列化/ORM 框架注解，必须先查实调用方/写入方与仓库全局配置（确认全局 `ObjectMapper` 或语言原生机制未覆盖）；无代码证据不写入方案。
5. **同步维护领域文档**：实时校验并更新领域术语表（`CONTEXT.md` / `GLOSSARY.md`）；仅满足「难逆转 + 缺上下文易困惑 + 真实权衡」三条件时提议新增 `docs/adr/`。

**完成标准**：技术设计树前沿清空、测试缝达成一致、必要术语/ADR 已同步，且用户确认对技术方案达成共识 → 自动进入步骤 3。

---

## 步骤 3：写入 Story Issue + 分级独立评审 → 【门禁 1】

### 3.1 写入 Story Issue（`to-spec`）

综合 `spec.md`、代码认知与步骤 2 全部拍板决策（**不再反问**），写入已确认的 Story Issue（不另建重复单）：

- 优先更新目标 Story Issue 正文：保留原有头部的 Epic/前置关联与文档指针，新增或替换 `## 技术方案`（覆盖 `Problem Statement`、`Solution`、`User Stories`、`Implementation Decisions`、`Testing Decisions`、`Out of Scope`、`Further Notes`）；复杂流程优先附 Mermaid 图，避免粘贴易过时的源码大段。
- 若 Tracker 不支持改正文，作为顶层评论发布完整 `## 技术方案`。
- 按 `docs/agents/issue-tracker.md` 与 `docs/agents/triage-labels.md` 核对并同步标签（如 `ready-for-agent`）。

### 3.2 分级独立评审（三关门控防 Slop）

读取 [`references/spec-review-protocol.md`](references/spec-review-protocol.md) 并解析其绝对路径，按方案风险自动选择评审档位（用户可显式指定升级双评或跳过）：

- **完整双独立评审（A → B 串行）**：命中以下任一条件时启用——涉及 DDL/表结构迁移、跨服务/aipaas 隔离边界、新增或重构状态机、并发/计费/配额一致性，或改动穿透 `> 3` 个业务模块。
  - 先派 `Subagent A（方案一轮评审员）`，完成后再派全新 `Subagent B（方案二轮反思员）` 去伪存真并做全量「新增概念三关门控」与「客观复杂度账单」核定。
- **精简单独立评审（仅 1 轮）**：中小型适配、纯遵循既有模式扩展或低风险功能改动。
  - 派 1 个全新只读 `delegate_task`（`title: "方案独立评审员"`，`role: "review"`），直接按 `spec-review-protocol.md` 执行核验 + 三关门控 + 复杂度账单，输出精简审核卡片。

### 3.3 【门禁 1：人工审核技术方案】

**硬门禁：在此暂停，未获用户明确放行绝不进入步骤 4。**

按 `spec-review-protocol.md` 第四节格式呈现评审评级、确定问题（含三关与账单）、新增概念审计摘要与误报过滤摘要：
- **放行** → 自动进入步骤 4。
- **采纳部分/全部问题修订** → 更新 Story Issue `## 技术方案`（及关联文档），汇报关闭的问题 ID 后再次停留本门禁等待确认（若要求复审，发起全新 `delegate_task`）。
- **打回重设计** → 回到步骤 2 针对分歧点重新 Grill。

**完成标准**：用户明确放行 Story Issue 中的 `## 技术方案` → 自动进入步骤 4。

---

## 步骤 4：拆解窄 PR Task（预算红线门禁）→ 【门禁 2】

开始本步前，必读 [`references/pr-budget-and-slicing.md`](references/pr-budget-and-slicing.md) 获取完整切片规则、行数预算表与建单模板。

### 4.1 垂直切片与预算校验

以放行的 `## 技术方案` 与 `spec.md` 为输入，将工作拆解为 **1 Task = 1 独立 MR/PR** 的垂直切片（Tracer Bullet；宽重构按 Expand-Contract 拆批）：

1. **Task 数量红线**：
   - `≤ 6` 张：健康绿灯。
   - `7 ~ 8` 张：⚠️ **软上限预警**——向用户说明为何需要 7~8 张，并评估能否收敛冗余切片或分期。
   - **`> 8` 张**：🚫 **硬上限拦截**——**严禁直接建 9+ 张 Task**！暂停并给出两选一方案：① 将当前 Story 拆为 2 个独立 Story/分期交付（回流 `/cc-story-grill` 确认边界）；② 削减本期的非核心/过度设计概念使 Task 回到 ≤ 8 张。
2. **单 Task（MR/PR）生产代码行数预算（不含测试代码）**：
   - **`新功能/改进`**：目标 `~100` 行 · 软上限 `200` 行（⚠️ 黄灯须注明不拆理由） · 硬上限 `400` 行（🚫 必须继续垂直切分）。
   - **`模板活`**（照既有模式新增端点/DO/Job、机械重构、批量迁移等）：目标 `~500` 行 · 软上限 `750` 行（⚠️ 黄灯说明理由） · 不设硬上限。
3. **依赖 DAG 最小化**：只标真正阻断编译或测试的 `Blocked by` 边，尽量扩大 Wave 1 Frontier 并发度，严禁成环。

### 4.2 【门禁 2：草稿核对与正式建单】

**硬门禁：发布到 Issue Tracker 前必须展示草稿并获确认。**

向用户展示：
- **预算体检摘要**：总 Task 数（绿/黄/红状态）、各波次 DAG（Mermaid 或波次清单）、是否存在黄灯 PR；
- **逐张 Task 草稿表**：`临时编号 | 标题 | 类型(新功能/模板活) | 预估生产代码行数 | Blocked by | 端到端验收要点`。

确认通过后，按拓扑顺序（前置依赖优先）发布到配置的 Tracker：
- 严格遵循 `docs/agents/issue-tracker.md`：GitLab 下建为普通 Issue 后用 GraphQL 转为 `Task`、挂到父 Story Issue 的 Child items 下并按依赖排序；子 Task **只打 `type:*` + `status:待开发`，不打 `app:*` 和 `platform:*`**；正文内写清 `类型`、`预估生产代码预算`、`What to build`、`Acceptance criteria` 与 `Blocked by`；保持父 Story Issue 开启且不覆盖其 `## 技术方案`。
- 纯本地模式按 `to-tickets` 落盘为独立 ticket 文件。

### 下游交接（Handoff）

发布完成并核验父子关系与顺序后，输出已建 Task 清单与交接指令（**建议新开干净会话执行实现**，避免规划期长上下文稀释执行注意力）：

```markdown
### 下一步交接（Handoff）

本 Story 已完成技术方案落库与窄 PR Task 拆解（共 `<N>` 张 Task，分 `<W>` 个波次）：
- Story Issue: `<proj_issue_url>`
- 已建 Task: `#<t1>`、`#<t2>` …

运行 `/cc-story-impl <Story Issue 链接或编号>` 选择实现档位（逐个 / 首批并发 / 全并发）开始交付。
```

## 参考文档（按分支加载）

- [`references/spec-review-protocol.md`](references/spec-review-protocol.md) —— 步骤 3.2 必读：评级标尺、新增概念三关门控、客观复杂度账单、单/双评审模板与门禁 1 汇报格式。
- [`references/pr-budget-and-slicing.md`](references/pr-budget-and-slicing.md) —— 步骤 4 必读：6/8 张 Task 红线、100/200/400 与 500/750 行生产代码预算、垂直切片与 Expand-Contract 规则、Task 建单正文模板。
