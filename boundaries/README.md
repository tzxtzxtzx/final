# 修复位置的边界与候选选择

[研究报告](report.md) · [探索方案](design.md) · [两组结果图](findings.svg) · [候选打分工具](rank.py)

## 复现

使用[项目环境](../ENV.md)，从仓库根目录运行。先按[上轮说明](../validation/README.md)准备主项目及跨提交缓存。回到原两套系统的对照还需要 [explore 的扩展缓存](../explore/README.md)，其中使用 31 题的补丁。仅有 Git 仓库时可直接查阅表格，完整重算需要下载公开输入。

~~~powershell
.\.venv-local\Scripts\python.exe boundaries/sources.py
.\.venv-local\Scripts\python.exe boundaries/build.py
~~~

第一条使用支持并发和 urlnum、exitcode 输出的 curl，限 6 个并发连接，缓存放在 data/validation，失败后可重试。第二条全程离线，检查哈希，生成表格和 SVG 并运行 19 项测试。保留 Python 断言。位置规则沿用 [review/check.py](../review/check.py)。只解析历史文本，无须运行评测容器或导入归档代码。

- [来源构造](sources.py)按[八份提交](../validation/models.csv)的 S3 路径、任务号、报告名和补丁名读取公开文件。基准 Python 源码由参考数据给出的仓库、提交和文件路径定位。每个文件对应[清单](inputs.csv)一行，按路径缓存，复用上轮部分材料。4,226 个预期输入中仅 FrogMini 的 sphinx-doc__sphinx-8269/report.json 在采集时返回 404，大小及哈希留空。上游补齐或改变内容时重建会拒绝不一致的清单，需查明差异再版本化。
- [报告核查](audit.py)生成 [audit.csv](audit.csv)、[log_check.csv](log_check.csv)、[log_choices.csv](log_choices.csv)。text_equal 对文本统一换行并去除两端空白。reason 描述报告分组，计数来自测试条目。missing、not_applied 均不解释成目标测试失败。
- [位置分析](locality.py)生成 [locality.csv](locality.csv)、[radii.csv](radii.csv)、[radius_tasks.csv](radius_tasks.csv)、[ties.csv](ties.csv)、[bounds.csv](bounds.csv)、[collisions.csv](collisions.csv)。r 后数字为半行单位。nearest 空值表示两方没有在同一文件中实际改动。函数按修复前 AST 范围判断，计入装饰器，取最内层。share_zero_success 为与其他零命中成功补丁共享至少一个位置的同题候选数。
- [候选选择](selection.py)生成 [candidates.csv](candidates.csv)、[choices.csv](choices.csv)、[selection.csv](selection.csv)、[subsets.csv](subsets.csv)。ties 为并列第一的候选总数，selected 用竖线分隔。support 用其他候选对自身位置的平均覆盖率打分。所有集合打分使用有理数。gain、loss、tie 按题比较两种策略的期望得分。
- [打乱对照](placebo.py)生成 [placebo.csv](placebo.csv) 和[逐提交分解](decomposition.csv)。[组合模型](rerank.py)输出[逐题结果](rerank_tasks.csv)及[汇总](rerank.csv)。[回到原两系统](transfer.py)生成[逐题对照](transfer_tasks.csv)和[汇总](transfer.csv)。[图形脚本](figure.py)读取结果表生成 SVG。重抽与置换均以 20261227 为种子。
- 先完成主方案，随后追加置换、组合模型、原系统对照和表征上界。所有分析共用已知样本，均按探索性结果解释。正式主项目一键流程和真人审计表保持原样。

## 独立使用位置共识

提供同一任务、相同基准版本的至少三份 UTF-8 Git diff。下例使用缓存中两份成功候选和一份失败候选观察平局。

~~~powershell
.\.venv-local\Scripts\python.exe boundaries/rank.py data/validation/oh_kimi/django__django-13023/patch.diff data/validation/oh_gpt5/django__django-13023/patch.diff data/validation/live_opus/django__django-13023/patch.diff
~~~

返回从 1 开始的候选序号、平均位置 Jaccard、文件数、位置数和全部并列第一序号。all_disjoint 表示所有分数均为零。此工具只读用户传入的补丁与仓库内的代码、配置，无须评测结果和参考补丁。请自行确保基准一致，重复内容会增加相应选票。沿用项目对普通文本 diff 的假设，不支持重命名、二进制和复杂引号路径，也不验证补丁是否可应用。
