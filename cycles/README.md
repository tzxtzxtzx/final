# 回返与试错研究复现指南

[结果报告](report.md) · [离线案例页](lab.html) · [首轮计划](design.md) · [第二批前记录的修订](revision.md)

## 查看和核查

双击 lab.html，默认案例是 sphinx-doc__sphinx-9673。先比较第 50、52、56 步的同一请求，再看第 54、55 步的其他编辑提示。取消「仅看首次回返附近」可展开全部源码编辑、测试和其他编辑。点上方分类可切换案例组。此页已使用后续编辑与结果，适合事后核查。它只嵌入数值、类别和公开题号。

若要只查看 V3 在指定步以前能找出的失败记录，用仓库根目录的 Python 3.11 环境运行以下命令。它读取已归档的动作表，输出前缀内的回返步、对应步、候选失败数、推荐复查的请求编号和先前失败步。没有尚待复查的明确失败时请求编号为空。命令不读取官方结果进行提醒。

~~~powershell
.\.venv-local\Scripts\python.exe cycles/recall.py --show oh_kimi django__django-16032 --steps 71
~~~

## 离线复算

沿用[上轮数据准备](../diagnostics/README.md)，保留 lab.html 作为模板。原始文件位于忽略目录 data 下。缓存已齐时，在项目根目录执行以下命令即可重算本轮所有表和离线页面，并运行本组测试。

~~~powershell
$env:PYTHONUTF8='1'
$env:OPENBLAS_NUM_THREADS='1'
.\.venv-local\Scripts\python.exe cycles/build.py
~~~

使用 [输入清单](inputs.csv) 核验字节数和 SHA-256。保留断言，避免用 Python 的优化模式跳过检查。需要上轮的原始数据缓存和 Git 中的派生表。归档网页与 CSV 可直接查看，无需原始文件。实验仅将历史轨迹、源码和补丁作为文本，不导入评测项目，不执行轨迹中记录的命令。

## 补齐本轮公共缓存

在前述上游数据齐备后按顺序执行。下载支持跳过完整文件。网络超时可原样重试。快照补齐使用本轮输入清单中的文件尺寸与摘要，按字节区间分段下载。

~~~powershell
.\.venv-local\Scripts\python.exe cycles/archive.py oh 200
.\.venv-local\Scripts\python.exe cycles/archive.py logs 200
.\.venv-local\Scripts\python.exe cycles/material.py
.\.venv-local\Scripts\python.exe cycles/snapshots.py 40 --repair
.\.venv-local\Scripts\python.exe cycles/build.py
~~~

[归档脚本](archive.py)根据[两份历史提交标识](../experiment.toml)和[新增模型表](../validation/models.csv)定位公开的 SWE-bench Verified 轨迹。OpenHands 的 Sonnet 组另取逐题提交补丁和评测报告。Kimi 与 GPT-5 从上游缓存的批量预测中取候选，结果取各提交汇总。SWE-agent 依据归档的逐步 Git 差异快照和提交汇总。基准源码按各题 base_commit 获取，优先复用已有缓存。实验未上传源码、工具参数、测试输出或个人评注。

## 分析索引

| 核查目的 | 程序 | 结果 |
|---|---|---|
| 抽样、输入、排除 | [材料](material.py)、[快照](snapshots.py)、[核验](grounding.py) | [运行表](runs.csv)、[动作](steps.csv)、[编辑对照](edits.csv) |
| 检测器迁移 | [旧规则](../diagnostics/signals.py)、[新版与消融](variants.py)、[稳健性](robustness.py) | [检出情况](accuracy.csv)、[聚类区间](intervals.csv)、[逐仓库剔除](omit_repository.csv) |
| 合成反例 | [生成规则](pressure.py) | [压力测试](stress.csv) |
| 运行级检验与重复片段 | [重复扫描](periods.py) | [按运行核对](per_run.csv)、[重复片段](blocks.csv)、[提醒时点](block_policies.csv) |
| 原规则的回返与后续行为 | [分析](episodes.py) | [逐次](episodes.csv)、[窗口](outcomes.csv)、[线索差异](contrasts.csv)、[提醒](policies.csv) |
| V3 的追加分析 | [分析](episodes.py) | [逐次](revised_episodes.csv)、[窗口](revised_outcomes.csv)、[线索差异](revised_contrasts.csv)、[提醒](revised_policies.csv) |
| 独立于是否报警的文本路径 | [状态序列](paths.py) | [逐次回返](exact_paths.csv)、[汇总](path_summary.csv) |
| 同一请求复测 | [相邻复测](retries.py) | [覆盖](retry_flow.csv)、[逐对](retries.csv)、[汇总](retry_summary.csv)、[比较](retry_contrasts.csv)、[失败提醒](retry_alerts.csv) |
| 检查测试条件 | [证据分级](evidence.py) | [逐次重复](repeated_tests.csv)、[测试条件](test_context.csv)、[额外输出标记](printed_warnings.csv)、[逐例分级](evidence.csv)、[分级汇总](evidence_summary.csv) |
| 失败记忆与案例展示 | [前缀提醒](recall.py)、[页面生成](lab.py) | [逐次建议](reminders.csv)、[后续复用](recall_summary.csv)、[核查页](lab.html) |

## 读表时需要区分的口径

- 同一个公开任务可能有多份运行，用 agent 和 instance_id 联合定位。openhands 是原 Sonnet 配置，oh_kimi 和 oh_gpt5 是另两份 OpenHands 提交。first、second 是两批 OpenHands，snapshot 是 SWE-agent。development 是旧的 182 条，new 是本轮新增。step 从 1 开始，锚点 0 表示起始状态，空值表示没有对应记录。
- edits 中 reference 为空表示无对照。check 为 match 表示回显中可见的连续编号行一致，absent 表示片段不足，snapshot 表示基于差异快照。tracked 为 V1 是否仍在追踪。v2、v3、v4 是候选历史步号，track2、track3、track4 是是否仍在追踪。accuracy 中 uncertain 表示提示缺少核验依据。inverse 本身不依赖字符追踪，其 tracked 仅列出同期原算法覆盖。
- episodes 中 online 使用历史流识别，checked 只保留锚点正确且有完整对照的提示，后续状态用独立重建判断。window 为 end 时一直看到运行末尾。complete 要求后续窗口足长。progress 指进入未见状态或在本次回返前的失败请求上观察到通过，loop 要求再次回到本次状态、没有该进展且期间没有未追踪的源码编辑。other 为其余。相关列只是行为筛查。
- path_summary 的 first 每条有回返的轨迹取一次，all 可含同一运行的多次回返。closed 是重复旧转换且后续无新状态、无区间失败请求的通过。evidence 的互斥分级在此基础上另检查回返后做过什么。分级不使用 resolved。
- retries 的 first 取每条轨迹第一次符合条件的相邻同请求复测。strict_first 再排除中间有其他编辑或其他测试的情况。recovered 是紧接着的同请求明确通过。later_pass 是这次复测之后同请求还出现过通过。测试请求相同不能保证脚本相同。
- policies 和 retry_alerts 每条运行每种策略最多触发一次，steps 或 remaining 是历史上实际继续发生的步数。没有真实拦截，不能当作节省量。
- steps 中 request、reply 只在一条运行内编号，reply 为 0 表示空反馈。blocks 扫描长度为 1 至 12 的相邻重复片段，允许重叠。block_policies 的 extra 是首次触发后仍按该周期连续重复的步数，persists 要求再持续完整一轮，terminal_more 还要求一直延续到最后。
