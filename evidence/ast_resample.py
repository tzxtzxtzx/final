"""Separate post hoc execution under an independently sorted method budget."""
from ast_results import DATA,parse,profile,summarize
from ast_budget import names
from benchmark import load
from contrast import write
from mutator import digest
import json


def main():
    rows=[r for g in ('old','new') for r in parse((DATA/f'ast-budget-{g}.log').read_text(encoding='utf8'))]
    original={(r['task'],r['version']):r for r in load('ast_profiles')}
    main={(r['task'],r['mode']):r for r in load('ast_pairs') if r['main']=='1'}
    runs={(r['task'],r['mode']):r for r in load('ast_runs') if r['version']=='B' and r['repeat']=='0'}
    assert {r['task'] for r in rows}=={t for t,v in original if v=='D'}
    summaries,comparisons=[],[]
    for t in sorted({r['task'] for r in rows}):
        plan=json.loads((DATA/'astlab'/t/'plan.json').read_bytes())
        a=original[t,'A']
        rank=lambda k:digest('budget2/2026/'+t+'/'+k)
        labels=sorted(sorted(plan['names']['B'],key=rank)[:len(plan['names']['A'])])
        plan['names']['H']=labels
        p,score=profile([r for r in rows if r['task']==t],plan,'H')
        summaries.append(dict(**p,labels='|'.join(labels)))
        for m,status in score.items():
            if (t,m) not in main or status=='X' or p['agent']!='P':
                continue
            item=main[t,m]
            comparisons.append(dict(task=t,mode=m,A=int(item['A']!='P'),H=int(status!='P'),
                                    equal=int(int(a['ran'])==p['ran']),prediction=int(bool(names(runs[t,m])&set(labels)))))
    write('ast_resample_runs.csv',rows)
    write('ast_resample_profiles.csv',summaries)
    write('ast_resample_pairs.csv',comparisons)
    out=[]
    for key in ('selected','executed'):
        obs=[(r['task'],r['A'],r['H']) for r in comparisons if key=='selected' or r['equal']]
        out.append(dict(budget=key,**summarize(obs)))
    write('ast_resample_stats.csv',out)
    print(out)
    print('Mismatch',sum(r['prediction']!=r['H'] for r in comparisons))


if __name__=='__main__':
    main()
