"""Analyze paired mutation contrasts. No duplicate weighting in task-level contrasts."""
from collections import defaultdict
from statistics import mean
from benchmark import load
from contrast import write


def compare(table):
    pairs=defaultdict(dict)
    for row in table:
        pairs[row['task'],row['pair']][row['version']]=row
    result=[]
    for (task,pair),versions in pairs.items():
        a,b,g=[versions[v] for v in 'ABG']
        assert g['ref']=='P'
        for mode in ('m1','m2','m3'):
            def outcome(row):
                return int(row[mode]=='F') if row['ref']=='P' and row[mode]!='X' else ''
            x,y,z=map(outcome,(a,b,g))
            result.append(dict(task=task,pair=pair,mutation=mode,A=x,B=y,G=z,
                               delta=y-x if '' not in (x,y) else ''))
    return result


def totals(rows):
    valid=[r for r in rows if r['delta']!='']
    by_task=defaultdict(list)
    for r in valid:
        by_task[r['task']].append(r['delta'])
    return dict(tasks=len(by_task),pairs=len({(r['task'],r['pair']) for r in valid}),
                exposures=len(valid),A=sum(r['A'] for r in valid),B=sum(r['B'] for r in valid),
                gain=sum(r['delta']==1 for r in valid),loss=sum(r['delta']==-1 for r in valid),
                macro=mean(mean(v) for v in by_task.values()) if by_task else '')


if __name__=='__main__':
    rows=compare(load('matrix_scores'))
    write('matrix_pairs.csv',rows)
    first={}
    for r in rows:
        first.setdefault(r['task'],r['pair'])
    same={(r['task'].split('-')[-1],r['pair']) for r in load('matrix_inputs') if r['A']==r['B']}
    groups={'all':rows,'same_outcome':[r for r in rows if (r['task'],r['pair']) in same],'earliest':[r for r in rows if r['pair']==first[r['task']]],
            'official_detected':[r for r in rows if r['G']==1],
            'official_survived':[r for r in rows if r['G']==0]}
    out=[dict(scope=k,**totals(v)) for k,v in groups.items()]
    write('matrix_sensitivity.csv',out)
    print(out)
