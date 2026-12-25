"""Post hoc measurement checks. No archived code is loaded or executed."""
from pathlib import PurePosixPath
from collections import Counter, defaultdict
from fractions import Fraction
import itertools
import json
import re
import sys
import numpy as np
from scipy.stats import binomtest, mannwhitneyu

from fetch import ROOT, OUT, DATA, CACHE, AGENTS, read, write, cohort, manifest

sys.path.insert(0,str(ROOT/'review'))
from check import positions, adjust
sys.path.insert(0,str(ROOT/'src'))
from align import compare

BASE = ROOT/'results/paired_60'
SWE, OH = 'sweagent','openhands'
PREFIX = {
    'astropy':'astropy/', 'django':'django/', 'matplotlib':'lib/matplotlib/',
    'pylint':'pylint/', 'requests':'requests/', 'pytest':'src/_pytest/',
    'xarray':'xarray/', 'scikit-learn':'sklearn/', 'sphinx':'sphinx/',
    'sympy':'sympy/', 'flask':'src/flask/', 'seaborn':'seaborn/'
}
SIGNALS = re.compile(r'(?:^|[_.-])(?:debug\w*|repro\w*|diagnos\w*|trac\w*|check|verify|verification|demo)(?:[_.-]|$)')
SUITE = re.compile(r'(?:^|[ /])(?:pytest|py\.test|unittest|runtests\.py|bin/test|tox)(?=\s|$)')


def role(task, f):
    repo = task.split('__')[1].rsplit('-',1)[0]
    path=PurePosixPath(f)
    if path.is_absolute() or '..' in path.parts:
        return 'outside'
    if 'tests' in path.parts[:-1] or 'test' in path.parts[:-1]:
        return 'test_tree'
    if f.startswith(PREFIX[repo]) and path.suffix in ('.py','.pyi','.pyx'):
        if path.name.startswith('test_') or path.name.endswith('_test.py'):
            return 'test_name'
        return 'source'
    if path.suffix in ('.md','.rst','.txt') or f.startswith(('doc/','docs/')):
        return 'docs_text'
    if path.suffix in ('.toml','.cfg','.ini','.yaml','.yml') or f=='setup.py':
        return 'config'
    if len(path.parts)==1 and path.suffix=='.py':
        if SIGNALS.search(path.name.lower()):
            return 'probe_name'
        if 'test' in path.stem.lower():
            return 'test_name'
        return 'root_python'
    return 'unknown'


def step(events, pred):
    return next((e['step'] for e in events if pred(e)),None)


def process(t, a, events, queries):
    """Only visible event records and precomputed query IDs enter this function."""
    n=len(events)
    assert list(range(1,n+1))==[e['step'] for e in events]
    edits=[e for e in events if e['event']=='edit']
    created=set()
    for e in edits:
        paths=e['files']
        e['source']=any(role(t,p)=='source' for p in paths)
        e['test_tree']=any(role(t,p)=='test_tree' for p in paths)
        e['existing_proxy']=e['subtype'] in ('str_replace','insert') and not e['has_error'] and any(
            p not in created and role(t,p)!='outside' for p in paths)
        if e['subtype'] in ('create','redirect','copy_move') and not e['has_error']:
            created.update(paths)
    tests=[e for e in events if e['event']=='test' and e['step'] not in queries]
    idx={e['step'] for e in tests}
    suite={e['step'] for e in tests if e['subtype']=='suite' or
           SUITE.search(e['command'].splitlines()[0].split(' -c ')[0].split(' | ')[0])}
    src=[e for e in edits if e['source'] and e['subtype'] in ('str_replace','insert','create')
         and not e['has_error']]
    first=src[0]['step'] if src else None
    last=src[-1]['step'] if src else None
    def div(v): return v/n if v is not None else None
    phases=[]
    for e in events:
        tag={'read':'R','search':'R','edit':'E'}.get(e['event'])
        if e['step'] in idx: tag='T'
        if tag: phases.append(tag)
    motif=''.join(k for k,g in itertools.groupby(phases))
    loops=sum(motif[i:i+3]=='ETE' for i in range(len(motif)-2))
    errs=[i for i,e in enumerate(events) if e['has_error']]
    consecutive=sum(j==i+1 for i,j in zip(errs,errs[1:]))
    # Latency is right-censored if no later test-like call is observed.
    lag=next((i-last for i in sorted(idx) if i>last),None) if last else None
    return dict(agent=a,instance_id=t,steps=n,first_edit=div(edits[0]['step']),
                existing_edit=div(step(edits,lambda e:e['existing_proxy'])),
                test_tree_edit=div(step(edits,lambda e:e['test_tree'] and not e['has_error'])),
                source_step=first,source_at=div(first),last_source_step=last,
                first_to_source=div(first-edits[0]['step']) if first else None,
                src_edits=len(src),source_share=len(src)/len(edits),test_count=len(tests),
                pre_source_tests=sum(i<first for i in idx) if first else None,
                tail_share=div(n-last) if last else None,
                after_last_test=int(lag is not None) if last else None,
                after_last_suite=int(any(i>last for i in suite)) if last else None,
                next_test_lag=lag,after_last_tests=sum(i>last for i in idx) if last else None,
                suite_count=len(suite),error_rate=len(errs)/n,adjacent_errors=consecutive,
                longest_error=max((len(list(g)) for v,g in itertools.groupby(e['has_error'] for e in events) if v),default=0),
                et_cycles=loops,cycles_per100=100*loops/n,compressed_states=len(motif),
                test_after_error=sum(i+2 in idx for i in errs),
                source_by20=int(first<=20) if first else 0,
                prefix20_tests=sum(i<=20 for i in idx),prefix20_n=min(n,20))


