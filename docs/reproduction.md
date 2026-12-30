# 论文复现入口与换机说明

## 按核对目标选择起点

在仓库根目录使用 Python 3.11。仅核对归档时运行 `python -B src/check_evidence.py`，应看到 C01 至 C12 各组均为 OK。该检查对照已有表格，不执行 Agent 或仓库测试，也不代替[人工复核](review-results.md)。需要生成文件时先按[环境说明](../ENV.md)安装依赖，建议在干净副本中操作，生成脚本可能覆盖同名文件。

| 目标 | 输入与操作 | 验收与边界 |
|---|---|---|
| 一、重新绘图 | 使用仓库内的统计表及中文字体，运行 `python src/figures.py` 和 `python src/core_figures.py` | 核对[图 5-1 至 5-4](../results/statistics/figures)与[其余八图](core-figures.md)。字体变化可能改变排版 |
| 二、复算统计 | 使用已归档的特征和对齐表，按顺序运行 `python src/study.py`、`python src/sensitivity.py --tables-only`、`python review/check.py` | 对照表 5-4、5-7 和[十二项合并校正](../review/joint_holm.csv)。SWE-agent 文件和代码块的合并校正 p 分别为 0.0211、0.0815 |
| 三、从原始轨迹重建 | 需本地原始缓存，缺失时需联网。按下节选择 reproduce.py 命令 | 查看 runs 下本次日志和校验结果，对照[既有日志](../results/reproduction/run.log)。主样本为 60 题、120 条轨迹、8,318 步。不含多提交扩展和局部对照 |
| 四、核查局部对照 | 仅查 Django 15695 时，在[归档表](../evidence/ast_probe.csv)对照 B、C 的 agent 与 ref 行。重建执行环境另见[专用说明](../evidence/ast_reproduce.md) | 仅 C 的 agent 失败。实际重跑需要额外补丁缓存、基线源码、依赖包和 Linux Docker，不能用归档核对替代执行 |

### 关键扩展结果

- 表 5-6 用 `python review/paired_definitions.py` 重建。成功方文件对齐度较高的题数从 18 变为 8。
- 表 5-8 用 `python review/verify_robust.py` 校验现有匹配结果。逐文件匹配有 122 题，联合匹配有 24 题。重新生成匹配表还需[多提交材料](../review/panel.md)和 `python review/robust.py`。
- 表 6-3 对照[留出报告](../evidence/replication.md)和[汇总表](../evidence/replicate_metrics.csv)。49 题的 278 次通过按调用统计误收和漏收，误判率则先在题内计算再按题等权，差值按仅查源码减去兼查测试编辑计算。

[返回项目首页](../README.md) · [按论文结论查代码与结果](evidence-map.md)

命令均在仓库根目录执行。主实验缓存验证写入独立目录。单独执行生成脚本会覆盖对应结果表，请先保存本地更改。

## 主实验缓存验证

[人工复核指南](human-review.md) · [实验环境](../ENV.md) · [集中配置](../experiment.toml) · [清洗与重试记录](cleaning.md) · [完整复现日志](../results/reproduction/run.log)

[错误标记变化](../results/reproduction/error_changes.csv)累计涉及 42 条轨迹的 63 步，标记总数从 607 增至 645，再增至 660。六项主指标及统计结论保持不变。[窄口径检验](../results/statistics/narrow_tests.csv)剔除 151 次明确查询，OpenHands 测试频率中位数降至成功组 29.3%、失败组 30.8%，Holm 校正后 p = 1.0000。已完成人工页面判断，原始记录完整性及四条存疑案例仍待本人确认。原[审查报告](progress-review.md)留作修订前基线。

按 [ENV](../ENV.md) 安装后，在仓库根目录使用 PowerShell。选择其中一条执行。结果、日志和校验信息写入独立的 runs 子目录，正式结果表保持不变。

~~~powershell
# 已有本地原始材料
.\.venv-local\Scripts\python.exe src/reproduce.py
# 新电脑首次运行或补齐缺失的下载
.\.venv-local\Scripts\python.exe src/reproduce.py --download
~~~

## 轨迹审计与典型案例

