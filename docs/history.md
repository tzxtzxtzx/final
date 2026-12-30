# 历史研究导航

[返回首页](../README.md) · [论文结论与证据](evidence-map.md) · [研究概览](overview.md)

这里按研究问题保留探索报告、原型、反例和复现入口。部分目录同时存放论文证据，是否用于正文以证据索引中的具体表格为准。不同研究可能重复使用同一任务。各次报告中的“本轮”和提交号限于写作当时。

[自我验证选题论证与交叉评审](self-verification-review.md)讨论独立复查的研究价值、近邻文献及启动条件。仅保留为候选研究问题。

## 从早期扩样到运行诊断

| 主题 | 主要发现或局限 | 资料 |
|---|---|---|
| 原样本外的 31 对补丁 | 扩展组未重现主样本的全文件配对优势 | [报告](../explore/report.md) · [演示](../explore/lab.html) · [复现](../explore/README.md) |
| 多提交验证 | 另 8 份提交中的 245 道分歧题，与论文的 184 题口径不同 | [报告](../validation/report.md) · [演示](../validation/view.html) · [复现](../validation/README.md) |
| 位置反例与候选选择 | 在 402 份反例中考察函数边界与回归失败 | [报告](../boundaries/report.md) · [结果图](../boundaries/findings.svg) · [复现](../boundaries/README.md) |
| 结构与修改过程 | 450 题、3,504 份补丁，另回放 182 条轨迹 | [报告](../deepening/report.md) · [轨迹](../deepening/trajectory.md) · [候选](../deepening/selection.md) · [演示](../deepening/view.html) · [复现](../deepening/README.md) |
| 运行诊断 | 重复命令、源码回返与候选排序的反例 | [报告](../diagnostics/report.md) · [诊断台](../diagnostics/console.html) · [复现](../diagnostics/README.md) |
| 有效试错与回返 | 43 条有源码回返的运行中，29 条后来探索了新状态，不能单凭回返判断无效循环 | [报告](../cycles/report.md) · [结论](../cycles/conclusions.md) · [复现](../cycles/README.md) |

## 测试与断言的进一步探索

这一阶段围绕测试的具体职责展开。比如原来要求返回值恰好等于 3，改成大于 0 后，返回 4 就可能被放过。如果同一输入上另有检查要求返回值等于 3，原职责仍被保留。判断补偿需要一起看输入、关联断言和任务要求。这个例子只用于解释方法。

|问题|完成的分析|可保留的结论|
|---|---|---|
|删掉一条检查是否有害|[跨仓库回归用例](../evidence/coverage.md)、[真实修改与最小集合](../evidence/linkage.md)|pytest 6197 中移除同一检查，5 份补丁中 3 份丢失最后失败信号，2 份仍由其他检查发现。最小集合需要在留出补丁上再验证。|
|修改预期是否合理|[独立预期和负对照](../evidence/independence.md)、[输入和上下文](../evidence/context.md)|结合需求、参考行为和输入依赖，区分合理修正、有害退化、历史错误延续与证据不足。直接复用被测结果生成预期会降低独立性。|
|其他断言是否补偿|[联合分析](../evidence/joint.md)、[跨仓库求解](../evidence/transfer.md)、[语义证据](../evidence/semantic.md)|用求解器寻找满足新版全部检查却违反旧职责的输入。还需反向检查新版新增了哪些限制，分开报告补偿与收紧。|
|能否自动建模|[AST 到 SMT](../evidence/autosmt.md)、[结构化职责](../evidence/duty.md)|从 Python 断言提取条件，检查输入、变量、作用域和语义依据。参考补丁、真实 Agent 修改与构造对照分别评估。|
|如何避免依赖人为指定的主断言|[整体职责与贡献分配](../evidence/whole.md)|把修改前的检查整体作为基准，研究最小保留集合和 Shapley 贡献。454 个参考组中 81 个对职责拆分粒度敏感。|
|失败能否被调用方看见|[失败信号追踪](../evidence/signal.md)|8,395 次直接 Python 调用中，176 次含 AssertionError，110 次有明确退出状态，其中 29 次退出码为零。单题贡献 17 次。捕获异常或忽略子进程状态都会影响信号，不能推出 Agent 一定误判。|

**覆盖率与可靠性分开报告。** 自动建模研究从 1,791 份可得参考补丁中筛选 Python 测试变更。冻结规则、事后扩展和严格筛选分别得到 424、486、378 组。另对 338 个差异块检查解析完整性和转换范围，68 个代码块的全部配对组均有结论，覆盖 33 题、6 个仓库。真实 Agent 补丁另行扩展扫描到 7,999 份。扫描数量、可建模数量和已证实退化案例数含义不同。逻辑反例仅对建模条件成立，实际危害还要确认输入可达、预期合理及真实运行结果。

## 轨迹扩样与并行研究

- [过程扩样记录](status.md)累计 822 条轨迹、46,512 步，包含主样本。不同模型、任务和抽样条件分开解释。
- 隔离环境、Django 15695 新增交叉实跑与在线预警继续暂缓。没有把待跑计划写入已完成结果。

## 试验记录和工具

- [测试证据研究入口](../evidence/README.md) · [跨仓库退化核查](../evidence/scope.md) · [回归对照](../evidence/scope.html) · [检查替代](../evidence/coverage.html) · [负对照](../evidence/independence.html)
- [属性与反例](../evidence/probes.md) · [多类型约束](../evidence/constraints.md) · [划分演示](../evidence/transfer.html) · [断言交互](../evidence/whole.html)
- [首轮审查](progress-review.md) · [模拟复核](simulated-review.md) · [深度审查](deep-review.md) · [审查清单](../review/evidence_flags.csv) · [独立审查基线](independent-review.md) · [交叉评审](../evidence/review_round.md)。历史审查按当时的表号和数据记录，现行对照请查[证据索引](evidence-map.md)。
