# 十二项研究结论与核对口径

[按论文表号查证据](evidence-map.md) · [课题要求](requirements.md) · [复现说明](reproduction.md) · [人工复核指南](human-review.md)

论文材料基线为 `f41f4bc`，整理时的仓库基线为 `7b435de`。C01–C12 随结论保留，章节移动时只改定位。下表按修订后的第五、六章编号。验证材料集中在 §6.4–6.5。[配套图表](core-figures.md)中图 1-1、3-1、3-2、4-1、5-5、5-6、6-1、6-2 已插入正文。

## 如何检查

在仓库根目录运行 `python -B src/check_evidence.py`。只需要 Python 标准库，读取已跟踪的 CSV，遇到缺表、重复键或对应关系不符即报错。脚本不读取真人导出文件，不执行历史命令，不下载数据，不重跑检验、置信区间或模型。数字变化时先查来源和筛选条件，保留旧版依据再更新检查值。

脚本核对表间关系和选定的冻结数值。原始输入真实性、动作含义、人工复核、图片排版和全部统计推断须分别核查。主实验原件按[输入哈希](../results/paired_60/inputs.csv)定位，扩展研究的缓存要求见[规模分析](../review/robust.md)、[版本留出](../evidence/replicate_plan.md)和[历史局部验证](../evidence/ast_reproduce.md)。

## 先选择分母

| 范围 | 连接键与筛选 | 单位与关系 |
|---|---|---|
| 主样本 | [抽样配置](../experiment.toml)、[排除记录](../results/paired_60/exclusions.csv)。500 个编号中 1 个无日志，499 个候选。抽中后 2 题标签冲突，整对排除并补位 | 双方成败四种组合各 15 题。60 题 × 2 套配置 = 120 条运行。每套成功、失败各 30 条，比例由抽样决定 |
| 主样本动作 | `instance_id + agent + step`。按 `source_index` 回查原文件，OpenHands 还要按工具调用 ID 配对 | 8,318 步。错误作为附加标记。一条消息可有多个调用，因此原始索引重复不一定表示重复计步 |
| 同题比较 | C04 固定 SWE-agent 对 OpenHands。C07 仅取同题双方 `resolved` 不同的运行，改按成功方对失败方 | 前者 60 题，后者 30 题且每套各胜 15 题。两种方向不能混算 |
| 复核材料 | [抽查清单](../audit/summary.csv)按 `audit_id`， [案例结果](../audit/outcomes.csv)按 `case_id`，跨表用任务和系统 | 10 条抽查共 648 步，10 组案例共 20 条。重合 5 条，共 25 条不同运行，均来自主样本。材料数与人工完成数分开 |
| 多提交位置比较 | [面板](../review/panel.md)按 `task + agent` 查补丁，按 `sample + task` 查题内差。只取非 Django | 14 份提交、184 题、2,537 份补丁。先在题内平均可比补丁对，再对任务等权。122 题和 63 题是两种匹配，联合匹配 24 题，不能用两张题单的交集代替补丁对联合筛选 |
| 版本归属 | [第二次留出题单](../evidence/replicate_ids.csv)按 `task`，调用再加 `step`。同一 SWE-agent 配置，按[方案](../evidence/replicate_plan.md)固定题序 | 60 题中 49 题有 278 次可比通过。另 11 题无可比通过，不能记零误差。20 题也参与过位置面板，留出针对版本判据。与主样本末次调用、首次留出的 212 次调用分开 |
| 局部对照 | [历史交叉表](../evidence/loss_audit.csv)按任务和测试版本对，[断言恢复表](../evidence/ast_probe.csv)按任务、版本、源码 | 21 题 23 对历史记录。15695 的 6 行是同一案例的 2 个测试版本 × 3 个源码版本 |

## RQ1–RQ2　行为如何计量

| 编号与现稿 | 数据、代码和核对办法 | 结论与限制 |
|---|---|---|
| C01 表4-1、5-1 | [清洗](../results/paired_60/cleaning.csv)与[特征](../results/paired_60/features.csv)按运行一一连接。[适配器](../src/events.py)输出后由[分析程序](../src/analyze.py)校验并连接评测标签 | 入组 120 条均可解析，动作序号连续。两题标签冲突发生在筛选阶段。过程指标不使用参考补丁、隐藏测试和官方结果 |
| C02 表5-1、§5.1 | [动作](../results/paired_60/actions.csv)按 `event` 计数，另汇总 `has_error`。[审计程序](../src/audit.py)生成抽查材料 | other 为 27/8,318（0.32%），660 个错误标记不重复计步。低未分类率只说明规则覆盖。早期 94.44% 来自 AI 辅助审阅，[本次复核](review-results.md)单独报告 |
| C03 表5-2、5-4、5-5，图5-1、5-3 | [检验表](../results/statistics/tests.csv)取 `scenario=main` 的 n_steps、first_edit、test_rate、repeat_rate。[统计代码](../src/study.py)按系统各六项 Holm 校正。[查询敏感性](../results/statistics/narrow_tests.csv)取 narrow | 8 项过程比较均未检出校正显著差异。排除 151 步纯查询后测试频率仍未显著。区间为单项区间，仍允许存在实际差异。仅 SWE-agent 可识别 3 条费用截断，OpenHands 未知 |
| C04 表5-3 | [首次编辑代码](../review/first_edits.py)取首个 edit 的步号除以本条总步数，再固定任务比较。按双方均成功、仅 SWE-agent 成功、仅 OpenHands 成功、双方均失败顺序核对 | SWE-agent 相对位置更早分别为 14、15、13、14 题，每层 15 题，合计 56/60。绝对步号更早为 58/60。仅描述两套配置的习惯，不能作框架排名 |
| C05 §5.2 | [运行检查](../review/run_checks.csv)取 `first_edit_type`，由[核查代码](../review/check.py)提取。唯一 redirect 为 OpenHands 的 pylint-dev__pylint-6386 | 119 次 create、1 次重定向。首次写文件可能是创建复现脚本，不能用来判定首次定位缺陷或首次有效修复 |

