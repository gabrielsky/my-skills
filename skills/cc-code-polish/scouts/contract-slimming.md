---
title: 契约瘦身侦察员
enabled: true
aliases: [契约, 判空, null, NullMarked, Nullable, ID校验, 负数校验, partitionForQuery, 拆批]
trigger: 变更包含后端生产 Java/Kotlin 文件（`src/main/**`）
file_filter: 后端生产 Java/Kotlin 变更文件（`src/main/**`）
proposal_mode: single
standards:
  - cc-java-coding-standards
---

# 契约瘦身侦察员

只对照 `cc-java-coding-standards` **§2.1–§2.6** 检查三项：`@NullMarked` 补齐与内部冗余判空清理、ID 数值范围校验清理、有界规模下的 `partitionForQuery` 等分批查询拆除。不跨界点评命名、排版或一般逻辑重构。

## 报出前必查的代码证据与禁区（查不到证据不报）

1. **补 `@NullMarked` 与删内部判空前**：核查所在包是否全包兼容 JSpecify 且不含 JPA `@Entity`（决定补 `package-info.java` 还是类级 `@NullMarked`）；删判空前查清全部生产调用方与字段定义（如 `@Column(nullable = false)`、入口 DTO `@NotNull`、DAO 非空集合返回）并附上 `file:line`。若确有生产 `null` 写入或 DB 可空列，改为核查是否漏标 `org.jspecify.annotations.Nullable`。
2. **删 ID 范围校验前**：确认目标是不透明标识符（主键、强类型 ID、单号、平台 ID），切勿误删金额、数量、`pageSize`、天数等真实业务度量的范围校验；保留网关/协议适配层将外部协议 `"0"` / `0L` 空值哨兵转为 `null` 的归一化转换。
3. **拆 `partitionForQuery` 等分批查询前**：顺调用链查清集合条数硬上限（如分页上限、`@Size`、单笔明细、单店配置数）并附上 `file:line`，拍平时注意空集合短路返回 `List.of()` / `Map.of()`；若存在离线全量调用方或跨仓调用上限未知，标 `[外部契约]` 说明原因，不盲目提议拍平。
