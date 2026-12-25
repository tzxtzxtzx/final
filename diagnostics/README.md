# 轨迹诊断台与离线实验

[研究报告](report.md) · [诊断台](console.html) · [最初设计](design.md)

## 用浏览器回放

在本地双击 console.html，无需服务器或账户。初始示例为 OpenHands 在 matplotlib__matplotlib-20826 上的第 97 步。点右侧线索中的第 94 步，再逐步向前播放到第 97 步，观察四次疑似回返分别指向此前哪一步。切换运行系统可以查看同题另一份记录。拖动进度条、按「回到开头」或切换任务即可重新查看。

色带只画到选中的步骤，深色底标表示有重复、逆向替换、回返或已排除的计数碰撞。请求编号只在单条轨迹内有效。「显示事后核对」展示已有的官方结论与该编辑步的重建证据。切换任务或系统会关闭此选项。归档页本身内嵌完整数据，进度条也按全长缩放，不能用于盲评。导出 JSON 只包含所选前缀的任务、系统、动作类别、错误标记、反馈摘要、请求编号和诊断信息，未导出官方结论或原始命令。

## 单独分析本地轨迹

在项目根目录的 Python 3.11 环境中运行。下例只展示前 43 个动作，适合检查一次计数碰撞。输出文件必须尚不存在。

~~~powershell
.\.venv-local\Scripts\python.exe diagnostics/dashboard.py openhands sympy__sympy-13757 data/raw/openhands/sympy__sympy-13757.json data/example-prefix.html --steps 43
~~~

支持本项目已定义源码路径的仓库和 SWE-bench 格式的任务号。第一项参数可换为 sweagent，对应含 trajectory 的 JSON 对象，openhands 对应消息数组。OpenHands 的调用标识须唯一且回复完整有序。省略 --steps 可查看全部动作。命令读取完整文件并校验配对，再按顺序取前缀。单条输出不内嵌归档标签或原文。命令不启动任何历史工具，不能连接正在运行的 Agent。要嵌入其他程序，可将按顺序完成的标准化步骤逐个送入 [monitor](signals.py)。

## 复算全部结果

使用[上轮复现说明](../deepening/README.md)准备原始缓存和上游表格，保留仓库内 console.html 作为模板。在项目根目录执行以下命令，保留 Python 断言。

~~~powershell
$env:PYTHONUTF8='1'
$env:OPENBLAS_NUM_THREADS='1'
.\.venv-local\Scripts\python.exe diagnostics/build.py
~~~

构建程序调用上轮输入校验，核对补丁、原始轨迹、基准源码和批量记录，重算本目录所有 CSV 并更新页面数据，最后运行本组测试。无需再次下载数据。若只检查本目录代码与已提交结果，可运行 `python diagnostics/test_diagnostics.py`。模拟反例、空响应、编辑分段、不同查看范围、跨文件计数、前缀一致性、输出隔离和归档统计均在测试范围内。

## 代码和数据索引

| 分析 | 程序 | 可核对的结果 |
|---|---|---|
| 逐步监测 | [signals.py](signals.py) | [动作与线索](events.csv)、[运行汇总](runs.csv) |
| 早期预测 | [early.py](early.py) | [各时点结果](forecast.csv)、[逐条概率](scores.csv)、[后续窗口](windows.csv)、[同轨迹比较](matched.csv) |
| 回返核查 | [reconstruct.py](reconstruct.py)、[ground.py](ground.py) | [文本状态](text_states.csv)、[逐步比对](revisits.csv)、[分组结果](revisit_checks.csv) |
| 问题与代码 | [relevance.py](relevance.py) | [八候选特征](batch_features.csv)、[逐题选择](selection.csv)、[规则汇总](choice_summary.csv)、[置换对照](shuffle.csv) |
| 组合模型 | [relevance.py](relevance.py) | [双系统特征](legacy_features.csv)、[模型逐题结果](model_tasks.csv)、[模型比较](models.csv) |
| 追加分析 | [followup.py](followup.py) | [首次回返](first_returns.csv)、[后续行为](after_return.csv)、[分差逐题结果](band_tasks.csv)、[候选范围汇总](bands.csv) |
| 工具与测试 | [dashboard.py](dashboard.py)、[test_diagnostics.py](test_diagnostics.py) | [离线页面](console.html) |

events 表中 step 从 1 开始。R、S、E、T、O 分别表示读查、源码编辑、其他编辑、窄口径测试类和其余操作。prior 是此前同一合格请求的步号，link 是四类原始提示的关联步，revisit 是字符计数对应步，0 代表初始状态，空值代表没有对应步。tracked 为 0 表示已无法继续追踪。trigram 为 different 时排除与对应步相同，为 unknown 时保留疑点。revisits 表中 text 为重建文本判断，revisited 为结构计数判断，两者的等价条件不同。
