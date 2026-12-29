"""Offline interactive table. Include only observed failures and hashed labels."""
import json
from contrast import OUT
from benchmark import load
from coverage_analysis import aggregate
from coverage_analysis import minimum

DESCRIPTIONS={
    'scikit-learn__scikit-learn-13124':'SWE-agent 第 36 步用当次运行结果生成预期，第 46 步通过。第 54 步恢复测试后，第 56 步同命令失败。该检查独占两份补丁的失败信号，只有一份有改后实跑。',
    'psf__requests-2931':'Frog 清理时删除了整个测试文件。它包含另四份补丁的唯一回归检查，均为异常。未验证整文件删除后能否收集测试。',
    'sphinx-doc__sphinx-11445':'两个函数的第一个元素都出现相同的文档头顺序差异。这是相同输出症状，尚不能证明根因相同。',
    'pytest-dev__pytest-6197':'同一父节点检查在 5 份补丁上都失败。移除它后，只有 2 份仍有其他失败信号。',
    'matplotlib__matplotlib-24570':'左右对齐参数同时失败。两份补丁的失败原因分别是局部变量错误和数值差异。',
    'pydata__xarray-6744':'同一个滚动窗口测试的 4 个参数都失败。去掉任意一项仍保留失败，去掉整个函数则失去信号。',
    'pytest-dev__pytest-5787':'3 份补丁都有多项失败。前两份有重叠，另一份的失败集合与它们完全分离。',
    'matplotlib__matplotlib-22871':'4 份目标测试已通过的提交，只剩 26 周边界用例能检出失败。'
}


def build():
    logs={(r['task'],r['patch']):r['tier'] for r in load('coverage_logs')}
    families={(r['task'],r['label']):r['family'] for r in load('coverage_labels')}
    signals={(r['task'],r['agent']):r['category'] for r in load('linkage_mechanisms')}
    result=[]
    for t,items in aggregate(load('coverage_records')):
        rows=[r for r in items if r['reg_fail'] and not r['target_fail']]
        if not rows:
            continue
        sets=[set(r['reg_fail'].split('|')) for r in rows]
        labels=sorted(set.union(*sets),key=lambda k:(-sum(k in s for s in sets),families[t,k],k))
        result.append(dict(task=t,description=DESCRIPTIONS.get(t,''),minimum=minimum(sets),
                           family=[families[t,k] for k in labels],
                           patches=[dict(agent=r['agent'],tier=logs[t,r['patch']],evidence=signals.get((t,r['agent']),''),
                                         failed=[j for j,k in enumerate(labels) if k in s])
                                    for r,s in zip(rows,sets)]))
    return sorted(result,key=lambda r:not r['description'])


if __name__=='__main__':
    text='const cases='+json.dumps(build(),ensure_ascii=False,separators=(',',':'))+';\n'
    curve=[r for r in load('linkage_curve') if r['horizon']=='2']
    (OUT/'coverage-data.js').write_text(text+'const curves='+json.dumps(curve)+';\n',encoding='utf8')
