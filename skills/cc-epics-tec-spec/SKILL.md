---
name: cc-epics-tec-spec
description: 从 cc-epics 的 Story spec.md 出发，串联技术方案设计（grill-with-docs）、写入 Story Issue（to-spec）、双独立 subagent 评审与反思、人工门禁、拆票（to-tickets）及并发实现（implement）；内部 subagent 统一经 T3 delegate_task（Gemini Neon / high）委派。
disable-model-invocation: true
---

# cc-epics-tec-spec

衔接 `cc-epics` 产出的产品行为规格 `spec.md`，按 8 个固定步骤完成「技术方案设计 → 写入 Story Issue → 双 subagent 评审反思 → 人工放行 → 拆票 → 人工放行 → 并发实现」全流程。

## 执行纪律

- **顺序推进、自动衔接**：严格按步骤 1 → 8 执行，并持续更新可见的步骤进度；每个非门禁步骤达成**完成标准**后，立即自动进入下一步。
- **仅在明确节点停下**：只在以下节点暂停等待用户输入——步骤 1 缺信息反问、步骤 2（`$grill-with-docs`）与步骤 6（`$to-tickets` 草稿核对）的交互轮次，以及**步骤 5（门禁 1）**、**步骤 7（门禁 2）**。
- **子技能调用方式**：按宿主能力调用 `$grill-with-docs`、`$to-spec`、`$to-tickets`、`$implement`；若宿主限制模型直接触发 `disable-model-invocation: true` 的技能，直接读取对应技能的 `SKILL.md` 并完整执行其流程（`$grill-with-docs` 等价于同时启用 `grilling` 与 `domain-modeling`）。

## 统一 Subagent 委托规范（T3 `delegate_task`）

本流程内**所有内部 subagent**（步骤 2 事实探查、步骤 4/5 方案评审与反思、步骤 8 共享探查 / 并发实现 / 整体评审与修复）统一经 T3 `delegate_task` 委派：

- **前置探测与模型锁定**：当前线程首次委派前调用一次 `orchestrator_capabilities` 核验可用模型与参数键，固定传入：
  `target: { providerInstanceId: "antigravity", model: "gemini-4-neon", options: { thought_level: "high" } }`（以 `orchestrator_capabilities` 实际返回的 Antigravity `gemini-4-neon` 及其 effort/thought 选项键为准，显式覆盖父会话默认档位）。若目标 Provider 或模型不可用，如实告知用户并暂停，不私自切换其他模型或退回原生子代理。
- **通用参数与生命周期**：统一 `mode: "async"`；省略 `clientRequestId`（由 T3 自动生成，避免重试/复审/多波次命中幂等去重）；省略 `runtimeMode`（继承父会话）。每次新评审、复审、反思或重试都发起全新 `delegate_task`，不向已有 `childThreadId` 发 `t3_thread_send`；终止废弃或多余子任务时用 `task_cancel`。
- **隔离模式**：只读探查与评审用 `isolation: "shared"`；并发写代码实现用 `isolation: "worktree"`（派发前确保父工作区干净且位于最新集成分支 `HEAD`，由 T3 基于该 commit 自动创建独立 checkout，不在 shell 或 `task` 中手建 worktree）。
- **异步唤醒与汇聚**：派发后按返回 `next` 指示结束本轮等待自动唤醒，不轮询 `task_status` 或 `sleep`；收到完成唤醒后再调用 `task_status` 读取完整 `summary`。需整批汇聚的步骤（步骤 2 并发探查、步骤 8.4 双轴评审）在兄弟任务未全完成时继续等待；步骤 8.2–8.3 滚动 DAG 可在单个 Ticket 完成唤醒后立即集成并派发新解锁前沿，再结束本轮等待其余运行中子任务。
- **子任务公共契约**：委派子代理无父对话历史，主会话必须在 `task` 中提供所有引用文档/规范的**实际绝对路径**，并明确约束：专注本任务、不在子代理内部再调用 `delegate_task` 或派生子代理；只读任务严禁修改仓库内文件或执行 `git` 写操作。
- **入口兜底**：T3 内若顶层未直接暴露 `delegate_task`，须经 `t3-code` MCP `tool_search` + `tool_call` 或 `T3_ACP_MCP_NODE` 加载调用，不退回原生子代理；仅完全脱离 T3 运行且无上述入口时才退回宿主原生 subagent。

