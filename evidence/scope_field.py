"""Compare two sets of report labels within the same archived run."""
from hashlib import sha256
import json
from collections import Counter
from benchmark import write
from scope_field_fetch import AGENTS, TARGETS, locate


def classify(report,target):
    path,node,keyword=target
    wanted=path+'::'+node
    flags={}
    for role in ('FAIL_TO_PASS','PASS_TO_PASS'):
        for value in ('success','failure'):
            for label in report.get('tests_status',{}).get(role,{}).get(value,[]):
                if label.startswith(path+'::') and keyword in label.lower():
                    flags.setdefault(label,set()).add(value)
    keep={x for x in flags if x==wanted or x.startswith(wanted+'[')}
    failures={x for x in flags if 'failure' in flags[x]}
    if not keep or len(flags)==len(keep) or any(len(x)>1 for x in flags.values()):
        result='unknown'
    elif not failures:
        result='clean'
    elif failures & keep:
        result='retained'
    else:
        result='lost'
    return dict(status=result,wide=len(flags),narrow=len(keep),failures=len(failures),
                kept_failures=len(failures & keep))


def records():
    for t,target in TARGETS.items():
        for a in AGENTS:
            p,r=[locate(a,t,f) for f in ('patch.diff','report.json')]
            row=dict(task=t,agent=a,patch='',report='',resolved='',status='missing',
                     wide='',narrow='',failures='',kept_failures='')
            if p.exists() and r.exists():
                raw=p.read_bytes()
                data=r.read_bytes()
                rep=json.loads(data)[t]
                row.update(patch=sha256(raw).hexdigest(),report=sha256(data).hexdigest(),
                           resolved=int(rep['resolved']),status='excluded')
                if raw.strip() and rep.get('patch_successfully_applied'):
                    row.update(classify(rep,target))
            yield row


if __name__=='__main__':
    rows=list(records())
    write('scope_field.csv',rows)
    for t in TARGETS:
        print(t,Counter(r['status'] for r in rows if r['task']==t))
    print([(r['agent'],r['task'].split('-')[-1],r['failures']) for r in rows if r['status']=='lost'])
