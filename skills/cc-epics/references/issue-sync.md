# 远端骨架 Issue 同步协议

仅在 **模式 A3（Gate 2 后用户确认同步）** 或 **模式 C（补建/同步 Issue）** 时加载。

**唯一真相源原则**：Issue 正文只写摘要、验收概览与指向仓库 `docs/epics/` 的相对/仓库链接，绝不把 `prd.md`、`intent.md` 或 `spec.md` 全文双写到 Issue 中。

**层级分离原则（Story 只建关联 Issue，不建 sub-task）**：Epic 拆出的每个 Story 都创建为**普通 Issue** 并与 Epic 建立**关联关系**（如 GitLab `relates_to` Linked items、正文顶部 `Part of #<epic-num>`），**不要**将 Story 转为 Task 或挂为 Epic 的 sub-task / Child items。sub-task / Child items 层级保留给后续单个 Story 细化 `spec.md` 后运行 `/to-tickets` 拆分开发子任务使用（尤其在仅支持 `Issue → Task` 两层结构的 GitLab 中，Story 一旦变为 Task 便无法再挂子 Task）。

---

## 一、检测 Issue Tracker 配置

按以下优先级确定操作规范：

1. **优先读取仓库 `docs/agents/issue-tracker.md`**（由 `/setup-matt-pocock-skills` 生成）：遵守其中声明的 CLI 命令、目标仓库、标签与阻塞边操作方式。**注意区分层级**：`docs/agents/issue-tracker.md` 中面向 `/to-tickets` / `/wayfinder` 的「子 ticket 转 Task 并挂到父级 Child items」规则仅适用于单个 Story 下的开发子任务，不适用于本阶段 Epic 拆出的 Story。
2. **若无 `docs/agents/issue-tracker.md`**：检查 `git remote -v` 与本机 CLI 可用性：
   - 指向 GitHub 且 `gh` 可用 → 使用下方 GitHub 流程；
   - 指向 GitLab 且 `glab` 可用 → 使用下方 GitLab 流程；
   - 无远端或 CLI 未登录 → 提示用户保持纯本地模式，或建议运行 `/setup-matt-pocock-skills` 完成配置。

**安全前置检查（建单前必做）**：
- 创建第一个 Issue 前，先校验目标仓库（GitHub 用 `gh repo view --json nameWithOwner`，GitLab 用 `glab repo view`），确保不是误指向 fork 的上游公共仓库；若目标仓库与预期不符，先向用户确认再写。

---

## 二、两阶段建单与连边流程

按依赖拓扑顺序执行，确保所有跨 Issue 引用均使用真实编号（绝不写入占位符 `#N`）：

### Pass 1：创建（或复用）Epic Issue 与各关联 Story Issue

1. 先确认目标仓库是否已有同一需求的现成主 Issue（用户已提供或检索到时，优先与用户确认复用而非重复新建）；若无，则创建 **1 个 Epic Issue**，拿到 `<epic-issue-id>` 与 URL。
2. 按 `story-map.md` 的编号顺序创建 **N 个普通 Story Issue**（逐个记录真实 `<story-issue-id>` 与 URL），通过**关联关系**连接到 Epic Issue（不转为 Task、不挂为 Epic 的 sub-task / Child items）：
   - **GitHub（`gh`）**：
     - 创建普通 Issue：`gh issue create --title "[Story <NN>] <名称>" --body-file -`，正文顶部保留 `Part of #<epic-num>`（同时在 Epic Issue 正文或评论维护 Story 列表索引），保留 sub-issue 层级给下游 `/to-tickets` 拆开发任务使用。
   - **GitLab（`glab`）**：
     - 创建普通 Issue 并建立 `relates_to` 关联：`glab issue create --title "[Story <NN>] <名称>" --description "..." --linked-issues <epic-num> --link-type relates_to`（若 CLI 参数不可用，先建普通 Issue 再调 `glab api -X POST "projects/<url-encoded-path>/issues/<story-iid>/links" -f "target_project_id=<repo>" -f "target_issue_iid=<epic-num>" -f "link_type=relates_to"`），并在 Story 正文顶部写 `Part of #<epic-num>`。不要调用 `workItemConvert` 转为 Task，也不要挂入 Epic 的 Child items。

### Pass 2：连结 `blocked-by` 依赖边并回写 `story-map.md`

1. 按 `story-map.md` 中的依赖 DAG 为有前置依赖的 Story 连边：
   - **GitHub**：优先原生依赖 `gh issue edit <story-num> --add-blocked-by <blocker-num>`（旧版用 `gh api --method POST repos/<owner>/<repo>/issues/<story-num>/dependencies/blocked_by -F issue_id=<blocker-db-id>`）；原生能力不可用时在 Story Issue 正文顶部更新 `Blocked by: #<n>`。
   - **GitLab**：优先原生快速命令 `glab issue note <story-num> --message "/blocked_by #<blocker-num>"`；免费版/社区版不支持时，在 Story Issue 正文顶部写 `Blocked by: #<n>`。
2. **回写仓库文档**：
   - 将 Epic Issue 链接回写到 `story-map.md`（及 `prd.md`）顶部；
   - 将每个 Story 的真实 Issue 编号/链接回写到 `story-map.md` 表格及对应 `stories/<NN>-<slug>/intent.md` 头部。

---

## 三、Issue 摘要模板

### Epic Issue 正文模板

```markdown
## 概述

<1–3 句话说明本 Epic 的业务背景与核心目标>

## 仓库真相源文档

- PRD: `docs/epics/YYYY-MM-<epic-slug>/prd.md`
- Story Map: `docs/epics/YYYY-MM-<epic-slug>/story-map.md`

## MVP 界线

<一句话说明哪些 Story 构成 MVP 闭环>
```

### Story Issue 正文模板

```markdown
Part of #<epic-issue-number>

## 目标

<摘自 intent.md 的 1–2 句话端到端价值>

## 仓库文档

- Intent: `docs/epics/YYYY-MM-<epic-slug>/stories/<NN>-<story-slug>/intent.md`
- Spec: `docs/epics/YYYY-MM-<epic-slug>/stories/<NN>-<story-slug>/spec.md`（滚动细化后生成）

## 验收边界

- [ ] <摘自 intent.md 的高层次可验证行为 1>
- [ ] <摘自 intent.md 的高层次可验证行为 2>

## 下游说明

本 Story 细化 `spec.md` 后，将通过 `/to-tickets` 在本 Issue 下拆分子开发 Ticket（sub-task / Child items）。
```