## RQ3–RQ4　修改位置与比较条件

| 编号与现稿 | 数据、代码和核对办法 | 结论与限制 |
|---|---|---|
| C06 表5-4，图5-2、5-3 | [对齐表](../results/paired_60/alignment.csv)按同题 base_commit 查[差异块代码](../src/align.py)。[主检验](../results/statistics/tests.csv)取 file_jaccard、hunk_overlap。文件指标用 U，二值重叠用 Fisher | 两套成功组方向均较高。文件、代码块校正 p 分别为 SWE-agent 0.0106、0.0370，OpenHands 0.2734、0.4202。未检验交互效应。P01 成功侧文件对齐度为零，参考修复不唯一 |
| C07 表5-6、图5-5 | [逐题方向](../review/paired_changes.csv)取 sign_file_jaccard、sign_existing，按[配对代码](../review/paired_definitions.py)连接[校正表](../review/paired_definitions.csv)的 main/file_jaccard 与 existing/existing | 同一批 30 题的较高、较低、相同从 18/4/8 变为 8/7/15。两行校正 p 为 0.0261、1.0000，不能据此检验两种效应之差或推断减少新增文件能提高成功率 |
| C08 表5-7、§5.5 | [仓库敏感性](../review/by_repository.csv)取 `scenario=omit:django__django`。[核查代码](../review/check.py)另列[合并校正](../review/joint_holm.csv) | 排除 Django 后剩 37 题，两套配置的两项位置指标均未达校正显著。样本量和构成都变了。12 项合并校正后仅 SWE-agent 文件指标显著 |
| C09 表5-8、§5.6、图 5-6 | [补丁规模](../review/robust_sizes.csv)经[匹配](../review/robust.py)形成[逐题差](../review/robust_tasks.csv)，对照[汇总](../review/robust_match.csv)的 recall。[固定题集代码](../evidence/paired_review.py)与[配对变化](../evidence/paired_budget.csv)单列 | 差值衡量参考位置覆盖率，单位为百分点。匹配改变入组题和题内补丁对，无法分离修改规模的因果贡献。区间对应平均差，符号检验对应方向 |

### C07 绘图底表

行是全文件，列是排除新增文件后。两轴均以成功方相对失败方为准。下表按“高、平、低”排列，表5-6原列序为“高、低、平”。绘图请按字段名读取。

| 全文件 ＼ 排除新增 | 高 | 平 | 低 | 合计 |
|---|---:|---:|---:|---:|
| 高 | 8 | 6 | 4 | 18 |
| 平 | 0 | 7 | 1 | 8 |
| 低 | 0 | 2 | 2 | 4 |
| 合计 | 8 | 15 | 7 | 30 |

Django 15563 的成功方保持 1/2，失败方从 2/5 变成 2/2。只改变统计范围，原始提交与官方结果均未改变。

### C09 绘图底表

从汇总表筛选 `metric=recall`，mean、lo、hi 乘 100。每行对应独立筛选条件，不能画成同一批题的连续下降趋势。

| sample | 条件 | 题数 | 平均差及单项 95% 区间（百分点） |
|---|---|---:|---|
| all | 不限规模 | 184 | +27.28 [22.86, 31.88] |
| same_loc | 总增删行数相同 | 63 | +26.33 [16.34, 36.53] |
| same_budget | 每个参考文件的修改位置数相同且合计非零 | 122 | +16.72 [11.46, 22.32] |
| same_budget_loc | 同一补丁对同时满足上述两项 | 24 | +7.81 [−6.46, 22.29] |
| same_budget_hit | 逐文件匹配且两侧均命中 | 65 | +4.11 [0.52, 7.79]，方向检验校正 p=0.4225 |

按[固定题集](../evidence/task_differences.csv)的 joint=1 另看同一批 24 题。不限规模、逐文件匹配、联合匹配的补丁对依次为 884、306、54 对，平均差为 15.79、13.60、7.81 个百分点。后两项变化 −5.79，区间 [−15.76, 3.16]。xarray 4695 的 kimi_swe 和 qwen30 各修改两个参考文件内位置，总增删行数却为 4 和 241。

