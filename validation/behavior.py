"""Observe summary evidence, retries and fixed-prefix behavior in the 120 original runs."""
from collections import Counter, defaultdict
import json
import re
import sys
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
from scipy.stats import rankdata
from acquire import DATA, ROOT, read, save, digest

sys.path.insert(0,str(ROOT/'src'))
from events import sweagent, openhands
sys.path.insert(0,str(ROOT/'explore'))
from analyze_more import role

ANSI=re.compile(r'\x1b\[[0-9;?]*[ -/]*[@-~]')
UNIT=re.compile(r'^Ran (\d+) tests? in [\d.]+s\s*\n\s*(OK|FAILED|ERROR)\b([^\n]*)',re.M)
PYTEST=re.compile(r'^(?:=+\s*)?((?:\d+ (?:passed|failed|skipped|xfailed|xpassed|deselected|warnings?|errors?)'
                  r'(?:, )?)+)\s+in\s+[\d.]+s(?: \([\d:]+\))?\s*=*\s*$',re.I)


def summaries(obs):
    obs=ANSI.sub('',obs.replace('\r',''))
    result=[]
    for match in UNIT.finditer(obs):
        n=int(match[1])
        skipped=re.search(r'skipped=(\d+)',match[3])
        if not n or (skipped and int(skipped[1])>=n):state='none_run'
        else:state='pass' if match[2]=='OK' else 'fail'
        result.append(('unittest',state,n))
    for line in obs.splitlines():
        # OpenHands often pads a short pytest summary to a terminal width of 1000.
        line=line.strip(' =\t')
        if len(line)>512:continue
        match=PYTEST.fullmatch(line.strip())
        if not match:continue
        count={k.lower():int(n) for n,k in re.findall(r'(\d+) (\w+)',match[1])}
        n=count.get('passed',0)+count.get('failed',0)
        errors=count.get('errors',0)+count.get('error',0)
        if not n:state='error_only' if errors else 'none_run'
        else:state='fail' if errors or count.get('failed',0) else 'pass'
        result.append(('pytest',state,n))
    return result


def state_of(sums):
    states={x[1] for x in sums}
    if not states:return 'unobserved'
    if 'fail' in states or ('pass' in states and 'error_only' in states):return 'fail'
    if 'pass' in states:return 'pass'
    if 'error_only' in states:return 'error_only'
    return 'none_run'


def source_edit(x,task):
    return (x['event']=='edit' and not x['has_error'] and x['subtype'] in ('str_replace','insert','create')
            and any(role(task,p)=='source' for p in x['files']))


def prefix_features(events):
    # No eventual trajectory length, final patch, task outcome or future event.
    c=Counter(x['event'] for x in events)
    test=[x for x in events if x['probe']]
    return dict(read=c['read'],search=c['search'],edit=c['edit'],test=len(test),
                errors=sum(x['has_error'] for x in events),src=sum(x['source'] for x in events),
                ran=sum(x['state'] in ('pass','fail') for x in test),
                passed=sum(x['state']=='pass' for x in test))


def observations():
    base=ROOT/'results/paired_60'
    q={(x['agent'],x['instance_id'],int(x['step'])) for x in read(base/'queries.csv')}
    keys=sorted({(x['agent'],x['instance_id']) for x in read(base/'actions.csv')})
    tests=[]; runs=[]; prefixes=[]; pairs=[]
    for a,t in keys:
        info=dict(agent=a,instance_id=t)
        raw=json.loads((DATA/'raw'/a/(t+'.json')).read_bytes())
        stream=(sweagent if a=='sweagent' else openhands)(raw)
        path=DATA/'visible'/a/(t+'.jsonl')
        events=[x for x in map(json.loads,path.read_text(encoding='utf8').splitlines()) if x['event']!='error']
        trials=[]; cmds={}
        for (i,cmd,obs,call_id),x in zip(stream,events,strict=True):
            assert (i,cmd[:500],call_id)==(x['source_index'],x['command'],x['call_id'])
            step=x['step']
            x['source']=source_edit(x,t)
            x['probe']=x['event']=='test' and (a,t,step) not in q
            sums=summaries(obs) if x['probe'] else []
            x['state']=state_of(sums)
            if x['probe']:
                code=cmd.strip()
                cmds.setdefault(code,len(cmds)+1)
                trial=dict(**info,step=step,index=i,local_command=cmds[code],state=x['state'],
                           summaries=len(sums),framework='+'.join(sorted(set(v[0] for v in sums))),
                           has_error=int(x['has_error']),max_reported=max((v[2] for v in sums),default=None))
                tests.append(trial)
                trials.append(trial)
        src=[x['step'] for x in events if x['source']]
        assert src
        last=max(src)
        for k in (10,20,30):
            if len(events)>=k:
                prefixes.append(dict(**info,k=k,**prefix_features(events[:k])))
        after=[x for x in trials if x['step']>last]
        seen=set()
        for j,r in enumerate(trials):
            command=r['local_command']
            if command in seen or r['state']!='fail':continue
            seen.add(command)
            later=[z for z in trials[j+1:] if z['local_command']==command]
            first=later[0] if later else None
            good=next((z for z in later if z['state']=='pass'),None)
            pairs.append(dict(**info,command=command,fail_step=r['step'],
                            retry_step=first['step'] if first else None,
                            retry_state=first['state'] if first else None,
                            pass_step=good['step'] if good else None,
                            source_between=int(any(r['step']<s<good['step'] for s in src)) if good else None))
        run=dict(**info,tests=len(trials),last_source=last,after=len(after),
                 ran_after=sum(z['state'] in ('pass','fail') for z in after),
                 pass_after=sum(z['state']=='pass' for z in after),
                 fail_after=sum(z['state']=='fail' for z in after),
                 last_observed=next((z['state'] for z in reversed(after) if z['state'] in ('pass','fail')),None))
        runs.append(run)
    assert len(tests)==2600
    save('test_calls',tests)
    save('verification',runs)
    save('retries',pairs)
    save('prefix_features',prefixes)
    return runs,prefixes


