# 数据筛选与清洗记录

## 从候选任务到统计样本

| 阶段 | 数量与处理 | 可追溯依据 |
|---|---|---|
| 轨迹索引 | OpenHands 500 个任务编号 | 本地 data/tasks.xml |
| 可抽样池 | 剔除 OpenHands 的 no_logs 任务 psf__requests-1142 后为 499 题 | 两个提交的 results.json |
| 分层初取 | 四种成败组合各 15 题，合计 60 题 | [抽样代码](../src/collect.py)与[配置](../experiment.toml) |
| 逐题核对 | 两题的 SWE-agent 单题结果与清单冲突，整对排除。按原序补入 sphinx-doc__sphinx-8551 和 django__django-14122 | [排除表](../results/paired_60/exclusions.csv) |
| 最终样本 | 60 题共 120 条，全部解析成功。早期四题已包括在内 | [解析状态](../results/paired_60/cleaning.csv) |
| 稳健性 | 3 条 SWE-agent 费用截断保留在主分析，单独重算时去除。OpenHands 60 条均未知 | [特征表](../results/paired_60/features.csv) |

本轮从缓存校验 [423 份输入](../results/paired_60/inputs.csv)，包括 1 份索引、2 份汇总、60 份参考数据，以及各 120 份轨迹、单题报告和最终补丁。未发现缺失、空文件或 JSON 损坏。对齐、成败交叉核对及解析失败均为 0。该结论只适用于本次留存的入选输入。若上游更新，先确认任务编号与各项校验值差异，再决定是否重建基线。索引的非研究元数据改变也可能导致哈希不同。

## 下载异常和后续处理

[历史采集明细](../results/reproduction/collection_history.csv)按日志文件名和原行号整理 889 行成功或异常记录。仅保留可追溯字段，不公开堆栈和本机路径。一次请求可能留下多行，多次运行可能命中本机缓存。以下次数为日志行数，不能当作失败任务数。

| 来源 | 可确认的现象 | 后续证据 |
|---|---|---|
| collect.log、replacements.log | 各 300 条 OK，分别对应初选和补选阶段 | 包括 OpenHands 轨迹、双侧报告和最终补丁。两批有重叠 |
| batch.log | 4 条成功、21 次超时、16 次写入失败、1 次分块长度异常 | 长度异常定位到 django__django-13794，resume.log 中该题成功。其余并发错误无法逐条对应任务，记 unknown |
| resume.log | 60 条成功 | 重跑或复用已下载文件，最终样本另按哈希和 JSON 校验 |
| gold.log | 57 条成功、9 条 HTTP 429 及一条关联 django__django-11141 的退出码 22 异常 | 9 条请求的单题归属未知，不能全部算在同一题。gold2.log 和 references.log 均含该题成功记录 |
| gold2.log、references.log | 各 60 条成功 | 对最终 60 份参考补丁重新校验实例号和基准版本 |

早期日志没有保留每次请求的时间与完整重试链，无法事后补造。新运行通过 [复现入口](../src/reproduce.py)保留阶段命令、输出、退出状态、配置及校验值。发现输入异常时保留失败现场和清单，停止分析，在独立缓存重新获取问题文件并复核后再运行。不要覆盖原始材料。
