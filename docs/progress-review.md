# 课题三毕业设计完成情况审查

> 修订说明：下文记录修订前的状态。后续已完成[窄口径分析](statistics.md)、[采集记录回溯](cleaning.md)、[环境与实验配置](../ENV.md)、[缓存复现](../results/reproduction/run.log)和论文修订。真人复核请从[操作指南](human-review.md)开始。

审查基线为 `main` 的 `a8fa926`，依据[课题三毕业设计要求清单](requirements.md)。结论仅覆盖该版本与本机已有材料。

**主实验已完成并能从本机缓存复现，论文已形成七章初稿。验收前最需要补的是随机 10 条轨迹的真人复核，其次是清洗与运行记录的归档。** 现有样本已超过最低要求，无需为了满足数量门槛继续扩样。

## 逐项核对

| 要求 | 判断 | 已核实的证据与缺口 |
|---|---|---|
| 真实样例与字段盘点 | 已完成 | [预实验记录](pilot.md)列出两种轨迹的结构、动作、反馈和结束状态，4 道预实验题已包含在正式样本中。 |
| 数据来源、筛选与标签 | 已完成 | [数据说明](dataset.md)、[采样代码](../src/collect.py)和论文 §4.1 记录两个提交、模型、日期及种子 2026。500 个编号剔除 1 个无日志任务，剩 499 个候选。抽中后另有 [2 题标签冲突](../results/paired_60/exclusions.csv)，整对排除并在原层顺序补足。最终 60 个共同任务，四种成败组合各 15 题。 |
| 清洗日志 | 部分完成 | [清洗表](../results/paired_60/cleaning.csv)有 120 条成功解析记录，排除表有两题冲突。下载阶段本地 `data/batch.log` 出现超时，`data/gold.log` 出现 HTTP 429。仓库缺少能串联失败、重试和最终处理结果的记录。不能将最终样本零解析失败外推到整个采集过程。 |
| 统一事件与质量控制 | 已实现，人工验证待补 | [适配器](../src/events.py)与[逐行 Schema 校验](../src/analyze.py)保留原始索引、动作摘要、路径及错误标志。8,318 步中附带 607 个 error 事件，未重复计步。[动作表](../results/paired_60/actions.csv)与[轨迹表](../results/paired_60/features.csv)可按 Agent 和任务编号连接。 |
| 分类规则与覆盖率 | 覆盖达标，规则说明可细化 | 27 个 other 均为空命令，占 27/8,318 = 0.32%。加上 325 个 aux 后总体为 4.23%，SWE-agent 为 3.82%，OpenHands 为 4.60%，均低于 5%。论文 §3.3 给出了复合调用示例，建议补明多条规则同时命中时的判定顺序。 |
| 随机 10 条人工比对 | **未完成** | [抽查汇总](../audit/summary.csv)含两种 Agent 各 5 条，共 648 步。已做 AI 辅助核对和程序检查。本机 `data/audit/A01-review.csv` 至 `A10-review.csv` 的人工类别、错误判断、备注、复核人、日期五列均为空。不能把 648 步一致写成人工准确率。 |
| 六项指标及文件覆盖率 | 已完成，测试口径有偏差 | [行为特征](../results/paired_60/features.csv)中从未编辑的轨迹为 0 条。重复编辑按已编辑路径再次出现计步。[对齐代码](../src/align.py)仅比较最终补丁和参考补丁，在旧侧行号上判断 Hunk 重叠，含上下文。另有[文件覆盖率](../results/paired_60/alignment.csv)。测试口径见下文。 |
| 四组统计、检验与图表 | 已完成 | 四组各 30 条。[描述表](../results/statistics/descriptive.csv)给出样本量、中位数、四分位数、IQR、均值和样本标准差。[检验表](../results/statistics/tests.csv)包括双侧 Mann–Whitney U、Fisher、效应量、单项 95% 区间及每个 Agent 内六项 Holm 校正。[四幅图](statistics.md)可重建。 |
| 截断、稳健性与跨系统比较 | 已完成，限制已披露 | SWE-agent 保留 3 条费用截断的失败轨迹，另以 30 成功、27 失败重算。OpenHands 全部 60 条截断状态未知，无法等价排除。另有 [30 题同题配对分析](../results/statistics/paired.csv)。论文说明了任务、工具、样本选择和观察性研究的局限。 |
| 成功与失败案例 | 证据齐备，采用 AI 辅助复核 | [案例报告](audit.md)从结果不同的任务中目的性选取 10 对，成功与失败各 10 条。[20 条结果](../audit/outcomes.csv)与 [40 段原文](../audit/evidence.csv)可按案例编号关联，区分局部测试和官方评测。建议作者逐例确认引用与解释。该项与随机解析复核分开验收。 |
| 数据隔离 | 已检查，未发现过程特征使用评测材料 | 论文 §3.1 区分 raw、visible、oracle。抽样读取结果分层，解析器只读轨迹，计算过程特征后才连接单题评测标签，参考补丁用于离线对齐。[测试](../tests/test_events.py)覆盖额外评测字段不改变解析输出。未新增模型调用，调用预算、提示词和重复推理条款不适用。 |
| 复现与材料归档 | 部分完成 | [README](../README.md)、[依赖版本](../requirements.txt)及论文附录 A 已说明步骤、关键版本和实验提交。种子和提交目录分散在源码，缺集中配置、独立环境说明和各阶段完整运行日志。公开仓库未保存原始日志，复现完整流程依赖外部存档或本机缓存。 |
| 论文 | 已有初稿 | [Markdown 初稿](../thesis/draft.md)含中英文摘要、七章正文、参考文献与两个附录，另有 [Word 版](../thesis/draft.docx)。第六章需在真人复核后更新。学校模板、字数、文献篇数与截止日期不在本次清单判定范围。 |

