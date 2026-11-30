---
name: cc-epics-tec-spec
description: 从 cc-epics 的 Story spec.md 出发，串联技术方案设计（grill-with-docs）、写入 Story Issue（to-spec）、双独立 subagent 评审与反思、人工门禁、拆票（to-tickets）及并发实现（implement）。
disable-model-invocation: true
---

# cc-epics-tec-spec

衔接 `cc-epics` 产出的产品行为规格 `spec.md`，按 8 个固定步骤完成「技术方案设计 → 写入 Story Issue → 双 subagent 评审反思 → 人工放行 → 拆票 → 人工放行 → 并发实现」全流程。

## 执行纪律

- **顺序推进、自动衔接**：严格按步骤 1 → 8 执行，并持续更新可见的步骤进度；每个非门禁步骤达成**完成标准**后，立即自动进入下一步。
- **仅在明确节点停下**：只在以下节点暂停等待用户输入——步骤 1 缺信息反问、步骤 2（`$grill-with-docs`）与步骤 6（`$to-tickets` 草稿核对）的交互轮次，以及**步骤 5（门禁 1）**、**步骤 7（门禁 2）**。
- **子技能调用方式**：按宿主能力调用 `$grill-with-docs`、`$to-spec`、`$to-tickets`、`$implement`；若宿主限制模型直接触发 `disable-model-invocation: true` 的技能，直接读取对应技能的 `SKILL.md` 并完整执行其流程（`$grill-with-docs` 等价于同时启用 `grilling` 与 `domain-modeling`）。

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

1. **事实自查先行**：凡可从代码库、配置、表结构或既有文档查明的客观事实，派独立只读探索 subagent 查证，只把真正的**技术决策**推上前沿提问。
2. **技术决策树覆盖**：按轮次收口前沿，涵盖模块边界与上下游影响、数据模型/迁移、接口契约与事件流、并发/一致性/幂等/容错与回滚策略，以及**测试缝（seams）与测试策略**（在本步一并拍板，确保步骤 3 无需再反问）。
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

开始本步前，先读取 [`references/spec-review-protocol.md`](references/spec-review-protocol.md)，并严格串行调度两个**全新、上下文隔离**的独立 subagent（均不复用主对话历史）：

1. **Subagent A（独立评审）**：
   - 仅通过上下文指针传入：[`references/spec-review-protocol.md`](references/spec-review-protocol.md)（一轮评审章节）、目标 Story Issue（含 `技术方案`）、`spec.md`、`prd.md`、`GLOSSARY.md`、相关 `docs/adr/` 与仓库规范文档路径。
   - 允许只读查阅代码库核验技术可行性与现状假设，产出 **`review一轮结果`**（逐条带稳定编号 `[R#]`、严重度 `P0/P1/P2`、证据、改进建议，以及整体评级 `A/B/C`）。
2. **Subagent B（独立反思）**：
   - 在 Subagent A 完成后启动**第二个全新 subagent**，传入 [`references/spec-review-protocol.md`](references/spec-review-protocol.md)（二轮反思章节）、`review一轮结果` 全文、以及相同的 `技术方案` / `spec.md` / 仓库上下文指针。
   - 独立查阅代码与文档，对 `[R1..Rn]` 逐条核验真伪与严重度，裁定为 **确认成立 / 需拍板 / 驳回**，剔除误报与过度设计，重算最终整体评级（`A/B/C`）。
3. **汇总发送用户审核**：
   - 按 `references/spec-review-protocol.md` 的汇报卡片格式，向用户呈现：一轮→终评变化、**确定的问题清单**（含 `确认成立` 与 `需拍板` 项及推荐改法）以及已驳回误报的一行摘要。
   - 在用户审核前，**不擅自改动** Story Issue 中的 `技术方案`。

**完成标准**：Subagent A 与 Subagent B 均已完成，且经过反思核定的确定问题与最终评级已发送给用户 → 自动进入步骤 5。

---

## 步骤 5：等待人工审核放行【门禁 1】

**硬门禁：在此暂停，等待用户明确指令，未获放行绝不进入步骤 6。**

按用户反馈分支处理：
- **明确放行**（如「放行 / 通过 / 继续」）→ 自动进入步骤 6。
- **采纳全部或部分问题先修订**：按用户拍板修改 Story Issue 中的 `技术方案`（涉及术语/ADR 同步更新），汇报修订摘要与对应关闭的问题 ID，**再次停留在本步等待用户确认放行**（若用户要求复审，再按需补跑复审）。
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

按 Ticket DAG 驱动多 subagent 并发交付，目标是将整个 Story 完整、绿灯地交付到单一 **集成分支（integration branch）**：

1. **准备集成分支与共享探查**：
   - 按仓库分支规范从最新基线创建 Story 集成分支；若 `story-map.md` 中本 Story 仍为 `spec-ready`，更新为 `in-progress`。
   - 若多张 Ticket 共享复杂的代码库探查，可先派 1 个只读探索 subagent 将共用笔记写到仓库外临时目录，供后续实现 subagent 通过指针复用。
2. **按前沿波次并发派发实现 Subagent**：
   - 计算当前 **Frontier**（所有前置 `Blocked by` 均已完成且尚未开工的 Ticket）。
   - 为前沿中的每张 Ticket 各派发 1 个**全新上下文、独立隔离 worktree/分支**（基于最新集成分支）的实现 subagent，并发执行。
   - 给每个 subagent 仅传精简**上下文指针**：目标 Ticket 编号/URL、Story Issue（`技术方案`）、`spec.md`、`GLOSSARY.md`/ADR、前置已合并提交摘要。
   - 每个实现 subagent 内按 **`$implement`** 流程执行：读取 Ticket → 在约定测试缝执行 `tdd` → 持续运行编译/类型检查与单测 → 提交到自己的分支 → 汇报前同步最新集成分支（rebase/merge）确保无冲突。
3. **串行集成与滚动解锁前沿**：
   - 每当有实现 subagent 完成，按顺序将其分支合并/快进到集成分支（避免并发合入竞争），按 `docs/agents/issue-tracker.md` 更新该 Ticket 状态/评论。
   - 立即重算 Frontier；一旦有新 Ticket 解锁，马上并发派发下一批全新实现 subagent，循环直至 DAG 中全部 Ticket 完成。
   - 若某个 subagent 失败或遇到方案未覆盖的阻断歧义，如实停报异常与现场，不静默吞错。
4. **整体验收与收尾**：
   - 所有 Ticket 集成完毕后，在集成分支运行全量编译与测试验证；
   - 对集成分支整体 diff 执行一次 `code-review`；若有需修问题，派单个全新实现 subagent 统一修复并复验；
   - 清理所有临时实现 subagent 的 worktree（保留集成分支）；
   - 向用户输出最终交付汇报：集成分支名、已完成 Ticket 清单与提交列表、全量验证与 code-review 结论，以及后续提 MR/PR 或更新 `story-map.md` 的建议。

**完成标准**：全部 Ticket 已合入集成分支、全量验证与整体 `code-review` 通过、临时 worktree 已清理，且交付汇报已输出。
