---
name: cc-report-team
description: 按指定时间范围统计 proj/jx/aikf 与 repos/jx/aikf 全员进展，输出「全量按人透视 + 精简三组工作量倒序」两段式团队简报。仅手动触发。
disable-model-invocation: true
---

# 团队双周 / 周期进展报告（cc-report-team）

基于 GitLab（`git.darcytech.com`）的 `proj/jx/aikf` Issue 标签变更事件（`resource_label_events`）、GraphQL 父子任务层级以及 `repos/jx/aikf` 全组仓库 Commit 与 MR 规模，生成可直接用于团队盘点与汇报的两段式 Markdown 报告。

## 执行步骤

### 1. 确定时间范围

- 若用户已给出明确日期（如 `2026-12-07 ~ 2026-12-20`）或相对表达（`本周`、`上周`、`近两周`、`近14天`、`本月`），结合当前本地日期换算为闭区间 `START` 与 `END`（`YYYY-MM-DD`，含首尾当天，东八区）。
  - 「上周」指上周一至上周日；「近两周」默认指前两周周一至上周日（若在周一运行，即最近两个完整自然周）。
- 若用户未提供时间范围，简短询问并给出三个快捷选项（`最近两个完整自然周` / `上周一至周日` / `本周一至今`），确认后再采集。

### 2. 运行采集脚本

执行本 Skill 目录下的采集脚本，将完整结果写入临时 JSON 文件后再读取：

```bash
python3 /Users/zhangjianfeng/.ai-tools-hub/repos/custom/skills/cc-report-team/scripts/collect.py \
  --start YYYY-MM-DD \
  --end YYYY-MM-DD \
  --out /tmp/cc-report-team-data.json
```

默认范围：`--host git.darcytech.com`、`--issue-project proj/jx/aikf`、`--code-group repos/jx/aikf`、`--docs-repos aikf-product-docs`、`--exclude-owners 俞琳颖,龚理`。若用户当次明确指定了不同项目、仓库组或排除人员，通过对应参数覆盖。

检查脚本输出的 `status` 与 `warnings`：若存在局部接口失败或告警，在报告开头如实声明缺失项，并基于可用事实继续生成。

### 3. 核验分类与边界标记

读取 `/tmp/cc-report-team-data.json`，按以下三类定义与边界核对数据：

- **已发布**：当前标签含 `status:已发布`，且 `status:已发布` 的 `add` 事件落在 `[START, END]` 内。
- **已完成**：`status:开发完成` 或 `status:待测试` 的 `add` 事件落在 `[START, END]` 内，且当前处于非已发布状态。
  - 若某条存在 `reverted_warning`（曾标 `开发完成` 后回退为 `开发中`），在说明中如实标注回退时间与子任务状态。
  - 脚本已自动剔除随父单发布的子任务（见 `part1.completed_excluded_released_with_parent`），同时保留父单发布后才独立完成或父单仍在进行中的子任务（见 `part1.completed_standalone_tasks`）。
- **进行中 / 开发中**：区间内有非 Merge Commit（含 `committed_date` 或 `authored_date` 落入区间）引用该 Issue，且不在「已发布」与「已完成」中。
  - 区分代码仓提交（`part1.in_progress_code`）与仅产品文档仓提交（`part1.in_progress_docs`）。
  - 若存在 `post_range_done_events`（区间次日或之后才打标 `待测试`/`开发完成`）或 `authored_only_in_range`（区间内编写、区间后合并 rebase），在说明中注明。
  - 核查 `part1.excluded_noise`（区间前已发布的历史单、疑似提交号误拼的老单），确保未被误归入进行中。
- **归属人补全**：未填 GitLab Assignee 的项脚本已按「父单指派人 → 代码提交作者 → 创建人」补齐，并通过 `dev_labels` 补齐协作者（如 `章建峰 / 程小益`）；在第一段对非 `assignee` 来源注明口径。

### 4. 分两段输出报告

