"""One-at-a-time removal of regression labels, retaining every target label."""
import sys
import json
from hashlib import sha256
from concurrent.futures import ThreadPoolExecutor
from benchmark import write, load
from scope_field_fetch import get, locate


def signature(record):
    outputs={}
    for role in ('FAIL_TO_PASS','PASS_TO_PASS'):
        group=record['tests_status'][role]
        for key in ('success','failure'):
            for test in group[key]:
                if not test or test in outputs:
                    return {}
                outputs[test]=(role,int(key=='failure'))
    return outputs


def extract(row):
    a,t=row['agent'],row['task']
    patch=locate(a,t,'patch.diff')
    if sha256(patch.read_bytes()).hexdigest()!=row['patch']:
        raise ValueError('Patch digest mismatch '+a+' '+t)
    path=locate(a,t,'report.json')
    out=dict(task=t,agent=a,patch=row['patch'],report='',status='missing',target='',regression='',
             resolved='',nf='',nr='',labels='',sole='')
    if not path.exists():
        return out
    raw=path.read_bytes()
    out['report']=sha256(raw).hexdigest()
    r=json.loads(raw)[t]
    if not r.get('patch_successfully_applied') or not r.get('tests_status'):
        return dict(out,status='unavailable')
    labels=signature(r)
    target=[k for k,v in labels.items() if v[0]=='FAIL_TO_PASS']
    reg=[k for k,v in labels.items() if v[0]=='PASS_TO_PASS']
    if not target or not reg:
        return dict(out,status='incomplete')
    nf=sum(labels[k][1] for k in target)
    failed=[k for k in reg if labels[k][1]]
    if bool(nf or failed)==bool(r['resolved']):
        return dict(out,status='inconsistent')
    keys=sorted((k,v[0]) for k,v in labels.items())
    return dict(out,status='ok',target=len(target),regression=len(reg),resolved=int(r['resolved']),
                nf=nf,nr=len(failed),labels=sha256(json.dumps(keys).encode()).hexdigest(),
                sole=sha256(failed[0].encode()).hexdigest() if nf==0 and len(failed)==1 else '')


def main():
    items=[r for r in load('scope_more') if r['state']=='available']
    if '--fetch' in sys.argv:
        with ThreadPoolExecutor(8) as pool:
            jobs=[(r['agent'],r['task'],'report.json') for r in items]
            print(sum(pool.map(get,jobs)),len(jobs))
    write('scope_distribution.csv',[extract(r) for r in items])


if __name__=='__main__':
    main()
