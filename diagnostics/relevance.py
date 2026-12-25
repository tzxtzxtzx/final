"""Use only visible issue text, code changes and, when available, local test summaries."""
from collections import defaultdict
from fractions import Fraction as F
import json
import re
import numpy as np
from signals import ROOT, grouped, read, save
from corpus import CACHE, LEGACY, IDS, gold, legacy_patch, panel, positions
from structural import sections
from choices import compare, success
from selection import winners
from rerank import predict

SKIP = set('as is in and for self else if from import pass class def true false none with return '
           'the this that what when where which will does not should was are have has test tests '
           'python django line file issue code error example using use would expected actual output '
           'version can you like get set only did but any out its all new result string raise try except'.split())


def identifiers(s):
    return {x.lower() for x in re.findall(r'\b[A-Za-z_]\w{2,}\b',s) if x.lower() not in SKIP}


def changed(patch):
    paths,new,_=positions(patch)
    parts=sections(patch)
    tokens=set()
    for f in paths-new:
        if not f.endswith('.py'):
            continue
        active=False
        for line in parts[f]:
            if line.startswith('@@ '):
                active=True
            elif active and line.startswith(('+','-')):
                tokens |= identifiers(line[1:])
    return tokens


def match(a,b):
    # Squared binary cosine keeps exact ties.
    return F(len(a&b)**2,len(a)*len(b)) if a and b else F()


def local(g):
    last = max((x['step'] for x in g if x['phase']=='S'),default=None)
    tests = [x for x in g if last and x['step']>last and x['phase']=='T']
    known = [x for x in tests if x['test'] in ('pass','fail')]
    return dict(after=len(tests),passed=sum(x['test']=='pass' for x in known),
                failed=sum(x['test']=='fail' for x in known),errors=sum(x['error'] for x in tests),
                last_pass=int(bool(known) and known[-1]['test']=='pass'),
                last_fail=int(bool(known) and known[-1]['test']=='fail'))


def batch(issues):
    votes = {(r['instance_id'],r['submission']):r for r in read(ROOT/'deepening/votes.csv')}
    ties = {r['instance_id']:r['chosen'].split('|') for r in read(ROOT/'deepening/choices.csv')
            if r['method']=='half'}
    tasks,features,results = [],[],[]
    for t,ps in panel().items():
        docs={m:changed(ps[m]) for m in IDS}
        rel={m:match(issues[t],docs[m]) for m in IDS}
        common={m:float(votes[t,m]['half']) for m in IDS}
        rules={'issue':rel, 'half':dict.fromkeys(ties[t],1),
               'break_tie':{m:rel[m] for m in ties[t]},
               'plus_issue':{m:round(common[m]+float(rel[m])/4,12) for m in IDS}}
        outcome={m:int(votes[t,m]['resolved']) for m in IDS}
        for m in IDS:
            features.append(dict(instance_id=t,agent=m,resolved=outcome[m],
                                 position=votes[t,m]['position'],structure=votes[t,m]['structure'],
                                 size=len(docs[m]),overlap=len(docs[m]&issues[t]),issue=float(rel[m])))
        tasks.append((t,docs,outcome))
        for name,rule in rules.items():
            results.append(dict(instance_id=t,method=name,top1=float(success(rule,outcome)),
                                ties=len(winners(rule)),chosen='|'.join(winners(rule))))
    save('batch_features',features)
    save('selection',results)
    summaries=[]
    for name in rules:
        group=[r for r in results if r['method']==name]
        base=[r['top1'] for r in results if r['method']=='half']
        summaries.append(dict(method=name,unique=sum(r['ties']==1 for r in group),
                              **compare([r['top1'] for r in group],base)))
    save('choice_summary',summaries)
    # Shuffle whole issue texts only among tasks in the same repository.
    rng=np.random.default_rng(20261229)
    control=[]
    for method in ('issue','break_tie'):
        by_repo=defaultdict(list)
        for entry in tasks:
            by_repo[entry[0].rsplit('-',1)[0]].append(entry)
        null=np.zeros(2000)
        expected=0.
        for repo,entries in sorted(by_repo.items()):
            n=len(entries)
            reward=np.zeros((n,n))
            for i,(t,docs,outcome) in enumerate(entries):
                choices=IDS if method=='issue' else ties[t]
                for j,(q,_,_) in enumerate(entries):
                    reward[i,j]=float(success({m:match(issues[q],docs[m]) for m in choices},outcome))
            shuffled=rng.permuted(np.tile(np.arange(n),(2000,1)),axis=1)
            null+=reward[np.arange(n),shuffled].sum(axis=1)
            expected+=reward.mean(axis=1).sum()
        null/=len(tasks)
        actual=next(r['mean'] for r in summaries if r['method']==method)
        control.append(dict(method=method,actual=actual,expected=expected/len(tasks),
                            low=np.quantile(null,.025),high=np.quantile(null,.975),
                            at_least=sum(null>=actual-1e-12)))
    save('shuffle',control)
    return features


