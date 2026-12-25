"""Offline unified diff comparison on the original (base commit) side."""
import csv
import argparse
import json
import re
from pathlib import Path
from download import DATA


def hunks(patch):
    result={}
    current=None
    for line in patch.splitlines():
        if line.startswith('diff --git '):
            match=re.fullmatch(r'diff --git a/(.*?) b/(.*)',line)
            if not match:
                raise ValueError('unsupported path quoting')
            current=result.setdefault(match[1],[])
        elif line.startswith('@@ '):
            match=re.match(r'@@ -(\d+)(?:,(\d+))? \+\d+(?:,\d+)? @@',line)
            if current is None or not match:
                raise ValueError('invalid diff header')
            start=int(match[1])
            count=int(match[2] or '1')
            # A pure insertion occupies the gap after line start.
            current.append((start,start+count-1) if count else (start+0.5,start+0.5))
    if patch.strip() and not result:
        raise ValueError('expected git diff')
    return result


def compare(patch,gold):
    a,g=hunks(patch),hunks(gold)
    if not g:
        raise ValueError('empty reference')
    common=a.keys() & g.keys()
    overlap=any(max(i,k)<=min(j,l) for p in common for i,j in a[p] for k,l in g[p])
    return dict(file_jaccard=len(common)/len(a.keys() | g.keys()),
                file_coverage=len(common)/len(g),hunk_overlap=int(overlap))


def main(n):
    folder=Path('results')/f'paired_{n}'
    rows=[]
    with (folder/'features.csv').open(encoding='utf8') as f:
        for item in csv.DictReader(f):
            a,t=item['agent'],item['instance_id']
            doc=json.loads((DATA/'oracle/references'/(t+'.json')).read_bytes())
            ref=doc['rows'][0]['row']
            if ref['instance_id']!=t:
                raise ValueError('reference mismatch')
            patch=(DATA/'oracle'/a/t/'patch.diff').read_text(encoding='utf8')
            rows.append(dict(agent=a,instance_id=t,base_commit=ref['base_commit'],
                             **compare(patch,ref['patch'])))
    if len(rows)!=2*n:
        raise ValueError('incomplete sample')
    with (folder/'alignment.csv').open('w',encoding='utf8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--n',type=int,default=4)
    main(parser.parse_args().n)
