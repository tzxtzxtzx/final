"""Cross-submission measurement, with task as the unit of comparison."""
import ast
from collections import Counter, defaultdict
from fractions import Fraction
import json
import re
import warnings
import numpy as np
from scipy.stats import binomtest
from acquire import MODELS, CACHE, OUT, ROOT, read, save, population, audit_ids, urls, freeze
from functions_sample import gold, candidates, positions
from check import adjust

KEYS = ('line_recall','file_jaccard','file_coverage','line_jaccard','any_hit',
        'func_recall','func_only','func_either')
SEED=20261226


def predictions(path):
    records=([json.loads(line) for line in path.read_bytes().splitlines() if line.strip()]
             if path.suffix=='.jsonl' else json.loads(path.read_bytes()))
    lookup=defaultdict(list)
    for key,r in (records.items() if isinstance(records,dict) else ((None,r) for r in records)):
        if isinstance(r,str) and key:
            lookup[key].append(r)
        else:
            t=r.get('instance_id',key)
            if key and key!=t:raise ValueError('key mismatch')
            lookup[t].append(r.get('model_patch'))
    return lookup


def parse(patch):
    if not patch or not patch.strip():return 'empty',None
    if not patch.lstrip().startswith('diff --git '):return 'unsupported_header',None
    try:
        f,_,pos=positions(patch.lstrip())
    except (ValueError,IndexError):
        return 'unsupported_diff',None
    if not f or not pos:return 'no_positions',None
    return 'ok',(f,pos)


def functions(text,file):
    # Parse only. No module is imported from the cached benchmark.
    with warnings.catch_warnings():
        warnings.simplefilter('ignore',SyntaxWarning)
        tree=ast.parse(text)
    ranges=[]
    for node in ast.walk(tree):
        if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):
            start=min([node.lineno]+[d.lineno for d in node.decorator_list])
            ranges.append((node.end_lineno-start,start,node.end_lineno))
    ranges.sort()
    def locate(changes):
        found=set()
        for path,index in changes:
            if path!=file:continue
            for _,lo,hi in ranges:
                if 2*lo<=index<=2*hi:
                    found.add(lo)
                    break
        return found
    return locate


def function_sample(ref):
    subset=candidates(ref)
    freeze([(p,url) for t,f,p,url in subset],'code_inputs')
    table=[]; lookup={}
    for t,file,path,url in subset:
        p=CACHE/path
        state='missing'; n=None
        if p.exists():
            try:
                loc=functions(p.read_bytes(),file)
                target=loc(positions(ref[t]['patch'])[2])
                n=len(target)
                state='ok' if target else 'no_reference_function'
                if target:lookup[t]=loc,target
            except (SyntaxError,ValueError,UnicodeError,RecursionError):
                state='parse_error'
        table.append(dict(instance_id=t,state=state,functions=n))
    save('ast_sample',table)
    return lookup


def measure(agent, target, scope):
    files,changes=agent
    goldfiles,ref=target
    n=len(changes&ref)
    row=dict(file_count=len(files),gold_count=len(goldfiles),file_hits=len(files&goldfiles),
             positions=len(changes),gold_positions=len(ref),hits=n,
             line_recall=Fraction(n,len(ref)),file_jaccard=Fraction(len(files&goldfiles),len(files|goldfiles)),
             file_coverage=Fraction(len(files&goldfiles),len(goldfiles)),
             line_jaccard=Fraction(n,len(changes|ref)),any_hit=int(n>0),
             func_recall=None,func_only=None,func_either=None)
    if scope:
        locate,targets=scope
        common=locate(changes)&targets
        row.update(func_recall=Fraction(len(common),len(targets)),func_only=int(bool(common) and not n),
                   func_either=int(bool(common) or n>0))
    return row


