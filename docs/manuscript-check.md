# 开题后第一次复现与文稿核查

核查基线为 [fc5afa1](https://github.com/tzxtzxtzx/final/commit/fc5afa1)。本次使用本机已有缓存，保留发布表格与两个版本的文稿。没有重新下载数据、运行历史补丁或更改官方判定。

## 只核对公开文稿

在仓库根目录运行以下命令。两项均只用 Python 标准库，适合在另一台电脑拉取仓库后先核查文稿。

~~~powershell
python review/verify_manuscript.py
python review/test_verify_manuscript.py
~~~

第一项先对照 Word 与 Markdown 的普通正文段落、所有表格、引文编号和参考文献链接，再将论文插图与对应 PNG 文件按字节比较。第二项另用内存中的错误样例检查数字调换、负号丢失以及两版表格不一致能否触发报错。错误样例不会写入论文。

| 核查范围 | 数据依据 | 结果 |
|---|---|---|
| 论文两版 | 16 张表、25 条文献链接、4 张插图 | 一致 |
| 开题报告两版 | 1 张表、14 条文献链接 | 一致 |
| 表 5-1 | actions.csv 按系统和动作计数 | 8 行一致 |
| 表 5-2、5-3 | descriptive.csv、tests.csv 中主分析的分位数、统计量、效应量、区间和 p 值 | 16 行一致 |
| 表 5-4 | features.csv 关联 test_rates.csv 后重新计算查询数和中位数 | 4 行一致 |
| 表 5-5 | by_repository.csv、by_definition.csv 和主分析 12 个原始 p 值，重新执行合并 Holm 校正 | 5 行一致 |
| 表 5-6、开题表 1-1 | robust_match.csv 的覆盖率差与区间，换算为百分点 | 7 行一致 |
| 表 5-7 | final_runs.csv 只取原样本，按末次调用分类计数 | 4 行一致 |

该核查可发现表格转录和版本同步错误。它不检查所有正文数字的原始出处、引用是否充分、网络链接是否可达或视觉排版。拿到学院模板后，如正文结构或表头发生变化，须重新核对提取规则。

## 有本机缓存时重建证据

按 [环境说明](../ENV.md) 准备环境，再从仓库根目录执行。下列命令应分别检查退出码。最后一项的 --verify 必须保留，省略时会按原有流程写出三张结果表。

~~~powershell
.\.venv-local\Scripts\python.exe src/reproduce.py
.\.venv-local\Scripts\python.exe review/verify_robust.py
.\.venv-local\Scripts\python.exe review/test_final_checks.py
.\.venv-local\Scripts\python.exe review/final_checks.py --verify
~~~

本轮主流程 41 项测试通过，423 份输入无校验错误，23 份 CSV 和 4 张 PNG 与存档一致。按运行目录保留日志，未替换早期复现记录。稳健性独立复算核对 2,537 份补丁、122 个匹配差、8 个系数和 25 轮剔除。末次验证规则的 4 项测试通过，重新解析后逐行比对 182 条轨迹、73 条用例提及记录及 27 行配对统计，未见差异。73 条记录允许同一用例在多步重复出现。

## 尚未完成的证据

本机现有 review-sim 导出属于 AI 辅助核查。真人初判和最终导出仍待取得。完成后按[复核指南](human-review.md)先检查版本及完整性，分开报告动作类别和错误标记的分歧，必要时修订规则并复算。
