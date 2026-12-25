"""Post hoc descriptive checks. No future features used to define an alert or shortlist."""
from collections import defaultdict
from statistics import mean
from signals import ROOT, HERE, read, grouped, save
from choices import compare, success


def progression():
    truth={(r['instance_id'],r['agent']):int(r['resolved']) for r in read(HERE/'runs.csv')}
    checks={(r['instance_id'],r['agent'],int(r['step'])):int(r['text']) for r in read(HERE/'revisits.csv')}
    rows=[]
    for (t,a),seq in grouped().items():
        depth=0
        for i,x in enumerate(seq):
            depth+=x['phase']=='S'
            if x['trigram'] not in ('same','unknown'):
                continue
            future=seq[i+1:]
            edit=next((j+1 for j,z in enumerate(future) if z['phase']=='S'),None)
            rows.append(dict(instance_id=t,agent=a,sample=x['sample'],step=x['step'],depth=depth,
                             anchor=x['revisit'],checked=checks.get((t,a,x['step'])),
                             left=len(future),next_edit=edit,within10=int(bool(edit and edit<=10)),
                             later_edit=int(bool(edit)),later_test=int(any(z['phase']=='T' for z in future)),
                             resolved=truth[t,a]))
            break
    save('first_returns',rows)
    out=[]
    for sample in ('original','extension','all'):
        for scope in ('all','text'):
            sub=[r for r in rows if sample in ('all',r['sample']) and (scope=='all' or r['checked']==1)]
            out.append(dict(sample=sample,scope=scope,n=len(sub),
                            **{k:sum(r[k] for r in sub) for k in ('within10','later_edit','later_test','resolved')}))
    save('after_return',out)


def bands():
    scores=defaultdict(dict)
    for r in read(ROOT/'deepening/votes.csv'):
        scores[r['instance_id']][r['submission']]=float(r['half'])
    issues=defaultdict(dict)
    labels=defaultdict(dict)
    for r in read(HERE/'batch_features.csv'):
        t,m=r['instance_id'],r['agent']
        issues[t][m]=float(r['issue'])
        labels[t][m]=int(r['resolved'])
    rows=[]
    for r in read(HERE/'selection.csv'):
        if r['method']!='half':
            continue
        t=r['instance_id']
        top=max(scores[t].values())
        for gap in (0,.01,.025,.05,.1,.2,1):
            members=(r['chosen'].split('|') if not gap else
                     [m for m,v in scores[t].items() if top-v<=gap+1e-12])
            y=[labels[t][m] for m in members]
            pick={m:issues[t][m] for m in members}
            rows.append(dict(instance_id=t,gap=gap,options=len(y),mixed=int(min(y)!=max(y)),
                             baseline=float(r['top1']),ceiling=max(y),random=mean(y),
                             issue=float(success(pick,labels[t]))))
    save('band_tasks',rows)
    out=[]
    for gap in sorted({r['gap'] for r in rows}):
        group=[r for r in rows if r['gap']==gap]
        out.append(dict(gap=gap,options=mean(r['options'] for r in group),
                        mixed=sum(r['mixed'] for r in group),ceiling=sum(r['ceiling'] for r in group),
                        random=mean(r['random'] for r in group),
                        **compare([r['issue'] for r in group],[r['baseline'] for r in group])))
    save('bands',out)


def main():
    progression()
    bands()


if __name__=='__main__':
    main()