## 四个研究问题目前能回答到什么程度

| 问题 | 已有答案 | 解释边界 |
|---|---|---|
| RQ1 统一解析 | 入选 120 条中 0 条解析失败，SWE-agent 3,952 步，OpenHands 4,366 步。 | 规则覆盖率可以核实，人工错类与漏步情况仍待核对。 |
| RQ2 行为差异 | 两个 Agent 各自的四项过程指标在校正后均未检出显著差异。 | 样本有限，区间跨零，仍有测试频率的测量偏差。 |
| RQ3 修复位置 | SWE-agent 成功组与失败组的文件 Jaccard 中位数为 1.00 与 0.50，Hunk 重叠率为 90.0% 与 56.7%。校正 p 分别为 0.0106 和 0.0370。剔除已知截断后分别为 0.0354 和 0.0151。 | 这是最终补丁与结果的关联，不能用于因果推断或声称提前预测。 |
| RQ4 跨系统一致性 | 文件与 Hunk 对齐的效应量 δ 在 SWE-agent 为 0.436 和 0.333，在 OpenHands 为 0.300 和 0.233。OpenHands 的校正 p 为 0.2734 和 0.4202。重复编辑率的效应方向相反。 | 两种系统的对齐方向一致。一个显著、另一个不显著，不能证明系统间效应不同。 |

## 最值得复查的测量问题

[现有抽查](audit.md)已指出，OpenHands 抽查的 317 步中有 16 次环境查询被计入 103 次测试。仅在这 5 条轨迹中扣除这些查询，合并频率由 32.49% 降至 27.44%。另外，A04 第 14 步读取源码中的 Traceback 示例被标为错误。错误标记不参与六项主指标。

本次在正式样本内进一步筛查。OpenHands 的 1,478 个 test 中，有 128 个动作摘要出现版本或帮助相关字符串，分布于 58 条轨迹。其中 40 个摘要以 `python -m pytest --version` 结尾。SWE-agent 对应为 1,273 个 test、3 个命中、涉及 2 条轨迹，匹配上述结尾的有 0 个。**字符串命中仅用于定位候选步骤，不能直接认定为误分类。** 例如 A06 第 5 步查询 pytest 版本，第 6 步查看测试脚本帮助。建议核对原命令及反馈，明确纯查询的规则，再按轨迹重算测试频率和组内校正结果，与原口径并列报告。

以下只读检查可在生成本机 JSONL 后复现。它限定在正式样本中，使用解析器保存的前 500 字符。

```python
import csv
import json
import re
from pathlib import Path

with open("results/paired_60/features.csv", encoding="utf8") as f:
    sample = list(csv.DictReader(f))
for agent in ("sweagent", "openhands"):
    tests = hits = version = 0
    tasks = set()
    for row in sample:
        if row["agent"] != agent:
            continue
        task = row["instance_id"]
        path = Path("data/visible") / agent / (task + ".jsonl")
        with path.open(encoding="utf8") as events:
            for event in map(json.loads, events):
                if event["event"] != "test":
                    continue
                tests += 1
                cmd = event["command"]
                if re.search(r"--version|__version__|--help", cmd):
                    hits += 1
                    tasks.add(task)
                version += cmd.strip().endswith("python -m pytest --version")
    print(agent, tests, hits, len(tasks), version)
```

## 交付前的处理顺序

1. **先完成真人复核。** 沿用 A01–A10，对照原始轨迹，按步记录人工类别与错误判断，另查是否存在整步遗漏。记录分歧步号、依据与结论，汇总到论文 §5.1、§6.1 和附录。确认 20 条案例的原文和官方结果。仅归档必要、脱敏的复核结果。
2. **补齐复现材料。** 汇总可证实的下载异常、重试与排除记录，无法回溯的项目注明未知。整理环境说明和实验配置，后续完整运行时留存命令、版本、各阶段输出和退出状态。旧日志缺失处保留说明。
3. **再定稿。** 核查测试与错误规则，若修订则保留原结果并同步更新表图、正文与案例。表 5-1 前文提到 error，但表内缺少单列计数，建议补注 SWE-agent 159、OpenHands 448，合计 607，均不计入动作总数。最后按学院通知核对 Word 格式。

## 本次验证范围

使用 Python 3.11.9 及论文附录列出的主要依赖，22 项单元测试全部通过。在独立临时目录从本机已下载的原始轨迹、评测材料和参考补丁重跑采样、解析、对齐、校验、审计、统计和绘图。沿用仓库的复核标签与案例选择，4 份样本 CSV、5 份审计 CSV、3 份统计 CSV 在统一换行后与仓库一致，4 张 PNG 逐字节一致。核对了 Markdown 正文的主要结论与统计表。未重新联网采集、未测试全新环境安装，未逐页审阅 Word 排版，未代填任何人工意见。
