---
name: cc-epics-tec-spec
description: 已拆分为 cc-story-grill → cc-story-design → cc-story-impl 三段独立 Story 研发流水线（本技能为过渡路由提示）。
disable-model-invocation: true
---

# cc-epics-tec-spec（已升级拆分）

原 8 步一体化长流程已按真实人机异步断点与「1 Task = 1 窄 MR」原则，拆分为 **3 个独立高内聚的 Story 技能**（保留全部三关门控与复杂度账单资产，同时避免长上下文腐化与巨型集成分支）：

| 阶段 | 技能 | 适用起点 | 核心产出 |
|---|---|---|---|
| **1. 需求体检与拆分** | **`/cc-story-grill`** | 产品交付的 Story `spec.md`（或 Story Issue） | 产品价值拆分判断 + 双向 Grill（查缺口 + 砍伪概念） → 修订 `spec.md` / Issue 澄清评论 / PM 清单 |
| **2. 技术方案与拆 Task** | **`/cc-story-design`** | 已确认的 `spec.md`（或已有技术方案的 Story Issue） | 技术方案 Grill → 写入 Story Issue → 分级三关评审 → 拆窄 PR Task（6/8 张上限 + 100/200/400 & 500/750 行预算） |
| **3. 分档位窄 PR 实现** | **`/cc-story-impl`** | 已建好子 Task 的 Story Issue | 模式 1 逐个 / 模式 2 首批并发 / 模式 3 全并发（支持动态换挡与断点续跑），1 Task = 1 窄 MR + 构建测试与独立自审门禁 |

## 路由指引

当用户调用本技能时，**不要继续按旧版单一大集成分支流程执行**：

1. 检查用户输入当前所处阶段：
   - 刚拿到产品 `spec.md`、尚未审查需求 → 提示用户改用 **`/cc-story-grill <spec.md>`**，或询问是否直接按 `cc-story-grill` 流程执行。
   - 需求已确认、需要做技术方案或拆 Task → 提示用户改用 **`/cc-story-design <spec.md>`**，或直接读取 `../cc-story-design/SKILL.md` 执行。
   - Task 已建单、准备写代码 → 提示用户改用 **`/cc-story-impl <Story Issue>`**，或直接读取 `../cc-story-impl/SKILL.md` 执行。
2. 原参考协议已迁移并升级至 [`../cc-story-design/references/spec-review-protocol.md`](../cc-story-design/references/spec-review-protocol.md)（本目录保留旧文件仅兼容历史 T3 workflow 引用）。
