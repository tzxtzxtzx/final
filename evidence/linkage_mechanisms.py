"""Conservative, case-specific log audit of compensation, using the original frozen records."""
import re
from hashlib import sha256
from benchmark import load,write
from scope_field_fetch import locate

# Two independent requirements: matched named failures in the previous audit,
# and recurring diagnostic evidence. No causal independence is inferred.
def mechanism(t,a,x):
    key=t.split('-')[-1]
    if key=='24570' and a=='oh_qwen':
        return 'same_assertion','alignment','assert_allclose([(0, y_height), (x1, 0)], offset_pairs)',2
    return {
        '6744':('same_assertion','nan_location','x and y nan location mismatch:',4),
        '11445':('same_assertion','prolog_order',"At index 0 diff: ('<rst_prolog>', 0, 'this is rst_prolog') != ('dummy.rst', 0, ':title: test",2),
        '24570':('shared_error','descent','offsetbox.py:179: UnboundLocalError',2),
        '14309':('shared_error','registry','registry/base.py:358: IORegistryError',28),
        '26323':('shared_error','local_pd','_column_transformer.py:864: UnboundLocalError',76),
        '18763':('shared_error','name_false',"ValueError: Name node can't be used with 'False' constant",2),
        '6197':('unproven','package','assert isinstance(col.parent, pytest.Package)',1),
        '13453':('unproven','html','assert out == expected.strip()',1),
        '14623':('unproven','image','ImageComparisonFailure',1),
        '24177':('unproven','axes','assert ax.get_ylim()[0] == -0.5',1),
        '24627':('unproven','attribute','AttributeError',1),
        '13328':('unproven','huber','n_iter_',1),
        '5787':('unproven','nested','test_reports.py' if a!='openhands' else 'test_excinfo.py',1)
    }[key]


def main():
    rows=[]
    for r in load('coverage_logs'):
        if r['tier']!='multiple':
            continue
        t,a=r['task'],r['agent']
        raw=locate(a,t,'test_output.txt').read_bytes()
        assert sha256(raw).hexdigest()==r['log']
        x=re.sub(r'\x1b\[[\d;]*m','',raw.decode(errors='replace'))
        category,signal,marker,n=mechanism(t,a,x)
        count=x.count(marker)
        assert count>=n,(t,a,count)
        if category=='same_assertion':
            assert int(r['matched'])==n==count
            if signal=='nan_location':
                assert x.count('np.testing.assert_allclose(actual.values, expected.values)')>=4
            if signal=='prolog_order':
                assert x.count('assert list(content.xitems())')>=2
        rows.append(dict(task=t,agent=a,patch=r['patch'],failed=r['matched'],category=category,
                         signature=signal,occurrences=count))
    write('linkage_mechanisms.csv',rows)


if __name__=='__main__':
    main()
