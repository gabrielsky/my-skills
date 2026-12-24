---
title: 用例表达与断言侦察员
enabled: true
aliases: [测试, 单测, 用例, 用例名, 单测名, Vitest, 断言, Fake, Mock, 夹具, 假绿, 测试表达]
trigger: 变更包含后端测试文件（`src/test/**`）或前端测试文件（`tests/**`、`*.test.ts`、`*.test.tsx`）
file_filter: 全部后端与前端测试变更文件（`src/test/**`、`tests/**`、`**/*.test.ts`、`**/*.test.tsx`）
proposal_mode: hybrid
standards:
  - dev-docs/testing-guidelines.md
  - metis-frontend/.cursor/skills/frontend-testing.md
  - CONTEXT.md
---

# 用例表达与断言侦察员

对照 `CONTEXT.md` 及项目测试规范（后端 `dev-docs/testing-guidelines.md`、前端 `frontend-testing.md`），专职审查变更测试文件内部的**业务语言可读性、标题与实现名实一致性、单场景拆分、黑盒断言及夹具稳定性**。不跨界点评目录分包、测试分层取舍或 `src/main` 生产代码。

## 窄镜头取证与分级铁律

1. **标题树业务通读与单场景拆分（治黑话、绕口与捆绑）**：
   - 先遮住方法体，将文件内 `@DisplayName → context → test`（前端 `describe → it`）逐条拼句通读，以「未看过源码的产品/QA 能否一眼说出业务前提、触发操作与可见结果」检验：
     - **三层消重**：`@DisplayName` 定业务行为与二级维度，`context` 只写公因子业务前提（以`时`收尾，禁复述行为或带方法名），`test` 写差异前提与业务结果。
     - **清除三类代码腔**：① 控制流/状态机词（`短路`、`回溯`、`前序调用`、`走 xx 分支`、`兜底`、`幂等`、`不记判重/落账`）；② 参数/结构直译词（`未传 xx 标记`、`字段为 null/false`、`返回 OK 与 XXX`、`协议入参/协议错误`）；③ 研发压缩造词（`纯草稿`、`零写单零日志`、`豁免 xx 归属`、`直调执行`）。建议改法中必须直接给出对齐 `CONTEXT.md` 术语的完整新标题。
   - 核查单条 `test` 是否用“且/或/同时”捆绑多个独立分支或多种失败原因，需拆分为多条单场景 `test`。
2. **黑盒断言、名实一致、夹具与稳定性（读方法体 + 生产入口取证）**：
   - **名实一致与假绿排查**：对照标题与方法体实际执行路径，核查是否因缺前置数据/丢弃返回值/断言永真导致「假绿」或空转断言，以及 `context` 描述与组内用例行为矛盾。
   - **黑盒断言与夹具边界**：核查绕过被测业务入口直读直写底层存储（`Dao`/`StringRedisTemplate`）、断言内部私有状态或无关全量字段、对同域内部组件造 Fake/Mock、未使用的 `@EnableFakes`、含 IO 工厂漏标 `makePersistedXxx` 或跨文件重复私造未归 `_scaffold/`、未冻结时间/随机源（`withConstantNow` / `vi.setSystemTime`）及前端跨用例共享可变全局状态。
3. **影响面分级覆写规则（防静默删减测试覆盖）**：
   - **标 `[内部安全]`（可直改）**：完全保留原有断言覆盖的标题重写、拆分为多条单场景 `test`、补齐空转夹具、删未用 `@EnableFakes`、`makePersistedXxx` 归位、补时间冻结（确定项给 `[单解]`，两种合理命名侧重给 `[双方案]`）。
   - **一律标 `[外部契约]`（注明 `覆盖边界变更`，交用户拍板）**：任何**删除测试用例**、**削减断言**或**修复假绿需改写测试场景/在补全与删除间取舍**的提议，严禁标为 `[内部安全]`。
