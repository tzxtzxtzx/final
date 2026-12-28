# 基于执行轨迹的仓库级代码 Agent 成功与失败行为分析

本科毕业设计开题报告（讨论稿）

## 一、选题背景与研究意义

面对同一个仓库缺陷，两个代码 Agent 都可能多次检索、编辑并运行测试，最终却只有一个通过评测。仅凭最终结果，难以判断两次运行在何处出现分歧。本课题以同一批任务为比较基础，研究成功与失败运行在操作过程和修复位置上的差异，并追溯典型差异对应的原始证据。

SWE-bench 将真实仓库问题与可执行评测联系起来，Verified 子集为比较不同提交提供共同任务[1,4]。SWE-agent 的研究关注 Agent 与开发环境之间的接口[2]，OpenHands 提供了另一种组织工具调用和反馈的方式[3]。两种系统对命令、参数和观察结果的记录形式不同，直接统计日志条数会混入记录格式的差异。

已有研究从成功与失败轨迹分析代码 Agent 行为[6]，也有工作将定位与补丁生成分阶段处理[5]。本课题把过程行为与最终修复位置分开测量，再用同题对照检查差异是否受具体仓库或系统配置影响。研究结果可帮助读者判断哪些指标值得回查，哪些指标容易被工具口径或测试条件误导。

### 国内外研究进展与待解决问题

Majgaonkar 等[6]已经比较成败轨迹及文件、函数和代码块。Meng 等[7]也在多个系统间分析定位。一个仍值得追问的问题是，若成功补丁改动较多，即使落点没有更准，是否也更容易触及参考位置？本课题在同一道题内让双方在每个参考文件中改动同样数量的位置，观察覆盖差异能否保留。

Chen 等[8]研究新增测试文件和提示干预，Ceka 等[9]考察复现与回归测试选择。本课题从另一角度跟踪已有断言的修改与恢复，再对照官方评测。Shi 等[10]关于定位提示的研究和 Goel 等[11]的改动回退实验也提醒我们，检验某种策略是否有效，需要实际干预。本课题以公开记录为依据，只讨论可观察关联。

近期预印本已研究补丁相对规模与修改范围[12]、连续任务中未发现的错误[13]和部分成功后的回归修复[14]。本课题聚焦单次任务，比较相同修改数量下的具体落点，并核对局部测试通过时的文件版本。目标测试通过而回归组未过的记录只作为部分成功候选。

## 二、研究目标与问题

RQ1　如何将两种日志转换成可回溯的统一事件？分别记录解析失败、样本排除与动作未分类的数量和原因。

RQ2　成功组与失败组在轨迹长度、首次编辑位置、测试调用频率和重复编辑率上有何差异？方向、大小和不确定性如何？

RQ3　最终补丁涉及的文件及代码块与官方参考修复位置的重叠程度，是否随任务结果而变化？

RQ4　上述差异在 SWE-agent 和 OpenHands 中是否一致？限定同一道题或改变指标口径后，结论是否稳定？

## 三、数据来源与研究方法

### 1. 确定共同任务并核查标签

采用 SWE-bench Verified 公开存档中 2025 年 5 月 22 日的 SWE-agent 与 5 月 24 日的 OpenHands 提交。两份提交均使用 Claude Sonnet 4，工具、预算及具体配置仍可能不同。以官方评测结果划分成败，逐题核对汇总清单与评测报告。冲突任务留存排除记录，按原抽样顺序在同层补足。

按双方均成功、双方均失败、仅前者成功、仅后者成功四层抽样，随机种子为 2026，每层 15 题。60 道共同任务产生 120 条轨迹，每个系统各有 30 条成功和 30 条失败。分层设计适合比较组间行为，样本成功比例不能作为系统整体成功率。

### 2. 统一事件并提取特征

将原始动作与对应反馈配对，保留任务号、系统、步号、动作类型、文件路径、错误标记及原文索引。一次工具调用计一步，附属错误记录不重复计步。分别统计未分类动作和辅助动作，未分类占比超过 5% 时补充规则并复算。

过程特征只使用当时可见的命令与反馈。按轨迹统计动作总数、首次编辑所在的相对位置、测试调用占比及重复编辑比例。另在运行结束后比较提交补丁与参考补丁修改的文件和代码块。参考补丁、隐藏测试和评测日志与过程解析分开存放，防止最终答案影响过程特征。

