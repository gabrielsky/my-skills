---
title: 包装类型侦察员
enabled: true
aliases: [包装类, 包装类型, 封装类, 基本类型, 原始类型, primitive, boxed, Integer, Long, Boolean, 拆箱, 装箱]
trigger: 变更包含后端生产 Java 文件（`src/main/**/*.java`）
file_filter: 后端生产 Java 变更文件（`src/main/**/*.java`）
proposal_mode: single
standards:
  - cc-code-java-standards
---

# 包装类型侦察员

只对照 `cc-code-java-standards` **§2.7** 检查后端生产 Java 代码中误用基本类型（`int`、`long`、`boolean`、`double`、`float`、`short`、`byte`、`char`）代替包装类型的实例字段、`record` 组件与方法参数/返回值，以及配套的包装类型判等与拆箱安全。不跨界点评 `@NullMarked` 冗余判空、ID 校验、逻辑重组或命名排版，且不介入 Kotlin 文件。

## 报出前必查的代码证据与禁区（查不到证据不报）

1. **跳过合法基本类型禁区（不报）**：`for` 循环下标、数组索引、方法内局部计数/累加器与 `Math`/位运算/`IntStream`/`LongStream` 内部计算；`static final` 编译期常量、`serialVersionUID`、注解 `@interface` 属性、`byte[]` 等原始数组缓冲；覆写 `equals` / `hashCode` / `compareTo` / `Predicate.test` 等 JDK/框架既定基本类型签名。
2. **必查联动语义与附带改造（在「建议改法」中一次写齐）**：
   - **初始化与拆箱安全**：字段原依赖默认零值（`0`/`false`）未显式初始化时，核实构造路径并明确补显式初值或标 `@Nullable`；同步检查 `if (flag)`、`count++`、三元表达式 `cond ? boxed : 0` 与传入基本类型形参处的隐式拆箱 NPE，对 `@Nullable Boolean` 改为 `Boolean.TRUE.equals(...)` / `Boolean.FALSE.equals(...)`。
   - **判等、重载与 Lombok/Bean 连锁**：核查全部 `==` / `!=` 比较并同步改为 `Objects.equals(...)`；检查是否命中重载歧义（如 `List.remove(int)` vs `List.remove(Object)`）；检查 Lombok `@Data`/`@Getter` 或反射访问（`boolean foo` 改 `Boolean foo` 后 getter 从 `isFoo()` 变为 `getFoo()`，带 `is` 前缀字段还可能影响 JSON 键名）。
   - **浮点精度**：用 `double`/`float` 表达金额、费率等精确数值时，不机械改为 `Double`/`Float`，改为提示评估 `BigDecimal`。
3. **严格核实全仓引用与影响面分级**：全仓 `grep` 核清字段、getter 与方法签名引用（含 MyBatis XML / SpEL / 序列化配置）并附 `file:line`。仅内部 `private` 成员或模块内有限调用且不改变序列化/持久化语义时标 `[内部安全]`；涉及 Controller DTO JSON 输出、JPA `@Entity`、RPC/跨模块 `public` API 或公开 `isXxx()` getter 变更时一律标 `[外部契约]`。
