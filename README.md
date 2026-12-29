# 基于执行轨迹的仓库级代码 Agent 成功与失败行为分析

**[毕设全程梳理](docs/overview.md)** · 从两种 Agent 的修复行为比较读起，查看五个研究问题、主要结果、探索边界与收尾清单。

[关键职责、等价归并与失败信号](evidence/signal.md) · [整体职责保留与贡献](evidence/whole.md) · [断言交互演示](evidence/whole.html) · [结构化职责与删除核查](evidence/duty.md) · [补偿、收紧与独立需求](evidence/semantic.md) · [AST 自动建模与补偿量化](evidence/autosmt.md) · [跨仓库求解与证据分层](evidence/transfer.md) · [划分演示](evidence/transfer.html) · [关联断言与补偿反例](evidence/joint.md) · [上下文与语义核查](evidence/context.md) · [多类型断言与真实修改](evidence/constraints.md) · [属性核查与反例实验](evidence/probes.md) · [测试预期独立性](evidence/independence.md) · [负对照实验](evidence/independence.html) · [实际测试改动与过拟合核查](evidence/linkage.md) · [关键回归用例与补偿机制](evidence/coverage.md) · [用例替代实验](evidence/coverage.html)

[测试退化跨仓库核查](evidence/scope.md) · [回归检查交互对照](evidence/scope.html)

[同题审计首页](evidence/index.html) · [模拟答辩记录](docs/mock-defense.md)

[项目进度与论文取舍](docs/status.md) · [课题三毕业设计要求清单](docs/requirements.md)

**开题后探索**　[局部通过能否对应到提交版本？测试快照、位置演化与固定题集对照](evidence/README.md)

**开题阶段**　[开题报告 Word](thesis/proposal.docx) · [在线阅读](thesis/proposal.md) · [三分钟讲稿与答辩问答](docs/opening.md) · [离线试讲与位置演示](thesis/defense.html)

**末次编辑后的验证**　[182 条轨迹、部分成功候选和同名用例核查](review/final_checks.md)

**稳健性与创新点**　[184 题逐项剔除与规模匹配](review/robust.md) · [15 篇文献对照与答辩表述](docs/innovation-evidence.md)

**测试与修复位置**　[182 条轨迹对称核查](review/symmetric.md) · [14 份提交、184 道同题分歧](review/panel.md)

**非 Django 验证**　[256 题位置比较](review/non_django.md) · [26 条失败轨迹与测试修改](review/trace26.md)

**主实验补充**　[60 条失败评测核查与敏感性分析](review/reliability.md) · [七题补丁与失败日志分析](review/mechanisms.md) · [回归失败同题对照](review/regression_pairs.md) · [逐项测试证据](review/regression_pairs.csv)

**已暂停的探索 · 有效试错与疑似循环**　[核心结论](cycles/conclusions.md) · [研究报告](cycles/report.md) · [复现与数据索引](cycles/README.md)

新增 200 题的 600 条 OpenHands 轨迹和其中 40 题的 SWE-agent 快照轨迹。43 条出现已核实源码回返的运行中，29 条后来探索了新状态，28 条最终通过。源码回返适合提醒使用者复查先前证据，单凭回返无法判定运行已陷入无效循环。

**运行诊断与候选排序**　[研究报告](diagnostics/report.md)　[轨迹诊断台](diagnostics/console.html)　[复现与表格索引](diagnostics/README.md)

用 182 条运行的 13,139 个动作检查重复请求与代码回返，在 535 个可重建编辑步上核对完整文本。另在 359 题上评估问题描述能否改善补丁选择，并在历史双系统中加入测试反馈。本轮为独立探索，保留反例和未获支持的假设。

**代码结构、修改过程和候选选择**　[研究总览](deepening/report.md)　[过程回放研究](deepening/trajectory.md)　[候选选择研究](deepening/selection.md)　[离线交互图](deepening/view.html)　[复现与工具](deepening/README.md)

在 450 道任务上分析 3,504 份补丁，重建两套历史系统的 182 条动作序列。另核对上轮参考补丁坐标，245 题中有 7 题需要重定位。实验区分事后比较、轨迹演化和无参考答案的候选选择，仍独立于正式论文。

**位置反例与候选选择**　[研究报告](boundaries/report.md)　[结果图](boundaries/findings.svg)　[离线打分工具与复现说明](boundaries/README.md)

核查 402 份反例，追踪参考位置、函数边界和目标组与回归组的失败情况。在 359 道题上评估无参考答案的候选排序，加入仓库内置换对照，再回到原两套系统检查结果能否迁移。均为拓展实验。

**跨提交验证**　[结果与边界](validation/report.md)　[245 题离线交互图](validation/view.html)　[复现说明](validation/README.md)

