"""Exhaust the 18 eligible regression choices on the same 13 archived runs."""
from collections import defaultdict
from hashlib import sha256
import json
from benchmark import load, write
from scope_field_fetch import locate
from scope_oracle import NODE, TASK


def main():
    choices=defaultdict(dict)
    results={}
    drops=[]
    for r in load('scope_field'):
        if r['task']!=TASK:
            continue
        a=r['agent']
        data=locate(a,TASK,'report.json').read_bytes()
        assert sha256(data).hexdigest()==r['report']
        s=json.loads(data)[TASK]['tests_status']
        target=s['FAIL_TO_PASS']
        reg=s['PASS_TO_PASS']
        fail=set(reg['failure'])
        all_reg=set(reg['success'])|fail
        assert not set(reg['success']) & fail and NODE in all_reg
        lost=bool(target['failure'])
        results[a]=lost or bool(fail)
        assert results[a]==(r['resolved']=='0')
        group={k for k in all_reg if k.startswith(NODE.split('show_offset')[0].rstrip('_'))}
        assert len(group)==18
        for k in group:
            choices[k][a]=int(lost or k in fail)
        drops.append(dict(agent=a,labels=len(all_reg),original=int(results[a]),
                          no_182=int(lost or bool(fail-{NODE}))))
    assert len(choices)==18
    rows=[]
    for name,d in sorted(choices.items()):
        assert set(d)==set(results)
        rows.append(dict(label=sha256(name.encode()).hexdigest(),boundary=int(name==NODE),
                         detected=sum(d.values()),missed=sum(results.values())-sum(d.values()),
                         rejected=sum(v for a,v in d.items() if not results[a])))
    write('scope_choices.csv',rows)
    write('scope_drop.csv',drops)


if __name__=='__main__':
    main()
