"""Fetch only public patches, evaluation summaries and reference rows, never execute them."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode
import csv
import hashlib
import json
import os
import re
import subprocess
import tomllib
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'explore'
DATA = ROOT / 'data'
CACHE = DATA / 'extension'
CFG = tomllib.loads((ROOT/'experiment.toml').read_text(encoding='utf8'))
AGENTS = tuple(CFG['submissions'])


def read(path):
    with path.open(encoding='utf8', newline='') as f:
        return list(csv.DictReader(f))


def write(name, rows, header=None):
    with (OUT / (name+'.csv')).open('w', encoding='utf8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=header or list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def cohort():
    order = sorted(k.text.split('/')[-1][:-5] for k in ET.parse(DATA/'tasks.xml').findall('.//{*}Key')
                   if k.text.endswith('.json'))
    assert len(order)==len(set(order))==500
    old = {x['instance_id'] for x in read(ROOT/'results/paired_60/features.csv')}
    excluded = set(CFG['excluded']) | old
    labels = {}
    for a in AGENTS:
        r = json.loads((DATA/'oracle'/a/'results.json').read_bytes())
        excluded.update(r['no_logs']+r['no_generation'])
        labels[a] = set(r['resolved'])
    candidates = {}
    for i,t in enumerate(order):
        if t in excluded or sum(t in labels[a] for a in AGENTS)!=1:
            continue
        assert re.fullmatch(r'[\w.-]+__[\w.-]+-\d+', t)
        candidates[t] = i, next(a for a in AGENTS if t in labels[a])
    assert len(old)==60 and len(candidates)==40
    return candidates


def sources():
    for t,(index,_) in cohort().items():
        for a,sub in CFG['submissions'].items():
            for kind in ('report.json','patch.diff'):
                yield t,a,kind,f'https://swe-bench-submissions.s3.amazonaws.com/verified/{sub}/logs/{t}/{kind}'
        params = urlencode(dict(dataset='princeton-nlp/SWE-bench_Verified',config='default',
                                split='test',offset=index,length=1))
        yield t,'reference','row.json','https://datasets-server.huggingface.co/rows?'+params


def fetch(job):
    t,a,name,url = job
    path = CACHE/t/a/name
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        temp = path.with_suffix('.part')
        result = subprocess.run(['curl.exe' if os.name=='nt' else 'curl',
                                 '--fail','--location','--silent','--retry','2','--max-time','45',
                                 '--proto','=https',url,'--output',str(temp)])
        if result.returncode:
            return t,a,name,result.returncode
        temp.replace(path)
    return t,a,name,0


def manifest():
    rows = []
    for t,a,name,url in sources():
        p = CACHE/t/a/name
        buf = p.read_bytes() if p.exists() else None
        rows.append(dict(instance_id=t,source=a,artifact=name,
                         size=len(buf) if buf is not None else '',
                         sha256=hashlib.sha256(buf).hexdigest() if buf is not None else ''))
    return rows


if __name__=='__main__':
    with ThreadPoolExecutor(max_workers=5) as pool:
        status=list(pool.map(fetch,sources()))
    missing=[x for x in status if x[-1]]
    print('Files:',len(status),'missing:',len(missing),missing[:8])
    path=OUT/'manifest.csv'
    rows=manifest()
    if path.exists() and read(path)!=[{k:str(v) for k,v in r.items()} for r in rows]:
        raise SystemExit('Different inputs. Inspect local cache before changing the frozen manifest.')
    if not missing:
        write('manifest',rows)
