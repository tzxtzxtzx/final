# 八张核心图表

[八页合订 PDF](../results/core_figures/core-figures.pdf) · [单图目录](../results/core_figures) · [绘图代码](../src/core_figures.py) · [结论与口径](claim-register.md)

图号沿用拟定目录。图 5-1 至 5-4 继续使用[原有统计图](../results/statistics/figures)。图 3-1、3-2、4-1、5-5、5-6、6-1、6-2 已插入论文，图 1-1 留待绪论调整。每张含图号和简题，排版时避免重复加题。PNG 为 300 dpi，PDF 使用矢量图形与嵌入字体。阅读时结合文字、点形、格内数字和区间判断，不依赖颜色。

## 单图与核查依据

| 图号 | 查看 | 材料与阅读要点 |
|---|---|---|
| 1-1 研究技术路线 | [PNG](../results/core_figures/1-1_route.png) · [PDF](../results/core_figures/1-1_route.pdf) | 综合[四个主问题](requirements.md)和[验证补充问题](claim-register.md)。连线表示分析顺序，不表示因果关系。 |
| 3-1 统一事件转换 | [PNG](../results/core_figures/3-1_events.png) · [PDF](../results/core_figures/3-1_events.pdf) | Django 13964 的[两条运行、四段反馈](../audit/evidence.csv)按系统、任务和步号连接[动作表](../results/paired_60/actions.csv)。索引从 0 开始。下方是事件与反馈联查示例，反馈摘录不作为过程指标字段。 |
| 3-2 补丁位置指标 | [PNG](../results/core_figures/3-2_locations.png) · [PDF](../results/core_figures/3-2_locations.pdf) | [对齐表](../results/paired_60/alignment.csv)与[严格落点](../review/paired_changes.csv)中 Django 13964 的 SWE-agent 记录。用基准版本旧侧行号，文件重合、差异块相交和实际落点重合分别判断。 |
| 4-1 样本关系 | [PNG](../results/core_figures/4-1_samples.png) · [PDF](../results/core_figures/4-1_samples.pdf) | [清洗记录](cleaning.md)、[排除项](../results/paired_60/exclusions.csv)、[特征](../results/paired_60/features.csv)、[位置样本](../review/robust_sizes.csv)和[版本题单](../evidence/replicate_ids.csv)。两组扩展材料有交集，不能累加。 |
| 5-5 文件对齐排序变化 | [PNG](../results/core_figures/5-5_transitions.png) · [PDF](../results/core_figures/5-5_transitions.pdf) | C07。对[30 题](../review/paired_changes.csv)交叉计数，行取 sign_file_jaccard，列取 sign_existing，均按 +1、0、−1 排列。原有 18 题中 8 题保持、6 题持平、4 题反转。 |
| 5-6 匹配与覆盖率 | [PNG](../results/core_figures/5-6_coverage.png) · [PDF](../results/core_figures/5-6_coverage.pdf) | C09。取[汇总表](../review/robust_match.csv)的 recall，mean、lo、hi 乘 100，方向为成功侧减失败侧。末行另列 holm_all。五行不是同一题集的时间趋势，同题限制另见[固定 24 题](../evidence/paired_budget.csv)。 |
| 6-1 测试版本时间轴 | [PNG](../results/core_figures/6-1_timeline.png) · [PDF](../results/core_figures/6-1_timeline.pdf) | C11 的扩展示例。Scikit-learn 13124 在[快照](../evidence/snapshots.csv)中取 extension，核对[同命令记录](../evidence/matrix_inputs.csv)第 46 和 56 步。第 26 步是较大测试集合，只比较 46 和 56 的同一命令。该例不属于 278 次留出统计。 |
| 6-2 单项断言恢复 | [PNG](../results/core_figures/6-2_assertion.png) · [PDF](../results/core_figures/6-2_assertion.pdf) | C12。按[固定对照表](../evidence/ast_probe.csv)的 mode 配对 B/C，读取 status、count、skipped。C 在 B 上恢复[零查询断言](../evidence/ast_runner.py)。[历史审计](../evidence/loss_audit.csv)的 23 对中仅本例满足严格条件，不能外推发生率。 |

## 归档标注与自动读取的区别

图中阶段名称、说明、校验基准值及以下案例注释由既有材料整理，绘图时无需加载私人复核文件或原始缓存。

- 图 3-2 的行号按[输入清单](../results/paired_60/inputs.csv)中 django__django-13964 的 reference 和 SWE-agent patch.diff 手工核对。base.py 参考块旧侧为 `-933,7`，替换 936 行。提交块旧侧为 `-937,6`，在 939 行后插入 5 行。相交部分为 937–939 行。归档汇总只提供重叠判定，不含逐行坐标。
- 图 6-1 的第 36 步改写、第 54 步恢复与两版判据来自[案例记录](../evidence/README.md)及原始扩展轨迹。快照仅核对记录到的文件差异。
- 图 6-2 的实际查询次数来自本机既有 `data/ast-probe.log` 的 RUN 15695 C agent 段，记录为 2 次、预期 0 次。CSV 仅提供失败用例及状态，见[历史运行说明](../evidence/ast_reproduce.md)。

## 重新生成

在[既有环境](../ENV.md)中切换到仓库根目录，使用已安装项目依赖和中文字体的 Python。推荐 Microsoft YaHei，亦可用 Noto Sans CJK SC。不同字体的字宽可能变化，绘图程序会检查文字越界与相互覆盖。

~~~powershell
python -B src/check_evidence.py
python -B src/core_figures.py
~~~

第一条只核对归档数据。第二条一次生成八张 PNG、八份单页 PDF 和合订 PDF，覆盖同名图表，不重跑统计或测试。如需小图检查，给第二条添加 `--preview`，检查副本仅写入本地 `.mpl/`。
