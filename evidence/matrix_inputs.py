from snapshots import DATA, OUT, CACHE, gold, extra_trace, scopes
from fetch_check import files
from prepare_ab import get
from concurrent.futures import ThreadPoolExecutor
import json
from contrast import write
from benchmark import load
from hashlib import sha256

cases = {'11149':(48,82),'13925':(101,103),'13124':(46,56),'13328':(36,39),
         '13568':(27,36),'11749':(21,34,53,57),'13406':(56,67,73,80),
         '16429':(16,23),'16642':(25,27),'15851':(52,63)}


def prepare():
    history={(r['task'],int(r['step'])):r['summary'] for r in load('snapshots')+load('check_calls')}
    rows=[]
    for t,item in gold().items():
        case=t.split('-')[-1]
        if case not in cases or not t.startswith(('django__','scikit-learn__')):
            continue
        d=DATA/'ab'/case
        d.mkdir(parents=True,exist_ok=True)
        (d/'gold.diff').write_bytes(item['patch'].encode())
        (d/'official.diff').write_bytes(item['test_patch'].encode())
        p=next(p for p in (DATA/'raw/sweagent'/(t+'.json'),CACHE/extra_trace(t,'sweagent'),files(t)[0][0]) if p.exists())
        traj=json.loads(p.read_bytes())['trajectory']
        steps=cases[case]
        for i,j in zip(steps[::2],steps[1::2]):
            a,b=[traj[k-1] for k in (i,j)]
            assert a['action'].strip()==b['action'].strip()
            rows.append(dict(task=t,pair=i,second=j,A=history[t,i],B=history[t,j],commit=item['base_commit'],
                             cmd_sha256=sha256(a['action'].strip().encode()).hexdigest(),
                             gold_sha256=sha256(item['patch'].encode()).hexdigest(),
                             tests_sha256=sha256(item['test_patch'].encode()).hexdigest()))
            x,y=[scopes(r['state']['diff'],t) for r in (a,b)]
            assert x[0]==y[0] and x[1]!=y[1] and x[2]==y[2]
            for k,r in [(i,a),(j,b)]:
                (d/f'{k}.diff').write_bytes((r['state']['diff'].rstrip('\r\n')+'\n').encode())
            print(case,i,item['version'],[l.split(' b/')[1] for l in item['patch'].splitlines() if l.startswith('diff --git')],[[z.splitlines()[0].split(' b/')[-1] for z in group] for group in (x[0],x[1],y[1])],flush=True)
        if t.startswith('django'):
            yield d/'base.tar.gz','https://codeload.github.com/django/django/tar.gz/'+item['base_commit']
    assert len(rows)==12
    write('matrix_inputs.csv',rows)


if __name__=='__main__':
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(get,prepare()))
