"""Reconcile report-level selection contrasts with official console evidence."""
import json
import re
from hashlib import sha256
from benchmark import load, write
from scope_field_fetch import locate, TARGETS


def fingerprint(raw,path):
    chunks=re.split(r'^diff --git ',raw.decode('utf8'),flags=re.M)[1:]
    found=[x for x in chunks if x.startswith('a/'+path+' b/'+path+'\n')]
    if len(found)!=1:
        return ''
    # Ignore blob prefixes, keep hunk coordinates and changed lines.
    lines=[s for s in found[0].splitlines() if s.startswith(('@@ ','+','-'))]
    return sha256('\n'.join(lines).encode()).hexdigest()


def compare(rep):
    target=rep['FAIL_TO_PASS']
    reg=rep['PASS_TO_PASS']
    file=TARGETS['matplotlib__matplotlib-22871'][0]+'::'
    key=file+'test_concise_formatter'
    assert target['failure']+target['success']==[file+'test_offset_changes']
    assert key in reg['success'] and key not in reg['failure']
    ids={s for s in reg['success']+reg['failure'] if s.startswith(key)}
    assert len(ids)==18 and not set(reg['success']) & set(reg['failure'])
    return dict(target=int(bool(target['failure'])),broad=int(bool(ids & set(reg['failure']))),
                day182=int(key+'_show_offset[t_delta5-]' in reg['failure']),
                narrow=int(key in reg['failure']))


def inspect(r):
    a,t=r['agent'],r['task']
    path,node,word=TARGETS[t]
    raw=locate(a,t,'test_output.txt').read_bytes()
    text=raw.decode('utf8',errors='replace').replace('\r','')
    text=re.sub(r'\x1b\[[\d;]*m','',text)
    assert re.search(r'^PASSED '+re.escape(path+'::'+node)+r'$',text,re.M)
    failed=[x for x in text.splitlines() if x.startswith('FAILED '+path+'::')]
    chosen=[x for x in failed if word in x.lower()]
    assert len(chosen)>=int(r['failures'])>0 and not any(x.startswith('FAILED '+path+'::'+node+' ') for x in failed)
    if t.endswith('22871'):
        if any('t_delta5-' in x for x in failed):
            assert "assert '1997' == ''" in text and 'days=182' in text
            why='offset182'
        else:
            assert any('t_delta6-' in x for x in failed)
            why='other_offset'
    elif t.endswith('14096'):
        assert "Regex: 'random_attr'" in text and 'test_subclass_property_exception_error' in str(failed)
        why='attribute_message'
    else:
        assert 'test_complete[png]' in str(failed)
        why='image_and_limits' if 'test_shared' in str(failed) else 'image'
    return dict(task=t,agent=a,log=sha256(raw).hexdigest(),signal=why,
                logged_failures=len(failed),selected_failures=len(chosen),
                report_failures=r['failures'])


def main():
    budget,logs=[],[]
    for r in load('scope_field'):
        t,a=r['task'],r['agent']
        if r['status']=='lost':
            logs.append(inspect(r))
        if t.endswith('22871'):
            raw=locate(a,t,'patch.diff').read_bytes()
            blob=locate(a,t,'report.json').read_bytes()
            assert sha256(raw).hexdigest()==r['patch'] and sha256(blob).hexdigest()==r['report']
            budget.append(dict(agent=a,edit=fingerprint(raw,'lib/matplotlib/dates.py'),
                               **compare(json.loads(blob)[t]['tests_status'])))
    write('scope_budget.csv',budget)
    write('scope_logs.csv',logs)


if __name__=='__main__':
    main()
