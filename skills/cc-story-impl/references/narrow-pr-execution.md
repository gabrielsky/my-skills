# 窄 PR 执行协议：Stacked 分支、行数实测与 Review 卡片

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
| **2. 仅 1 个前置 Task 尚未合入（典型如模式 3 全并发，或用户暂未合并 Wave 1）** | 该前置 Task 的最新分支 tip | 前置 Task 分支（MR 描述顶部注明 `Stacked on !<前置MR>`） | **Stacked MR**：保证本 MR 净 diff 只含本 Task 的 ~100-400 行，前置合并后 GitLab 自动切回或一键 rebase 到 `develop` |
| **3. 存在 ≥ 2 个未合入的前置 Task（汇合节点）** | **暂停汇合节点**，先等待用户合并至少一个前置 MR（或由用户明确授权创建临时汇合基线） | 同上 | 防止多路未审分支交叉合并产生污染 diff 与冲突雪崩 |

---

## 二、生产代码行数确定性实测命令（门禁 B）

每个 Task 提交后、提交 Review 前，必须用确定性命令核算出**真实生产代码净变更行**（排除测试文件、文档与锁文件），不得靠肉眼估算：

```bash
# <BASE_REF> 为本 Task 的直接基线（origin/develop 或 Stacked 前置分支）
git diff --numstat "<BASE_REF>...HEAD" | awk '
  $3 ~ /(^|\/)(src\/test|test|tests|__tests__)\// { next }
  $3 ~ /(Test|Tests|Spec|IT)\.(java|kt|ts|tsx|js|jsx)$/ { next }
  $3 ~ /\.(md|txt|lock)$/ || $3 ~ /(package-lock\.json|pnpm-lock\.yaml|yarn\.lock)$/ { next }
  $1 ~ /^[0-9]+$/ && $2 ~ /^[0-9]+$/ {
    add += $1; del += $2; files += 1
  }
  END {
    printf "prod_files=%d added=%d deleted=%d total_changed=%d\n", files, add, del, add + del
  }
'
```

### 行数门禁判定（以 `total_changed` 为主，同时汇报 `+added / -deleted`）

| Task 类型 | 🟢 绿灯 | 🟡 黄灯（须写明原因） | 🔴 红灯（拦截） |
|---|---|---|---|
| **`新功能/改进`** | `≤ 200` 行 | `201 ~ 400` 行 | **`> 400` 行**：禁止静默交付，先评估拆为 2 张 MR；确因不可切分语义超限的，必须在卡片顶部置红提示请求用户拆单或显式豁免 |
| **`模板活`** | `≤ 750` 行 | `> 750` 行（说明为何未拆批） | 不设硬上限 |

---

## 三、独立只读自审契约（门禁 C）

派发 1 个独立只读审查子代理（`title: "自审·#<task-iid>"`，`role: "review"`，`isolation: "shared"`），传入 `<BASE_REF>...HEAD`、`spec.md`、`## 技术方案`、当前 Task 正文、仓库规范文档及 `cc-story-design/references/spec-review-protocol.md` 绝对路径：

- **必查 3 轴**：
  1. **Spec 对齐**：是否完整覆盖本 Task 验收标准，有无越界改其他 Task 范围（scope creep）；
  2. **代码正确性与规范**：逻辑 bug、事务/并发/越权风险、禁用 API、测试是否遵守 `cc-testing-boundaries`；
  3. **减法审视（三关门控）**：是否私自加了方案外的新字段、兼容分支、无用抽象、内部冗余判空或残缺静默兜底。
- **反膨胀底线**：遵循 `cc-code-review` 举证门槛——无代码证据不报、无实质危害不报、无问题即最佳结果。
- **收敛上限**：仅针对确定性 `硬缺陷` 让实现子代理自动修复 1 轮并重跑 `mvnd` 与行数实测；仍有争议或主观取舍直接写入 Review 卡片交用户拍板。

---

## 四、给用户的 Review 汇报卡片模板（步骤 3）

每张 MR 控制在 5 行以内，确保用户扫一眼就能决定是否点开细看或直接合并：

```markdown
## 本批实现交付（待 Review）

- **Story**: `proj/jx/aikf#<story-iid>` · **当前模式**: 模式 `<1/2/3>` · **进度**: 已完成 `<done>/<total>`（本批 `<batch>` 张）

### 待审 MR 清单

1. **`#<task-iid>` <Task 标题>** → [MR !<mr-iid>](<mr-url>)（`target: <develop 或 Stacked on !xx>`）
   - **预算实测**: `<新功能/改进 | 模板活>` · 生产代码 **`<total>` 行**（`+<add> / -<del>`，`<files>` 文件）`<🟢 绿灯 | 🟡 超软上限：<原因> | 🔴 超硬上限：待拆单或豁免>`
   - **改动意图**: <一句话说明交付了什么端到端行为>
   - **自动验证**: `mvnd` 编译与 `<N>` 个测试全绿 · 独立自审 `<通过 / 已自动修复 k 处硬缺陷>`
   - **重点关注**: <需你肉眼确认的 0~2 个核心决策或边界；无则写「无特殊风险」>

---
**下一步（支持动态换挡）**：
- Review 通过并合并后，回复 **「继续」**（沿用当前档位），或直接指定换挡：**「切模式 1（逐个）」/「切模式 2（下一批并发）」/「切模式 3（剩余全并发）」**；
- 若需调整风格或修 Review 意见，直接告诉我修改点即可；若先暂停，随时重呼 `/cc-story-impl proj/jx/aikf#<story-iid>` 自动续跑。
```
