# 扩展实验与复现

[研究报告](report.md)　[离线交互图](lab.html)　[扩展样本方案](plan.md)

在仓库根目录执行下列命令。仅看结果和交互图无需联网，也无需安装 Python。GitHub 页面显示 HTML 源码时，下载 lab.html 在浏览器中打开。图中已嵌入脱敏的计算表，不向外发送数据。

## 重建

沿用 [ENV.md](../ENV.md) 的 Python 3.11 环境和依赖。先按[项目说明](../README.md)备好原 60 题缓存及 data/visible 的 120 份 JSONL。若完整复现只在独立 runs 目录运行过，须先在项目根目录运行 `python src/analyze.py --n 60` 生成本地可见事件，该命令同时重建原样本的特征及清洗表。已有对应缓存时不需要重复运行。

~~~powershell
.\.venv-local\Scripts\python.exe explore/fetch.py
.\.venv-local\Scripts\python.exe explore/run.py
.\.venv-local\Scripts\python.exe explore/test_explore.py
~~~

- 第一个命令只补缺失文件，用 curl 读取 [SWE-bench 公开实验存档](https://github.com/SWE-bench/experiments) 对应的 S3 补丁和单题报告，以及 [Verified 参考补丁](https://huggingface.co/datasets/princeton-nlp/SWE-bench_Verified)。沿用 [experiment.toml](../experiment.toml) 的两套提交。扩展候选按两份结果清单及索引生成，文件仅缓存在 data/extension。下载失败时可重试，文件内容与本轮清单不一致时先检查来源，脚本不会自动重写已冻结的校验值。参考行接口可能随数据集版本变化。原任务候选不作外部重抽。
- 第二个命令在本地重算并覆盖本目录生成表及交互图的数据段，不改正文或基线表。运行时保留 Python 断言。依赖原表、缓存和 review/check.py 的补丁位置与 Holm 算法。新增文件按补丁中的路径排序编号，去掉文件内容和路径后公开。权重曲线、比较表与任务明细均可由该命令重建。
- 第三个命令核对方法边界、原始配对结果、分组规模、交互图数据、位置计数和权重端点。原版的 41 项测试仍单独执行。本轮未修改原一键复现入口，扩展实验可整体移除。
- 如需回查，在 [manifest.csv](manifest.csv) 中按任务、系统、文件名核对 SHA-256，再读取本地对应文件。来源路径由 [fetch.py](fetch.py) 中的 sources 生成。两系统的报告名均为 report.json，补丁为 patch.diff，参考记录为 reference/row.json。

## 输出索引

| 材料 | 用途 |
|---|---|
| [候选清单校验](manifest.csv)、[排除项](omissions.csv)、[标签对照](label_audit.csv) | 200 个文件、9 道排除题、18 条单题核对 |
| [补丁](patches.csv)、[新增文件](added_files.csv)、[内容线索](file_clues.csv) | 182 份补丁及 418 个新增文件。通过 sample、agent、instance_id、file_no 对应 |
| [配对差值](pair_deltas.csv)、[方向与检验](comparisons.csv)、[高低变化](transitions.csv)、[条件子集](subsets.csv) | 成功方减失败方。high 表示前者较高，tie 表示相同。区间为非平局中胜出比例的精确区间 |
| [固定系统方向](fixed_agent_deltas.csv)、[分组对照](controls.csv) | 除 discordant 行外均按 SWE-agent 减 OpenHands。discordant 按成功减失败 |
| [权重扫描](weights.csv)、[差值分解](decomposition.csv)、[图表输入](dashboard_data.csv) | 文件集合计分和组间构成敏感性 |
| [轨迹特征](process.csv)、[时间节点](milestones.csv)、[筛查](screen.csv)、[逐仓库检查](leave_one_repo.csv) | 只含原样本。milestones 按每组全部 30 条为分母，shorter 为早于该步结束数。每个指标的有效数另列 |
| [成败类型](failure_profiles.csv)、[失败逐条核验](failure_cases.csv) | 只含原样本的分组描述和可回查步骤 |

路径类别、脚本线索与时序定义见 [analyze_more.py](analyze_more.py) 和 [run.py](run.py)。combined_filter 要求根目录新增 Python 文件、打印输出、未见测试框架线索，且文件名提示复现等用途或含主程序入口。print_filter 放宽最后一项限制。两者都是探索性静态规则。源码范围由包目录与扩展名决定，未包含所有文档、配置或非 Python 实现。实际改动按原始位置计算，新增文件多行纯插入仅占一个间隙。未推断修改语义。
