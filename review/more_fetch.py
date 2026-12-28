"""Download only public aggregate labels and inert prediction files."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import subprocess

NEW = dict(dev_swe='20250725_sweagent_devstral_small_2507',
           kimi_swe='20250804_codesweep_sweagent_kimi_k2_instruct',
           qwen30='20250805-openhands-Qwen3-Coder-30B-A3B-Instruct',
           boss='20251110_frogboss-32b')
BASE=Path('data/validation')


def sources():
    for m,s in NEW.items():
        git=s.replace('20250805-openhands','20250805_openhands')
        yield BASE/m/'results.json',f'https://raw.githubusercontent.com/SWE-bench/experiments/main/evaluation/verified/{git}/results/results.json'
        artifact='preds.json' if m.endswith('_swe') else 'all_preds.jsonl'
        yield BASE/m/artifact,f'https://swe-bench-submissions.s3.amazonaws.com/verified/{s}/{artifact}'


SIZES={'dev_swe':90728706,'kimi_swe':15244157,'qwen30':9523622,'boss':12903257}


def download(job):
    p,url,start,end,total=job
    temp=p.parent/f'chunk-{start}'
    if temp.exists() and temp.stat().st_size==end-start+1:
        return temp
    for _ in range(3):
        proc=subprocess.run(['curl.exe','--fail','--silent','--show-error','--location','--max-time','80',
                         '-D','-','-r',f'{start}-{end}',url,'-o',str(temp)],capture_output=True)
        if not proc.returncode and f'bytes {start}-{end}/{total}'.encode() in proc.stdout and temp.stat().st_size==end-start+1:
            return temp
    raise ValueError((p,start,proc.stderr))


if __name__=='__main__':
    import json
    jobs=[]
    for p,url in sources():
        if p.name=='results.json':
            if not p.exists():
                p.parent.mkdir(parents=True,exist_ok=True)
                subprocess.run(['curl.exe','--fail','--location','--silent','--show-error',url,'-o',str(p)],check=True)
            continue
        size=SIZES[p.parent.name]
        if p.exists() and p.stat().st_size==size:
            continue
        for start in range(0,size,900000):
            jobs.append((p,url,start,min(start+899999,size-1),size))
    with ThreadPoolExecutor(12) as pool:
        chunks={}
        for job,tmp in zip(jobs,pool.map(download,jobs)):
            p=job[0]
            chunks.setdefault(p,[]).append(tmp)
            if job[3]+1==job[4]:
                buf=b''.join(x.read_bytes() for x in chunks[p])
                if p.suffix=='.json':
                    json.loads(buf)
                else:
                    for line in buf.splitlines():
                        json.loads(line)
                p.write_bytes(buf)
                print(p,len(buf),flush=True)
