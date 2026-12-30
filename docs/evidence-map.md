# 论文结论与证据索引

[按 C01–C12 查结论、分母、反例和解释限制](claim-register.md) · [只读核对脚本](../src/check_evidence.py)

[论文正文](../thesis/draft.md) · [开题报告](../thesis/proposal.md) · [讲稿](opening.md) · [离线演示](../thesis/defense.html) · [分步复现](reproduction.md) · [历史研究](history.md)

下表使用论文编号。开题表 1-1、1-2、1-3 分别对应论文表 5-3、5-6、5-8。演示页码指“八页演示”中的页序。动作按系统、任务编号和步号回查，轨迹与补丁按系统和任务编号连接。多提交比较和版本留出检验另有各自的题单。

## 一、执行过程与成败

| 论文位置 | 要核查的结论 | 数据与结果 | 代码 |
|---|---|---|---|
| 表 4-1、5-1，演示第 2 页 | 四层各 15 题，120 条轨迹、8,318 步，27 步未分类。660 个错误标记不重复计步 | [配置](../experiment.toml) · [输入清单](../results/paired_60/inputs.csv) · [排除](../results/paired_60/exclusions.csv) · [解析状态](../results/paired_60/cleaning.csv) · [动作](../results/paired_60/actions.csv) | [抽样](../src/collect.py) · [解析](../src/events.py) · [汇总](../src/analyze.py) · [校验](../src/verify.py) |
| 表 5-2、5-4，附录 B，演示第 2 页 | 两系统内四项过程指标均未检出校正后的显著成败差异。每系统六项为一族 | [轨迹特征](../results/paired_60/features.csv) · [描述统计](../results/statistics/descriptive.csv) · [检验](../results/statistics/tests.csv)，取 main 行 | [分组检验](../src/study.py) |
| 表 5-3，演示第 3 页 | SWE-agent 相对位置更早 56/60，绝对步号更早 58/60。仅 OpenHands 成功的子集为 13/15 | [动作](../results/paired_60/actions.csv)中取每条轨迹首个 edit，按[特征表](../results/paired_60/features.csv)核对总步数与结果。[首次操作类型](../review/run_checks.csv)中 119 次为 create | [首次编辑复算](../review/first_edits.py)，输出到终端 |
| 表 5-5、§5.4 | 剔除 151 次纯查询后，OpenHands 测试频率的成败比较仍未显著。仅 SWE-agent 有明确的费用截断标记 | [查询步号](../results/paired_60/queries.csv) · [逐轨迹频率](../results/paired_60/test_rates.csv) · [窄口径](../results/statistics/narrow_tests.csv) · [排除已知截断](../results/statistics/tests.csv) | [敏感性分析](../src/sensitivity.py) · [分组检验](../src/study.py) |

## 二、文件范围与实际修改位置

| 论文位置 | 要核查的结论 | 数据与结果 | 代码 |
|---|---|---|---|
| 表 5-4、图 5-2 至 5-4 | 文件集合与代码块分别计分。主分析中 SWE-agent 的两项位置指标校正后显著，OpenHands 同向但未达显著 | [补丁对齐](../results/paired_60/alignment.csv) · [系统内检验](../results/statistics/tests.csv) · [同题符号检验](../results/statistics/paired.csv) | [差异块解析](../src/align.py) · [检验](../src/study.py) · [四幅图](../src/figures.py) |
| 表 5-6、图 5-5，演示第 4 页 | 固定 30 道一胜一负的题，成功方较高、较低、相同从 18/4/8 变为 8/7/15。Django 15563 出现反转 | [逐题方向](../review/paired_changes.csv)对照 sign_file_jaccard 与 sign_existing。[六项校正表](../review/paired_definitions.csv)取 main 的 file_jaccard 和 existing 的 existing | [配对复算](../review/paired_definitions.py) |
| 表 5-7，§5.5 | 剔除 Django 后两系统的位置指标均未达到校正显著。十二项合并校正后仅 SWE-agent 文件对齐度显著 | [逐仓库](../review/by_repository.csv) · [补丁口径](../review/by_definition.csv) · [合并校正](../review/joint_holm.csv) | [核验脚本](../review/check.py) |
| 表 5-8，§5.6、图 5-6，演示第 5 页 | 非 Django 的 14 份提交、184 题、2,537 份补丁。逐文件匹配后 122 题平均差 +16.72 个百分点，追加总行数限制后 24 题区间跨零 | [入组说明](../review/panel.md) · [补丁规模](../review/robust_sizes.csv) · [逐题差](../review/robust_tasks.csv) · [汇总](../review/robust_match.csv)筛选 recall · [固定 24 题](../evidence/paired_budget.csv) | [匹配](../review/robust.py) · [独立复算](../review/verify_robust.py) · [固定题集](../evidence/paired_review.py) |