def collect():
    freeze(list(urls()),'inputs')
    ref=gold()
    pool,holdout=population()
    scope=function_sample(ref)
    base={}
    for t in pool:
        status,b=parse(ref[t]['patch'])
        if status=='ok':base[t]=b
    rows=[]; checks=[]; coverage=[]
    for model in MODELS:
        m=model['id']
        folder=CACHE/m
        pred=predictions(folder/model['artifact'])
        labels=json.loads((folder/'results.json').read_bytes())
        ok=set(labels['resolved'])
        audit=audit_ids(m)
        assert not (set(pred)-set(pool)) and ok<=set(pool)
        for t in pool:
            values=pred.get(t,[])
            patch=values[0] if len(values)==1 else None
            status,parsed=parse(patch)
            if t in labels['no_logs']:status='no_logs'
            elif t in labels['no_generation']:status='no_generation'
            elif not values:status='missing_prediction'
            elif len(values)>1:status='duplicate'
            elif t not in base:status='bad_reference'
            if t in audit:
                report=folder/t/'report.json'
                file=folder/t/'patch.diff'
                actual=None
                if report.exists():
                    actual=json.loads(report.read_bytes()).get(t,{}).get('resolved')
                same=None
                differences={}
                if file.exists() and parsed is not None:
                    _,q=parse(file.read_bytes().decode('utf8',errors='replace'))
                    if q is not None:
                        same=int(q==parsed)
                        for source,patch_set in (('batch',parsed),('log',q)):
                            d=measure(patch_set,base[t],None)
                            for field in ('line_recall','file_jaccard'):
                                differences[source+'_'+field]=float(d[field])
                checks.append(dict(submission=m,instance_id=t,listed=int(t in ok),
                                   reported=None if actual is None else int(actual),
                                   same_files_positions=same,eligible=int(status=='ok'),
                                   **{s+'_'+k:differences.get(s+'_'+k)
                                      for s in ('batch','log') for k in ('line_recall','file_jaccard')}))
            r=dict(submission=m,instance_id=t,repo=ref[t]['repo'],new=int(t in holdout),
                   resolved=int(t in ok),status=status)
            coverage.append(r)
            if status=='ok':
                rows.append(dict(**r,**measure(parsed,base[t],scope.get(t))))
    save('eligibility',coverage)
    save('audit',checks)
    save('scores',[{k:float(v) if isinstance(v,Fraction) else v for k,v in r.items()} for r in rows])
    return rows,checks


def matched(rows,metric,minimum):
    tasks=defaultdict(list)
    for r in rows:
        if r[metric] is not None:tasks[r['instance_id']].append(r)
    for t,group in tasks.items():
        win,loss=[[r[metric] for r in group if r['resolved']==i] for i in (1,0)]
        if win and loss and len(group)>=minimum:
            a,b=sum(win,Fraction())/len(win),sum(loss,Fraction())/len(loss)
            yield dict(instance_id=t,repo=group[0]['repo'],wins=len(win),losses=len(loss),
                       metric=metric,success=float(a),failure=float(b),delta=float(a-b))


def describe(rows,bootstrap=False):
    v=np.array([r['delta'] for r in rows],dtype=float)
    pos=int(sum(v>0));neg=int(sum(v<0))
    p=binomtest(pos,pos+neg).pvalue if pos+neg else 1.
    lo=hi=None
    if bootstrap and len(v):
        est=np.random.default_rng(SEED).choice(v,(10000,len(v))).mean(axis=1)
        lo,hi=np.quantile(est,[.025,.975])
    return dict(n=len(v),high=pos,low=neg,tie=len(v)-pos-neg,
                mean=v.mean() if len(v) else None,lo=lo,hi=hi,p=p,holm=None)


def summary(rows,checks):
    fresh=[r for r in rows if r['new']]
    conflicts={x['instance_id'] for x in checks if x['reported'] not in (x['listed'],None)
               or x['same_files_positions']==0}
    complete=len(MODELS)
    groups=[('primary',fresh,complete),('available',fresh,2),
            ('full_index',rows,complete),('audit_conflicts_removed',
            [r for r in fresh if r['instance_id'] not in conflicts],complete)]
    groups += [('omit_'+r['id'],[x for x in fresh if x['submission']!=r['id']],complete-1) for r in MODELS]
    groups += [('omit_'+repo,[x for x in fresh if x['repo']!=repo],complete)
               for repo in sorted({x['repo'] for x in fresh})]
    measures=[]; pairs=[]
    for name,g,minimum in groups:
        for metric in (KEYS if name in ('primary','available') else KEYS[:2]):
            dif=list(matched(g,metric,minimum))
            if name in ('primary','available'):
                pairs.extend(dict(sample=name,**r) for r in dif)
            item=dict(sample=name,metric=metric,**describe(dif,name in ('primary','available','full_index')))
            if name!='primary' or metric not in KEYS[:2]:item['p']=None
            measures.append(item)
    for r,p in zip(measures,adjust([m['p'] for m in measures[:2]])):r['holm']=p
    save('matched',pairs)
    save('validation',measures)
    separate=[]
    for model in MODELS:
        m=model['id']
        for metric in KEYS:
            w,l=[np.array([float(x[metric]) for x in fresh if x['submission']==m and
                         x['resolved']==i and x[metric]!=None]) for i in (1,0)]
            if len(w) and len(l):
                separate.append(dict(submission=m,metric=metric,success_n=len(w),failure_n=len(l),
                            success_mean=w.mean(),failure_mean=l.mean(),delta=np.sign(np.subtract.outer(w,l)).mean()))
    save('by_model',separate)
    print('Main:',measures[:2])


if __name__=='__main__':
    summary(*collect())
