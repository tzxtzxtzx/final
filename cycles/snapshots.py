"""Resumable public SWE-agent downloads. No archive code is ever run."""
import hashlib
import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from archive import BASE, DATA, IDS, HERE, trace, read, digest

CHUNK=1024*1024


def sizes():
    if (HERE/'inputs.csv').exists():
        return {row['key'].split('/')[-1][:-5]:(int(row['size']),row['sha256'])
                for row in read(HERE/'inputs.csv') if row['key'].startswith('validation/cycles/sweagent/')}
    return {k.find('{*}Key').text.split('/')[-2]:
            (int(k.find('{*}Size').text),k.find('{*}ETag').text.strip('"'))
            for i in (0,1) for k in ET.parse(DATA/f'swe{i}.xml').findall('.//{*}Contents')
            if k.find('{*}Key').text.endswith('.traj')}


def collect(n):
    index=sizes()
    parts=[]
    for t in IDS[:n]:
        dest,url=trace('sweagent',t)
        if dest.exists():
            continue
        dest.parent.mkdir(exist_ok=True,parents=True)
        size,tag=index[t]
        for i in range(0,size,CHUNK):
            part=BASE/'parts'/t/str(i)
            part.parent.mkdir(exist_ok=True,parents=True)
            length=min(CHUNK,size-i)
            if not part.exists() or part.stat().st_size!=length:
                parts.append((part,url,i,length))
    for start in range(0,len(parts),64):
        cfg=[]
        for p,u,i,length in parts[start:start+64]:
            cfg+=['url = '+json.dumps(u),'output = '+json.dumps(p.relative_to(BASE).as_posix()),
                  'range = "'+str(i)+'-'+str(i+length-1)+'"','next']
        common=['silent','fail','connect-timeout = 15','max-time = 85','proto = "=https"']
        config='\n'.join('\n'.join(common+[line for line in cfg[j:j+4]]) for j in range(0,len(cfg),4))
        subprocess.run(['curl.exe' if os.name=='nt' else 'curl','--parallel','--parallel-max','14',
                        '--config','-'],cwd=BASE,input=config.rsplit('next',1)[0],text=True)
        assemble(n,index)
        print(start,len(parts),sum(trace('sweagent',t)[0].exists() for t in IDS[:n]),flush=True)
    assemble(n,index)


def assemble(n,index):
    for t in IDS[:n]:
        dest,_=trace('sweagent',t)
        if dest.exists():
            continue
        size,tag=index[t]
        paths=[BASE/'parts'/t/str(i) for i in range(0,size,CHUNK)]
        if not all(p.exists() for p in paths) or sum(p.stat().st_size for p in paths)!=size:
            continue
        body=b''.join(p.read_bytes() for p in paths)
        if len(tag)==64 and digest(body)!=tag:
            raise ValueError('Frozen input mismatch')
        if len(tag)==32 and hashlib.md5(body,usedforsecurity=False).hexdigest()!=tag:
            raise ValueError('S3 content mismatch')
        if not json.loads(body)['trajectory']:
            raise ValueError('No events')
        temp=dest.with_suffix('.'+str(os.getpid())+'.part')
        temp.write_bytes(body)
        temp.replace(dest)


def repair(n,skip=0):
    index=sizes()
    pending=[]
    for t in IDS[skip:n]:
        dest,url=trace('sweagent',t)
        dest.parent.mkdir(exist_ok=True,parents=True)
        if dest.exists():
            continue
        size,_=index[t]
        for start in range(0,size,CHUNK):
            p=BASE/'parts'/t/str(start)
            length=min(CHUNK,size-start)
            if not p.exists() or p.stat().st_size!=length:
                pending.append((p,url,start,length))

    def retry(job):
        p,url,start,length=job
        p.parent.mkdir(parents=True,exist_ok=True)
        chunks=[]
        for offset in range(start,start+length,CHUNK//2):
            end=min(offset+CHUNK//2,start+length)
            r=subprocess.run(['curl.exe' if os.name=='nt' else 'curl','-fsS','--max-time','90',
                              '--retry','2','--range',f'{offset}-{end-1}',url],stdout=subprocess.PIPE)
            if r.returncode or len(r.stdout)!=end-offset:
                return False
            chunks.append(r.stdout)
        p.write_bytes(b''.join(chunks))
        return True
    with ThreadPoolExecutor(6) as pool:
        print('recovered',sum(pool.map(retry,pending)),'of',len(pending),flush=True)
    assemble(n,index)


if __name__=='__main__':
    if '--repair' in sys.argv:
        repair(int(sys.argv[1]),int(sys.argv[3]) if len(sys.argv)>3 else 0)
    else:
        collect(int(sys.argv[1]))
