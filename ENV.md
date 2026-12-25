# 实验环境与复现范围

本轮在 Windows x64、PowerShell、Python 3.11.9 和 curl 8.23.0 下运行。统计与绘图依赖的确切版本见 [requirements.txt](requirements.txt)。推荐安装微软雅黑、Noto Sans CJK SC、黑体或苹方之一。字体和渲染器会影响图片字节，不影响统计表。无需 GPU、模型账号或 API 密钥。

[experiment.toml](experiment.toml)固定 60 题设计、两个提交的顺序、模型标记、排除清单、种子 2026、每个系统复核 5 条及 10,000 次重抽样。样本抽取与复核使用独立的 Python Random 实例，统计重抽样与画图使用 NumPy 生成器。初始样本、审计标签和论文数字绑定此配置，改变样本需同时重建下游材料。

## 在仓库根目录使用 PowerShell

```powershell
python -m venv .venv-local
.\.venv-local\Scripts\python.exe -m pip install -r requirements.txt
.\.venv-local\Scripts\python.exe -m pip check
```

| 目的 | 在上述解释器后使用的参数 | 输入与输出 |
|---|---|---|
| 主统计 | src/study.py | 从已提交的轨迹表和对齐表生成主检验与配对表 |
| 窄口径统计 | src/sensitivity.py --tables-only | 使用已发布的逐轨迹查询数重算三份统计表 |
| 重建全部图 | src/figures.py | 在主统计后运行，写入 results/statistics/figures |
| 完整缓存验证 | src/reproduce.py | 只读原始缓存，重建到 runs 下独立目录 |
| 首次构建 | src/reproduce.py --download | 先下载缺失材料，再执行同样验证。需要联网、curl 和额外磁盘空间 |
| 生成本机复核页 | src/review.py | 需先按 README 生成本机审计记录 |

直接执行单个生成脚本会重写对应结果表。推荐使用完整验证入口，它在临时目录中重算，不改写已发表的结果与人工复核记录。日志记录各阶段退出码和输出，失败时保留已生成的公开表。默认使用仓库内的正式样本名单复制输入，再由抽样程序按原始索引和标签重新抽取并校验。校验输入与正式表均按 SHA-256 比对，文本统一换行，PNG 差异单列，PDF 只核实生成。历史下载细节见[清洗说明](docs/cleaning.md)。

[本次缓存复现日志](results/reproduction/run.log)记录源码、配置、选例文件及输出摘要。原始材料、命令全文、环境目录、未脱敏日志和人工进度不纳入 Git。主分析未新增任何模型推理。Word 论文为独立交付文件，统计脚本不会覆盖论文或代填审计结论。

## 本轮验证结果

新建 Python 3.11.9 虚拟环境并核对 19 个依赖版本，pip check 未发现依赖冲突。31 项测试全部通过。完整缓存复现核验 423 份输入，18 份 CSV 和 4 张 PNG 与基线一致。另在不提供原始数据的临时目录中，使用已发布样本表重新生成 6 份统计表，均与正式结果相同。未从公网重新下载整批原始数据。论文附录中的实验数字与手工复核结论应在真人操作后另行审核。
