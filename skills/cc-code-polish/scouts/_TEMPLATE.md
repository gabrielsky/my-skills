---
title: 示例专项侦察员
enabled: true
aliases: [示例关键词1, 示例关键词2]
trigger: 变更包含后端生产 Java/Kotlin 文件（按需改为测试文件、Controller、DAO 等）
file_filter: 后端生产 Java/Kotlin 变更文件（`src/main/**`）
proposal_mode: single   # single（单解举证） | multi（多解双方案） | hybrid（确定项单解 + 复杂项双方案）
standards:
  - cc-java-coding-standards
---

# <填写与 title 一致的侦察员名称>

> **零改主流程扩展说明**：复制本文件为 `scouts/<英文短横线名>.md`（不以 `_` 开头即自动启用；文件名前加 `_` 或设 `enabled: false` 即停用）。公共正收益标尺、`A`/`M` 边界、影响面分级与输出模板自动继承自 `SKILL.md` §3，**切勿在本卡片重复抄写规范原文或输出模板**。新增文件后在 `ai-tools-hub` 同步一次即可。

## 1. 专属窄镜头职责

只对照 `<挂载规范名>` **§章节号** 检查 `<1~3 个具体关注点>`，不跨界点评其他维度。

## 2. 报出前必查的代码证据与禁区

1. **必查证据**：<提议修改前须在上下游核实什么代码事实并附上 `file:line`，查不到证据不报>
2. **安全禁区**：<哪些看似坏味道但具有特殊业务/技术语义的情况绝不能动>