---

## 步骤 1：确认目标 Story 与 `spec.md`

1. **定位 Story 与 `spec.md`**：
   - 从用户输入识别目标 Story（`spec.md` 路径、Story 目录、Epic + Story 编号或 Story Issue 链接/编号）。
   - 若未指定 Story：扫描 `docs/epics/` 下已有 `spec.md`（或 `story-map.md` 中 `spec-ready`）的 Story 列出供选择，**反问用户确认**后再继续。
   - 若目标 Story 缺少 `spec.md`（例如仅有 `intent.md`）：**反问用户**确认是先运行 `/cc-epics <intent.md>` 生成 `spec.md`，还是提供其他 `spec.md` 路径；未拿到 `spec.md` 前不进入步骤 2。
2. **加载上下文与确认 Story Issue**：
   - 读取目标 `spec.md`，并按需读取同 Epic 下的 `intent.md`、`prd.md`、`story-map.md`，以及仓库 `CLAUDE.md`/`AGENTS.md`、`GLOSSARY.md`、相关 `docs/adr/`、`docs/agents/issue-tracker.md`、`docs/agents/triage-labels.md`。
   - 从 `spec.md` 头部、`story-map.md` 或用户输入提取目标 **Story Issue**（编号/URL）。若当前为本地模式且无远端 Story Issue，**反问一次**确认：提供已有 Issue、先建 Story Issue，或改用本地模式。
   - 若 `story-map.md` 显示存在未完成的阻塞 Story，简短提醒用户确认是否继续。

**完成标准**：目标 Story、`spec.md` 内容、Story Issue（或已确认的本地目标）及项目上下文全部明确 → 自动进入步骤 2。

---

## 步骤 2：使用 `$grill-with-docs` 做技术方案设计

调用 `$grill-with-docs`（即 `grilling` + `domain-modeling`），以 `spec.md` 的外部行为与验收场景为输入，围绕技术实现完成逐轮设计访谈：

1. **事实自查先行**：凡可从代码库、配置、表结构或既有文档查明的客观事实，按「统一 Subagent 委托规范」通过 `delegate_task` 派只读探索子代理查证（`title: "代码事实探查·<主题>"`，`role: "research"`，`isolation: "shared"`），只把真正的**技术决策**推上前沿提问。
2. **技术决策树与概念克制**：按轮次收口前沿，涵盖模块边界与上下游影响、数据模型/迁移、接口契约与事件流、并发/一致性/幂等/容错与回滚策略，以及**测试缝（seams）与测试策略**（在本步一并拍板，确保步骤 3 无需再反问）。提出方案须遵守：
   - **第一性原理与概念归属**：先给不迁就旧结构的根因最优解，再对比渐进兼容方案；同边界内与既有模型高度重合时优先修旧合一，规则前提校验贴回规则真源，能靠生命周期自然隔离的状态不另加主动清理接口；不把可顺手重构的局部旧代码（如展示层裁剪/渲染）当成不可动约束而新增并行概念。
   - **事实诚实与契约完整**：通用事实模型（历史快照、事件载荷、同步留存等）只记录当刻业务事实，不存下游专属诊断布尔（如 `*Unresolved`/`*Complete`），非合规/成本硬约束不在采集期迎合单一消费方提前裁剪；业务区分「缺失」与「默认值」时，不以有效业务值（如 `0`/`false`/`""`）代指缺失；生效态契约对象只承载合法完整态，残缺数据在边界显式处置（失败、外提至容器/结果或明示降级），不在计数/聚合等全量语义下静默丢弃。
   - **实证驱动**：兼容分流、版本前缀、业务决策状态位及面向内部受控数据的脏值防御，须先查明真实写入方、调用方或数据结构证据——仅短时冗余且可自愈时不加兼容分支；新增决策状态位须指明真实差异写入路径，新增决策布尔须举出「其余字段全同、仅此位不同导致行为不同」的反例。
