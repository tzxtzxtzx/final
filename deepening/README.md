# 代码改动、编辑过程与候选选择

[研究报告](report.md) · [过程研究](trajectory.md) · [候选选择](selection.md) · [离线逐题查看](view.html) · [最初探索方案](design.md)

## 从头复算

从仓库根目录使用项目的 Python 3.11 环境，保留断言。先完成[跨提交验证](../validation/README.md)、[扩展组采集](../explore/README.md)和[逐题核查](../boundaries/README.md)。本轮读取原来的 raw、oracle、extension、validation 缓存以及仓库内的已有分析表。运行命令如下。

~~~powershell
.\.venv-local\Scripts\python.exe deepening/resume.py
.\.venv-local\Scripts\python.exe deepening/corpus.py
.\.venv-local\Scripts\python.exe deepening/build.py
~~~

前两步需要网络和 curl。第一步利用项目已有分段脚本续传约 402 MB 的 31 份 SWE-agent 公开轨迹。第二步只下载缺失的内容，补齐 31 份 OpenHands 记录和按固定提交标识定位的 Python 源文件。传输中断时可重复运行。原始文本保存在 Git 忽略的 data 目录内。SHA-256 校验失败时先确认上游是否改变，不要覆盖清单。最后一步离线运行，会重新生成表格和整合进 view.html 的数据，请保留该文件作为界面模板。

[输入清单](inputs.csv)列出 62 份附加轨迹和 962 份基准源码，部分源码与上轮相同。上一轮的批量预测及参考记录由 [validation/inputs.csv](../validation/inputs.csv) 校验。原始 120 条轨迹和 182 份历史补丁通过 [原清单](../results/paired_60/inputs.csv)与[扩展清单](../explore/manifest.csv)核对。工具仅解析文本，不导入评测仓库，不运行历史命令，不向源码目录应用补丁。结构特征中间文件位于 data/validation/deep/features.jsonl，包含哈希化的集合与多重集合，不提交原文。

## 单独给补丁打分

在项目根目录运行下列命令，把参数替换为同一个任务的基准代码目录和至少三份独立 Git diff。此命令无需研究用原始数据与结果标签。

~~~powershell
.\.venv-local\Scripts\python.exe deepening/rank.py BASE_DIR A.diff B.diff C.diff
~~~

要求基准目录为修复前版本。工具只读目录内所需的既有 Python 文件，要求普通未加引号的 Git 路径，拒绝目录越界。它不检查候选是否确实来自同一道题。返回按位置与结构等权打分的顺序和所有并列第一名编号，编号从 1 开始。ast_status 为语法树提取状态，ast_available 要求存在非空结构变化，blank_tail 记录补丁末尾省略空白上下文的文件数。缺失结构的一对候选退回位置 Jaccard。该工具只适合离线比较，无法判定补丁是否可用。

## 结果表索引

| 环节 | 主要文件 | 用途 |
|---|---|---|
| 坐标核对 | [offsets](offsets.csv)、[逐题](offset_tasks.csv)、[汇总](offset_summary.csv) | 旧坐标与唯一上下文重定位的差异 |
| 结构提取 | [coverage](coverage.csv)、[identical](identical.csv) | 各文件集合的可用性和参考 AST 完全一致情况 |
| 事后比较 | [reference](reference.csv)、[逐题](within_task.csv)、[同坐标](same_sites.csv)、[汇总](comparison.csv) | 各候选与参考值的相似度、胜负及平局 |
| 条件对照 | [adjusted_tasks](adjusted_tasks.csv)、[汇总](adjusted.csv) | 重定位后限定文件、提交、仓库及补丁完整性 |
| 候选选择 | [votes](votes.csv)、[逐题选择](choices.csv)、[期望通过率](selection.csv)、[置换](placebo.csv) | 按候选互相打分，排除自身 |
| 组合学习 | [逐题](model_tasks.csv)、[汇总](models.csv)、[历史迁移](transfer.csv) | 留一仓库训练与旧系统对照 |
| 第二份补丁 | [固定惩罚](diversity.csv)、[折外逐题](held_diversity.csv)、[折外汇总](held_results.csv) | 比较共识排序与鼓励第二份不同的规则 |
| 轨迹 | [runs](runs.csv)、[四分段](quarters.csv)、[阶段汇总](quarters_groups.csv)、[成败对照](process_pairs.csv) | 按原样本和扩展样本分开 |
| 顺序与反馈 | [order](order.csv)、[反馈](feedback.csv)、[五步响应](responses.csv)、[窗口对照](sequence_tests.csv) | 轨迹内顺序置换及失败后重新编辑 |
| 编辑回放 | [文件](replay_files.csv)、[每步](replay_steps.csv)、[每条](replay_runs.csv)、[分组](replay_groups.csv)、[同题](replay_pairs.csv) | 重建、快照核对与终点变化 |
| 进展曲线 | [十分段](progress.csv)、[分组](progress_groups.csv) | 以每条轨迹自己的最终提交为终点 |

口径以研究报告为准。候选分析沿用种子 20261227，过程分析的顺序置换和任务聚类重抽使用 20261228。原组与扩展组的比较都以任务为单位。表中比例以 0 至 1 保存，区间列 lo、hi 对应差值或所标明的统计量。研究用实验与正式论文的复现流程各自独立。
