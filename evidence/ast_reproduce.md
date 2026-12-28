# AST 实验复现

依赖原项目的本机 Verified 元数据、cycles 固定顺序前 200 个 OpenHands 提交补丁缓存和已配置的项目 Python 3.11 环境。沿用 [交叉实验](matrix.md)准备的两个 Linux wheel 目录，锁文件为 [旧版](ab_requirements.txt) 和 [新版](matrix_new.txt)。需要 PowerShell 7、Linux Docker 和可访问公开基线源码的网络。首条命令按需下载 GitHub 提交归档，后续测试均断网。原始材料和详细日志不提交。

~~~powershell
python evidence/ast_inputs.py
python evidence/ast_build.py
python evidence/test_mutator.py
foreach ($group in 'old','new') {
    ./evidence/ast_run.ps1 $group
    ./evidence/ast_run.ps1 $group -Budget
}
./evidence/ast_run.ps1 probe
python evidence/ast_results.py
python evidence/ast_dimensions.py
python evidence/ast_budget.py
python evidence/ast_resample.py
python evidence/test_ast_results.py
~~~

- ast_inputs 按旧题清单与路径条件筛题，保存源码提交号、Agent 补丁散列。ast_build 仅读归档文本，校验上下文、补丁块长度与 Agent 修改前后的 Git 文件标识。仅允许补齐历史序列化丢掉的空白上下文。所有目标路径以公开基线为准。
- mutator 使用宿主 Python AST 的 UTF-8 字节位置替换表达式。ast_candidates 记录位置、算子、距离、排序键、文件散列和入选编号。0 表示未入选。ast_labels 保存测试方法和版本散列。ast_profiles 的 eligible 为零时没有可计分变异，不应将 detected 为零解释成 0%。
- ast_run 检查 wheel 散列，只在无网络、无额外能力、只读根目录、只读输入、非特权用户的临时容器里执行选定 Django 测试。Python 3.7 用于 Django 3，3.11 用于 Django 4。每次启动独立 Python 进程、关闭字节码写入。每题共享临时项目，顺序固定，不能排除文件系统残留和顺序效应。镜像摘要见脚本。
- ast_runs 为 383 次主矩阵调用，repeat=1 为复跑。ast_resample_runs 单列事后 H；ast_probe 是 15695 单断言对照。status 的 P 为通过，F 为有断言失败（可同时有异常），E 为仅用例异常，X 为不可评分。对不可评分的测试版本，ast_pairs 用 X 记录，原始状态见 ast_runs。空分母的敏感性行没有估计值。每个任务用自己的共同有效变异作分母，按题平均差。耗时是墙钟读数，不能按文件散列验证。
- ast_dimensions 在所有题上比较基线拒绝、参考通过和 G 分歧。ast_budget 使用组合公式投影，不作为新运行。若 B 有 n 个实际执行的方法，其中 r 个拒绝某变异，等量保留 k 个时，至少保留一个拒绝方法的概率为 1 − C(n−r,k)/C(n,k)。该计算假定选择其他方法不会改变保留方法的结果。
- 独立排序 H 仅用于追加敏感性。ast_resample_stats 的 selected 限定方法数一致，executed 进一步要求未跳过的用例数一致。该文件沿用统计函数的 B 列，指 H 的检出数。