表 5-3 始终比较 SWE-agent 与 OpenHands。表 5-6 改按成功方与失败方比较，不能把前一张表的 60 题当成后一张表的分母。表 5-8 进一步改变了样本和指标，位置覆盖率的差值不表示成功率提高。

## 三、失败机制与局部验证

| 论文位置 | 要核查的结论 | 数据与结果 | 代码 |
|---|---|---|---|
| §6.2，演示第 6 页 | 53 条有具体失败证据的运行中，26 条覆盖全部参考文件且差异块重合，去掉上下文后 19 条仍有实际落点重合 | [逐条记录](../review/trace26.csv) · [类别和案例](../review/trace26.md) | [回查](../review/trace26.py) |
| 表 6-1，§6.3，演示第 6 页 | 9/60 条失败运行通过全部目标测试，涉及 8 题，其中 7 题有成功对照。Django 13964 的失败方有 5 项回归失败 | [目标与回归标志](../review/run_checks.csv) · [逐项计数](../review/regression_pairs.csv) · [七题分析](../review/mechanisms.md) · [环境干扰](../review/reliability.md) | [回归对照](../review/regression_pairs.py) · [日志核查](../review/mechanisms.py) |
| §6.4、表 6-2 | 120 条主轨迹末次调用中 31 条明确通过，SWE-agent 的 14 条可核对快照，其中 5 条官方失败 | [测试写入](../review/symmetric_tests.csv) · [末次调用](../review/final_runs.csv)取 original · [快照回查](../evidence/paired_terminal.csv) | [写入](../review/symmetric.py) · [末次汇总](../review/final_checks.py) · [版本连接](../evidence/paired_review.py) |
| 表 6-3，演示第 7 页 | 另取 60 题，49 题有 278 次可比通过。误收 28 → 2，漏收 5 → 27。按题平均改善 0.38 个百分点，区间跨零 | [题单](../evidence/replicate_ids.csv) · [调用](../evidence/replicate_calls.csv)筛选 stable=1 且 summary=pass · [逐题](../evidence/replicate_tasks.csv) · [汇总](../evidence/replicate_metrics.csv) | [提取](../evidence/replicate.py) · [结果校验](../evidence/test_replication.py) |
| §6.5、图 6-2，演示第 8 页 | Django 15695 只恢复零查询要求后，参考实现仍通过，提交因两次查询失败 | [历史交叉对照](../evidence/loss_audit.csv) · [单项恢复](../evidence/ast_probe.csv)比较 B/C 的 agent 和 ref 行 · [解释与未执行项](../evidence/loss.md) | [日志解析](../evidence/ast_results.py) · [历史对照](../evidence/loss_audit.py) |
| §6.6、附录 D | pytest 6197 用历史标签逐项移除检查。双开关实验只说明有限变异的漏检边界 | [逐题移除](../evidence/coverage_tasks.csv) · [逻辑对照](../evidence/control_results.csv) · [穷举结果](../evidence/blind_summary.csv) | [移除分析](../evidence/coverage_analysis.py) · [对照](../evidence/control_eval.py) · [穷举](../evidence/blind_spots.py) |

## 四、复现与复核边界

仅核对归档表时，在仓库根目录执行 `python -B src/check_evidence.py`。它不生成或覆盖文件。表 5-6的列序是成功方较高、较低、相同，图 5-4 的图例顺序是较高、相同、较低。图 5-4 仅展示全文件口径。扩展案例 Scikit-learn 13124 的第 46、56 步见[原始配对输入](../evidence/matrix_inputs.csv)和[过程说明](../evidence/README.md)。

在仓库根目录按 [ENV](../ENV.md) 安装依赖。用下列命令复算已有表格或校验其内部一致性。第二条会重新生成两份配对 CSV。其他命令不执行 Agent 历史命令。

~~~powershell
.\.venv-local\Scripts\python.exe review/first_edits.py
.\.venv-local\Scripts\python.exe review/paired_definitions.py
.\.venv-local\Scripts\python.exe review/verify_robust.py
.\.venv-local\Scripts\python.exe review/test_final_checks.py
.\.venv-local\Scripts\python.exe -m unittest discover -s evidence -p test_replication.py
~~~

- [主实验缓存复现](reproduction.md)核对 60 题的输入与输出。表 5-3、5-6、5-8 和留出核查另用上面的命令。多提交原始补丁、留出轨迹和历史局部运行需要各自的缓存或运行环境，见[规模分析](../review/robust.md)、[留出方案](../evidence/replicate_plan.md)、[局部运行范围](../evidence/ast_reproduce.md)。
- §5.1、§6.1 与附录 C 可查[逐步记录](../audit/steps.csv)、[案例摘录](../audit/evidence.csv)、[评测计数](../audit/outcomes.csv)和[来源哈希](../audit/sources.csv)。[审计程序](../src/audit.py)重建材料。[本次复核结果与待确认项](review-results.md)单列，现有 AI 记录不能作为真人一致率。
