"""Read only finalized logs. Refuse to aggregate incomplete or non-comparable runs."""
import re
from pathlib import Path
from contrast import write


def parse(path):
    text=path.read_text(encoding='utf-8-sig')
    for block in re.split('^ROW ',text,flags=re.M)[1:]:
        meta,_,out=block.partition('\n')
        t,pair,k,mode,blob,code=meta.split()
        if t=='11749' and 'older' in path.name:
            # Discard the entire superseded subprocess environment, never individual outcomes.
            continue
        assert 'ModuleNotFoundError:' not in out and "Couldn't import Django" not in out
        count=re.search(r'^Ran (\d+) tests? in ',out,re.M)
        skipped=re.search(r'skipped=(\d+)',out)
        failures=re.findall(r'^(FAIL|ERROR): (\w+)',out,re.M)
        if count:
            n=int(count[1])
            skip=int(skipped[1]) if skipped else 0
            ok=code=='0' and '\nOK' in out
            fail=code=='1' and 'FAILED (' in out and bool(failures)
        else:
            n=int('collected 1 item' in out)
            skip=0
            ok=code=='0' and '1 passed' in out
            fail=code=='1' and '1 failed' in out
            if fail:
                failures=[('FAIL',re.search(r'::(\w+) FAILED',out)[1])]
        status=('P' if ok else 'F' if fail else '?') if n>skip else '?'
        if status=='?' and t=='11749' and mode=='m3' and 'ValueError: min() arg is an empty sequence' in out:
            status='X'
        if status=='?' and t=='13568' and mode=='m3' and 'SystemCheckError' in out and 'auth.E003' in out:
            status='X'
        yield dict(task=t,pair=pair,step=k,mode=mode,source_blob=blob,exit_code=code,
                   tests=n,skipped=skip,result=status,
                   failures='|'.join(sorted(set(name for _,name in failures))),
                   errors=sum(kind=='ERROR' for kind,_ in failures))


def summarize(rows):
    assert len(rows)==206
    assert all(r['result']!='?' for r in rows)
    index={(r['task'],r['pair'],r['step'],r['mode']):r for r in rows}
    assert len(index)==len(rows)
    table=[]
    for t in sorted({r['task'] for r in rows}):
        pairs=sorted({r['pair'] for r in rows if r['task']==t},key=int)
        for pair in pairs:
            steps=sorted({r['step'] for r in rows if r['task']==t and r['pair']==pair and r['step']!='0'},key=int)
            assert len(steps)==2
            for label,k in zip('ABG',steps+['0']):
                def find(m):
                    i=pairs[0] if k=='0' and m!='agent' else pair
                    return index[t,i,k,m]
                records=[find(m) for m in ('base','agent','ref','m1','m2','m3')]
                for r in records:
                    assert r['source_blob']==index[t,pair,steps[0],r['mode']]['source_blob']
                ref=find('ref')
                assert all((r['tests'],r['skipped'])==(ref['tests'],ref['skipped']) for r in records[3:] if r['result']!='X')
                score=sum(r['result']=='F' for r in records[3:]) if ref['result']=='P' else ''
                denom=sum(r['result']!='X' for r in records[3:]) if score!='' else ''
                table.append(dict(task=t,pair=pair,version=label,step=k,tests=ref['tests'],skipped=ref['skipped'],
                                  **{r['mode']:r['result'] for r in records},detected=score,eligible=denom))
    return table


if __name__=='__main__':
    rows=[r for p in sorted(Path('data').glob('matrix-*-?.txt')) for r in parse(p)]
    table=summarize(rows)
    write('matrix_runs.csv',rows)
    write('matrix_scores.csv',table)