新增 8 份公开提交，排除先前接触过的任务后，在 245 道八方结果齐全且成败有分歧的任务上比较修复位置。另检查函数范围、测试运行反馈、失败后重试与早期预警。材料独立于原论文主分析。

**新增探索**　[研究报告](explore/report.md)　[离线交互图](explore/lab.html)　[扩展实验复现与表格索引](explore/README.md)

在论文 60 题之外，另核对 40 道候选题，排除 9 道标签冲突题后纳入 31 对补丁。扩展组未重现原样本的全文件配对优势。新增实验只对原 120 条轨迹分析行为，未改论文主样本与统计表。

[论文深度审查报告](docs/deep-review.md) · [审查脚本](review/check.py) · [原审查清单](review/evidence_flags.csv)

已修正 14 处编辑失败漏标及 1 处外层退出码解析问题。全样本重算另检出 1 处内部检查失败，见[本轮 16 步诊断](review/corrections.csv)。第五章增加[逐仓库剔除](review/by_repository.csv)、[补丁口径对照](review/by_definition.csv)和[十二项合并校正](review/joint_holm.csv)。第六章以全部单题报告核实 60 条失败运行中 9 条仅回归组未通过。

[毕业论文初稿（Word）](thesis/draft.docx) · [在线阅读（Markdown）](thesis/draft.md)

初稿含中英文摘要、七章正文、参考文献和四个附录。首轮分析对应提交 0878e64。现已根据[模拟复核](docs/simulated-review.md)修正 6 处漏报和 1 处误报，重跑全部 120 条轨迹。封面未写入个人信息，版式待与学校模板核对。第六章分析定位接近却仍然失败的原因，并核对测试版本与断言恢复证据。表 5-3 和表 5-6 分别比较首次编辑时点与新增文件对同题排序的影响。附录 C 保留十组同题案例，附录 D 收录构造实验。已有 AI 辅助复核，真人独立审计尚未完成。

本项目分析 SWE-agent 与 OpenHands 在 SWE-bench Verified 上的公开执行轨迹。研究重点是统一事件格式、比较成功与失败轨迹的行为特征、核对修复位置，并检查两种 Agent 的表现是否一致。

## 当前进度和复现入口

[人工复核指南](docs/human-review.md) · [实验环境](ENV.md) · [集中配置](experiment.toml) · [清洗与重试记录](docs/cleaning.md) · [完整复现日志](results/reproduction/run.log)

[错误标记变化](results/reproduction/error_changes.csv)累计涉及 42 条轨迹的 63 步，标记总数从 607 增至 645，再增至 660。六项主指标及统计结论保持不变。[窄口径检验](results/statistics/narrow_tests.csv)剔除 151 次明确查询，OpenHands 测试频率中位数降至成功组 29.3%、失败组 30.8%，Holm 校正后 p = 1.0000。当前尚需本人完成 10 条随机复核与案例确认。原[审查报告](docs/progress-review.md)留作修订前基线。

按 [ENV](ENV.md) 安装后，在仓库根目录使用 PowerShell。选择其中一条执行。结果、日志和校验信息写入独立的 runs 子目录，正式结果表保持不变。

~~~powershell
# 已有本地原始材料
.\.venv-local\Scripts\python.exe src/reproduce.py
# 新电脑首次运行或补齐缺失的下载
.\.venv-local\Scripts\python.exe src/reproduce.py --download
~~~

## 轨迹审计与典型案例

[审计报告和 10 对案例](docs/audit.md) · [随机抽查结果](audit/summary.csv) · [逐步复核](audit/steps.csv) · [原始反馈摘录](audit/evidence.csv) · [官方评测计数](audit/outcomes.csv) · [来源和哈希](audit/sources.csv)

本轮为 AI 辅助复核，未代填真人意见。完成下方数据采集和解析后运行 `python src/audit.py`，即可核对并重建审计证据。已在本机生成的入口为 `data/audit/开始复核.html`。页面支持逐步判断、暂存、导出和恢复，使用前请阅读[复核指南](docs/human-review.md)。公开仓库不保存原始日志和进度。

在新电脑上完成上述缓存验证后，依次执行以下命令生成本机事件与复核页面。保留已有人工表，页面使用浏览器存储，换机前请导出 JSON。

~~~powershell
.\.venv-local\Scripts\python.exe src/analyze.py --n 60
.\.venv-local\Scripts\python.exe src/verify.py
.\.venv-local\Scripts\python.exe src/audit.py
.\.venv-local\Scripts\python.exe src/review.py
~~~

## 论文统计结果