def motion():
    q=defaultdict(set)
    for r in read(BASE/'queries.csv'):
        q[r['agent'],r['instance_id']].add(int(r['step']))
    keys={(r['agent'],r['instance_id']) for r in read(BASE/'actions.csv')}
    data=[]
    for a,t in sorted(keys):
        f=DATA/'visible'/a/(t+'.jsonl')
        events=[e for e in map(json.loads,f.read_text(encoding='utf8').splitlines()) if e['event']!='error']
        data.append(process(t,a,events,q[a,t]))
    assert len(data)==120 and sum(x['steps'] for x in data)==8318
    assert sum(x['test_count'] for x in data)==2600
    write('process',data)
    return data


def outcome(t, doc, expected):
    r=doc[t]
    st=r['tests_status']
    f,g=[bool(st[k]['failure']) for k in ('FAIL_TO_PASS','PASS_TO_PASS')]
    if r['resolved']!=expected or expected!=(not f and not g):
        raise ValueError('label_conflict')
    if not f and not st['FAIL_TO_PASS']['success']:
        raise ValueError('no_target_tests')
    return {(0,0):'success',(0,1):'regression_only',(1,0):'target_only',(1,1):'both'}[f,g]


def one_patch(t,patch,reference):
    if patch.strip() and not patch.startswith('diff --git '):
        raise ValueError('unrecognized_patch')
    af,added,changed=positions(patch)
    gold,_,target=positions(reference)
    if not gold: raise ValueError('empty_reference')
    info={f:role(t,f) for f in af|gold}
    old=af-added
    # The narrow filter relies on name signals only. It never deletes a test tree.
    probes={f for f in added if info[f]=='probe_name'}
    rootpy={f for f in added if '/' not in f and f.endswith('.py') and f!='setup.py'}
    src={f for f in info if info[f]=='source'}
    def jac(x):return len(x & gold)/len(x | gold)
    return dict(patch_files=len(af),reference=len(gold),hits=len(af&gold),
                added=len(added),added_gold=len(added&gold),outside_gold=len(af-gold),
                extra_existing=len(old-gold),probe_added=len(probes),root_added=len(rootpy),
                full=jac(af),drop_probe=jac(af-probes),drop_root_py=jac(af-rootpy),
                existing=jac(old),coverage=len(af&gold)/len(gold),
                source_only=len(af&gold&src)/len((af|gold)&src) if gold&src else None,
                context_overlap=compare(patch,reference)['hunk_overlap'],actual_overlap=int(bool(changed&target)),
                patch_positions=len(changed),ref_positions=len(target),
                hit_positions=len(changed&target),
                line_recall=len(changed&target)/len(target) if target else None,
                line_precision=len(changed&target)/len(changed) if changed else None,
                line_jaccard=len(changed&target)/len(changed|target) if changed|target else None
                ),[(info[f],f) for f in sorted(added)]


