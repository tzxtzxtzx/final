"""Conservative audit of every single remaining regression label."""
import json
import re
from hashlib import sha256
from benchmark import load, write
from scope_field_fetch import locate

# Explicitly reviewed log anchors. Class is a sensitivity stratum, not a causal verdict.
RULES={
    '22871':('direct','offset',"assert '1997' == ''"),
    '1724':('network','http502','502'),
    '2317':('exception','cookie','KeyError:'),
    '2931':('exception','bytes','Cannot mix str and non-str'),
    '7277':('unconfirmed','missing_node','TOMLKitError'),
    '7490':('nested','output_match','Failed: nomatch:'),
    '13124':('direct','split','array([1, 4])'),
    '8265':('direct','tuple',"assert 'Tuple[(int, int)]' == 'Tuple[int, int]'"),
    '15976':('direct','mathml',"assert mml.nodeName == 'ci'"),
    '24066':('direct','raises','DID NOT RAISE'),
}


def main():
    data=load('scope_distribution')
    seen={}
    for r in data:
        if r['status']=='ok':
            seen.setdefault((r['task'],r['patch']),set()).add((r['nf'],r['nr'],r['sole'],r['labels']))
    sites=[]
    for r in data:
        t,a=r['task'],r['agent']
        conflict=len(seen.get((t,r['patch']),()))>1
        if not (r['sole'] or conflict):
            continue
        raw=locate(a,t,'test_output.txt').read_bytes()
        text=re.sub(r'\x1b\[[\d;]*m','',raw.decode(errors='replace'))
        key=t.split('-')[-1]
        tier,why,marker=RULES[key]
        if r['sole']:
            report=locate(a,t,'report.json').read_bytes()
            assert sha256(report).hexdigest()==r['report']
            label,=json.loads(report)[t]['tests_status']['PASS_TO_PASS']['failure']
            assert sha256(label.encode()).hexdigest()==r['sole']
            assert marker in text,(a,t,marker)
            line=any(x.startswith('FAILED '+label) for x in text.splitlines())
            if key in ('15976','24066'):
                line='in '+label in text
            if tier=='unconfirmed':
                assert not line
            else:
                assert line,(a,t,label)
        else:
            assert conflict and '502 == 200' not in text
            tier,why='control','no_sole'
        sites.append(dict(task=t,agent=a,patch=r['patch'],conflict=int(conflict),
                          tier=tier,signal=why,log=sha256(raw).hexdigest()))
    write('scope_sites.csv',sites)


if __name__=='__main__':
    main()
