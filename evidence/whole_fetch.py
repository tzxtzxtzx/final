"""Download only public archive JSON, never execute commands in it."""
from concurrent.futures import ThreadPoolExecutor
from urllib.request import urlopen
from urllib.error import HTTPError
from collections import Counter
import json,re
from autosmt_sources import ROOT,AGENTS,DATA,digest
from benchmark import load,write

CACHE=DATA/'whole_external'


def selection():
    tasks={v['task'] for v in load('autosmt_inventory') if v['layer']=='reference'}
    for repo in sorted({t.split('__')[0] for t in tasks}-{'django'}):
        pool=[t for t in tasks if t.startswith(repo+'__')]
        yield from sorted(pool,key=lambda t:digest(('whole-v1/'+t).encode()))[:8]


def fetch(t):
    if not re.fullmatch(r'[A-Za-z0-9_.-]+',t):
        raise ValueError(t)
    path=CACHE/(t+'.json')
    url=ROOT+AGENTS['swe']+'/trajs/'+t+'/'+t+'.traj'
    row=dict(task=t,status='ok',sha='')
    try:
        if path.is_file():
            data=path.read_bytes()
        else:
            with urlopen(url,timeout=35) as r:
                data=r.read(8000001)
        if len(data)>8000000:
            row['status']='size'
        elif not isinstance(json.loads(data).get('trajectory'),list):
            row['status']='format'
        else:
            row['sha']=digest(data)
            if not path.exists():
                path.write_bytes(data)
    except HTTPError as e:
        row['status']=str(e.code)
    except (OSError,ValueError) as e:
        row['status']=type(e).__name__
    return row


if __name__=='__main__':
    CACHE.mkdir(exist_ok=True)
    with ThreadPoolExecutor(6) as pool:
        rows=list(pool.map(fetch,selection()))
    write('whole_external.csv',rows)
    print(Counter(v['status'] for v in rows))