def patches():
    runs=read(BASE/'features.csv')
    refchecks={(r['agent'],r['instance_id']):r for r in read(OUT.parent/'review/run_checks.csv')}
    orig={(r['agent'],r['instance_id']):r for r in read(BASE/'alignment.csv')}
    tasks=defaultdict(dict)
    for r in runs:tasks[r['instance_id']][r['agent']]=r['resolved']=='True'
    more=cohort()
    assert not set(more)&tasks.keys()
    assert read(OUT/'manifest.csv')==[{k:str(v) for k,v in r.items()} for r in manifest()]
    for t,(_,a) in more.items():tasks[t]={b:a==b for b in AGENTS}
    records=[]; artifacts=[]; rejected=[]
    for t,labels in sorted(tasks.items()):
        new=t in more
        mode='extension' if new else 'original'
        folder=CACHE/t if new else DATA/'oracle'
        pair=[]; added_rows=[]
        try:
            ref=folder/'reference/row.json' if new else folder/'references'/(t+'.json')
            row=json.loads(ref.read_bytes())['rows'][0]['row']
            if row['instance_id']!=t:raise ValueError('reference_id')
            for a in AGENTS:
                p=folder/a if new else folder/a/t
                status=outcome(t,json.loads((p/'report.json').read_bytes()),labels[a])
                patch=(p/'patch.diff').read_bytes().decode().replace('\r\n','\n')
                d,added=one_patch(t,patch,row['patch'])
                if not new:
                    old=orig[a,t]
                    assert row['base_commit']==old['base_commit']
                    assert d['full']==float(old['file_jaccard']) and d['coverage']==float(old['file_coverage'])
                    assert d['existing']==float(refchecks[a,t]['existing'])
                    assert d['actual_overlap']==int(refchecks[a,t]['strict'])
                idcols=dict(sample=mode,agent=a,instance_id=t)
                pair.append(dict(**idcols,status=status,**d))
                for j,(r,f) in enumerate(added,1):
                    added_rows.append(dict(**idcols,file_no=j,role=r,root_python=int('/' not in f and f.endswith('.py') and f!='setup.py')))
        except (ValueError,KeyError,FileNotFoundError,IndexError) as e:
            if not new:raise
            reason=str(e) if isinstance(e,ValueError) and not isinstance(e,json.JSONDecodeError) else type(e).__name__
            rejected.append(dict(instance_id=t,expected_winner=more[t][1],reason=reason[:70]))
            continue
        records.extend(pair)
        artifacts.extend(added_rows)
    write('omissions',rejected,['instance_id','expected_winner','reason'])
    write('patches',records)
    write('added_files',artifacts)
    print('Excluded',Counter(r['reason'] for r in rejected))
    return records


def rate(v):
    return float(np.mean(v)) if v else None


def med(v):
    return float(np.median(v)) if v else None


def contrast(xs):
    high=sum(x>0 for x in xs)
    low=sum(x<0 for x in xs)
    out=dict(n=len(xs),high=high,low=low,tie=len(xs)-high-low,mean=rate(xs),median=med(xs))
    if high+low:
        test=binomtest(high,high+low)
        bound=test.proportion_ci()
        out.update(win_non_ties=high/(high+low),lo=bound.low,hi=bound.high,p=test.pvalue)
    else:
        out.update(win_non_ties=None,lo=None,hi=None,p=1.)
    return out


