# 主实验分步复现与换机说明

[返回项目首页](../README.md) · [按论文结论查代码与结果](evidence-map.md)

命令均在仓库根目录执行。主实验缓存验证写入独立目录。单独执行生成脚本会覆盖对应结果表，请先保存本地更改。

## 主实验缓存验证

[人工复核指南](human-review.md) · [实验环境](../ENV.md) · [集中配置](../experiment.toml) · [清洗与重试记录](cleaning.md) · [完整复现日志](../results/reproduction/run.log)

[错误标记变化](../results/reproduction/error_changes.csv)累计涉及 42 条轨迹的 63 步，标记总数从 607 增至 645，再增至 660。六项主指标及统计结论保持不变。[窄口径检验](../results/statistics/narrow_tests.csv)剔除 151 次明确查询，OpenHands 测试频率中位数降至成功组 29.3%、失败组 30.8%，Holm 校正后 p = 1.0000。当前尚需本人完成 10 条随机复核与案例确认。原[审查报告](progress-review.md)留作修订前基线。

按 [ENV](../ENV.md) 安装后，在仓库根目录使用 PowerShell。选择其中一条执行。结果、日志和校验信息写入独立的 runs 子目录，正式结果表保持不变。

~~~powershell
# 已有本地原始材料
.\.venv-local\Scripts\python.exe src/reproduce.py
# 新电脑首次运行或补齐缺失的下载
.\.venv-local\Scripts\python.exe src/reproduce.py --download
~~~

## 轨迹审计与典型案例

[审计报告和 10 对案例](audit.md) · [随机抽查结果](../audit/summary.csv) · [逐步复核](../audit/steps.csv) · [原始反馈摘录](../audit/evidence.csv) · [官方评测计数](../audit/outcomes.csv) · [来源和哈希](../audit/sources.csv)

已有记录为 AI 辅助复核，未代填真人意见。完成下方数据采集和解析后运行 `python src/audit.py`，即可核对并重建审计证据。生成后的本地入口为 `data/audit/开始复核.html`。页面支持逐步判断、暂存、导出和恢复，使用前请阅读[复核指南](human-review.md)。公开仓库不保存原始日志和进度。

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
