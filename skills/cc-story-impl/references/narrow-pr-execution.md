# 窄 PR 执行协议：Stacked 分支、独立自审、公开 MR 与对话卡片

仅在 `cc-story-impl` **步骤 2、3** 加载。

---

## 一、分支命名、基线与 Stacked MR 策略

严格遵守 `cc-git-conventions` 与仓库 `docs/agents/issue-tracker.md`：

- **分支命名**：`<type>/proj-<task-iid>-<slug>`（不含 `#`；`feature/`、`refactor/`、`chore/`、`bugfix/` 按 Task 性质选）。
- **Commit 第一行**：`<type>: proj/jx/aikf#<task-iid> <祈使句描述>`（完整跨 group 路径）。
- **回主干用 rebase，不用 merge**；已 push 的 commit 不改写历史。

### 基线与 Stacked 分支判定（按序匹配）

| 场景 | 拉取基线 | MR Target 分支 | 说明 |
|---|---|---|---|
| **1. 无 `Blocked by`，或所有前置 Task 的 MR 已合入主干（如 `develop`）** | `origin/<base>`（通常 `origin/develop`，先 `git fetch --prune`） | `<base>`（`develop`） | 最干净形态，优先达成 |
| **2. 仅 1 个前置 Task 尚未合入（典型如模式 3 全并发，或用户暂未合并 Wave 1）** | 该前置 Task 的最新分支 tip | 前置 Task 分支（MR 关联任务注明 `Stacked on !<前置MR>`） | **Stacked MR**：保证本 MR 净 diff 只含本 Task 改动，前置合并后 GitLab 自动切回或一键 rebase 到 `develop` |
| **3. 存在 ≥ 2 个未合入的前置 Task（汇合节点）** | **暂停汇合节点**，先等待用户合并至少一个前置 MR（或由用户明确授权创建临时汇合基线） | 同上 | 防止多路未审分支交叉合并产生污染 diff 与冲突雪崩 |

---

## 二、独立只读自审契约（门禁 B）

派发 1 个独立只读审查子代理（`title: "自审·#<task-iid>"`，`role: "review"`，`isolation: "shared"`），传入 `<BASE_REF>...HEAD`、`spec.md`、`## 技术方案`、当前 Task 正文、仓库规范文档及 `cc-story-design/references/spec-review-protocol.md` 绝对路径：

- **必查 3 轴**：
  1. **Spec 对齐**：是否完整覆盖本 Task 外部业务验收标准、DDL 与跨模块接口契约，有无越界改其他 Task 范围（scope creep）；若方案中指定的纯框架注解或局部内部写法已被语言机制/仓库全局配置原生保证，允许按更简方式实现并在汇报卡片注明，不判为缺陷；
  2. **代码正确性与规范**：逻辑 bug、事务/并发/越权风险、禁用 API、测试是否遵守 `cc-testing-boundaries`（既查关键业务漏测，也删测框架原生语义与内部实现细节的冗余测试）；**后果放大视同本次引入**——本次新增持久化、跨轮状态写入或对外透传将既有/前置机制的短暂问题放大为脏数据或并发串扰的，直接判为本次 `硬缺陷`，不得借 `Out of Scope` 或“既有协议”降级为 `HUMAN_REVIEW_NOTES`（确需触及外部协议边界时标 `[待拍板]`，只陈述触发条件、实际后果与改法成本，不附“确认不扩 scope 即可”等诱导跳过语）；
  3. **减法审视（三关门控）**：是否引入了三关 `FAIL` 的新字段、无故放宽的内部 `@Nullable` 契约、兼容分支、无用抽象、内部冗余判空或残缺静默兜底。
- **反膨胀底线**：遵循 `cc-code-review` 举证门槛——无代码证据不报、无实质危害不报、无问题即最佳结果。
- **收敛上限**：仅针对确定性 `硬缺陷` 让实现子代理自动修复 1 轮并重跑对应模块构建与测试；仍有争议或主观取舍直接写入对话 Review 卡片交用户拍板。
- **事实对账**：主会话转述子代理或兄弟线程“已修复/已落地某改动”前，须先核验目标分支 `HEAD` / `git diff` 实际存在，不直接转发未经核验的自然语言摘要。

---

