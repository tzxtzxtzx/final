"""Check single-part public S3 ETags as transport checksums, plus JSON structure."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from hashlib import md5,sha256
import subprocess, json,re,sys
from replicate_fetch import load,files,write
from snapshots import DATA

ROOT=DATA/'replicate_clean'


def matches(raw,tag):
    if '-' not in tag:
        return md5(raw).hexdigest()==tag
    size=8*1024*1024
    parts=[md5(raw[i:i+size]).digest() for i in range(0,len(raw),size)]
    return md5(b''.join(parts)).hexdigest()+'-'+str(len(parts))==tag


def run(job):
    t,i=job
    p,url=files(t)[i]
    clean=ROOT/t/p.name
    if '--repair-overlap' in sys.argv:
        clean.parent.mkdir(parents=True,exist_ok=True)
        temp=clean.with_suffix('.download')
        subprocess.run(['curl.exe','--fail','--location','--silent','--show-error','--max-time','1600',
                        '--retry','1','-o',str(temp),url],check=True)
        json.loads(temp.read_bytes())
        temp.replace(clean)
    if clean.exists():
        p=clean
    meta=clean.with_suffix('.headers')
    if '--offline' not in sys.argv:
        meta.parent.mkdir(parents=True,exist_ok=True)
        meta.write_bytes(subprocess.check_output(['curl.exe','--silent','--fail','--head','--location',
            '--max-time','35','--retry','2',url]))
    headers=meta.read_text()
    length=int(re.findall(r'^Content-Length: *(\d+)',headers,re.I|re.M)[-1])
    tag=re.findall(r'^ETag: *"([^"]+)"',headers,re.I|re.M)[-1]
    raw=p.read_bytes() if p.exists() else b''
    status='ok' if p.exists() and len(raw)==length and matches(raw,tag) else 'check'
    if status=='ok' and i==0:
        json.loads(raw)
    if status!='ok':
        print(t,i,length,len(raw),tag,flush=True)
    return dict(task=t,artifact=['trace','patch'][i],expected=length,actual=len(raw),etag=tag,
                sha256=sha256(raw).hexdigest(),status=status)


if __name__=='__main__':
    rows=load('replicate_ids')
    jobs=[(r['task'],i) for r in rows for i in (0,1)]
    if '--repair-overlap' in sys.argv:
        jobs=[(r['task'],0) for r in rows[32:38]]
    with ThreadPoolExecutor(6) as pool:
        checks=list(pool.map(run,jobs))
    if '--repair-overlap' not in sys.argv and all(r['status']=='ok' for r in checks):
        write('replicate_integrity.csv',checks)
    print(len(checks),sum(r['status']=='ok' for r in checks))