## RQ5　局部验证支持什么判断

| 编号与现稿 | 数据、代码和核对办法 | 结论与限制 |
|---|---|---|
| C10 表6-1、§6.2–6.3 | [运行检查](../review/run_checks.csv)取失败且 target_failure=False、regression_failure=True，核对[逐项回归](../review/regression_pairs.csv)与[对照代码](../review/regression_pairs.py)。[环境核查](../review/reliability.md)另列 | 9/60 条失败运行通过全部官方目标测试但有回归未通过，涉及 8 题，其中 7 题有成功对照。网络和跳过等情况限制归因。另从 53 条具体失败中选出[26 条位置重合](../review/trace26.csv)，仅 19 条去掉上下文后仍重合 |
| C11 表6-2、6-3、图6-1 | [调用](../evidence/replicate_calls.csv)取 stable=1 且 summary=pass，按[判据](../evidence/validate_holdout.py)比较 simple、strict 与 same_both。核对[逐题](../evidence/replicate_tasks.csv)和[汇总](../evidence/replicate_metrics.csv) | 仅查源码、兼查测试的误收/漏收分别为 28/5、2/27。按题平均误判率 9.16% 和 8.78%，前者减后者为 0.38 个百分点，区间 [−2.88, 3.41]。不能认定总体改善，也不能解释成错误补丁或 Agent 成功声明 |
| C12 §6.5 | [单项恢复代码](../evidence/ast_runner.py)将零查询要求加回 B 得 C。[日志解析](../evidence/ast_results.py)生成[六行对照](../evidence/ast_probe.csv)。另查[历史范围](../evidence/loss.md) | 两版均接受基准与参考，提交从通过转为失败。15695 是 23 对历史记录中唯一满足该组严格条件的案例。不能推断普遍发生率、Agent 意图或测试整体强度 |

### 三条案例回查路径

1. **Django 13964**。在[案例摘录](../audit/evidence.csv)与[官方计数](../audit/outcomes.csv)查 P02-S、P02-O，再查[回归日志分析](../review/mechanisms.md)。双方目标测试通过，回归通过数 36/36 与 31/36。局部运行条数与官方回归计数不能互换。
2. **Scikit-learn 13124**。在[扩展样本输入](../evidence/matrix_inputs.csv)定位 pair=46、second=56，按[原案例](../evidence/README.md)回查第 26 步失败、36 步改测试、46 步通过、54 步恢复、56 步失败。第 46、56 步命令相同，观测到的源码差异相同，测试内容不同。完整命令与反馈需本地扩展轨迹。不能将这两步计入第二次留出。
3. **Django 15695**。过滤 task=15695，按 mode 配对 B/C，只有 C 的 agent 行失败。CSV 可查失败用例和状态，具体“执行 2 次，预期 0 次”须回查本机 `data/ast-probe.log` 中 RUN 15695 C agent 段。复现依赖见[运行说明](../evidence/ast_reproduce.md)。

### C11 两种分母

[末次调用](../review/final_runs.csv)只取 original 和 terminal=pass，共 31 条。SWE-agent 的[14 条快照](../evidence/paired_terminal.csv)与提交一致，其中 5 条官方失败。OpenHands 的 17 条缺同口径快照，不能计入一致率。未观察到结果不能当失败。

第二次留出按记录检查源码和测试目录与提交的差异内容，未覆盖工作区全部文件和依赖。判据接受而 same_both=0 为误收，判据拒绝而 same_both=1 为漏收。48 次改变判定，减少 26 次误收、新增 22 次漏收。先按题算误判率再等权平均，5 题改善、4 题恶化、40 题持平。首次留出按题平均由 8.29% 升至 8.88%，方向相反，不能只报告第二次。

## 真人复核交接

[本人操作步骤](human-review.md)与自动核对分开。[已提交的复核结果](review-results.md)已按页面版本检查，保留初判及最终导出。存疑单报，不能将分歧直接算成程序错误。参与规则修订的样本只能用于样本内复查。

| 后续匿名交付 | 必要字段 | 验收条件 |
|---|---|---|
| 轨迹完整性 | 审计号、原始和解析步数、漏步、重复、反馈错配 | 10 条整体结论，648 步有判断或存疑理由 |
| 动作类别 | 初判、程序类别、分歧归类、处置 | 说明有效分母，区分错类、口径差异和未决 |
| 错误标记 | 初判、程序标记、漏报、误报、存疑 | 分开核算动作类别和错误标记，保留更正前后记录 |
| 案例审计 | 案例号、原步号、证据是否一致、更正建议 | 成功、失败各 10 条，确认局部反馈和官方结果分开 |

原始导出、复核人代号、个人备注和完整反馈留在本机。若发现解析错误，先列出受影响的运行、指标、图表和结论，再决定是否更正，不能静默替换基线数字。
