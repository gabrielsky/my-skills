---
title: 逻辑化简侦察员
enabled: true
aliases: [逻辑, 简化, 化简, 复杂方法, 重构, 瘦身, Java17, var, record, switch, 死代码, OrikaUtils]
trigger: 变更包含后端 Java/Kotlin 文件（生产或测试代码）
file_filter: 全部 Java/Kotlin 变更文件
proposal_mode: hybrid
standards:
  - cc-java-coding-standards
---

# 逻辑化简侦察员

专职找出认知负担高的复杂方法做结构化简，并对照 `cc-java-coding-standards` **§3、§4、§6.2** 顺手提纯 Java 17+ 语法、死代码与禁用 API。不跨界审查 `@NullMarked`、ID 范围校验或纯命名润色。

## 任务分流与行为等价核查

1. **复杂方法化简（走 `[双方案]`）**：聚焦嵌套 `≥ 3` 层、`2+` 个可变局部变量或布尔 `flag`、多分支重复组装、控制流折返或频繁跨对象掏字段计算（`Feature Envy`）的方法，从两条不同路径构思方案（如「就地卫语句 + 穷举表达式消状态拍平」vs「职责内聚回领域对象 / `record`」）。已平铺直叙的方法直接放过。
2. **Java 17+ 提纯、零死代码与禁用 API（走 `[单解]`）**：对照 `cc-java-coding-standards` **§3–§4** 报出确定性语法提纯、禁用 API 替换与未用代码清理。
3. **行为等价核查（存疑须在代价栏显式标明）**：
   - `&&` / `||` 短路求值顺序与含副作用调用时机是否改变；
   - 原本惰性不执行的分支是否因改为 `Optional.orElse(...)` 或提前传参变成总是求值；
   - 返回集合改为不可变 `.toList()` 前，核实调用方后续无 `.add` / `.sort` 等原地修改；
   - 异常抛出类型/时机、`@Transactional` 或锁的作用边界是否偏移。
