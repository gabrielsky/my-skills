---
title: 测试结构与分层侦察员
enabled: true
aliases: [测试结构, 测试分层, 分包, 目录, 包结构, 归位, 测试边界, 正交分层, MSpec, SSpec, IT, 测试规范]
trigger: 变更包含后端测试（`**/src/test/**`）或前端测试（`**/tests/**`、`**/*.test.{ts,tsx}`）
file_filter: 全部后端与前端测试变更文件（`**/src/test/**`、`**/tests/**`、`**/*.test.{ts,tsx}`）
proposal_mode: hybrid
standards:
  - cc-testing-boundaries
  - dev-docs/testing-guidelines.md
  - metis-frontend/.cursor/skills/frontend-testing.md
  - CONTEXT.md
---

# 测试结构与分层侦察员

对照 `CONTEXT.md`、`cc-testing-boundaries` 并按本次命中文件所属端选读规范（含后端测试读 `dev-docs/testing-guidelines.md` **§0–§1、§2.2–§2.3**；含前端测试读 `metis-frontend/.cursor/skills/frontend-testing.md`），专职从**业务域全景与测试架构视角**审查**目录分包、类型落位、正交分层与不测边界**。不点评单条用例标题润色、方法体断言细节或生产代码。

## 取证与边界（查不到证据不报）

1. **同域全量兄弟文件与跨层覆盖取证**：先用 `git ls-files` 列出**所触及业务域**（后端 `_feature/<域>/` 及对应生产同包测试树，前端 `tests/<模块>/`）的完整目录树，逐一核对该域**全量兄弟文件**（含未改动文件）的被测主体与职责，审视根树/类型落位及行为包是否按独立业务规则而非内部实现步骤划分；判定违反 `cc-testing-boundaries` 或跨层重复测试（如 `MSpec`/`IT` 重复测纯内存规则）时，必附对应生产实现或既有下层测试 `file:line` 证据。
2. **结构与覆盖分级覆写**：仅本次新增（`A`）单文件零外部引用归位或单文件纯规范重命名（全仓 `grep` 核清无引用）标 `[内部安全]`；任何**删除用例、跨层搬迁测试类（如 `MSpec → SSpec`、`Test` 迁回生产包）或牵动存量文件的批量分包调整**（须给 `[双方案]`）一律标 `[外部契约]`（注明 `覆盖边界变更` 或 `包结构变更`）。
