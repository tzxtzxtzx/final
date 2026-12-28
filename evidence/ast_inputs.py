from matrix_inputs import cases,gold,get,DATA,OUT
from fetch_check import IDS
from archive import BASE
from contrast import write
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import re


def paths(diff):
    return re.findall(r'^diff --git .*? b/(.*)$',diff,re.M)


def prepare():
    refs=gold()
    rows=[]
    for t in IDS[:200]:
        if not t.startswith('django__') or t.split('-')[-1] in cases:
            continue
        item=refs[t]
        case=t.split('-')[-1]
        a=(BASE/'openhands'/t/'patch.diff').read_text(encoding='utf8')
        s=paths(item['patch'])
        u=paths(item['test_patch'])
        tests=[f for f in paths(a) if f.startswith('tests/')]
        src=[f for f in paths(a) if f.startswith('django/')]
        valid=len(s)==1 and s==src and len(u)==1 and u==tests and u[0].endswith('.py') and 'new file mode' not in a.split('diff --git a/'+u[0]+' ')[-1].split('diff --git ')[0]
        rows.append(dict(task=t,version=item['version'],selected=int(valid),commit=item['base_commit'],
                         agent=sha256(a.encode()).hexdigest(),source='|'.join(s),test='|'.join(u)))
        if valid:
            d=DATA/'astlab'/case
            d.mkdir(parents=True,exist_ok=True)
            for name,diff in [('agent',a),('ref',item['patch']),('official',item['test_patch'])]:
                (d/(name+'.diff')).write_bytes(diff.encode())
            print(case,flush=True)
            yield d/'base.tar.gz','https://codeload.github.com/django/django/tar.gz/'+item['base_commit']
    write('ast_sample.csv',rows)


if __name__=='__main__':
    jobs=list(prepare())
    with ThreadPoolExecutor(10) as pool:
        list(pool.map(get,jobs))
