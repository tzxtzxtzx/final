"""Public evaluation artifacts only. Run from project root."""
import csv
import json
import re
import subprocess
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

D = Path('data')
SUB = tomllib.loads(Path('experiment.toml').read_text('utf8'))['submissions']
GOLD = {r['row']['instance_id']: r['row'] for p in (D/'validation/gold').glob('*.json')
        for r in json.loads(p.read_bytes())['rows']}
MAIN = {r['instance_id'] for r in csv.DictReader(open('results/paired_60/features.csv',encoding='utf8'))}
PRIOR = {r['instance_id'] for r in csv.DictReader(open('explore/manifest.csv',encoding='utf8'))}
TASKS = sorted(t for t in GOLD if not t.startswith('django__'))
assert len(GOLD)==500 and all(re.fullmatch(r'[\w.-]+__[\w.-]+-\d+',t) for t in TASKS)


def folder(t,a):
    if t in MAIN:
        return D/'oracle'/a/t
    if t in PRIOR:
        return D/'extension'/t/a
    return D/'expansion'/t/a


def url(t,a,k):
    return f'https://swe-bench-submissions.s3.amazonaws.com/verified/{SUB[a]}/logs/{t}/{k}'


def fetch(job):
    t,a,k=job
    p=folder(t,a)/k
    if p.exists():
        return True
    p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_suffix('.part'+p.suffix)
    result=subprocess.run(['curl.exe','--fail','--silent','--location','--max-time','40','--retry','1',
                           url(t,a,k),'-o',str(tmp)])
    if result.returncode:
        print('missing',job,flush=True)
        return False
    if k=='report.json':
        json.loads(tmp.read_bytes())[t]
    tmp.replace(p)
    return True


if __name__=='__main__':
    jobs=[(t,a,k) for t in TASKS for a in SUB for k in ('report.json','patch.diff')]
    with ThreadPoolExecutor(10) as pool:
        print(len(TASKS),sum(pool.map(fetch,jobs)),len(jobs))
