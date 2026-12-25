"""A fixed subsample of single-Python-file reference fixes for function locality."""
import json
import re
import sys
from acquire import ROOT, CACHE, batch, digest, freeze, population

sys.path.insert(0,str(ROOT/'review'))
from check import positions


def gold():
    rows={}
    for off in range(0,500,50):
        for item in json.loads((CACHE/f'gold/{off}.json').read_bytes())['rows']:
            r=item['row']
            assert not set(item.get('truncated_cells',[])) & {'base_commit','instance_id','repo','patch'}
            rows[r['instance_id']]=r
    assert sorted(rows)==population()[0]
    return rows


def candidates(ref):
    sample=[]
    for t in sorted(population()[1],key=lambda t:digest(('func/'+t).encode())):
        r=ref[t]
        files,new,_=positions(r['patch'])
        if len(files)!=1 or new:continue
        file=next(iter(files))
        repo,sha=r['repo'],r['base_commit']
        assert t.startswith(repo.replace('/','__')+'-') and re.fullmatch('[0-9a-f]{40}',sha)
        if not re.fullmatch(r'[\w./-]+\.py',file) or '..' in file or file.startswith('/'):continue
        sample.append((t,file,f'code/{t}.txt',f'https://raw.githubusercontent.com/{repo}/{sha}/{file}'))
        if len(sample)==80:break
    return sample


if __name__=='__main__':
    jobs=[(p,url) for t,f,p,url in candidates(gold())]
    batch(jobs)
    print('Missing:',sum(not (CACHE/p).exists() for p,_ in jobs))
    if all((CACHE/p).exists() for p,_ in jobs):freeze(jobs,'code_inputs',True)
