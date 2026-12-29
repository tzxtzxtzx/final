"""Render the replication report from published intermediate tables."""
from benchmark import load,OUT
from collections import Counter


def render():
    rows=load('replicate_inputs')
    m=load('replicate_metrics')[0]
    drops=[float(r['gain'])*100 for r in load('replicate_omit') if r['gain']]
    eligible=[r for r in load('replicate_calls') if r['stable']=='1' and r['summary']=='pass']
    delta=Counter(r['same_both'] for r in eligible if r['simple']!=r['strict'])
    percent=lambda k:format(100*float(m[k]),'.2f')
    overlap=len({r['task'] for r in rows}&{r['task'] for r in load('task_differences')})
    return f"""# 局部通过是否对应最终提交？第二次留出

[事前口径](replicate_plan.md) · [入组清单](replicate_ids.csv) · [材料校验](replicate_inputs.csv) · [逐调用](replicate_calls.csv) · [逐题](replicate_tasks.csv) · [逐仓库剔除](replicate_omit.csv) · [离线查看](audit.html)

## 验证对象

既有 SWE-agent 配置，按原有任务排序排除开发集、此前留出、已复核轨迹、交叉实验和真实补丁审计任务，以及本地已有该配置轨迹的题目。锁定 {len(rows)} 题。与另一项位置分析的 task_differences 表重合 {overlap} 题。留出只针对本次版本规则，不能宣称未接触过任务，也不是跨模型验证。本地先定方案，未外部预注册。下载只读取轨迹和补丁文本。

成功解析 {sum(r['status']=='ok' for r in rows)} 题，{m['n']} 题贡献 {m['calls']} 次可比通过，原始可读通过共 {sum(int(r['passes']) for r in rows)} 次。审计页列出 {len({r["task"] for r in load("replicate_calls")})} 道有可读通过或失败摘要的题。没有可比通过的任务不作为零误差题。调用前后源码和测试目录差异稳定，且这两部分与归档补丁相同，作为一致的参照。快照未记录的文件和依赖仍然不可见。

|规则|误收次数|漏收次数|按题等权误判率|
|---|---:|---:|---:|
|仅查后续源码编辑|{m['simple_fp']}|{m['simple_fn']}|{percent('simple')}%|
|同时查源码和测试编辑|{m['strict_fp']}|{m['strict_fn']}|{percent('strict')}%|

按题误判率差为 {percent('gain')} 个百分点（前者减后者），按题重抽 95% 区间为 {percent('low')} 至 {percent('high')} 个百分点。改善 {m['better']} 题，恶化 {m['worse']} 题，持平 {int(m['n'])-int(m['better'])-int(m['worse'])} 题。逐仓库剔除后的差值为 {min(drops):.2f} 至 {max(drops):.2f} 个百分点。两条规则在 {sum(delta.values())} 次调用上不同，其中 {delta['0']} 次不一致、{delta['1']} 次实际一致。此处衡量版本归属，不能用来估计测试能力退化检出率。

## 复现

仓库根目录运行 python evidence/replicate_fetch.py。若有缺失，待其退出再运行 python evidence/replicate_resume.py。采集阶段曾因续传批次重叠导致六份缓存损坏，已单独重取并核对全部 120 份远端长度和单文件或分片 ETag。ETag 只用于传输检查。[完整性表](replicate_integrity.csv)另附 SHA-256。运行 python evidence/replicate.py 对照已提交的 SHA-256 后计算统计。仅在需要重新核对远端元数据时运行 python evidence/replicate_integrity.py，先比较归档有无变化。不要重抽样。公开归档较大，原始内容不上传。离线运行 python evidence/replicate_report.py 与 python evidence/build_view.py 可重新生成说明和审计数据。运行 python -m unittest discover -s evidence -p "test_*.py" 复核分母、重叠、两类错误和汇总。
"""


if __name__=='__main__':
    (OUT/'replication.md').write_text(render(),encoding='utf8')
