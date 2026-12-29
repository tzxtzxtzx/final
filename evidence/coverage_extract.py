"""Make the report comparisons reproducible without publishing source or logs."""
from hashlib import sha256
import json
from benchmark import write, load
from coverage_fetch import tasks
from scope_distribution import signature
from scope_field_fetch import AGENTS, locate


def digest(raw):
    return sha256(raw).hexdigest()


def tag(s):
    return digest(s.encode())[:20]


def extract(t,a,names,group):
    row=dict(task=t,group=group,agent=a,status='missing',patch='',report='',labels='',
             targets='',regressions='',target_fail='',reg_fail='')
    p=locate(a,t,'patch.diff')
    if not p.exists():
        return row
    raw=p.read_bytes()
    row['patch']=digest(raw)
    if not raw.strip():
        return dict(row,status='empty')
    path=locate(a,t,'report.json')
    if not path.exists():
        return row
    data=path.read_bytes()
    report=json.loads(data)[t]
    row['report']=digest(data)
    if not report.get('patch_successfully_applied') or not report.get('tests_status'):
        return dict(row,status='unavailable')
    labels=signature(report)
    targets=sorted(k for k,v in labels.items() if v[0]=='FAIL_TO_PASS')
    regs=sorted(k for k,v in labels.items() if v[0]=='PASS_TO_PASS')
    if not targets or not regs:
        return dict(row,status='incomplete')
    tf=[k for k in targets if labels[k][1]]
    rf=[k for k in regs if labels[k][1]]
    if bool(tf or rf)==bool(report['resolved']):
        return dict(row,status='inconsistent')
    for name in rf:
        assert names.setdefault((t,tag(name)),name)==name
    return dict(row,status='ok',labels=digest(json.dumps([targets,regs]).encode()),
                targets=len(targets),regressions=len(regs),target_fail=len(tf) or '',
                reg_fail='|'.join(tag(k) for k in rf))


def main():
    old={r['task'] for r in load('scope_more')}
    names={}
    rows=[extract(t,a,names,'prior' if t in old else 'extension') for t in tasks() for a in AGENTS]
    write('coverage_records.csv',rows)
    write('coverage_labels.csv',[dict(task=t,label=k,family=tag(v.partition('[')[0]),parameter=int('[' in v))
                                 for (t,k),v in sorted(names.items())])
    print(len(rows),len(names))


if __name__=='__main__':
    main()
