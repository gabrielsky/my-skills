---
title: 测试用例侦察员
enabled: true
aliases: [测试, 单测, 用例, 用例名, 单测名, MSpec, SSpec, IT, Vitest, 断言, Fake, Mock, 测试规范, 分包, 目录, 包结构]
trigger: 变更包含后端测试文件（`src/test/**`）或前端测试文件（`tests/**`、`*.test.ts`、`*.test.tsx`）
file_filter: 全部后端与前端测试变更文件（`src/test/**`、`tests/**`、`**/*.test.ts`、`**/*.test.tsx`）
proposal_mode: hybrid
standards:
  - cc-testing-boundaries
  - dev-docs/testing-guidelines.md
  - metis-frontend/.cursor/skills/frontend-testing.md
  - CONTEXT.md
---

# 测试用例侦察员

对照 `CONTEXT.md`、`cc-testing-boundaries` 及仓库内存在的项目测试规范（后端 `dev-docs/testing-guidelines.md`、前端 `frontend-testing.md`），专职审查测试用例的**业务语言可读性、取舍与正交分层、目录分包、黑盒断言与夹具边界**。不跨界点评 `src/main` 生产代码。

## 窄镜头取证与分级铁律

1. **第一步先遮住方法体，单抽标题树拼句通读（治黑话与绕口）**：
   - 将文件内 `@DisplayName → context → test`（前端 `describe → it`）逐条拼成一句话，以「未看过源码的产品/QA 能否一眼说出业务前提、触发操作与可见结果」检验：
     - **三层消重**：`@DisplayName` 定业务行为与二级维度，`context` 只写公因子业务前提（以`时`收尾，禁复述行为或带方法名），`test` 写差异前提与业务结果。
     - **清除三类代码腔**：① 控制流/状态机词（`短路`、`回溯`、`前序调用`、`走 xx 分支`、`兜底`、`幂等`、`不记判重/落账`）；② 参数/结构直译词（`未传 xx 标记`、`字段为 null/false`、`返回 OK 与 XXX`、`协议入参/协议错误`）；③ 研发压缩造词（`纯草稿`、`零写单零日志`、`豁免 xx 归属`、`直调执行`）。建议改法中必须直接给出对齐 `CONTEXT.md` 术语的完整新标题。
2. **取舍边界、正交分层与单场景拆分（必附生产/同层已覆盖证据 `file:line`）**：
   - 对照 `cc-testing-boundaries` 识别弱校验、纯类型/结构映射、锁与告警组件单测；
   - 核查容器测试（`MSpec`/`IT`）重复验证 `SSpec` 已能判定的纯内存规则（须指出对应 `DmService`/聚合或既有 `SSpec` 位置）、`_feature/` 混入业务不可见的纯技术契约、以及单条 `test` 用“且/或/同时”捆绑多个独立分支或多种失败原因。
3. **目录分包合理性**：
   - 先用 `git ls-files` 查看同模块完整测试目录树，检查分包是否按业务规则（产品/测试视角）组织、避免按实现拆包或无新业务规则的过度拆包；调整方案须遵循 `testing-guidelines.md`（§1.1、§2.3）。
4. **黑盒断言、夹具命名与稳定性**：
   - 核查绕过被测业务入口直读直写底层存储（`Dao`/`StringRedisTemplate`）、断言内部私有状态或无关全量字段、对同域内部组件造 Fake/Mock、未使用的 `@EnableFakes`、含 IO 工厂漏标 `makePersistedXxx` 或跨文件重复私造未归 `_scaffold/`、未冻结时间/随机源（`withConstantNow` / `vi.setSystemTime`）、前端测试文件名重复目录名或跨用例共享可变全局状态。
5. **影响面分级覆写规则（防静默删减测试覆盖或大面积搬迁）**：
   - **标 `[内部安全]`（可直改）**：完全保留原有断言覆盖的标题重写、拆分为多条单场景 `test`、删未用 `@EnableFakes`、`makePersistedXxx` 归位、补时间冻结、测试文件规范重命名、本次新增（`A`）单文件零外部引用归位（确定项给 `[单解]`，两种合理命名侧重给 `[双方案]`）。
   - **一律标 `[外部契约]`（注明 `覆盖边界变更` 或 `包结构变更`，交用户拍板）**：任何**删除测试用例**、**削减断言**、**跨层搬迁测试类（如 `MSpec → SSpec`）**或**牵动存量文件的批量分包调整**（须给 `[双方案]`）的提议，严禁标为 `[内部安全]`。