def auc(y,p):
    n=int(y.sum());m=len(y)-n
    return (rankdata(p)[y==1].sum()-n*(n+1)/2)/(m*n) if n*m else None


def train(x,y,xt):
    # Unpenalized intercept. Scale fitted only on the training fold.
    mu=x.mean(0);sd=x.std(0);sd[sd==0]=1
    def design(z):return np.column_stack([np.ones(len(z)),(z-mu)/sd])
    a=design(x)
    def loss(b):
        v=a@b
        return (np.logaddexp(0,v).sum()-v@y+np.dot(b[1:],b[1:])/2,
                a.T@(expit(v)-y)+np.r_[0,b[1:]])
    opt=minimize(loss,np.zeros(a.shape[1]),jac=True,method='L-BFGS-B')
    assert opt.success
    return expit(design(xt)@opt.x)


def early(features,labels):
    scores=[]; results=[]
    for a in ('sweagent','openhands'):
        for k in (10,20,30):
            block=[r for r in features if r['agent']==a and r['k']==k]
            y=np.array([labels[a,r['instance_id']] for r in block])
            x=np.array([[v for key,v in r.items() if key not in ('agent','instance_id','k')] for r in block],float)
            repo=np.array([r['instance_id'].rsplit('-',1)[0] for r in block])
            for rule in ('repo','task'):
                folds=repo if rule=='repo' else np.array([int(digest(r['instance_id'].encode())[:8],16)%5 for r in block])
                pred=np.zeros(len(x));baseline=np.zeros(len(x))
                for f in sorted(set(folds)):
                    out=folds==f
                    pred[out]=train(x[~out],y[~out],x[out])
                    baseline[out]=y[~out].mean()
                for r,score,b in zip(block,pred,baseline):
                    scores.append(dict(agent=a,instance_id=r['instance_id'],step=k,hold_out=rule,
                                       success=labels[a,r['instance_id']],score=score,baseline=b))
                # Pooled OOF ranks can be distorted by differing fold prevalence.
                ranks=[(auc(y[folds==f],pred[folds==f]),sum(y[folds==f])*sum(1-y[folds==f]))
                       for f in sorted(set(folds))]
                within=sum(v*w for v,w in ranks if w)/sum(w for v,w in ranks)
                results.append(dict(agent=a,k=k,hold_out=rule,n=len(y),positive=int(y.sum()),
                                    pooled_auc=auc(y,pred),within_fold_auc=within,
                                    brier=np.mean((pred-y)**2),prior_brier=np.mean((baseline-y)**2)))
    save('prefix_scores',scores)
    save('early',results)


def main():
    runs,features=observations()
    labels={(x['agent'],x['instance_id']):int(x['resolved']=='True')
            for x in read(ROOT/'results/paired_60/features.csv')}
    out=[]
    for a in ('sweagent','openhands'):
        for success in (1,0):
            group=[r for r in runs if r['agent']==a and labels[a,r['instance_id']]==success]
            out.append(dict(agent=a,resolved=success,n=len(group),**{key:sum(r[key]>0 for r in group)
                       for key in ('after','ran_after','pass_after','fail_after')},
                       final_pass=sum(r['last_observed']=='pass' for r in group)))
    save('verification_groups',out)
    early(features,labels)


if __name__=='__main__':
    main()