3. **同步维护领域文档**：按 `domain-modeling` 实时校验并更新 `GLOSSARY.md`；仅在满足「难逆转 + 缺上下文易困惑 + 真实权衡」三条件时提议新增 `docs/adr/`。

**完成标准**：技术设计树前沿清空、测试缝已达成一致、必要的术语/ADR 已更新，且用户确认对技术方案达成共识 → 自动进入步骤 3。

---

## 步骤 3：执行 `$to-spec` 输出 `技术方案` 到 Story Issue

调用 `$to-spec`，直接综合 `spec.md`、代码库认知与步骤 2 拍板的全部技术决策，**不再反问**，将完整的 `技术方案` 写入步骤 1 确认的 **Story Issue** 中：

1. **写入已有 Story Issue（不另建重复 Issue）**：
   - 优先更新目标 Story Issue 正文：保留原有的 Epic 关联与仓库文档指针（如 `Part of #<epic>`、`Intent`/`Spec` 链接），新增或替换 `## 技术方案` 完整内容（覆盖 `$to-spec` 模板的全部章节：`Problem Statement`、`Solution`、`User Stories`、`Implementation Decisions`、`Testing Decisions`、`Out of Scope`、`Further Notes`）。
   - 遵循 `$to-spec` 约束：正文聚焦模块职责、接口契约、数据与状态变更、测试缝与取舍，避免粘贴易过时的文件路径或大段源码（原型关键状态机/Schema 片段除外）；复杂流程优先附 Mermaid 图。
   - 若当前 Issue Tracker 不支持编辑正文，将完整 `技术方案` 作为顶层评论发到该 Story Issue。
2. **标签同步**：按 `docs/agents/issue-tracker.md` 与 `docs/agents/triage-labels.md` 核对并应用对应的 `ready-for-agent` 标签。

**完成标准**：`技术方案` 已成功写入目标 Story Issue 并校验落库（记录 Story Issue 编号/URL）→ 自动进入步骤 4。

---

## 步骤 4：双独立 Subagent 评审与反思

开始本步前，先读取 [`references/spec-review-protocol.md`](references/spec-review-protocol.md) 并解析其**实际绝对路径**，按「统一 Subagent 委托规范」严格串行发起两个全新的 `delegate_task`（均使用 `role: "review"`、`isolation: "shared"`）：

1. **Subagent A（独立评审，`title: "方案一轮评审员"`）**：
   - 在 `task` 中仅通过上下文指针传入（文件路径用绝对路径）：`references/spec-review-protocol.md`（指明执行「二、Subagent A：一轮独立评审」）、目标 Story Issue（含 `技术方案`）、`spec.md`、`prd.md`、`GLOSSARY.md`、相关 `docs/adr/` 与仓库规范文档。
   - 只读查阅代码库核验技术可行性与现状假设，产出 **`review一轮结果`**（逐条带稳定编号 `[R#]`、严重度 `P0/P1/P2`、证据、改进建议，以及整体评级 `A/B/C`）；派发后等待唤醒，再通过 `task_status` 读取完整结果。
2. **Subagent B（独立反思，`title: "方案二轮反思员"`）**：
   - 在 Subagent A 完成后发起**第二个全新 `delegate_task`**，传入 `references/spec-review-protocol.md` 绝对路径（指明执行「三、Subagent B：二轮独立反思」）、`review一轮结果` 全文、以及相同的 `技术方案` / `spec.md` / 仓库上下文指针。
   - 独立只读查阅代码与文档，对 `[R1..Rn]` 逐条核验真伪与严重度，并**对原方案及全部 `[R#]` 引入的新增概念执行全量「三关门控」审计与客观复杂度账单核定**，裁定为 **确认成立 / 需拍板 / 驳回**，剔除误报与过度设计，重算最终整体评级（`A/B/C`）。
