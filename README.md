# 基于执行轨迹的仓库级代码 Agent 成功与失败行为分析

本项目分析 SWE-agent 与 OpenHands 在 SWE-bench Verified 上的公开执行轨迹。研究重点是统一事件格式、比较成功与失败轨迹的行为特征、核对修复位置，并检查两种 Agent 的表现是否一致。

## 复现第一轮配对试验

在项目根目录使用 Python 3.11 和 curl。以下命令适用于 Windows PowerShell。首次运行需联网，下载文件保留在本机。

```powershell
python -m venv .venv-local
.\.venv-local\Scripts\python.exe -m pip install -r requirements.txt
$env:PYTHONPATH = "src"
.\.venv-local\Scripts\python.exe -m unittest discover -s tests
.\.venv-local\Scripts\python.exe src/collect.py --n 4
.\.venv-local\Scripts\python.exe src/analyze.py --n 4
.\.venv-local\Scripts\python.exe src/gold.py
.\.venv-local\Scripts\python.exe src/align.py
```

参数 n 是共同任务数，每个任务有两条轨迹。若大文件下载超时，可在原进程退出后运行 `python src/ranges.py` 分段补齐前四个任务的 SWE-agent 轨迹，再重跑采集。下载器跳过已完成的文件。

查看[字段盘点与研究计划](docs/pilot.md)、[清洗记录](results/paired_4/cleaning.csv)和[行为特征](results/paired_4/features.csv)。这是流程验证，尚未用于正式统计推断。

另见[补丁对齐表](results/paired_4/alignment.csv)。标准补丁下载及对齐脚本目前限定为首批四个任务。

## 两台电脑如何接续工作

第二台电脑首次使用时，从 GitHub 项目页复制 HTTPS 地址，运行 `git clone <仓库地址>`，进入克隆后的项目目录，切到同一工作分支。

1. 开工前运行 `git status -sb`，确认分支正确且没有未保存的改动，再运行 `git pull --ff-only`。
2. 离开当前电脑前用 `git status` 检查文件，运行 `git add -- <需要同步的路径>` 和 `git diff --cached --stat`，核对提交内容。
3. 运行 `git commit -m "说明本次工作"` 和 `git push`。确认推送成功后再换电脑。

如果拉取或推送提示分支分叉，请先保留两端的修改，再解决冲突。不要强制推送。Git 只同步已经提交并推送的文件，聊天记录、未保存的编辑和本机环境不会自动同步。
