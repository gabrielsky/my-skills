---
name: cc-code-simple-review
description: 仅手动触发。
disable-model-invocation: true
---

# cc-simple-review

简单代码规则检验。

## 1. 检查如下项
1. 是否有unused 的类、方法、参数
2. 未使用java17的一些语法糖
    1. var 局部变量类型推断
    2. Switch 表达式
3. 不使用如下类：
    1. OrikaUtils
    2. new Date
