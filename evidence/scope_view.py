"""Build evidence-only offline view with strict reconciliation of published labels."""
import json
from collections import Counter
from benchmark import load
from contrast import OUT


def build():
    panel=load('scope_field')
    logs={(r['task'],r['agent']):r for r in load('scope_logs')}
    equal={r['agent']:r for r in load('scope_budget')}
    oracle={r['agent']:r for r in load('scope_oracle')}
    assert len(panel)==len({(r['task'],r['agent']) for r in panel})==65
    assert {k for k in logs}=={(r['task'],r['agent']) for r in panel if r['status']=='lost'}
    assert len(oracle)==len(equal)==13
    assert len({r['edit'] for r in equal.values() if r['edit']})==13
    rows=[]
    for r in panel:
        a,t=r['agent'],r['task']
        row=dict(task=t,agent=a,status=r['status'],patch=r['patch'][:10],
                 wide=r['wide'],narrow=r['narrow'],signal=logs.get((t,a),{}).get('signal',''))
        if t.endswith('22871'):
            b=equal[a]
            assert b['day182']==oracle[a]['actual_fail']
            assert b['broad']==str(int(r['status']=='lost'))
            assert int(r['resolved'])==1-max(int(b['target']),int(b['day182']))
            row.update(target=int(b['target']),day182=int(b['day182']),ordinary=int(b['narrow']))
            row['projected']=int(oracle[a]['projected_fail'])
        rows.append(row)
    return rows


if __name__=='__main__':
    rows=build()
    print(Counter(r['status'] for r in rows))
    tasks=[r for r in load('scope_tasks') if r['mode']=='aligned']
    for task in tasks:
        task['direct']=len({r['patch'] for r in load('scope_sites')
                            if r['task']==task['task'] and r['conflict']=='0' and r['tier']=='direct'})
    text='const scopeData='+json.dumps(rows,separators=(',',':'))+';\n'
    text+='const removalData='+json.dumps(tasks,separators=(',',':'))+';\n'
    (OUT/'scope-data.js').write_text(text,encoding='utf8')
