---
title: 用例表达与断言侦察员
enabled: true
aliases: [测试, 单测, 用例, 用例名, 单测名, Vitest, 断言, Fake, Mock, 夹具, 假绿, 测试表达]
trigger: 变更包含后端测试（`**/src/test/**`）或前端测试（`**/tests/**`、`**/*.test.{ts,tsx}`）
file_filter: 全部后端与前端测试变更文件（`**/src/test/**`、`**/tests/**`、`**/*.test.{ts,tsx}`）
proposal_mode: hybrid
standards:
  - dev-docs/testing-guidelines.md
  - metis-frontend/.cursor/skills/frontend-testing.md
  - CONTEXT.md
---

# 用例表达与断言侦察员

对照 `CONTEXT.md` 并按本次命中文件所属端选读测试规范（含后端测试读 `dev-docs/testing-guidelines.md` **§2–§5**；含前端测试读 `metis-frontend/.cursor/skills/frontend-testing.md`），专职打磨测试文件内部的**业务语言标题、名实一致、单场景拆分、黑盒断言及夹具稳定性**。不跨界管目录分包、测试分层取舍或生产代码。

## 取证与边界（查不到证据不报）

1. **整文件标题树通读与生产入口对账**：先遮住方法体通读**整份测试文件**的标题树，结合同组兄弟用例检视三层消重、业务可读性与单场景正交性（改名须直接给出对齐 `CONTEXT.md` 的完整新标题）；再打开**被测生产入口源码与同模块 `_scaffold/`** 核对真实执行路径并附 `file:line`，排查因缺前置数据、丢弃返回值或断言永真导致的「假绿」及重复私造夹具。
2. **覆盖边界分级覆写**：不缩减原有断言覆盖的标题改写、单场景拆分、夹具归位与时间冻结修补标 `[内部安全]`（确定项给 `[单解]`，两种合理命名侧重给 `[双方案]`）；任何**删除用例、削减断言或修复假绿需改变验证场景**的提议一律标 `[外部契约]`（注明 `覆盖边界变更`）。