直接在对话中输出完整的两段式 Markdown 报告（用户未要求落盘时不写入项目目录）。

#### 第一段：全量透视（按负责人视图）

面向研发内部核对与全貌盘点，保留全部类别与边界注记：

```markdown
# 团队进展全量透视（YYYY-MM-DD ~ YYYY-MM-DD）

> 口径：`proj/jx/aikf`（Issue）+ `repos/jx/aikf` 全组活跃仓库（Commit），以主 Issue 为主视图；未填指派人按提交/创建人归属。

### 总览（按主 Issue 统计）

| 负责人 | 已发布（主 Issue） | 已完成（主 Issue） | 进行中（代码仓） | 进行中（仅文档仓） | 备注（独立已完成子任务） |
| :--- | :---: | :---: | :---: | :---: | :--- |

## 一、已发布 Issue（N 个主 Issue，含独立打标子任务共 M 条）
### <负责人>（K）
- [#IID](url) `类型` 标题（打标：`MM-DD HH:MM`）

## 二、已完成 Issue（N 个主 Issue + K 个独立已完成子任务）
### 2.1 主 Issue（按负责人分组）
- [#IID](url) `类型` 标题（`标签@MM-DD HH:MM`，当前：`状态`；若有子任务/回退说明一并注明）
### 2.2 独立已完成的子任务（按负责人分组）
> 补充口径：列出 `completed_excluded_released_with_parent`（随父单发布的子任务，不重复计入已完成）。

## 三、进行中 Issue
### 3.1 代码仓有提交的研发 Issue（按负责人分组）
> 附注：`in_progress_children_under_cat12`（父单已在已发布/已完成中的子任务）。
### 3.2 仅产品文档仓（`aikf-product-docs`）有提交的需求 / 规划 Issue（按负责人分组）

## 四、已核实排除的噪音 / 历史项说明
- 逐条列出 `excluded_noise`（如区间前已发布单、误拼编号老单）。
```

#### 第二段：精简汇报版（三组 · 按工作量倒序）

面向对外/团队同步，紧接第一段后以分隔线 `---` 隔开输出，直接使用 `part2`（已自动排除 Bugfix、排除 `俞琳颖`/`龚理` 及仅产品文档规划单与 QA 提测汇总单、归并 `Part of #NNNN` Story 与父子任务，并按工作量 `SP` → 子任务数 → MR/改动规模倒序排列）：

```markdown
---

# 精简汇报版（YYYY-MM-DD ~ YYYY-MM-DD）

> 整理口径：仅分 **开发中 / 已完成 / 已发布** 三组，各组按任务工作量（`SP`、子任务数、关联 MR 与改动规模）从大到小倒序；已排除 Bugfix（列出 IID）、俞琳颖/龚理及纯文档规划单、QA 提测清单；已归并 `Part of` Story（列出归并关系）与随父单发布的子任务。

### 一、开发中（A 项）

| 排序 | Issue | 负责人 | 工作量参考 | 进展说明 |
| :---: | :--- | :--- | :--- | :--- |

### 二、已完成（B 项）

| 排序 | Issue | 负责人 | 工作量参考 | 当前状态 / 关键说明 |
| :---: | :--- | :--- | :--- | :--- |

### 三、已发布（C 项）

| 排序 | Issue | 负责人 | 工作量参考 | 发布打标时间 |
| :---: | :--- | :--- | :--- | :---: |
```

若某组无记录，写明「本区间无记录」。

## 完成标准

- 已通过 `scripts/collect.py` 采集真实数据并核对 `warnings`，每条 Issue 均带真实可点击 GitLab 链接与准确打标时间。
- 两段报告结构完整、数字自洽：第一段总览表各列合计与正文逐项数量完全一致；第二段三张表仅含非 Bugfix、非排除人员的研发项且严格按工作量倒序，排除项与归并项在口径说明中透明列出。
- 全文纯事实导向，只陈述采集到的客观状态与时间节点。
