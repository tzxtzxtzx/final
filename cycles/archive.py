"""Acquire inert public data in deterministic nested cohorts."""
import csv
import json
import os
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'diagnostics'))
import signals
from corpus import CACHE, CFG, DATA, MODELS, S3, digest, read
from acquire import population

SUB={**CFG['submissions'],**{m['id']:m['submission'] for m in MODELS}}
IDS=sorted(population()[1],key=lambda t:digest(('cycles-v1/'+t).encode()))
OH=('openhands','oh_kimi','oh_gpt5')
BASE=CACHE/'cycles'


def save(name, rows):
    with (HERE/(name+'.csv')).open('w',encoding='utf8',newline='') as file:
        out=csv.DictWriter(file,fieldnames=list(rows[0]),lineterminator='\n')
        out.writeheader()
        out.writerows(rows)


def fetch(items, workers=10, timeout=60):
    pending=[(p,u) for p,u in items if not p.is_file()]
    for start in range(0,len(pending),100):
        chunk=pending[start:start+100]
        config=[]
        for p,u in chunk:
            p.parent.mkdir(exist_ok=True,parents=True)
            config+=['url = '+json.dumps(u),'output = '+json.dumps(p.relative_to(BASE).as_posix()+'.part')]
        r=subprocess.run(['curl.exe' if os.name=='nt' else 'curl','--parallel','--parallel-max',str(workers),
                          '--connect-timeout','12','--max-time',str(timeout),'--proto','=https','--fail',
                          '--silent','--write-out','%{urlnum} %{response_code} %{exitcode}\n','--config','-'],
                         cwd=BASE,text=True,input='\n'.join(config)+'\n',stdout=subprocess.PIPE)
        for line in r.stdout.splitlines():
            idx,code,status=line.split()
            p=chunk[int(idx)][0]
            if code=='200' and status=='0':
                Path(str(p)+'.part').replace(p)
        print(start+len(chunk),'/',len(pending),'missing',sum(not p.exists() for p,u in chunk),flush=True)


def trace(a,t):
    tail=f'{t}/{t}.traj' if a=='sweagent' else t+'.json'
    return BASE/a/(t+'.json'),S3+SUB[a]+'/trajs/'+tail


def artifacts(a,t):
    for k in ('patch.diff','report.json'):
        yield BASE/a/t/k,S3+SUB[a]+'/logs/'+t+'/'+k


def jobs(groups,n):
    for t in IDS[:n]:
        for a in groups:
            yield trace(a,t)


if __name__=='__main__':
    n=int(sys.argv[2])
    if sys.argv[1]=='oh':
        fetch(list(jobs(OH,n)),14)
    elif sys.argv[1]=='logs':
        fetch([x for t in IDS[:n] for x in artifacts('openhands',t)],12)
    else:
        raise SystemExit('Expected oh or logs')
