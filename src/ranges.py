"""Optional parallel range download for slow S3 connections."""
import subprocess
import re
import json
from concurrent.futures import ThreadPoolExecutor
from download import DATA, S3, SUB
from collect import sample


def transfer(task):
    dst=DATA/'raw'/'sweagent'/(task+'.json')
    if dst.exists():
        return
    dst.parent.mkdir(parents=True,exist_ok=True)
    url=S3+SUB['sweagent']+f'/trajs/{task}/{task}.traj'
    curl=['curl','-fsSL','--max-time','45','--retry','2']
    head=subprocess.check_output(curl+['-I',url]).decode()
    length=int(re.search('Content-Length: (.*)',head,re.I)[1])
    size=256*1024

    def part(start):
        stop=min(length,start+size)
        data=subprocess.check_output(curl+['-r',f'{start}-{stop-1}',url])
        if len(data)!=stop-start:
            raise ValueError('bad range')
        return data
    with ThreadPoolExecutor(6) as pool:
        body=b''.join(pool.map(part,range(0,length,size)))
    json.loads(body)
    dst.write_bytes(body)
    print(task,length,flush=True)


if __name__=='__main__':
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(transfer,sample()[:4]))
