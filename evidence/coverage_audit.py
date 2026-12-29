"""Verify archived regression-only reports against original console markers."""
from hashlib import sha256
import json
import re
from benchmark import load,write
from scope_field_fetch import locate
from coverage_analysis import aggregate

# Cases checked manually against the observed output; no universal classifier.
DIRECT={
    '22871':"assert '1997' == ''", '13124':'array([1, 4])',
    '8265':"assert 'Tuple[(int, int)]' == 'Tuple[int, int]'",
    '15976':"assert mml.nodeName == 'ci'", '24066':'DID NOT RAISE',
    '20676':'assert (90.0, 290.0) == (10, 100)',
    '6197':'assert isinstance(col.parent, pytest.Package)',
    '7236':"assert [] == ['test_pdb_te",
    '10323':'def baz(', '8548':'attr3', '18189':'assert diophantine(eq, syms=[y,x])',
}


def audit(r):
    t,a=r['task'],r['agent']
    key=t.rsplit('-',1)[1]
    raw=locate(a,t,'test_output.txt').read_bytes()
    text=re.sub(r'\x1b\[[\d;]*m','',raw.decode('utf8',errors='replace'))
    blob=locate(a,t,'report.json').read_bytes()
    assert sha256(blob).hexdigest()==r['report']
    tests=json.loads(blob)[t]['tests_status']['PASS_TO_PASS']['failure']
    assert {sha256(k.encode()).hexdigest()[:20] for k in tests}==set(r['reg_fail'].split('|'))
    failed={s[7:].split(' - ',1)[0].strip() for s in text.splitlines() if s.startswith('FAILED ')}
    def matched(k):
        if t.startswith('sympy__'):
            return re.search(r'  File .+, line \d+, in '+re.escape(k)+r'\s*$',text,re.M) is not None
        # Some report labels are truncated; accept a single parameter-prefix expansion.
        return k in failed or ('[' in k and not k.endswith(']') and
                               sum(v.startswith(k+' ') for v in failed)==1)
    n=sum(matched(k) for k in tests)
    tier='multiple'
    if n!=len(tests):
        tier='unconfirmed'
    elif key in ('1724','1766','1921','20488'):
        tier='network'
    elif len(tests)==1:
        if key in DIRECT:
            assert DIRECT[key] in text,(a,t)
            tier='direct'
        elif key in ('7490','7432'):
            tier='nested'
        else:
            tier='exception'
    if key=='7606':
        assert '242 passed' in text and not failed and tier=='unconfirmed'
    if key=='6197':
        assert 'assert isinstance(col.parent, pytest.Package)' in text and 'False = isinstance(<Session' in text
    return dict(task=t,agent=a,patch=r['patch'],log=sha256(raw).hexdigest(),
                failures=len(tests),matched=n,tier=tier)


if __name__=='__main__':
    rows=[audit(r) for t,items in aggregate(load('coverage_records')) for r in items
          if not r['target_fail'] and r['reg_fail']]
    write('coverage_logs.csv',rows)
    from collections import Counter
    print(Counter(r['tier'] for r in rows))
    print([(r['task'],r['agent'],r['matched']) for r in rows if r['tier']=='unconfirmed'])
