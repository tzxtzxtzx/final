"""Materialize only the four selected pairs and retrieve their public baseline files."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from subprocess import run
from snapshots import CACHE, DATA, OUT, extra_trace, gold, read


def inputs():
    refs = gold()
    for r in read(OUT/'switches.csv'):
        if (r['source_changed'],r['tests_changed'],r['other_changed']) != ('0','1','0'):
            continue
        t = r['task']
        p = DATA/'raw/sweagent'/(t+'.json')
        if not p.exists():
            p = CACHE/extra_trace(t,'sweagent')
        traj = json.loads(p.read_bytes())['trajectory']
        x,y = [traj[int(r[k])-1] for k in ['prior','step']]
        assert x['action']==y['action']
        d = DATA/'ab'/t.split('-')[-1]
        d.mkdir(parents=True,exist_ok=True)
        for variant,step in zip('AB',[x,y]):
            (d/(variant+'.diff')).write_bytes((step['state']['diff'].rstrip('\r\n')+'\n').encode())
        b,repo = refs[t]['base_commit'],refs[t]['repo']
        if t.startswith('django'):
            yield d/'base.tar.gz',f'https://codeload.github.com/{repo}/tar.gz/{b}'
        else:
            for line in x['state']['diff'].splitlines():
                if line.startswith('diff --git a/sklearn/'):
                    f = line.split(' b/')[1]
                    assert Path(f).is_relative_to('sklearn') and '..' not in Path(f).parts
                    yield d/f,f'https://raw.githubusercontent.com/{repo}/{b}/{f}'


def get(job):
    p,url = job
    p.parent.mkdir(exist_ok=True,parents=True)
    if not p.exists():
        temp = str(p)+'.part'
        run(['curl','--fail','--location','--silent','--show-error','--retry','2','-o',temp,url],check=True)
        Path(temp).replace(p)


if __name__=='__main__':
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(get,inputs()))