3. **汇总发送用户审核**：
   - 按 `references/spec-review-protocol.md` 的汇报卡片格式，向用户呈现：一轮→终评变化、**确定的问题清单**（含 `三关与账单`、`确认成立` 与 `需拍板` 项及推荐改法）、**新增概念三关审计摘要**以及已驳回误报的一行摘要（可附两个委托子线程 `link`）。
   - 在用户审核前，**不擅自改动** Story Issue 中的 `技术方案`。

**完成标准**：Subagent A 与 Subagent B 均已完成，且经过反思核定的确定问题与最终评级已发送给用户 → 自动进入步骤 5。

---

## 步骤 5：等待人工审核放行【门禁 1】

**硬门禁：在此暂停，等待用户明确指令，未获放行绝不进入步骤 6。**

按用户反馈分支处理：
- **明确放行**（如「放行 / 通过 / 继续」）→ 自动进入步骤 6。
- **采纳全部或部分问题先修订**：按用户拍板修改 Story Issue 中的 `技术方案`（涉及术语/ADR 同步更新），汇报修订摘要与对应关闭的问题 ID，**再次停留在本步等待用户确认放行**（若用户要求复审，按步骤 4 发起全新 `delegate_task` 复审）。
- **方案需大改 / 打回**：回到步骤 2 针对分歧点重新走 `$grill-with-docs` → 步骤 3 更新 Story Issue → 步骤 4 重新评审。

**完成标准**：用户明确放行当前 Story Issue 中的 `技术方案` → 自动进入步骤 6。

---

## 步骤 6：执行 `$to-tickets`

调用 `$to-tickets`，以步骤 5 放行的 **Story Issue（含 `技术方案`）** 与 `spec.md` 为输入拆解开发任务：

1. **垂直切片与依赖边**：拆为端到端可独立验证的垂直切片（Tracer Bullet），每张 Ticket 粒度适配单个全新 subagent 上下文窗口，并标清 `Blocked by` 阻塞依赖 DAG。
2. **草稿核对与建单**：按 `$to-tickets` 展示切片清单与阻塞边供确认后，按拓扑顺序（前置依赖优先）发布到配置的 Issue Tracker。
3. **挂载父子关系**：按 `docs/agents/issue-tracker.md` 将所有子 Ticket 挂到目标 Story Issue 下（如 GitLab 转为 Task 并挂入 Child items、GitHub 建为 sub-issue 并连原生 blocked-by 边；纯本地模式落盘为独立 ticket 文件），保持父 Story Issue 开启且不覆盖其 `技术方案`。

**完成标准**：本 Story 全部开发 Ticket 已发布到配置的 Tracker，父子关联与阻塞依赖 DAG 完整 → 自动进入步骤 7。

---

## 步骤 7：等待人工审核放行【门禁 2】

**硬门禁：在此暂停，等待用户明确指令，未获放行绝不进入步骤 8。**

向用户展示本次发车清单并等待放行：
- 已发布 Ticket 清单（编号/链接、标题、验收重点、`Blocked by`）；
- 依赖 DAG 与预计并发波次（重点标出首批无阻塞的 **Frontier 前沿 Ticket**）；
- 计划使用的 Story **集成分支（integration branch）**命名（遵循仓库 git 分支规范）。

按用户反馈处理：
- **明确放行** → 自动进入步骤 8。
- **要求调整 Ticket**（增删、合并/拆分、调整依赖或验收口径）→ 更新 Tracker 中对应 Ticket 并重新展示确认。

**完成标准**：用户明确放行 Ticket 清单与并发执行方案 → 自动进入步骤 8。

---

## 步骤 8：`$implement` 派送 Subagent 并发执行

按 Ticket DAG 与「统一 Subagent 委托规范」通过 T3 `delegate_task` 驱动多子代理并发交付，目标是将整个 Story 完整、绿灯地交付到单一 **集成分支（integration branch）**：

1. **准备集成分支与共享探查**：
   - 按仓库分支规范从最新基线创建 Story 集成分支；若 `story-map.md` 中本 Story 仍为 `spec-ready`，更新为 `in-progress` 并先提交到集成分支，确保父工作区干净，作为后续 `isolation: "worktree"` 派发的基线 commit。
   - 若多张 Ticket 共享复杂的代码库探查，可先发起 1 个只读 `delegate_task`（`title: "共享代码探查员"`，`role: "research"`，`isolation: "shared"`），将共用探查笔记落盘到仓库外临时目录，供后续实现子代理通过绝对路径指针复用。
