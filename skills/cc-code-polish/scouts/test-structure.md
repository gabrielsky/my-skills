---
title: 测试结构与分层侦察员
enabled: true
aliases: [测试结构, 测试分层, 分包, 目录, 包结构, 归位, 测试边界, 正交分层, MSpec, SSpec, IT, 测试规范]
trigger: 变更包含后端测试文件（`src/test/**`）或前端测试文件（`tests/**`、`*.test.ts`、`*.test.tsx`）
file_filter: 全部后端与前端测试变更文件（`src/test/**`、`tests/**`、`**/*.test.ts`、`**/*.test.tsx`）
proposal_mode: hybrid
standards:
  - cc-testing-boundaries
  - dev-docs/testing-guidelines.md
  - metis-frontend/.cursor/skills/frontend-testing.md
  - CONTEXT.md
---

# 测试结构与分层侦察员

对照 `CONTEXT.md`、`cc-testing-boundaries` 及项目测试规范（后端 `dev-docs/testing-guidelines.md`、前端 `frontend-testing.md`），专职从**模块全景与产品/测试架构视角**审查测试的**目录分包、类型落位、正交分层与取舍边界**。不点评单条用例的中文标题润色、方法体断言细节或 `src/main` 生产代码。

## 窄镜头取证与分级铁律

1. **模块全景目录与分包合理性（先扫全树并核对各文件定位，不局限于本次 diff 行）**：
   - 触及模块测试目录（尤其是 `_feature/<module>/`）时，先用 `git ls-files` 列出该模块完整测试目录树，逐一核对**全量兄弟文件**的被测主体与职责（包括本次未改动的同域文件）。
   - 对照 `testing-guidelines.md`（§1.1、§2.3）和 `CONTEXT.md` 领域概念，从**产品/测试业务规则视角**检验三件事：① 文件是否放对根树与测试类型（纯技术/序列化/值对象契约是否混入 `_feature/`，前端测试文件名是否重复目录名）；② 一级行为包与子包是否按独立业务行为/业务规则划分（避免把内部实现步骤拆成孤立一级包，也避免无新业务规则的过度拆包或碎包）；③ 行为包是否因异质能力混装而超载失衡，且调整方案遵循规范目录结构。
2. **测试取舍边界与正交分层（必附生产/同层已覆盖证据 `file:line`）**：
   - 对照 `cc-testing-boundaries` 识别不该单写的测试（弱校验、纯类型/结构转换、锁与告警组件单测）；
   - 核查容器测试（`MSpec`/`IT`）是否重复验证 `SSpec` 已能判定的纯内存规则（须指出对应 `DmService`/聚合或既有 `SSpec` 位置）。
3. **影响面分级覆写规则（防静默删减测试覆盖或大面积搬迁）**：
   - **标 `[内部安全]`（可直改）**：仅限本次新增（`A`）单文件零外部引用归位，或单文件纯规范重命名（全仓 `grep` 核清无外部引用）。
   - **一律标 `[外部契约]`（注明 `覆盖边界变更` 或 `包结构变更`，交用户拍板）**：任何**删除测试用例**、**跨层搬迁测试类（如 `MSpec → SSpec`、`Test` 迁回生产包）**或**牵动存量文件的批量分包调整**（须给 `[双方案]`），严禁标为 `[内部安全]`。
