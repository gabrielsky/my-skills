---
name: cc-story-impl
description: 基于 Story Issue 与已拆解的窄 PR Task DAG，以「1 Task = 1 MR」模式支持逐个/首批并发/全并发三档位实现与动态换挡，强制执行编译测试、生产代码行数实测与独立自审门禁。
disable-model-invocation: true
---

# cc-story-impl

衔接 `/cc-story-design` 产出的 Story Issue 与子 Task DAG，以 **1 Task = 1 独立窄 MR/PR** 完成代码交付。以 Issue Tracker 中的 Task 状态与现有 MR 为唯一真相源，**天然支持跨会话中断、断点续跑与 Review 后动态换挡**。

## 执行纪律与子代理规范

- **主会话只做编排与把关**：所有编码、调试与独立审查均派发给全新上下文子代理，主会话保持轻量、只传绝对路径与精简上下文指针。
- **统一委托规范（T3 `delegate_task`）**：
  - 首次派发前调用一次 `orchestrator_capabilities`；用户未指定模型时省略 `target`（继承父会话），指定时按返回填入 `target`；统一 `mode: "async"`，省略 `clientRequestId` 与 `runtimeMode`。
  - **隔离模式**：只读探查与审查用 `isolation: "shared"`；每个实现 Task 单独用 `isolation: "worktree"`（派发前确保父工作区干净且处于目标基线 commit，不在 shell 或 `task` 中手建 worktree）。
  - **异步唤醒**：派发后按返回 `next` 指示结束本轮等待自动唤醒，不轮询 `task_status` 或 `sleep`；需整批停顿 Review（模式 2）或整批汇总（模式 3）时，按规则汇聚后再汇报。
  - **子代理禁令**：不在子代理内部再调 `delegate_task` 或派生子代理；严禁超出技术方案与 Task 约定私自加兼容分支、兜底转换或静默吞错。
  - 脱离 T3 运行时退回宿主原生 subagent + 独立 worktree。

---

## 步骤 1：盘点实时 DAG 并选择实现档位

1. **恢复现场（断点续跑友好）**：
   - 从用户输入提取 Story Issue（支持链接、`#iid` 或含 `proj_issue` frontmatter 的 `spec.md` 路径）。
   - 读取 `docs/agents/issue-tracker.md`、`spec.md`、Story Issue 的 `## 技术方案` 及所有子 Task（编号、标题、类型与行数预算、当前 `status:*` / 开闭状态、`Blocked by`），并核对本地/远端已有分支与 MR。
   - 若所有子 Task 均已合并完成，直接汇报收尾并结束。
2. **计算实时 Frontier 与波次**：
   - 剔除已合并/已关闭或已有待审 MR 的 Task，计算剩余未完成 DAG 的拓扑波次，标出当前可立即开工的 **Frontier（无未完成前置依赖的 Task）**。
   - 若多张未完成 Task 共享复杂的代码库探查，可先派 1 个只读探索子代理（`role: "research"`）将共用探查笔记落盘到仓库外临时目录，供后续实现子代理复用。
3. **向用户展示盘点并确认档位**（标注推荐档位）：
   - 展示已完成数、待做波次 DAG 与当前 Frontier 清单（含每张 Task 的类型与生产代码行数预算）。
   - 请用户选择执行方式：
     1. **模式 1 · 逐个实现**：只派发 **1 张** Frontier Task → 过门禁并提交 MR → **停下等待你 Review**。（适合首个建立范式的核心 PR 或高风险改动）
     2. **模式 2 · 首批并发校准（默认推荐）**：并发派发当前 **第一批 Frontier（Wave 1）** → 全部过门禁并提交 MR → **停下等待你集中 Review**。（兼顾并发与首轮风格校准，防批量跑偏）
     3. **模式 3 · 全 DAG 并发**：按依赖波次滚动并发实现**全部剩余 Task** → 全部过门禁并提交 MR → **汇总全部 MR 等待统一 Review**。（适合高确定性/模板活，或首批校准通过后的后半程）

**完成标准**：用户已选定执行模式（以及若选模式 1 时确认先做哪张 Task）→ 进入步骤 2。

---

## 步骤 2：窄 PR 实现与三道确定性门禁

开始本步前，必读 [`references/narrow-pr-execution.md`](references/narrow-pr-execution.md) 获取分支/Stacked MR 策略、生产代码行数实测命令、自审契约与 Review 卡片模板。

按用户所选模式派发实现子代理：
- **模式 1**：派发 1 张选中的 Frontier Task；
- **模式 2**：并发派发当前 Frontier 的全部 Task；
- **模式 3**：并发派发当前 Frontier，并在有前置 Task 完成（且满足 Stacked 分支条件）时自动解锁派发下一波次，直至全部剩余 Task 完成。