def paired(data):
    tasks=defaultdict(list)
    for x in data:tasks[x['instance_id']].append(x)
    rows=[]; tables=[]; sweep=[]; stability=[]; shifts=[]
    metrics=['full','existing','drop_probe','drop_root_py','coverage','source_only',
             'context_overlap','actual_overlap','line_jaccard','line_recall','line_precision']
    for t,both in sorted(tasks.items()):
        if sum(x['status']=='success' for x in both)!=1:continue
        w,l=sorted(both,key=lambda r:r['status']!='success')
        row=dict(sample=w['sample'],instance_id=t,winner=w['agent'],repo=t.rsplit('-',1)[0])
        for m in metrics:
            row[m]=w[m]-l[m] if w[m]!=None and l[m]!=None else None
        row.update(winner_added=w['added'],loser_added=l['added'],
                   delta_added=row['full']-row['existing'],
                   delta_existing_extra=row['existing']-row['coverage'])
        rows.append(row)
    rng=np.random.default_rng(20261225)
    for mode in ('original','extension'):
        subset=[r for r in rows if r['sample']==mode]
        assert subset and (mode!='original' or len(subset)==30)
        for group in ('all',SWE,OH):
            sample=[r for r in subset if group=='all' or r['winner']==group]
            tests=[]
            for m in metrics:
                vals=[r[m] for r in sample if r[m] is not None]
                tests.append(dict(sample=mode,winner=group,metric=m,**contrast(vals),holm2=None))
            if group=='all':
                tests[0]['holm2'],tests[1]['holm2']=adjust([r['p'] for r in tests[:2]])
            for result in tests:
                if result['holm2'] is None:result['p']=None
            tables.extend(tests)
            shift=Counter((int(np.sign(r['full'])),int(np.sign(r['existing']))) for r in sample)
            for f,g in itertools.product([1,0,-1],repeat=2):
                shifts.append(dict(sample=mode,winner=group,full=f,existing=g,n=shift[f,g]))
            for k in range(21):
                values=[]
                for r in sample:
                    def value(x):
                        # Credit both sides of an addition if present in gold. Current data has no such hits.
                        assert not x['added_gold']
                        den=x['extra_existing']+x['reference']+Fraction(k,20)*x['added']
                        return Fraction(x['hits'],1)/den
                    w,l=sorted(tasks[r['instance_id']],key=lambda v:v['status']!='success')
                    values.append(value(w)-value(l))
                sweep.append(dict(sample=mode,winner=group,weight=k/20,n=len(values),
                                  high=sum(x>0 for x in values),low=sum(x<0 for x in values),
                                  tie=sum(x==0 for x in values),mean=float(sum(values)/len(values))))
        for m in ['coverage','delta_existing_extra','existing','delta_added','full','drop_probe','drop_root_py']:
            # Resample tasks within winner strata, preserving pairing and the observed quotas.
            strata=[np.array([r[m] for r in subset if r['winner']==a]) for a in (SWE,OH)]
            assert all(len(x)>0 for x in strata)
            boot=[rng.choice(v,size=(10000,len(v))).mean(axis=1) for v in strata]
            for method in ('observed','equal_winners'):
                alpha=len(strata[0])/len(subset) if method=='observed' else .5
                estimate=alpha*strata[0].mean()+(1-alpha)*strata[1].mean()
                low,high=np.quantile(alpha*boot[0]+(1-alpha)*boot[1],[.025,.975])
                loo=[]
                for name in {x['repo'] for x in subset}:
                    arr=[[x[m] for x in subset if x['repo']!=name and x['winner']==a] for a in (SWE,OH)]
                    if not all(arr):continue
                    loo.append(np.mean(arr[0]+arr[1]) if method=='observed' else np.mean([np.mean(v) for v in arr]))
                stability.append(dict(sample=mode,weights=method,term=m,estimate=estimate,
                                      lo=low,hi=high,repo_n=len(loo),omit_min=min(loo),omit_max=max(loo)))
    write('pair_deltas',rows)
    write('comparisons',tables)
    write('transitions',shifts)
    write('weights',sweep)
    write('decomposition',stability)


def trajectories(moves,data):
    lookup={(r['agent'],r['instance_id']):r for r in data if r['sample']=='original'}
    for x in moves:x.update(lookup[x['agent'],x['instance_id']])
    tests=[]; summaries=[]; cases=[]
    fields=['first_edit','existing_edit','test_tree_edit','source_at','source_step',
            'first_to_source','src_edits','source_share','test_count','pre_source_tests',
            'tail_share','after_last_test','after_last_suite','next_test_lag','after_last_tests',
            'suite_count','error_rate','adjacent_errors','longest_error','et_cycles','cycles_per100',
            'compressed_states','test_after_error','source_by20','prefix20_tests',
            'patch_files','added','full','existing','coverage','line_recall','line_precision','line_jaccard']
    for a in AGENTS:
        group=[r for r in moves if r['agent']==a]
        for m in fields:
            x,y=[[r[m] for r in group if (r['status']=='success')==ok and r[m]!=None] for ok in (True,False)]
            if not x or not y:continue
            d=rate([float((i>j)-(i<j)) for i in x for j in y])
            p=mannwhitneyu(x,y,method='asymptotic',alternative='two-sided').pvalue
            tests.append(dict(agent=a,metric=m,n_success=len(x),n_failure=len(y),mean_success=rate(x),
                              mean_failure=rate(y),median_success=med(x),median_failure=med(y),delta=d,p=p))
    for r,adj in zip(tests,adjust([r['p'] for r in tests])):r['holm_all']=adj
    for a in ('all',SWE,OH):
        group=[r for r in moves if a=='all' or r['agent']==a]
        for category in ('success','target_only','regression_only','both'):
            runs=[r for r in group if r['status']==category]
            for m in fields:
                vals=[r[m] for r in runs if r[m]!=None]
                summaries.append(dict(agent=a,status=category,metric=m,total=len(runs),n=len(vals),
                                      median=med(vals),mean=rate(vals)))
    for r in moves:
        if r['status']=='success':continue
        cases.append({k:r[k] for k in ['agent','instance_id','status','source_step','last_source_step',
                      'after_last_test','after_last_suite','et_cycles','full','existing','coverage','actual_overlap']})
    write('screen',tests)
    write('failure_profiles',summaries)
    write('failure_cases',cases)


def main():
    moves=motion()
    data=patches()
    paired(data)
    trajectories(moves,data)
    print('Process:',len(moves),'Patches:',Counter(r['sample'] for r in data))
    print('Complete. Original study files unchanged.')


if __name__=='__main__':
    main()