def legacy(issues):
    seq=grouped()
    counts={(r['instance_id'],r['submission']):r for r in read(ROOT/'deepening/coverage.csv')}
    rows=[]
    for r in LEGACY:
        t,m=r['instance_id'],r['agent']
        code=changed(legacy_patch(r))
        counts_row=counts[t,m]
        rows.append(dict(instance_id=t,agent=m,sample=r['sample'],resolved=int(r['status']=='success'),
                         issue=float(match(issues[t],code)),size=len(code),overlap=len(code&issues[t]),
                         position=int(counts_row['position']),structure=int(counts_row['structure']),
                         **local(seq[t,m])))
    save('legacy_features',rows)
    return rows


def models(rows,group):
    """Standardize non-identity features using training data only. Fixed unit L2 regularization."""
    panel=group=='batch'
    identity=IDS if panel else ('sweagent','openhands')
    agents=np.array([[float(r['agent']==m) for m in identity] for r in rows])
    repo=np.array([r['instance_id'].rsplit('-',1)[0] for r in rows])
    y=np.array([r['resolved'] for r in rows])
    base=['position','structure']
    issue=['issue']
    feedback=['last_pass','last_fail','errors','after']
    configs={'identity':[], 'code':base,'issue':issue, 'code_issue':base+issue}
    if not panel:
        configs.update(feedback=feedback,code_feedback=base+feedback,all=base+issue+feedback)
    results=[]
    for scheme in (['repo'] if panel else ['repo','transfer']):
        train=np.array([r.get('sample')=='original' for r in rows])
        splits=[(repo!=z,repo==z) for z in sorted(set(repo))] if scheme=='repo' else [(train,~train)]
        for name,extra in configs.items():
            x=np.array([[float(r[k]) for k in extra] for r in rows])
            if not panel:
                x=np.log1p(x)
            p=np.full(len(y),np.nan)
            for tr,te in splits:
                mu=x[tr].mean(0)
                sd=x[tr].std(0)
                sd[sd==0]=1
                design=np.column_stack([agents,(x-mu)/sd])
                p[te]=predict(design,y,tr)
            tasks=defaultdict(list)
            for i in range(len(rows)):
                if scheme=='repo' or not train[i]:
                    assert np.isfinite(p[i])
                    tasks[rows[i]['instance_id']].append(i)
            for t,ix in sorted(tasks.items()):
                rule={i:round(float(p[i]),9) for i in ix}
                outcome={i:int(y[i]) for i in ix}
                results.append(dict(sample=group,scheme=scheme,model=name,instance_id=t,
                                    mixed=int(len(set(outcome.values()))==2),
                                    brier=np.mean((p[ix]-y[ix])**2),top1=float(success(rule,outcome))))
    return results


def main():
    for i in range(0,500,50):
        for x in json.loads((CACHE/f'gold/{i}.json').read_bytes())['rows']:
            assert 'problem_statement' not in x.get('truncated_cells',[])
    issues={t:identifiers(r['problem_statement']) for t,r in gold().items()}
    rows=models(batch(issues),'batch')+models(legacy(issues),'legacy')
    save('model_tasks',rows)
    out=[]
    for sample,scheme in [('batch','repo'),('legacy','repo'),('legacy','transfer')]:
        sub=[r for r in rows if (r['sample'],r['scheme'])==(sample,scheme)]
        for key in ('top1','brier'):
            group=[r for r in sub if key=='brier' or sample=='batch' or r['mixed']]
            for m in sorted({r['model'] for r in group}):
                values=[r[key] for r in group if r['model']==m]
                baseline=[r[key] for r in group if r['model']=='code']
                out.append(dict(sample=sample,scheme=scheme,target=key,method=m,**compare(values,baseline)))
    save('models',out)


if __name__=='__main__':
    main()