[研究贡献与答辩准备](docs/innovation.md)另附[同题指标口径对照](review/paired_definitions.csv)，其中两种文件口径的配对结果已收入论文表 5-6。在根目录运行 `python review/paired_definitions.py` 可单独复算。

[分析报告与四幅论文图](docs/statistics.md) · [300 dpi PNG 和矢量 PDF](results/statistics/figures) · [分组描述统计](results/statistics/descriptive.csv) · [主检验及稳健性检验](results/statistics/tests.csv) · [同题配对检验](results/statistics/paired.csv)

已安装 requirements.txt 的 Python 环境可直接读取仓库内的 CSV。生成图表需要微软雅黑、思源黑体 Noto Sans CJK SC、黑体或苹方之一。无需下载原始轨迹。

```powershell
.\.venv-local\Scripts\python.exe src/study.py
.\.venv-local\Scripts\python.exe src/sensitivity.py --tables-only
.\.venv-local\Scripts\python.exe review/check.py
.\.venv-local\Scripts\python.exe src/figures.py
```

## 60 个共同任务与 120 条执行轨迹

阅读[样本与分类规则](docs/dataset.md)。两份公开提交各包含 30 条成功轨迹和 30 条失败轨迹。首批四题包含在这 60 题中，合并表格时请勿重复计数。

| 表格 | 一行代表什么 |
| --- | --- |
| [行为特征](results/paired_60/features.csv) | 一条轨迹，包括官方标签及原始文件的 SHA-256 |
| [补丁对齐](results/paired_60/alignment.csv) | 一条轨迹的最终补丁与参考补丁的比较 |
| [动作序列](results/paired_60/actions.csv) | 一次动作，去除命令、文件名与模型文本 |
| [清洗状态](results/paired_60/cleaning.csv) | 一个 Agent 在一个任务上的解析状态 |
| [排除记录](results/paired_60/exclusions.csv) | 一道因官方标签冲突被剔除的题 |

## 分阶段重建样本（会重写对应结果文件）

在项目根目录使用 Python 3.11 和 curl。以下命令适用于 Windows PowerShell。首次运行需联网，下载文件保留在本机。

```powershell
python -m venv .venv-local
.\.venv-local\Scripts\python.exe -m pip install -r requirements.txt
$env:PYTHONPATH = "src"
.\.venv-local\Scripts\python.exe -m unittest discover -s tests
.\.venv-local\Scripts\python.exe src/collect.py --n 60 --separate-swe
.\.venv-local\Scripts\python.exe src/batch.py
.\.venv-local\Scripts\python.exe src/gold.py --n 60
.\.venv-local\Scripts\python.exe src/analyze.py --n 60
.\.venv-local\Scripts\python.exe src/align.py --n 60
.\.venv-local\Scripts\python.exe src/verify.py
.\.venv-local\Scripts\python.exe src/inventory.py
.\.venv-local\Scripts\python.exe src/audit.py
.\.venv-local\Scripts\python.exe src/study.py
.\.venv-local\Scripts\python.exe src/sensitivity.py
.\.venv-local\Scripts\python.exe src/figures.py
.\.venv-local\Scripts\python.exe src/review.py
```

参数 n 是共同任务数，每个任务有两条轨迹。batch.py 专门下载 60 题的 SWE-agent 轨迹，可续传。网络中断或数据服务限流时，等进程退出并稍后重跑对应下载步骤。下载器跳过已完成的文件。仅查阅 CSV 时无需下载原始数据。

查看[字段盘点与研究计划](docs/pilot.md)、[清洗记录](results/paired_4/cleaning.csv)和[行为特征](results/paired_4/features.csv)。这是流程验证，尚未用于正式统计推断。

另见[首轮补丁对齐表](results/paired_4/alignment.csv)。复现前四题可将 collect、gold、analyze、align 的 n 改为 4，collect 去掉 --separate-swe，仅运行这四个脚本。

## 两台电脑如何接续工作

第二台电脑首次使用时，从 GitHub 项目页复制 HTTPS 地址，运行 `git clone <仓库地址>`，进入克隆后的项目目录，切到同一工作分支。

1. 开工前运行 `git status -sb`，确认分支正确且没有未保存的改动，再运行 `git pull --ff-only`。
2. 离开当前电脑前用 `git status` 检查文件，运行 `git add -- <需要同步的路径>` 和 `git diff --cached --stat`，核对提交内容。
3. 运行 `git commit -m "说明本次工作"` 和 `git push`。确认推送成功后再换电脑。

如果拉取或推送提示分支分叉，请先保留两端的修改，再解决冲突。不要强制推送。Git 只同步已经提交并推送的文件，聊天记录、未保存的编辑和本机环境不会自动同步。
