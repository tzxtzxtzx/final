"""Fetch public SWE-bench data as inert text, never apply or execute patches."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import json
import os
import re
import subprocess
import tomllib
import xml.etree.ElementTree as ET

OUT = Path(__file__).resolve().parent
ROOT = OUT.parent
DATA = ROOT/'data'
CACHE = DATA/'validation'
S3 = 'https://swe-bench-submissions.s3.amazonaws.com/verified/'
RAW = 'https://raw.githubusercontent.com/SWE-bench/experiments/main/evaluation/verified/'


def read(p):
    with p.open(encoding='utf8',newline='') as f:
        return list(csv.DictReader(f))


def save(name, rows):
    with (OUT/(name+'.csv')).open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


MODELS=read(OUT/'models.csv')


def digest(b):
    return hashlib.sha256(b).hexdigest()


def population():
    tasks={i.text.split('/')[-1][:-5] for i in ET.parse(DATA/'tasks.xml').findall('.//{*}Key')
           if i.text.endswith('.json')}
    prior={r['instance_id'] for r in read(ROOT/'explore/manifest.csv')}
    prior.update(r['instance_id'] for r in read(ROOT/'results/paired_60/features.csv'))
    prior.update(tomllib.loads((ROOT/'experiment.toml').read_text(encoding='utf8'))['excluded'])
    prior.update(json.loads((DATA/'oracle/openhands/results.json').read_bytes())['no_logs'])
    assert len(tasks)==500 and len(prior)==103 and prior<tasks
    assert all(re.fullmatch(r'[\w.-]+__[\w.-]+-\d+',t) for t in tasks)
    return sorted(tasks),sorted(tasks-prior)


def audit_ids(model):
    return sorted(population()[1],key=lambda t:digest((model+'/'+t).encode()))[:12]


def urls():
    for offset in range(0,500,50):
        yield f'gold/{offset}.json',('https://datasets-server.huggingface.co/rows?dataset=princeton-nlp%2F'
                                      f'SWE-bench_Verified&config=default&split=test&offset={offset}&length=50')
    for r in MODELS:
        m,s,f=r['id'],r['submission'],r['artifact']
        github=s.replace('20250805-openhands','20250805_openhands')
        yield f'{m}/results.json',RAW+github+'/results/results.json'
        yield f'{m}/{f}',S3+s+'/'+f
        meta='metadata.yml' if m=='oh_qwen' else 'metadata.yaml'
        yield f'{m}/metadata.yaml',RAW+github+'/'+meta
    for r in MODELS:
        for t in audit_ids(r['id']):
            for k in ('report.json','patch.diff'):
                yield f"{r['id']}/{t}/{k}",S3+r['submission']+'/logs/'+t+'/'+k


def download(job):
    key,url=job
    path=CACHE/key
    if path.is_file():return 0
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+'.part')
    res=subprocess.run(['curl.exe' if os.name=='nt' else 'curl','--fail','--location','--silent',
                        '--retry','2','--max-time','420' if 'preds.' in key else '55',
                        '--proto','=https',url,'-o',str(tmp)])
    if res.returncode:return res.returncode
    tmp.replace(path)
    return 0


def freeze(jobs,name,create=False):
    vals=[]
    for key,_ in jobs:
        p=CACHE/key
        b=p.read_bytes() if p.exists() else None
        vals.append(dict(path=key,size=str(len(b)) if b is not None else '',sha256=digest(b) if b is not None else ''))
    if create and not (OUT/(name+'.csv')).exists():save(name,vals)
    elif read(OUT/(name+'.csv'))!=vals:raise ValueError('Input drift: '+name)


def batch(jobs):
    with ThreadPoolExecutor(5) as pool:
        for i,(job,status) in enumerate(zip(jobs,pool.map(download,jobs)),1):
            if status:print('unavailable',job[0],status,flush=True)
            if i%30==0:print('attempted',i,flush=True)


if __name__=='__main__':
    jobs=list(urls())
    batch(jobs)
    missing=[k for k,_ in jobs if not (CACHE/k).exists()]
    print('Files',len(jobs),'missing',len(missing))
    if not missing:freeze(jobs,'inputs',True)