## 三、公开 MR 描述模板（极简、面向团队）

创建或更新 GitLab MR 时，正文**仅保留面向团队审阅者的干净信息**：

```markdown
## 关联任务

- Parent Story: `proj/jx/aikf#<story-iid>`
- Task: `proj/jx/aikf#<task-iid>`（<Task 标题>）
<!-- 若为 Stacked MR 才追加：- Stacked on: `!<base-mr-iid>` -->

## 改动摘要

1. <按模块或外部行为简要说明本次核心改动>
2. ...
```

**强约束（严禁泄露内部流程噪音）**：公开 MR 描述**禁止写入**生产代码行数统计、软/硬上限预算、门禁编号（门禁 A/B/C）、构建测试命令行日志或「AI 独立自审」结论；这些信息**全部只放在第五节的对话 Review 汇报卡片里**。

---

## 四、对话体量速览与超 400 行纯提醒（仅限对话，非门禁）

本统计**只用于第五节对话卡片**，方便用户一眼感知本 MR 体量：

```bash
# <BASE_REF> 为本 Task 的直接基线（origin/develop 或 Stacked 前置分支）
git diff --numstat "<BASE_REF>...HEAD" | awk '
  $3 ~ /(^|\/)(src\/test|test|tests|__tests__)\// { next }
  $3 ~ /(Test|Tests|Spec|IT)\.(java|kt|ts|tsx|js|jsx|cjs|mjs)$/ { next }
  $3 ~ /\.(md|txt|lock)$/ || $3 ~ /(package-lock\.json|pnpm-lock\.yaml|yarn\.lock)$/ { next }
  $1 ~ /^[0-9]+$/ && $2 ~ /^[0-9]+$/ {
    add += $1; del += $2; files += 1
  }
  END {
    printf "prod_files=%d added=%d deleted=%d total_changed=%d\n", files, add, del, add + del
  }
'
```

- **取消 200 / 750 软上限判定，不拦截、不要求拆单、绝不写进 MR 描述**；
- 仅当该 Task 性质为 **`新功能/改进`** 且 `total_changed > 400` 时，在对话 Review 卡片里附一句纯提醒（`⚠️ 提醒：新功能生产代码超 400 行`），其余情况正常展示客观行数即可。

---

## 五、给用户的对话 Review 汇报卡片模板（步骤 3）

每张 MR 默认控制在 5 行以内；**但涉及正确性、并发、数据一致性或越权的未修项、`[待拍板]` 与 `HUMAN_REVIEW_NOTES` 必须 100% 原样无损透传（允许该卡超出 5 行，严禁主会话压缩汇总时静默丢弃）**：

```markdown
## 本批实现交付（待 Review）

- **Story**: `proj/jx/aikf#<story-iid>` · **当前模式**: 模式 `<1/2/3>` · **进度**: 已完成 `<done>/<total>`（本批 `<batch>` 张）

### 待审 MR 清单

1. **`#<task-iid>` <Task 标题>** → [MR !<mr-iid>](<mr-url>)（`target: <develop 或 Stacked on !xx>`）
   - **代码体量**: `<新功能/改进 | 模板活>` · 生产代码 **`<total>` 行**（`+<add> / -<del>`，`<files>` 文件）<!-- 仅「新功能/改进」且 total > 400 时追加： · ⚠️ 提醒：新功能生产代码超 400 行 -->
   - **改动意图**: <一句话说明交付了什么端到端行为>
   - **本地验证**: <实际执行的构建/lint/测试结果摘要> · 独立自审 `<通过 / 已自动修复 k 处硬缺陷>`
   - **重点关注**: <全部未修正确性/并发/数据风险项与 `[待拍板]`（必录、禁止裁剪），另附需肉眼确认的核心决策；均无则写「无特殊风险」>

---
**下一步（支持动态换挡）**：
- Review 通过并合并后，回复 **「继续」**（沿用当前档位），或直接指定换挡：**「切模式 1（逐个）」/「切模式 2（下一批并发）」/「切模式 3（剩余全并发）」**；
- 若需调整风格或修 Review 意见，直接告诉我修改点即可；若先暂停，随时重呼 `/cc-story-impl proj/jx/aikf#<story-iid>` 自动续跑。
```