### 3. 统计检验与案例核查

在每个系统内分别比较成功与失败组。连续或有序指标采用双侧 Mann–Whitney U 检验，二元指标采用 Fisher 精确检验。报告组间差异、Cliff’s δ 等适用效应量与置信区间，对每个系统的六项检验实施 Holm 校正。

对双方结果相反的 30 道题作同题比较。通过逐仓库剔除、排除截断轨迹、剔除纯查询和改变补丁范围检验结论。跨系统比较结合效应方向和区间，避免仅凭一方显著、另一方不显著就断定系统存在差异。

### 4. 同题匹配与失败核查

若参考补丁修改第 10 和第 20 行，而提交修改第 10 和第 30 行，则参考位置覆盖率为 1/2。删除与替换按基准版本行号计算，连续纯插入按间隙计数。分析先限定同题，再分别匹配总增删行数、各参考文件修改位置数和两者的组合。题内先平均所有合格成败配对的差值，再按题等权汇总。用按题重抽样的区间描述平均差，对非平局方向作双侧符号检验并在 45 项比较中校正。

另在任务和提交固定效应模型中加入六项补丁规模变量，逐一剔除仓库或提交，检查结果是否由少数来源决定。对失败运行核对目标组和回归组日志，保留原标签，另行排除存在明显环境干扰的整道题。

## 四、前期结果与研究边界

### 1. 主实验发现与疑问

120 条轨迹共有 8,318 步，27 步未分类。两个系统的四项过程指标均未检出校正显著差异。SWE-agent 的文件对齐度中位数在成功组为 1.00，在失败组为 0.50。去掉占 23 题的 Django 后，两个系统的位置差异均未达到校正显著水平。仓库构成和样本量同时变化，需要更多同题对照。

### 2. 成功补丁只是改得更多吗？

在 256 道非 Django 任务中，原两份提交只有 38 题成败不同，原四项位置检验均未通过校正。将提交增至 14 份，要求每题至少 8 份有效提交且有成有败，得到 184 题、2,537 份补丁。部分题目与主样本重合。这部分只能分析最终补丁，不能增加轨迹样本量。

表 1-1　成功侧比失败侧多覆盖的参考位置（百分点）

| 对照条件 | 题数 | 平均差 | 单项 95% 区间 |
|---|---:|---:|---:|
| 同题 | 184 | +27.28 | 22.86～31.88 |
| 逐文件位置数相同 | 122 | +16.72 | 11.46～22.32 |
| 再限总增删行相同 | 24 | +7.81 | −6.46～22.29 |

控制任务、提交和补丁规模后，覆盖率差为 20.63 个百分点。逐一去掉任一仓库或提交，调整值均为正。但最严格匹配的 24 题有 17 题平局，只有 7 题提供方向信息。现有结果仍无法完全排除规模与样本选择的影响。覆盖率差也不能解释为成功率提升。

### 3. 为什么还要看测试和日志？

主样本中排除仅恢复的操作后，成功组有 14/60 条写入测试目录，失败组有 9/60 条。30 道分歧题中仅 6 题恰好一侧写入，配对检验 p 为 0.6875。现有证据不足以建议增加或减少测试修改。

60 条失败记录中有 9 条通过全部目标测试却出现回归失败。7 道题有同题成功对照，其中 4 题的异常与修改逻辑吻合，3 题涉及网络或测试跳过。对全部失败记录核查后，整题排除存在明显环境信号的 4 题，主实验位置指标的显著性判断不变。

30 道成败分歧题中，双方在末次可识别源码编辑后都调用过测试。60 条失败记录中，40 条最后可判定的框架汇总显示通过，其中只有 13 条的最后一次调用本身提供了通过汇总。其余 27 条随后还有无法判定的调用。七项验证行为在同题检验校正后均未显著。

扩展样本 Scikit-learn 13124 中，SWE-agent 第 26 步测试失败，第 36 步修改测试后同名项通过，第 54 步恢复原版测试，第 56 步再次失败。最终补丁没有保留测试改动。这一案例说明，核对测试版本有助于解释局部通过与最终结果的分歧。

## 五、拟强调的创新点与预期贡献

