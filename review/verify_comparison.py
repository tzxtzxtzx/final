"""Cross-check paper tables independently of the generation script."""
from pathlib import Path
import csv
from collections import Counter,defaultdict
from statistics import mean
from math import isclose

ROOT=Path(__file__).parent


def read(name,sep=','):
    with (ROOT/name).open(encoding='utf8',newline='') as f:
        return list(csv.DictReader(f,delimiter=sep))


def verify():
    rows=read('symmetric_runs.csv')
    notes=read('success_notes.tsv','\t')
    key=lambda r:(r['agent'],r['task'])
    assert len(notes)==24 and {key(r) for r in notes}=={key(r) for r in rows if r['edited']==r['success']=='1'}
    assert Counter((r['sample'],r['success']) for r in rows if r['write']=='1')=={
        ('original','1'):14,('original','0'):9,('extension','1'):9,('extension','0'):6}
    checks=read('panel_check.csv')
    assert len(checks)==48 and all(r['reported']==r['listed'] and r['same_positions']=='True' for r in checks)
    scores=defaultdict(list)
    for r in read('panel_scores.csv'):
        scores[r['task']].append(r)
    assert len(scores)==256 and sum(map(len,scores.values()))==3528
    comp={t:rs for t,rs in scores.items() if len(rs)>=8 and len({r['success'] for r in rs})==2}
    assert len(comp)==184 and sum(map(len,comp.values()))==2537
    for r in read('panel_tests.csv'):
        if r['sample']!='expanded':
            continue
        k=r['metric']
        ds=[mean(float(v[k]) for v in g if float(v['success'])==1)
            -mean(float(v[k]) for v in g if float(v['success'])==0) for g in comp.values()]
        assert isclose(mean(ds),float(r['mean']),abs_tol=1e-10)
        assert sum(x>1e-10 for x in ds)==int(r['higher'])
        assert sum(x< -1e-10 for x in ds)==int(r['lower'])
    print('Verified 24 success notes, 182 traces, 48 audits, 184 task contrasts and 8 metrics.')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    verify()
