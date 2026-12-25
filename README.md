# 基于执行轨迹的仓库级代码 Agent 成功与失败行为分析

[课题三毕业设计要求清单](docs/requirements.md)

[毕业论文初稿（Word）](thesis/draft.docx) · [在线阅读（Markdown）](thesis/draft.md)

初稿含中英文摘要、七章正文、参考文献和两个附录。实验与复核材料对应提交 0878e64。封面未写入个人信息，版式待与学校模板核对。第六章按 AI 辅助复核报告，真人独立审计尚未完成。

本项目分析 SWE-agent 与 OpenHands 在 SWE-bench Verified 上的公开执行轨迹。研究重点是统一事件格式、比较成功与失败轨迹的行为特征、核对修复位置，并检查两种 Agent 的表现是否一致。

## 轨迹审计与典型案例

[审计报告和 10 对案例](docs/audit.md) · [随机抽查结果](audit/summary.csv) · [逐步复核](audit/steps.csv) · [原始反馈摘录](audit/evidence.csv) · [官方评测计数](audit/outcomes.csv) · [来源和哈希](audit/sources.csv)

本轮为 AI 辅助复核，未代填真人意见。完成下方数据采集和解析后运行 `python src/audit.py`，即可核对并重建审计证据。本地 data/audit/ 中另有 10 份待填的人工复核表和 20 份案例反馈文件。公开仓库不保存完整原始日志。

## 论文统计结果

[分析报告与四幅论文图](docs/statistics.md) · [300 dpi PNG 和矢量 PDF](results/statistics/figures) · [分组描述统计](results/statistics/descriptive.csv) · [主检验及稳健性检验](results/statistics/tests.csv) · [同题配对检验](results/statistics/paired.csv)

已安装 requirements.txt 的 Python 环境可直接读取仓库内的 CSV。生成图表需要微软雅黑、思源黑体 Noto Sans CJK SC、黑体或苹方之一。无需下载原始轨迹。

```powershell
.\.venv-local\Scripts\python.exe src/study.py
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

## 复现完整样本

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
```

参数 n 是共同任务数，每个任务有两条轨迹。batch.py 专门下载 60 题的 SWE-agent 轨迹，可续传。网络中断或数据服务限流时，等进程退出并稍后重跑对应下载步骤。下载器跳过已完成的文件。仅查阅 CSV 时无需下载原始数据。

查看[字段盘点与研究计划](docs/pilot.md)、[清洗记录](results/paired_4/cleaning.csv)和[行为特征](results/paired_4/features.csv)。这是流程验证，尚未用于正式统计推断。

另见[首轮补丁对齐表](results/paired_4/alignment.csv)。复现前四题可将 collect、gold、analyze、align 的 n 改为 4，collect 去掉 --separate-swe，跳过 batch 和 verify。

## 两台电脑如何接续工作

第二台电脑首次使用时，从 GitHub 项目页复制 HTTPS 地址，运行 `git clone <仓库地址>`，进入克隆后的项目目录，切到同一工作分支。

1. 开工前运行 `git status -sb`，确认分支正确且没有未保存的改动，再运行 `git pull --ff-only`。
2. 离开当前电脑前用 `git status` 检查文件，运行 `git add -- <需要同步的路径>` 和 `git diff --cached --stat`，核对提交内容。
3. 运行 `git commit -m "说明本次工作"` 和 `git push`。确认推送成功后再换电脑。

如果拉取或推送提示分支分叉，请先保留两端的修改，再解决冲突。不要强制推送。Git 只同步已经提交并推送的文件，聊天记录、未保存的编辑和本机环境不会自动同步。
