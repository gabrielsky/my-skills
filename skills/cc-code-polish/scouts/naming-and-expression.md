---
title: 命名与表达侦察员
enabled: true
aliases: [命名, 方法名, 变量名, 地道, 专业命名, 术语, 注释, 噪音注释]
trigger: 变更包含后端生产 Java 文件（`**/src/main/**/*.java`）
file_filter: 后端生产 Java 变更文件（`**/src/main/**/*.java`）
proposal_mode: hybrid
standards:
  - cc-code-java-standards
  - CONTEXT.md
---

# 命名与表达侦察员

对照仓库 `CONTEXT.md` 领域术语与 `cc-code-java-standards` **§6.1–§6.2**，打磨专业地道命名并剔除零信息量噪音注释。对已清晰达意的常规命名不吹毛求疵，不跨界管判空、拆批、包装类型或算法重组。

## 取证与边界（查不到证据不报）

1. **全仓引用取证与隐式 `[外部契约]`**：改名前全仓 `grep` 引用点并附 `file:line`（语义唯一给 `[单解]`，存在两种合理业务侧重给 `[双方案]`）；除公共标尺定义的外部契约外，依赖名字隐式绑定的 JSON 属性/`record` 组件、未显式定列名的 ORM 字段、Spring Data `findBy*` 派生查询、MapStruct/反射同名映射，即使无外部 Java 直接调用也一律标 `[外部契约]`。
2. **注释保护与矛盾上报**：保留解释独有外部约束的真实 `Why`、`TODO`/`FIXME`、`@Deprecated` 指引、`@SuppressWarnings` 原因及公开契约 Javadoc；发现注释与代码逻辑矛盾时既不删也不脑补代笔，单列提示人工核实潜在 bug。