[审计报告和 10 对案例](audit.md) · [随机抽查结果](../audit/summary.csv) · [逐步复核](../audit/steps.csv) · [原始反馈摘录](../audit/evidence.csv) · [官方评测计数](../audit/outcomes.csv) · [来源和哈希](../audit/sources.csv)

早期 AI 辅助记录与[匿名人工结果](review-results.md)分开保存。完成下方数据采集和解析后运行 `python src/audit.py`，即可核对并重建审计证据。生成后的本地入口为 `data/audit/开始复核.html`。页面支持逐步判断、暂存、导出和恢复，使用前请阅读[复核指南](human-review.md)。公开仓库不保存原始日志和进度。

在新电脑上完成上述缓存验证后，依次执行以下命令生成本机事件与复核页面。保留已有人工表，页面使用浏览器存储，换机前请导出 JSON。

~~~powershell
.\.venv-local\Scripts\python.exe src/analyze.py --n 60
.\.venv-local\Scripts\python.exe src/verify.py
.\.venv-local\Scripts\python.exe src/audit.py
.\.venv-local\Scripts\python.exe src/review.py
~~~

## 论文统计结果

[研究贡献与答辩准备](innovation.md)另附[同题指标口径对照](../review/paired_definitions.csv)，其中两种文件口径的配对结果已收入论文表 5-6。在根目录运行 `python review/paired_definitions.py` 可单独复算。

[分析报告与四幅论文图](statistics.md) · [300 dpi PNG 和矢量 PDF](../results/statistics/figures) · [分组描述统计](../results/statistics/descriptive.csv) · [主检验及稳健性检验](../results/statistics/tests.csv) · [同题配对检验](../results/statistics/paired.csv)

已安装 requirements.txt 的 Python 环境可直接读取仓库内的 CSV。生成图表需要微软雅黑、思源黑体 Noto Sans CJK SC、黑体或苹方之一。无需下载原始轨迹。

```powershell
.\.venv-local\Scripts\python.exe src/study.py
.\.venv-local\Scripts\python.exe src/sensitivity.py --tables-only
.\.venv-local\Scripts\python.exe review/check.py
.\.venv-local\Scripts\python.exe src/figures.py
```

## 60 个共同任务与 120 条执行轨迹

阅读[样本与分类规则](dataset.md)。两份公开提交各包含 30 条成功轨迹和 30 条失败轨迹。首批四题包含在这 60 题中，合并表格时请勿重复计数。

| 表格 | 一行代表什么 |
| --- | --- |
| [行为特征](../results/paired_60/features.csv) | 一条轨迹，包括官方标签及原始文件的 SHA-256 |
| [补丁对齐](../results/paired_60/alignment.csv) | 一条轨迹的最终补丁与参考补丁的比较 |
| [动作序列](../results/paired_60/actions.csv) | 一次动作，去除命令、文件名与模型文本 |
| [清洗状态](../results/paired_60/cleaning.csv) | 一个 Agent 在一个任务上的解析状态 |
| [排除记录](../results/paired_60/exclusions.csv) | 一道因官方标签冲突被剔除的题 |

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

查看[字段盘点与研究计划](pilot.md)、[清洗记录](../results/paired_4/cleaning.csv)和[行为特征](../results/paired_4/features.csv)。这是流程验证，尚未用于正式统计推断。

另见[首轮补丁对齐表](../results/paired_4/alignment.csv)。复现前四题可将 collect、gold、analyze、align 的 n 改为 4，collect 去掉 --separate-swe，仅运行这四个脚本。

## 两台电脑如何接续工作

第二台电脑首次使用时，从 GitHub 项目页复制 HTTPS 地址，运行 `git clone <仓库地址>`，进入克隆后的项目目录，切到同一工作分支。

1. 开工前运行 `git status -sb`，确认分支正确且没有未保存的改动，再运行 `git pull --ff-only`。
2. 离开当前电脑前用 `git status` 检查文件，运行 `git add -- <需要同步的路径>` 和 `git diff --cached --stat`，核对提交内容。
3. 运行 `git commit -m "说明本次工作"` 和 `git push`。确认推送成功后再换电脑。

如果拉取或推送提示分支分叉，请先保留两端的修改，再解决冲突。不要强制推送。Git 只同步已经提交并推送的文件，聊天记录、未保存的编辑和本机环境不会自动同步。