第一，按每个参考文件匹配修改位置数，将改动数量与具体落点分开比较，并报告更严格条件下证据减弱的边界。第二，对成败两侧同时记录测试写入、恢复和最终保留，解释仅看提交遗漏的过程。第三，把目标测试、回归测试与环境信号关联到具体补丁，为失败归因提供可回查的依据。核心贡献是第一项实证比较，后两项用于核查解释。

## 六、后续工作与预期成果

开题后第 1～2 周　由本人对照原始记录独立复核随机抽取的 10 条轨迹、648 步动作，检查漏步、重复和反馈错配。另确认成功与失败各 10 个案例的步号和原文依据。前期 AI 辅助检查与本次人工判断分开记录。

第 3～4 周　汇总分类一致率与分歧原因。对确认的问题补充回归测试，必要时重算全部受影响指标，逐项检查结果表、图和正文数值。

第 5～6 周　按四个研究问题逐表复算，复核引用版本，检查补丁证据与失败归因的措辞，保留严格匹配下的不确定结果。

第 7～8 周　完成复现检查、论文排版与答辩准备。交付论文、解析与分析程序、数据清单、统计表图、复核记录和离线案例工具。进度以学院正式安排为准。

## 主要参考文献

[1] JIMENEZ C E, YANG J, WETTIG A, et al. SWE-bench: Can Language Models Resolve Real-World GitHub Issues?[C]. ICLR, 2024. https://arxiv.org/abs/2310.06770

[2] YANG J, JIMENEZ C E, WETTIG A, et al. SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering[C]. NeurIPS, 2024. https://arxiv.org/abs/2405.15793

[3] WANG X, LI B, SONG Y, et al. OpenHands: An Open Platform for AI Software Developers as Generalist Agents[C]. ICLR, 2025. https://arxiv.org/abs/2407.16741

[4] OPENAI. Introducing SWE-bench Verified[EB/OL]. 2024. https://openai.com/index/introducing-swe-bench-verified/

[5] XIA C S, DENG Y, DUNN S, et al. Demystifying LLM-Based Software Engineering Agents[J]. Proceedings of the ACM on Software Engineering, 2025, 2(FSE): 801–824. https://doi.org/10.1145/3715754

[6] MAJGAONKAR O, FEI Z, LI X, et al. Understanding Code Agent Behaviour: An Empirical Study of Success and Failure Trajectories[EB/OL]. 2025. https://arxiv.org/abs/2511.00197


[7] MENG X, MA Z, GAO P, et al. An Empirical Study on LLM-based Agents for Automated Bug Fixing[EB/OL]. 2024. https://arxiv.org/abs/2411.10213

[8] CHEN Z, SUN Z, SHI Y, et al. Rethinking the Value of Agent-Generated Tests for LLM-Based Software Engineering Agents[EB/OL]. 2026. https://arxiv.org/abs/2602.07900

[9] CEKA I, MITCHELL H, PUJAR S, et al. Understanding Automated Program Repair Agents through the Lens of Traceability: An Empirical Study[J]. Proceedings of the ACM on Software Engineering, 2026, 3(ISSTA): 4450–4473. https://doi.org/10.1145/3832285

[10] SHI X, YANG Z, CHEN AR. From Finding to Fixing: How Useful is Fault Localization for Agentic Program Repair?[EB/OL]. 2026. https://arxiv.org/abs/2610.25826

[11] GOEL A, STEENHOEK B, HU Y. How Much Do Coding Agents Over-Edit, and Why? An Empirical Study of Unneeded Edits in Repository-Level Agent Patches[EB/OL]. 2026. https://arxiv.org/abs/2611.34875

[12] DESAI J, WU F, SENGAMEDU S H. Don't Over-Engineer It: AI Coding Agents Write Too Much Code, and a Short Prompt Reduces It[EB/OL]. arXiv, 2026. https://arxiv.org/abs/2612.04613

[13] CUADRON A, GUPTA A. Built on Broken Assumptions (BOBA): Why Coding Agents Cannot Be Left Alone[EB/OL]. arXiv, 2026. https://arxiv.org/abs/2611.02207

[14] Lang Hong Nguyet Anh, Ho Viet Duc Luong. Patch-Conditioned Regression Recovery from Partial Success in Coding Agents[EB/OL]. arXiv, 2026. https://arxiv.org/abs/2612.41320
