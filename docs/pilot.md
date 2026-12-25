# 第一次配对试验与字段盘点

本文记录初版规则和初次观测。当前仓库的四题特征表已用[扩样版分类规则](dataset.md)重算。初版统计保留在提交 f50ff8b。

## 研究对象和问题

研究单位是一个 Agent 在一个 Verified 实例上的一次公开运行。以官方 resolved 为结果标签。观察单位包含检索、阅读、编辑、测试和结束操作。两次运行即使针对同一任务，也可能采用不同工具、预算和提示词。以下问题均限于本次选定的提交。

1. 两套日志能否统一表示并保留回溯原始记录的索引？报告下载、解析失败数量、未知动作比例和抽查结果。
2. 在每种 Agent 内部，成功与失败轨迹的长度、首次编辑位置、测试频率和重复编辑率差异多大？
3. 最终补丁与官方补丁在文件集合及修改行区间上的重合程度是否不同？
4. 两种 Agent 的差异方向和大小是否一致？针对同题不同结果的实例另做配对比较。

## 样本来源

选取 [SWE-agent 提交](https://github.com/SWE-bench/experiments/tree/main/evaluation/verified/20250522_sweagent_claude-4-sonnet-20250514) 和 [OpenHands 提交](https://github.com/SWE-bench/experiments/tree/main/evaluation/verified/20250524_openhands_claude_4_sonnet)。二者提交日期相差两天，均标注 Claude Sonnet 4。提交名不足以证明模型快照和参数完全一致。

从 OpenHands 的公开 S3 索引取得 500 个实例 ID，排除两份 results.json 中任一方 no_logs 或 no_generation 的任务。按两者都成功、都失败、仅 SWE-agent 成功、仅 OpenHands 成功划分四层。每层按 ID 排序，再用 Python Random(2026) 依次洗牌，轮流取样。实际下载时核对双方文件是否存在。首次每层取一题，只检查流程是否正确。若扩到 60 题，每层取 15 题，共 120 条轨迹。平衡抽样会改变原始结果分布，不能用样本成功率估计排行榜成绩。

## 字段盘点

| 内容 | SWE-agent | OpenHands |
| --- | --- | --- |
| S3 文件 | trajs/实例/实例.traj | trajs/实例.json |
| 根结构 | 对象，trajectory 数组 | 消息数组，含 system、user、assistant、tool |
| 步骤来源 | 每个 trajectory 元素的 action | assistant.tool_calls 中每次函数调用 |
| 观察 | 同一步的 observation | 以 tool_call_id 匹配调用 id，取 content 文本 |
| 结束状态 | info.exit_status | 本轮未找到可靠截断标记，记 unknown |
| 追溯 | source_index 从 0 开始 | 消息下标及 call_id，可区分同消息的多次调用 |

保留原始文件及 SHA-256。统一事件只保存动作摘要，最长 500 字符。原始思考、命令和代码不随项目公开。data/raw 存原始轨迹，data/visible 存解析事件，data/oracle 存标签、报告和补丁。解析器只接受轨迹对象，特征计算完成后再连接标签。每条事件执行 JSON Schema 校验。报告 resolved 与已解决清单冲突时中止该条处理。

## 暂定计算规则

- 每次调用算一步，步骤从 1 开始。额外生成的 error 事件沿用动作步号，不计入长度。仅识别明确退出码、异常回溯和部分错误前缀，错误记录可能有遗漏。
- 编辑器 view 归 read，写入、替换、插入、撤销及明确的单文件还原归 edit。路径去除仓库工作目录前缀。rm 清理和 think 归 other。显式 submit 或 finish 才记提交，不补造缺失步骤。
- 测试频率为 test 数除以动作数。按宽口径包含 Python 脚本和 python -c，可能混入环境检查。复合命令按识别到的主操作计一次。
- 首次编辑位置为第一次 edit 步号除以动作数。重复编辑率为同一路径第二次及后续编辑数除以总编辑数。未编辑时两项留空，编辑目标不明时重复率留空。
- other 占比超过 5% 时回查未分类命令。多行 shell、路径别名、工具返回缺失均需人工复核。试验阶段允许修正规则，正式实验前固定版本并重新计算全部样本。

## 第一轮实测结果

共 4 对任务，8 条可解析轨迹，636 个动作。两个来源的成功标签均已与各自的 report.json 核对。下表各列均先列 SWE-agent，再列 OpenHands。

| 实例 | 官方结果 | 动作数 | 文件 Jaccard | Hunk 重叠 |
| --- | --- | --- | --- | --- |
| sympy__sympy-13757 | 成功 / 成功 | 51 / 70 | 1 / 1 | 有 / 有 |
| astropy__astropy-14598 | 失败 / 失败 | 60 / 83 | 0.5 / 1 | 有 / 无 |
| sphinx-doc__sphinx-9658 | 成功 / 失败 | 122 / 69 | 0 / 0 | 无 / 无 |
| sympy__sympy-19040 | 失败 / 成功 | 84 / 97 | 1 / 0 | 无 / 无 |

以 Sphinx 为例，两个 Agent 都修改了 `sphinx/util/typing.py`，而参考修复修改了 `sphinx/ext/autodoc/mock.py`。两份补丁的文件对齐度均为零，评测结果却不同。因此需要保留官方评测标签，不能用参考补丁重合度代替成功判定。

Hunk 按原文件一侧的 @@ 行号区间计算，含上下文。纯插入表示为相邻两行之间的位置。有共同文件且至少一对区间相交记 1，否则记 0。上下文重叠也可能被计入，正式实验需对照仅修改行的口径。

共有 37 个 other 动作（5.82%），包括 19 个 Git 状态管理动作、9 个清理动作、8 个 think 和 1 个空动作。其中 SWE-agent 的 Sphinx 轨迹包含 17 个 Git 状态管理动作，典型操作为 git reset。已增加 git_state 子类，保留在 other 内，以免把暂存区操作算作代码编辑。当前仍超过 5% 复核线，正式扩样前需确认分类口径。OpenHands 的截断状态仍未知。首批样本用于调试，不做显著性推断。

## 后续验收

1. 先核对两份提交的截断信息与模型配置。扩样后随机抽 10 条比对源记录与事件，保存步号、错类和漏步。
2. 将已验证的四题对齐流程扩展到正式样本。从 [Verified 数据集](https://huggingface.co/datasets/princeton-nlp/SWE-bench_Verified) 取得标准补丁，逐一核对实例 ID。只在对齐分析时比较最终 patch.diff 与标准补丁。
3. 按 Agent 和结果分组报告中位数、IQR、均值、标准差及有效样本量。连续指标用双侧 Mann–Whitney U 和 Cliff’s δ，二值指标用 Fisher 精确检验，按每个 Agent 的六项主检验做 Holm 校正。报告区间和排除截断后的敏感性结果。
4. 成功、失败各选 5 至 10 条做案例审计。用具体步号支持观察结果，讨论任务难度、抽样偏差与工具差异，避免因果推断。
