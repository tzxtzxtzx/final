"""Compute results from published per-rule data without the raw archive."""
from benchmark import load,write


def summary(rows):
    for group in ['task_value','unique']:
        data = rows if group=='task_value' else list({(r['value'],r['rule']):r for r in rows}.values())
        for name in ['weak','control','na']+sorted({r['rule'] for r in data if r['kind']=='weak'}):
            panel = [r for r in data if r['kind']==name or r['rule']==name and r['kind']=='weak']
            result = dict(group=group,category=name,n=len(panel))
            for stage in ('base','extended','dense'):
                result[stage] = sum(int(r[stage])>0 for r in panel)
            yield result


if __name__=='__main__':
    rows=load('probe_results')
    write('probe_summary.csv',list(summary(rows)))
    values=[r for r in rows if r['rule']=='equal']
    print(len({r['task'] for r in rows}),len(values),len({r['value'] for r in rows}))
    for stage in ('base','extended','dense'):
        print(stage,sum(int(r[stage+'_cost']) for r in values))
