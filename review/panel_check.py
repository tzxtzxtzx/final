"""Audit a deterministic 12 tasks per added submission using single-task records."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import subprocess
import sys
from panel import BASE, NEW, OUT, read, save, sources, predictions, positions


def subset():
    for a,s in NEW.items():
        ids=[r['instance_id'] for r in read(OUT/'non_django_inputs.csv') if r['agent']=='sweagent'
             and r['status']=='ok' and r['instance_id']!='psf__requests-1142']
        assert len(ids)==256
        for t in sorted(ids,key=lambda t:sha256((a+'/'+t).encode()).hexdigest())[:12]:
            yield a,s,t


def fetch(job):
    a,s,t=job
    for f in ['report.json','patch.diff']:
        p=BASE/a/t/f
        if p.exists():
            continue
        p.parent.mkdir(exist_ok=True,parents=True)
        url=f'https://swe-bench-submissions.s3.amazonaws.com/verified/{s}/logs/{t}/{f}'
        tmp=p.with_suffix('.temp')
        if not subprocess.call(['curl.exe','--fail','--silent','--location','--retry','1','--max-time','35',url,'-o',str(tmp)]):
            tmp.replace(p)


def check():
    rows=[]
    for path,_ in sources():
        if path.name=='results.json':
            continue
        a=path.parent.name
        pred=predictions(path)
        ok=set(json.loads((path.parent/'results.json').read_bytes())['resolved'])
        for m,s,t in subset():
            if a!=m:
                continue
            report=BASE/a/t/'report.json'
            patch=BASE/a/t/'patch.diff'
            label=json.loads(report.read_bytes()).get(t,{}).get('resolved') if report.exists() else None
            match=None
            if patch.exists() and patch.stat().st_size and len(pred[t])==1 and pred[t][0]:
                try:
                    match=positions(pred[t][0].lstrip())==positions(patch.read_text('utf8'))
                except (ValueError,IndexError):
                    pass
            rows.append(dict(agent=a,task=t,listed=t in ok,reported=label,same_positions=match,
                    report_hash=sha256(report.read_bytes()).hexdigest() if report.exists() else '',
                    patch_hash=sha256(patch.read_bytes()).hexdigest() if patch.exists() else ''))
    save(OUT/'panel_check.csv',rows)


if __name__=='__main__':
    if '--fetch' in sys.argv:
        with ThreadPoolExecutor(6) as pool:
            list(pool.map(fetch,subset()))
    else:
        check()
