"""Resumable range downloads for the paired SWE-agent dataset."""
import hashlib
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from collect import sample
from download import S3, SUB, DATA

CURL=['curl','-fsSL','--connect-timeout','15','--max-time','180','--retry','2']
CHUNK=512*1024


def download(task):
    dest=DATA/'raw'/'sweagent'/(task+'.json')
    if dest.exists():
        return
    url=S3+SUB['sweagent']+f'/trajs/{task}/{task}.traj'
    head=subprocess.check_output(CURL+['-I',url]).decode()
    size=int(re.search(r'Content-Length: (\d+)',head,re.I)[1])
    tag=re.search(r'ETag: "([^"]+)"',head,re.I)[1]
    folder=DATA/'parts'/task/tag
    folder.mkdir(parents=True,exist_ok=True)

    def block(i):
        p=folder/str(i)
        end=min(size,i+CHUNK)
        if not p.exists() or p.stat().st_size!=end-i:
            body=subprocess.check_output(CURL+['-H',f'If-Match: "{tag}"','-r',f'{i}-{end-1}',url])
            if len(body)!=end-i:
                raise ValueError('invalid range')
            p.write_bytes(body)
        return p

    with ThreadPoolExecutor(4) as pool:
        files=list(pool.map(block,range(0,size,CHUNK)))
    body=b''.join(p.read_bytes() for p in files)
    if '-' not in tag and hashlib.md5(body,usedforsecurity=False).hexdigest()!=tag:
        raise ValueError('S3 checksum mismatch')
    if not json.loads(body)['trajectory']:
        raise ValueError('empty trajectory')
    dest.parent.mkdir(exist_ok=True,parents=True)
    tmp=dest.with_suffix('.ready')
    tmp.write_bytes(body)
    tmp.replace(dest)
    for p in files:
        p.unlink()


if __name__=='__main__':
    with ThreadPoolExecutor(5) as pool:
        jobs={pool.submit(download,t):t for t in sample()[:60]}
        failed=[]
        for j in as_completed(jobs):
            print(jobs[j],j.exception() or 'ok',flush=True)
            if j.exception():
                failed.append(jobs[j])
        if failed:
            raise SystemExit(failed)
