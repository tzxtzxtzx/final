# 基于执行轨迹的仓库级代码 Agent 成功与失败行为分析

同一道仓库缺陷，较早动手的 Agent 更容易成功吗？改到了参考文件、局部测试也通过了，为什么仍会失败？本研究比较 SWE-agent 与 OpenHands 在 SWE-bench Verified 上的公开运行，用最终补丁和失败日志检查行为指标能解释什么。

**[论文正文](thesis/draft.md) · [Word 初稿](thesis/draft.docx) · [研究概览](docs/overview.md) · [结论与证据索引](docs/evidence-map.md)**

[开题报告](thesis/proposal.md) · [开题 Word](thesis/proposal.docx) · [三分钟讲稿](docs/opening.md) · [离线演示与抽问](thesis/defense.html) · [贡献与案例](docs/innovation.md) · [模拟答辩](docs/mock-defense.md)

主实验和论文初稿已完成。[复核结果与待确认项](docs/review-results.md)已整理，原始记录的本人核对仍待确认，学院模板和引文仍待终校。HTML 演示请在本地打开，保留相邻目录以便回查证据。

**核对研究数字**　[十二项结论、样本关系与绘图口径](docs/claim-register.md)按 C01–C12 组织。运行 `python -B src/check_evidence.py` 可离线核对已归档的关键表格，无需原始缓存或真人复核文件。

## 主要发现

[八张核心图表合订本](results/core_figures/core-figures.pdf) · [单图下载、数据来源与生成命令](docs/core-figures.md)

主样本按两系统的四种成败组合各抽 15 题，共 60 道任务、120 条轨迹、8,318 步。各系统成功和失败各 30 条，比例由抽样决定。以下各组有不同的比较单位，不能相加估算总体成功率。

| 研究问题 | 观察结果 | 论文与依据 |
|---|---|---|
| 更早编辑意味着更容易成功吗？ | 两系统内的四项过程指标均未检出校正后的显著成败差异。固定任务后，SWE-agent 在 56/60 题中首次编辑相对位置更早。即使仅 OpenHands 成功，仍有 13/15 题如此。 | 表 5-3、5-4 · [同题复算](review/first_edits.py) · [主检验](results/statistics/tests.csv) |
| 文件更相似就说明定位更准吗？ | 在相同的 30 道成败分歧题中，成功方文件 Jaccard 系数更高的题数从计入全部文件时的 18 题降至排除新增文件后的 8 题。 | 表 5-6 · [逐题排序](review/paired_changes.csv) |
| 修改规模相近时，落点还有差异吗？ | 扩展到 14 份提交、184 题、2,537 份补丁。逐参考文件匹配修改位置数后，122 题中成功侧的参考位置覆盖率平均高 16.72 个百分点。再匹配总增删行数只剩 24 题，区间跨零。 | 表 5-8 · [匹配分析](review/robust.md) |
| 位置接近为什么仍会失败？ | 26 条失败运行覆盖全部参考文件且有代码块重叠，仍可能遗漏边界条件或输出要求。主样本 60 条失败中有 9 条通过全部官方目标测试，却未通过回归评测。 | §6.2–6.3 · [轨迹核查](review/trace26.md) · [回归对照](review/regression_pairs.md) |
| 局部测试通过能证明什么？ | 补充研究中，49 题提供 278 次可比通过。兼查测试编辑后误收从 28 降至 2，漏收从 5 增至 27。Django 15695 中，恢复零查询断言才暴露提交的两次查询。 | 表 6-3、§6.5 · [版本检验](evidence/replication.md) · [断言记录](evidence/ast_probe.csv) |

上述结果描述特定提交和样本。参考位置只在事后可知，覆盖率差不能解释为成功率提升。

## 如何复现

[论文复现总入口](docs/reproduction.md)按图表、统计、原始轨迹和局部对照列出输入、输出与核对标准。只查论文数字时，使用上方离线核对命令即可。

在仓库根目录使用 Python 3.11 和 PowerShell。仅复算表 5-3 需要标准库和仓库自带的 CSV。

~~~powershell
python review/first_edits.py
~~~

按 [环境说明](ENV.md) 配置依赖后，以下三条命令分别重建表 5-6、校验表 5-8 的匹配结果、核对版本留出结果。第一条会重写对应的两份配对 CSV。

~~~powershell
.\.venv-local\Scripts\python.exe review/paired_definitions.py
.\.venv-local\Scripts\python.exe review/verify_robust.py
.\.venv-local\Scripts\python.exe -m unittest discover -s evidence -p test_replication.py
~~~

主实验从原始轨迹重建时，按缓存情况二选一。输出在本机 `runs/` 下，范围为主实验及指定复核表。扩展分析的输入与命令见[证据索引](docs/evidence-map.md)。

~~~powershell
# 首次下载或补齐缺失输入
.\.venv-local\Scripts\python.exe src/reproduce.py --download
# 已有完整缓存
.\.venv-local\Scripts\python.exe src/reproduce.py
~~~

[分步复现与换机说明](docs/reproduction.md) · [配置](experiment.toml) · [数据卡](docs/dataset.md) · [清洗记录](docs/cleaning.md) · [主实验日志](results/reproduction/run.log) · [论文图表](results/statistics/figures)

## 仓库导航

| 路径 | 用途 |
|---|---|
| [thesis/](thesis) · [docs/](docs) | 论文、开题与汇报材料、[任务要求](docs/requirements.md)和[阶段进度](docs/status.md) |
| [src/](src) · [tests/](tests) · [results/](results) | 统一解析、主实验、单元测试、轨迹级数据与统计表 |
| [audit/](audit) · [review/](review) | [案例与摘录](docs/audit.md)、[真人复核指南](docs/human-review.md)、同题与稳健性分析 |
| [evidence/](evidence) | 测试版本与断言案例。正文相关入口见[证据索引](docs/evidence-map.md)，其余原型按主题归档 |
| [历史研究导航](docs/history.md) | 早期扩样、候选排序、源码回返、断言建模与贡献分配等探索，保留原目录和复现路径 |

原始轨迹、完整反馈和个人复核进度保留在本机。已有 AI 辅助核查，不能代替真人判断。
