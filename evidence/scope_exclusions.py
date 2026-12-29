"""Check the other three shortlisted failures with the matching archived text."""
import json
import re
from hashlib import sha256
from contrast import write
from benchmark import load
from scope_field_fetch import ROOT, locate, DATA
from corpus import gold
import events


def main():
    g=gold()
    hits=[r for r in load('scope_more') if r['resolved']=='0']
    covered={(r['task'],r['agent']) for r in load('scope_edits')}
    covered.add(('matplotlib__matplotlib-22871','oh_kimi'))
    rows=[]
    for row in hits:
        a,t=row['agent'],row['task']
        if (t,a) in covered:
            continue
        patch=locate(a,t,'patch.diff').read_bytes()
        assert sha256(patch).hexdigest()==row['patch']
        blob=(ROOT/(t+'.txt')).read_bytes()
        text=re.sub(r'\x1b\[[\d;]*m','',blob.decode('utf8',errors='replace'))
        ref=g[t]['test_patch']
        steps=trace=''
        if t.endswith('8872'):
            assert 'ERROR collecting astropy/units/tests/test_quantity.py' in text
            assert 'DeprecationWarning: distutils Version classes are deprecated' in text
            why='collection_error'
        elif t.endswith('21568'):
            raw=(DATA/'raw/openhands'/(t+'.json')).read_bytes()
            seq=list(events.openhands(json.loads(raw)))
            assert seq[61][1]==seq[71][1] and 'delta1-expected1] FAILED' in seq[61][2]
            assert '3 passed' in seq[71][2] and '76 passed' in seq[116][2]
            assert 'test_dates.py' in seq[64][1] and 'test_dates.py' in seq[70][1]
            failed=re.findall(r'^FAILED .*?usetex\[(.*?)\]',text,re.M)
            assert len(failed)==4 and all(v.endswith(('expected2','expected3')) for v in failed)
            trace=sha256(raw).hexdigest()
            steps='62|65|71|72|117'
            why='different_parameters'
        elif t.endswith('23950'):
            raw=(DATA/'raw/sweagent'/(t+'.json')).read_bytes()
            seq=json.loads(raw)['trajectory']
            assert all('test_as_set passed' in seq[k-1]['observation'] for k in (58,67,68))
            assert 'test_contains.py' in seq[65]['action']
            assert 'NotImplementedError: Sorry, as_set' in text
            assert 'Contains(x, FiniteSet(y)).as_set() == FiniteSet(y)' in ref
            trace=sha256(raw).hexdigest()
            steps='58|66|67|68'
            why='passes_both'
        else:
            raise ValueError(t)
        rows.append(dict(task=t,agent=a,steps=steps,reason=why,trace=trace,
                         log=sha256(blob).hexdigest(),test_patch=sha256(ref.encode()).hexdigest()))
    assert len(rows)+len(covered)==len(hits)
    write('scope_exclusions.csv',rows)


if __name__=='__main__':
    main()
