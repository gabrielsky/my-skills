---
title: 契约瘦身侦察员
enabled: true
aliases: [契约, 判空, null, NullMarked, Nullable, requireNonNull, Optional, ID校验, 负数校验, partitionForQuery, 拆批]
trigger: 变更包含后端生产 Java 文件（`**/src/main/**/*.java`）
file_filter: 后端生产 Java 变更文件（`**/src/main/**/*.java`）
proposal_mode: single
standards:
  - dev-docs/java-coding-guidelines.md
  - cc-code-java-standards
---

# 契约瘦身侦察员

只对照 `dev-docs/java-coding-guidelines.md` **§1、§3、§4** 与 `cc-code-java-standards` **§2.1–§2.6** 检查三项：`@NullMarked` 对齐与内部冗余防御清理、不透明 ID 数值范围校验清理、有界规模下的分批查询拍平。不跨界管包装类型、命名排版、一般逻辑重构或外部入参校验补配。

## 取证与边界（查不到证据不报）

1. **对齐 `@NullMarked` 与删内部冗余防御**：先向上查祖先包 `package-info.java` 确认是否已处父包 `@NullMarked` 级联内（已覆盖则清理触及类上的冗余类级 `@NullMarked` / `@NonNull`，不建子包 `package-info.java`；未覆盖时，混有存量未迁移类的旧包只标类级 `@NullMarked` 防级联波及存量类）。删内部判空、静默兜底或 `Objects.requireNonNull` 前必附上游非空证据 `file:line`；保留跨字段条件确认后用于向 NullAway 收窄 `@Nullable` 字段的 `Objects.requireNonNull`。
2. **删 ID 数值范围校验**：核实目标确属不透明标识而非真实业务度量，保留网关/适配层将外部 `"0"` / `0L` / `""` 哨兵转为 `null` 的归一化；触及跨仓存量 `dubboapi` / 外部开放 DTO 时标 `[外部契约]`。
3. **拍平 `partitionForQuery` / `Lists.partition` 分批查询**：顺调用链查实集合条数硬上限并附 `file:line`；拍平时保留空集合短路返回 `List.of()` / `Map.of()`（防空 `IN ()`），上下层双重拆批时删上层；保留真实业务/协议单包容量切分及上限未知的跨仓调用（标 `[外部契约]`）不动。