### 单 Task 交付闭环（每张 Task 必过 3 道门禁才交给人 Review）

1. **状态与分支就位**：
   - 按 `docs/agents/issue-tracker.md` 将该 Task 切为 `status:开发中`（移除 `status:待开发`）。
   - 遵循 `cc-git-conventions` 命名分支（`<type>/proj-<task-iid>-<slug>`）与 commit（`<type>: proj/jx/aikf#<task-iid> <祈使句描述>`）。
   - 按 `references/narrow-pr-execution.md` 决定分支基线：无依赖或前置 MR 已合入基线 → 基于最新 `origin/<base>`；前置 MR 尚未合入（模式 3 或未合前置）→ 基于前置分支走 **Stacked MR**，保证每张 MR 的净 diff 严格控制在单 Task 范围内。
2. **门禁 A · TDD 实现与构建验证**：
   - 实现子代理在独立 `worktree` 内按 `tdd` 与 `cc-testing-boundaries` 完成开发与测试，运行 `mvnd` 编译及对应测试全绿，提交干净 commit。
3. **门禁 B · 生产代码行数确定性实测（信任金字塔）**：
   - 针对 `<base_ref>...HEAD` 运行 `git diff --numstat`（过滤 `src/test/`、`*Test.*`、`*.spec.*`、文档与锁文件），核算出真实生产代码变更行，对照该 Task 预算：
     - 🟢 **绿灯**：`≤ 软上限`（新功能 ≤ 200 / 模板活 ≤ 750）；
     - 🟡 **黄灯**：`软上限 ~ 硬上限` → 放行但必须在 Review 卡片写明超软上限原因；
     - 🔴 **红灯**：`新功能/改进 > 400 行` → **触发拦截**，先尝试收窄/拆为 2 张 MR，或在卡片置顶提示用户决定「拆 MR / 显式豁免」。
4. **门禁 C · 独立只读自审**：
   - 派发 1 个独立只读审查子代理（`role: "review"`，`isolation: "shared"`），对照 `spec.md`、`## 技术方案`、仓库编码规范与「新增概念三关门控」（引用 `cc-story-design/references/spec-review-protocol.md` 及 `cc-code-review` 反膨胀举证门槛）审查该 Task commit。
   - 若存在确定性 `硬缺陷`，由实现子代理修复、复验 `mvnd` 与行数后更新提交（最多 1 轮自动修，防无限循环）；争议性判断留给人类 Review 卡片。
5. **创建/更新 MR**：
   - 推送分支并按 `references/narrow-pr-execution.md` 创建草稿或待审 MR（注明关联 Task、`Stacked on !<mr>` 若适用、实测行数与验证结果）；按 `issue-tracker.md` 约定，**合并到 `develop` 之前 Task 保持开启且留在 `status:开发中`**，仅用 `glab issue note` 记录 MR 链接。

---

## 步骤 3：Review 停顿点与动态换挡

当本批次任务全部完成（模式 1 完成 1 张 / 模式 2 完成当前 Wave / 模式 3 完成全部剩余 Task）后，按 `references/narrow-pr-execution.md` 格式向用户输出精简 **Review 汇报卡片**（每张 MR 5 行：Task + MR 链接、类型与实测生产代码行数 vs 预算、改动意图、`mvnd` 验证结果、自审结论与需重点看的风险点）。

### 动态换挡（停顿点交互）

- **若还有未完成 Task（模式 1 / 模式 2）**：在此暂停等你 Review；你回复后支持无缝切换：
  - **继续同档位**：如「已合并，继续下一张 / 下一批」；
  - **动态换挡**：如「首批风格完全 OK，后面切模式 3 全并发跑完」或「这个模块太复杂，切模式 1 逐个来」；
  - **注入微调约定**：如「合并了，后面统一把 XX 抽成 helper / 改用 YY 命名」→ 记录为会话约定并传给后续全部实现子代理；
  - **按反馈修改当前 MR**：根据你的 Review 意见修改并复验后重新汇报；
  - **暂止**：随时结束会话，下次执行 `/cc-story-impl <Story Issue>` 自动从剩余 Frontier 续跑。
- **全部 Task 完成并 Review 确认**：
  - 汇总全部已交付 MR 清单、验证结论与待手动合入/关单提醒（按 `issue-tracker.md`，待 MR 合并到 `develop` 后再将对应 Task 切为 `status:开发完成` 并关闭）。

## 参考文档（按分支加载）

- [`references/narrow-pr-execution.md`](references/narrow-pr-execution.md) —— 步骤 2、3 必读：分支与 Stacked MR 规则、生产代码行数实测脚本命令、独立自审契约与 Review 卡片模板。
