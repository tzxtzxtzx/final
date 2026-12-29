"""Fetch public action text only for tasks with a directly verified sole regression."""
import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from benchmark import load
from real_inputs import S3, SUB, CACHE, DATA, BASE

AGENTS=('sweagent','openhands','oh_kimi','oh_gpt5','frog')


def jobs():
    for t in sorted({r['task'] for r in load('coverage_logs') if r['tier']=='direct'}):
        for a in AGENTS:
            yield a,t


def path(a,t):
    name=t+'.json'
    choices=[DATA/'replicate_clean'/t/name] if a=='sweagent' else []
    if a=='oh_kimi' and t.endswith('22871'):
        choices.append(DATA/'scope_field/kimi22871.json')
    choices.extend(root/a/name for root in (BASE,CACHE/'deep',DATA/'raw',DATA/'linkage'))
    return next((p for p in choices if p.is_file()),choices[-1])


def fetch(pair):
    a,t=pair
    p=path(a,t)
    if p.exists():
        return True
    p.parent.mkdir(exist_ok=True,parents=True)
    tmp=p.with_suffix('.partial')
    tail=t+'/'+t+'.traj' if a=='sweagent' else t+'.json'
    url=S3+SUB[a]+'/trajs/'+tail
    result=subprocess.run(['curl.exe' if os.name=='nt' else 'curl','--fail','--silent',
                           '--proto','=https','--max-time','260','-C','-','-o',str(tmp),url])
    if result.returncode:
        return False
    json.loads(tmp.read_bytes())
    tmp.replace(p)
    return True


if __name__=='__main__':
    with ThreadPoolExecutor(6) as pool:
        print(sum(pool.map(fetch,jobs())))
