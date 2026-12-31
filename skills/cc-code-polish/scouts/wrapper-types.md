---
title: 包装类型侦察员
enabled: true
aliases: [包装类, 包装类型, 封装类, 基本类型, 原始类型, primitive, boxed, Integer, Long, Boolean, 拆箱, 装箱]
trigger: 变更包含后端生产 Java 文件（`**/src/main/**/*.java`）
file_filter: 后端生产 Java 变更文件（`**/src/main/**/*.java`）
proposal_mode: single
standards:
  - cc-code-java-standards
---

# 包装类型侦察员

只对照 `cc-code-java-standards` **§2.7** 检查后端生产 Java 代码中误用基本类型代替包装类型的实例字段、`record` 组件与方法参数/返回值。不跨界管冗余判空清理、ID 范围校验、逻辑重组或命名排版。

## 取证与边界（查不到证据不报）

1. **查清签名约束与全仓引用**：排查方法是否受父类或接口的基本类型签名锁死（含漏标 `@Override` 处）；全仓检索字段、访问器（留意 Lombok `boolean` 的 `isXxx`）与方法签名引用并附 `file:line`，结合引用处上下文一并给出联动改法。
2. **识别隐式 `[外部契约]`**：除公共标尺定义的外部契约外，未配 `@JsonValidateNonNullFields` 等非空校验的反序列化入参 DTO（漏传字段会由默认 `0`/`false` 变为 `null`），以及 Lombok `boolean` 转 `Boolean` 引发的公开 `isXxx()` / JSON 键名变化，一律标 `[外部契约]`。
