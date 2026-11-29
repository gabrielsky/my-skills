---
name: cc-fast-finish
description: 手动收尾当前 worktree：临时提交改动、cherry-pick -n 到主干目录，并弹窗确认是否清理本 worktree。
disable-model-invocation: true
---

# 快速收尾

将当前 worktree 的改动快速提取到主干目录的暂存区，不自动提交、不跑测试、不执行 `git push`。

## 1. worktree 临时提交

- 确认当前处于非主仓库的 worktree，且没有进行中的 merge / rebase / cherry-pick 冲突；否则停止。
- 有未提交改动时，执行 `git add -A && git commit -m "temp"`；工作区已干净则跳过提交。
- 记录当前 `HEAD` SHA，并找出主仓库（`git worktree list` 首项）路径及其当前分支，计算提交区间 `<merge-base>..<HEAD>`；区间为空则停止。

## 2. 主干目录 `cherry-pick -n`

- 确认主仓库工作区干净；若有未提交改动则停止，避免与本次改动混杂。
- 在主仓库目录执行 `git cherry-pick -n <merge-base>..<HEAD>`（单提交等价于 `git cherry-pick -n <HEAD>`），将改动落入主仓库暂存区而不产生提交。
- 发生冲突时保留现场并报告冲突文件，停止后续步骤。

## 3. 弹窗确认清理本 worktree

- 仅在第 2 步无冲突完成后，使用提问弹窗询问用户是否清理当前 worktree。
- 用户确认清理：优先使用宿主提供的 worktree 清理工具，否则在目录外执行 `git worktree remove <当前 worktree 绝对路径>`（禁用 `--force` / `rm -rf`）；保留本地任务分支，防止主仓库工作区误清后丢失改动。
- 用户选择保留或清理失败时，如实汇报保留路径。

## 报告

简洁汇报：主仓库目录与当前分支、提取的提交 SHA 与变更文件概况、worktree 清理结果。
