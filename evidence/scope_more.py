"""Supplementary search of test replacements outside the earlier archive list."""
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from contrast import write
from scope_field_fetch import AGENTS, get, locate
from archive import IDS
from corpus import gold



def deleted(raw):
    for chunk in re.split(r'^diff --git ',raw.decode('utf8'),flags=re.M)[1:]:
        f=chunk.splitlines()[0].partition(' b/')[2]
        if f.endswith('.py') and re.search(r'(^|/)(tests?/|test_)',f):
            if re.search(r'^-(?!-)[ \t]*\S',chunk,re.M):
                yield f


def main():
    tasks=sorted(t for t in gold() if t not in IDS and not t.startswith('django__'))
    pairs=[(a,t) for t in tasks for a in AGENTS]
    if '--fetch' in sys.argv:
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(get,[(a,t,'patch.diff') for a,t in pairs]))
    records=[]
    for a,t in pairs:
        p=locate(a,t,'patch.diff')
        raw=p.read_bytes() if p.exists() else None
        files=list(deleted(raw)) if raw else []
        records.append(dict(task=t,agent=a,patch=sha256(raw).hexdigest() if raw is not None else '',
                            files=len(files),state='missing' if raw is None else 'empty' if not raw.strip() else 'available'))
    hits=[(r['agent'],r['task'],'report.json') for r in records if r['files']]
    if '--fetch' in sys.argv:
        with ThreadPoolExecutor(6) as pool:
            list(pool.map(get,hits))
    for r in records:
        a,t=r['agent'],r['task']
        r.update(report='',resolved='')
        if r['files']:
            p=locate(a,t,'report.json')
            if p.exists():
                b=p.read_bytes()
                r.update(report=sha256(b).hexdigest(),resolved=int(json.loads(b)[t]['resolved']))
            print(t,a,r['resolved'])
    write('scope_more.csv',records)


if __name__=='__main__':
    main()
