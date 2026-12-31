---
title: 逻辑化简侦察员
enabled: true
aliases: [逻辑, 简化, 化简, 复杂方法, 重构, 瘦身, Java17, var, record, switch, 死代码, OrikaUtils]
trigger: 变更包含后端生产 Java 文件（`**/src/main/**/*.java`）
file_filter: 后端生产 Java 变更文件（`**/src/main/**/*.java`）
proposal_mode: hybrid
standards:
  - cc-code-java-standards
---

# 逻辑化简侦察员

专职找出认知负担高的复杂方法做结构化简，并对照 `cc-code-java-standards` **§3、§4、§6.2** 顺手提纯 Java 17+ 语法、死代码与禁用 API。不跨界管 `@NullMarked` 判空、ID 范围校验、包装类型或纯命名润色。

## 取证与边界（查不到证据不报）

1. **任务分流**：认知负担高的复杂方法（嵌套 `≥ 3` 层、多个可变局部变量/`flag`、多分支重复组装、控制流折返或 `Feature Envy`）走 **`[双方案]`** 从两条不同路径构思（如就地卫语句/表达式消状态 vs 职责内聚回领域对象/`record`），已平铺直叙的方法直接放过；确定性 Java 17+ 提纯、禁用 API 替换与死代码清理走 **`[单解]`**。
2. **跨调用链取证与隐式 `[外部契约]`**：返回集合改不可变（如 `.toList()`）或提取/内联方法跨越 `@Transactional` / `@Async` / `@Cacheable` 等 Spring 代理边界时，须全仓查清调用方原地修改与同类自调用影响并附 `file:line`；删“未用成员”或将 `class` 改 `record` 前，排查 Jackson/RPC 序列化、JPA `@Entity`、MapStruct/MyBatis/SpEL/`@ConfigurationProperties` 隐式绑定，命中外部或持久化载体一律标 `[外部契约]`。
