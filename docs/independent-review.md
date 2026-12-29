# 毕设独立审查意见

审查基线为 `75964a1`。依据仓库内的[课题要求](requirements.md)和[论文初稿](../thesis/draft.md)，按能否复算、证据能否支撑表述、是否满足交付条件分别判断。以下属于技术审查，不计入人工抽查。

**主实验已完成，论文可以送导师审阅。正式交付还缺真人复核和定稿核验。** 目前最值得投入的工作是把已有反例写到对应结论旁边。建议冻结新增实验，除非人工复核发现会影响结果的问题。

## 验收情况

| 项目 | 核查结果 | 判断 |
|---|---|---|
| 数据与解析 | 60 道共同任务，120 条可解析轨迹，四组各 30 条。8,318 步中 27 步归入 other，约 0.32%。计入辅助动作合计约 4.23% | 达到样本量和分类覆盖要求。成功比例由抽样设计决定 |
| 行为与补丁 | [主检验](../results/statistics/tests.csv)含六项指标、效应量、区间和校正结果。两套系统的四项过程指标均未检出显著差异。SWE-agent 的文件与代码块指标在系统内校正后显著 | 可回答原四问。排除 Django 后两项均不显著，OpenHands 截断状态未知 |
| 复核与案例 | 本地复核页与当前原始输入生成的数据一致。随机抽查 10 条共 648 步，另有成功和失败各 10 个案例、40 段证据。两组重合 5 条运行，合计 25 条不同运行 | 能确认 AI 复核和案例材料。未见可验收的真人结果，无法从仓库判断浏览器中是否有未导出的进度 |
| 论文与展示 | 七章初稿、开题报告、三份附录和八页开题演示已具备 | 学院版式、引用原文、最终答辩时长及成稿一致性尚需核对 |

## 三处值得写进答辩的观察

### 1. 首次编辑更早，能说明什么

从[动作表](../results/paired_60/actions.csv)逐题重算，60 题中，SWE-agent 的首次编辑相对位置有 **56 题更早、1 题相同、3 题更晚**。改用绝对步号，仍有 58 题更早。即便只看 OpenHands 成功、SWE-agent 失败的 15 题，SWE-agent 仍有 13 题相对位置更早。

这是按系统比较同一道题。第 5.2 节做的是在每个系统内比较成功与失败。两种结果可以同时成立。[逐轨迹记录](../review/run_checks.csv)中 120 次首次编辑有 119 次创建文件。建议在第 5.2 节用一两句话说明，首次编辑能反映这两份提交在何时开始写文件，无法直接衡量找到缺陷源码的速度。上述比较为事后描述，未新增显著性检验。

### 2. 同题文件对齐的结论对新增文件很敏感

第 5.4 节报告了第一行，第 5.5 节给出的新增文件分析按系统分组。读者还需要看到**固定同一批 30 道成败分歧题**后的对照。

| 文件集合口径 | 成功方更高 | 更低 | 相同 | 各方案内六项 Holm 校正 p |
|---|---|---|---|---|
| 全部文件 | 18 | 4 | 8 | 0.0261 |
| 排除新增文件 | 8 | 7 | 15 | 1.0000 |

[逐题明细](../review/paired_changes.csv)中，原先成功方较高的 18 题有 6 题变平、4 题反转。[方案对照](../review/paired_definitions.csv)与[示例](innovation.md)均已在库。建议把两行并列放在第 5.4 节，答辩用 Django 15563 展示分母如何改变排序。两种口径没有改变实际提交或官方结果，也没有检验两种效应之差。不能据此建议 Agent 少写文件。

扩展分析换成了实际修改位置覆盖率。逐参考文件匹配位置数量后，122 题平均差为 +16.72 个百分点。再匹配总增删行数，24 题中有 17 题持平，平均差的区间跨零。这个[规模对照](../review/robust.md)值得保留，但不能当成对原文件 Jaccard 结论的独立重复验证。

### 3. 局部通过的证据有两层限制

60 条官方失败记录中有 9 条通过全部目标测试却有回归失败。它们涉及 8 题，其中 7 题有同题成功对照。按[回归核查](../review/regression_pairs.md)和论文第 6.3 节，部分记录涉及网络或跳过，不能全部归因于补丁破坏了已有功能。

另一批 60 题中，49 题提供 278 次可比通过。按[调用表](../evidence/replicate_calls.csv)核算，规则改变判断的 48 次调用集中在 12 题。误收从 28 降至 2，漏收从 5 升至 27。[按题统计](../evidence/replicate_metrics.csv)为 5 题改善、4 题恶化、40 题不变，平均改善 0.38 个百分点，95% 区间为 −2.88 至 3.41。建议把 RQ5 放在原四问之后，用一个具体案例解释为什么要回查版本和断言。构造实验、求解器和贡献分配留作备查。

## 收尾顺序

1. 按[复核指南](human-review.md)记录真人初判、轨迹结论和案例核对结果。保留分歧、存疑及修订依据，公开匿名汇总。已用于修订规则的样本可以查错，不能据此估计新任务上的准确率。
2. 将复核结果同步到第 4.2、6.1、7.3 节及附录。若改了规则，保留修订前后数字，重跑受影响的表图。第 5.4 节补入同题敏感性对照。
3. 对照中英文摘要、开题稿和演示逐项核对分母。把主实验、扩展分析和历史实跑各自的输入、命令、表名列到附录 A。定稿时逐条核引文、套用学院模板并检查最终导出件。

## 本次核验范围与复算

在项目根目录，使用项目 Python 环境运行以下命令。

~~~powershell
python src/reproduce.py
python review/verify_robust.py
python review/test_final_checks.py
python -m unittest discover -s evidence -p test_replication.py -v
~~~

主流程 41 项测试通过，423 份缓存输入检查通过。23 份 CSV 和 4 张 PNG 与基线一致，4 份 PDF 只核实生成。另从已存表复算 2,537 份补丁的 122 个匹配对照、8 个系数及 25 次剔除，两个补充测试组各 4 项通过。没有重新联网采集、执行历史补丁、全面重跑探索目录或逐篇核对外部文献。主流程的复现结论只覆盖其实际生成的产物。

以下只读代码从动作级记录复算第一项观察，使用原始步号与总步数的精确分数比较。

~~~python
import csv
from fractions import Fraction

def rows(name):
    with open(f"results/paired_60/{name}.csv", encoding="utf8") as f:
        yield from csv.DictReader(f)

first, length = {}, {}
for row in rows("actions"):
    key = row["instance_id"], row["agent"]
    length[key] = int(row["step"])
    if row["event"] == "edit":
        first.setdefault(key, length[key])

won = {(r["instance_id"], r["agent"]): r["resolved"] == "True"
       for r in rows("features")}
tasks = {task for task, agent in won}
pairs = [((t, "sweagent"), (t, "openhands")) for t in tasks]
relative = {k: Fraction(first[k], length[k]) for k in won}

def counts(values, pairs):
    diffs = [values[a] - values[b] for a, b in pairs]
    return sum(x < 0 for x in diffs), diffs.count(0), sum(x > 0 for x in diffs)

print(counts(relative, pairs), counts(first, pairs))
print(counts(relative, [(a, b) for a, b in pairs if won[b] and not won[a]]))
~~~
