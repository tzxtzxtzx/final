"""Collect only fixed public files over HTTPS, with resume support."""
from concurrent.futures import ThreadPoolExecutor
from subprocess import run
from pathlib import Path
from fetch_check import GROUPS, files


def get(item):
    path,url = item
    if path.exists():
        return
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp = path.with_suffix(path.suffix+'.retry')
    if not tmp.exists() and Path(str(path)+'.part').exists():
        Path(str(path)+'.part').replace(tmp)
    r = run(['curl','--fail','--silent','--show-error','--proto','=https','--max-time','1500','-C','-',
             '--retry','1','--connect-timeout','10','-o',str(tmp),url])
    if not r.returncode and not path.exists():
        tmp.replace(path)


if __name__=='__main__':
    jobs = [files(t)[i] for i in (1,0) for ids in GROUPS.values() for t in ids]
    with ThreadPoolExecutor(10) as pool:
        list(pool.map(get,jobs))
    print('missing',sum(not p.exists() for p,_ in jobs))
