# 跨提交验证的复现入口

[主要结果与论文取舍](report.md)　[离线交互图](view.html)　[分析方案](design.md)

在仓库根目录使用 [项目环境](../ENV.md)。HTML 自带所需的 245 道任务得分，下载单个文件即可离线使用。点击方块、选择任务或按仓库筛选。正式研究的一键复现仍独立运行。

## 输入与重建

需要原研究的 data/tasks.xml、data/oracle/openhands/results.json、data/raw 和 data/visible，以及仓库内的 experiment.toml、results/paired_60 和 explore/manifest.csv。准备步骤见[前一轮说明](../explore/README.md)。扩展候选只读此前公开清单，无须重下该轮原始补丁。运行时保留 Python 断言。网络采集需要 curl。

~~~powershell
.\.venv-local\Scripts\python.exe validation/acquire.py
.\.venv-local\Scripts\python.exe validation/functions_sample.py
.\.venv-local\Scripts\python.exe validation/build.py
~~~

前两条命令只补缺失的本地缓存，最后一条离线重建 CSV、核对 14 项测试并更新 view.html 的内嵌数据。保留原有 HTML 作为模板。脚本不应用补丁，不导入下载的项目，也不运行历史命令。

- [八份提交](models.csv)依次从 [官方实验存档](https://github.com/SWE-bench/experiments)获取 results/results.json 和元数据，从该存档的公开 S3 目录获取预测及抽查日志。Qwen 的 GitHub 目录日期后为下划线，S3 为连字符。参考行从 [Verified 测试集](https://huggingface.co/datasets/princeton-nlp/SWE-bench_Verified)按 50 题一页读取。具体 URL 由 [acquire.py](acquire.py) 的 urls 函数构造。
- [226 项分析输入](inputs.csv)含 10 页参考记录、24 份提交材料、96 份单题报告和 96 份日志补丁。另有 [80 个基准源码校验值](code_inputs.csv)，下载地址由 [functions_sample.py](functions_sample.py) 从任务所在仓库、基准提交号和参考文件路径构造。缓存仅放在 data/validation。上游动态内容有变动时校验会失败，先检查变更来源，不要直接替换清单。
- [validate.py](validate.py) 使用原项目的补丁位置定义，按任务内各方均值判断方向，使用分数精确比较。[controls.py](controls.py) 生成条件子集、指标直接对照和双向固定效应。重抽样种子 20261226。主表仅两行给出 p 值，其余对照用于探索。matched.csv 中每一行是一题在一个方案下的一项指标。
- [behavior.py](behavior.py) 仅读取原 120 条轨迹计算早期特征，后连接官方标签。命令由轨迹内编号表示，完整反馈未写入公开表。AUC 同时提供折外合并值与折内按正负配对数加权值。单一成败的测试折不参与折内 AUC，Brier 分数保留所有可用运行。
- [test_validation.py](test_validation.py) 单独运行需要现有结果表。原有 41 项与上一轮 13 项测试分别按原说明执行。研究代码不修改原论文和原实验结果。
