# 配对轨迹数据说明

## 研究范围

数据来自 [SWE-bench 官方实验存档](https://github.com/SWE-bench/experiments/tree/main/evaluation/verified) 的两个 Claude Sonnet 4 提交。SWE-agent 为 [20250522](https://github.com/SWE-bench/experiments/tree/main/evaluation/verified/20250522_sweagent_claude-4-sonnet-20250514)，OpenHands 为 [20250524](https://github.com/SWE-bench/experiments/tree/main/evaluation/verified/20250524_openhands_claude_4_sonnet)。两者配置、工具、模型快照及预算未必一致。参考补丁和原始提交号取自 [SWE-bench Verified](https://huggingface.co/datasets/princeton-nlp/SWE-bench_Verified)。

## 样本选择和标签核对

读取 OpenHands 的 500 个任务 ID，去掉任一方标记 no_logs 或 no_generation 的任务。按两个提交的 results.json 对任务分层，依次为双方成功、双方失败、仅 SWE-agent 成功、仅 OpenHands 成功。对每层按 ID 排序，按上述顺序共用 Python Random(2026) 洗牌。每层取 15 题，两个 Agent 在同一批题上各有 30 次成功和 30 次失败。四题预实验全部包含在内。

初次抽取的 scikit-learn__scikit-learn-26323 和 matplotlib__matplotlib-24149 在 SWE-agent 的 report.json 中均为成功，汇总清单未列入成功。为避免自行裁定或混用标签，从洗牌后的序列中排除这两对。按“仅 OpenHands 成功”层原顺序补入 sphinx-doc__sphinx-8551 和 django__django-14122。两项排除记录在 exclusions.csv 中，原始下载缓存不参与样本计数。

最终样本涉及 10 个仓库，其中 Django 占 23 题，SymPy 和 Sphinx 各 9 题。平衡抽样使成功比例预先固定为一半，不能根据这批数据估计整体成功率或做排行榜比较。预实验及扩样期间都看过样本来调整规则，后续分析应声明这一点。

## 复核结果

| Agent | 轨迹数 | 动作数 | 辅助动作 | 未分类 | 两者合计占比 |
| --- | ---: | ---: | ---: | ---: | ---: |
| SWE-agent | 60 | 3,952 | 124 | 27 | 3.82% |
| OpenHands | 60 | 4,366 | 201 | 0 | 4.60% |
| 合计 | 120 | 8,318 | 325 | 27 | 4.23% |

27 个未分类动作均为空命令，已保留原始步号。按六类之外全部计入的口径，两种 Agent 均低于 5%。各轨迹可能高于此比例。每条轨迹均有首次编辑和重复编辑率。SWE-agent 中 3 条状态为 submitted (exit_cost)，已标记截断，其余 57 条为 submitted。OpenHands 的 60 条均缺少可靠截断标记。

## 分类与计数

轨迹按 agent 和 instance_id 联合标识。SWE-agent 的一个 trajectory 元素算一步。OpenHands 的一次 assistant 工具调用算一步，用调用 ID 关联工具结果。source_index 从 0 开始，step 从 1 开始。命令仅作文本分析。一个动作可以伴随错误，错误不再另计一步。

| 标记 | 主要依据 |
| --- | --- |
| read | 文件查看、git diff、路径读取、测试工具帮助 |
| search | grep、rg、find、ls、标签检索 |
| edit | 编辑器写入、定向还原文件、明确的重定向写入及部分 shell 文件操作 |
| test | pytest、Django runtests.py、SymPy bin/test、Python 脚本及复现命令 |
| submit | 明确的 submit 或 finish |
| error | 非零退出码、行首回溯或特定诊断。动作表用 has_error 表示 |
| aux | 明确识别的辅助动作。细分 Git 状态管理、清理、目录创建、think 和依赖环境操作 |
| other | 空命令和规则无法识别的动作 |

错误标记沿用原动作步号。回溯标头须位于行首（允许缩进），避免把编辑器输出的带行号源码示例当作异常。保留行首 ERROR: 和 SyntaxError:。仅对 test 增加 Python 解释器缺少模块、查找模块失败、末尾参数不受支持和 pytest 收集中断的诊断。参数错误后若还有正常套件汇总，不据这一行标错。即使管道末端返回 0，上游也可能报告模块缺失，故同时保留退出码与错误标记。未标错也不代表用例实际通过。

对 str_replace 和 create 分别检查工具反馈开头是否提示未执行替换或父目录不存在。失败调用仍保留编辑动作。解析退出码时优先读取工具末尾的结构化结束行。无结束行时，沿用文本退出码作为诊断线索，不能认定它来自外层进程。对测试输出中紧随独立 Exit code 行的 ✗ 失败提示，另记 internal_check_failed。该字段仅表示命中这一特定模式。外层退出码可以为零，内部检查仍可失败。其他格式可能漏检。多条规则命中只产生一个附加错误事件。

aux 是为保留原有六类事件语义而增设的辅助标记。按六类规则复核时应同时报告 (aux + other) / 总步数。只报告 other 会低估原六类之外的比例。规则识别率不能代替人工准确率。首批 636 个动作中，原先 37 个 other 包含 36 个可解释辅助动作和 1 个空动作。新规则让这 36 个动作可以单独检查，总步数保持不变。

先去掉常见的切换目录和环境变量前缀，再识别具体工具及子命令。git restore --staged 属于状态管理，git checkout -- 文件属于编辑。按 [classify 的顺序](../src/events.py)首次命中即返回。依次检查空命令与特殊工具、文件还原、清理及复制移动、Git 状态与包管理、重定向及变量读取、编辑器、提交及其余命令规则。复合命令只记一次，例如复制脚本后执行 Python 归为编辑。通用 Python 调用按宽口径算 test，可能高估实际测试频率。rm 只标记清理，未判断删除对象是否为源码。

## 指标与数据边界

- n_steps 包含辅助和未知动作。first_edit 为首次编辑步号除以总步数。test_rate 为测试类动作占全部动作的比例。
- repeat_rate 为涉及已编辑路径的编辑步数除以总编辑步数。一条命令涉及多个文件时，只要任一路径重复就记一次。未编辑时首次编辑位置和重复率留空。存在无法确认路径的编辑时重复率留空，unknown_edit_paths 记录相应步数。
- 文件 Jaccard 为交集大小除以并集大小，覆盖率分母为参考补丁文件数。Hunk 在共同文件的旧侧行号区间相交时记 1，包含上下文。纯插入按行间位置表示。重合不代表功能等价。
- 只在离线评测环节读取参考补丁。解析器不接收官方测试或成败标签。SHA-256 用于核对本地原始轨迹。原始日志、工具命令和思考文本不进入公开 CSV。
- actions.csv 的 local_file_ids 只在本条轨迹内有效，按路径首次出现顺序编号，多文件用竖线分隔。has_error 是规则检出的错误标志。没有明确退出信息的轨迹保留 unknown，不能据此推断未截断。
- 自动校验包括标签一致性、JSON Schema、配对完整性、动作顺序、计数和对齐指标范围。主分析动作表保留原判，窄口径另见[查询步骤](../results/paired_60/queries.csv)和[双口径频率](../results/paired_60/test_rates.csv)。[清洗日志](cleaning.md)说明历史失败与本次校验。[人工复核](human-review.md)仍需作者完成。