2. **按前沿波次并发派发实现子代理**：
   - 计算当前 **Frontier**（所有前置 `Blocked by` 均已完成且尚未开工的 Ticket）。
   - 确认父工作区干净且处于最新集成分支 `HEAD`，为前沿中的每张 Ticket 并发发起 1 个全新 `delegate_task`（`title: "实现·#<Ticket编号> <简短标题>"`，`role: "implementation"`，`isolation: "worktree"`）。由 T3 基于当前集成分支 `HEAD` 自动创建独立 checkout，不在 shell 或 `task` 中手建 worktree。
   - 在 `task` 中仅传精简**上下文指针**（文件路径用绝对路径）：目标 Ticket 编号/URL、Story Issue（`技术方案`）、`spec.md`、`GLOSSARY.md`/ADR、共用探查笔记（若有）、前置已合并提交摘要及当前集成分支名。
   - 要求每个实现子代理在自己的 worktree 分支内独立按 **`$implement`** 核心流程完成开发（不在子代理内派生子代理，整体 `code-review` 留给第 4 小步统一执行）：读取 Ticket → 在约定测试缝执行 `tdd` → 持续运行编译/类型检查与单测 → 提交到当前 worktree 分支 → 汇报**分支名、HEAD commit SHA、变更摘要与验证结果**。严禁超出方案与 Ticket 约定私自添加兼容分流、版本前缀、防御性范围截断、`null` 兜底转换、造半残对象或在全量语义下静默丢弃残缺数据（确有隐患仅在汇报中说明，不擅自加分支）。
3. **串行集成与滚动解锁前沿**：
   - 每当任一实现委托完成唤醒主会话，通过 `task_status` 读取结果，按顺序将其 worktree 分支/提交合入（rebase/fast-forward 或 merge）集成分支并保持工作区干净，按 `docs/agents/issue-tracker.md` 更新该 Ticket 状态/评论（遇简单冲突由主会话就地解决并复验，复杂冲突单独发起 1 个修复 `delegate_task`）。
   - 立即重算 Frontier；一旦有新 Ticket 解锁，马上基于更新后的集成分支 `HEAD` 并发派发下一批全新 `delegate_task`，结束本轮等待其余运行中子任务（不轮询仍在运行的兄弟任务），循环直至 DAG 中全部 Ticket 完成。
   - 若某个子任务失败或遇到方案未覆盖的阻断歧义，如实停报异常与现场（必要时用 `task_cancel` 终止受影响的未完成子任务），不静默吞错。
4. **整体验收与收尾**：
   - 所有 Ticket 集成完毕后，在集成分支运行全量编译与测试验证；
   - 对集成分支整体 diff 执行**三轴验收评审**（均按统一规范经 `delegate_task` 并发派发，`role: "review"`，`isolation: "shared"`）：除 `code-review` 的 **Standards / Spec** 两轴外，并行增加 **Quality（减法审视）轴**（传入 `references/spec-review-protocol.md` 绝对路径，按其「新增概念三关门控」与契约完整性核查整体 diff，揪出删掉后更简单的形态与残缺兜底）；若有需修问题，发起 1 个全新 `delegate_task`（`title: "整体验收修复"`，`role: "implementation"`，`isolation: "shared"`）在集成分支统一修复、提交并复验；
   - 确认集成分支状态干净并保留（T3 托管的子任务 worktree 由 T3 生命周期管理，无需手动强删；仅在非 T3 兜底模式自建了临时 worktree 时清理之）；
   - 向用户输出最终交付汇报：集成分支名、已完成 Ticket 清单与提交列表、全量验证与 code-review 结论，以及后续提 MR/PR 或更新 `story-map.md` 的建议。

**完成标准**：全部 Ticket 已合入集成分支、全量验证与整体 `code-review` 通过、集成分支状态干净，且交付汇报已输出。
