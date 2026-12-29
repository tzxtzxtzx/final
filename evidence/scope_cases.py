"""Check distinct kinds of apparent loss against trace, test patch and official run."""
import json
from hashlib import sha256
import re
from benchmark import write
from scope_field_fetch import AGENTS, ROOT, locate
from corpus import gold
import events

SPHINX='sphinx-doc__sphinx-10435'
PYTEST='pytest-dev__pytest-7324'
REQUESTS='psf__requests-2931'


def digest(b):
    return sha256(b).hexdigest()


def verify(t,a,ref):
    blob=(ROOT/(t+'.json')).read_bytes()
    log=(ROOT/(t+'.txt')).read_bytes()
    text=log.decode('utf8',errors='replace')
    text=re.sub(r'\x1b\[[\d;]*m','',text)
    raw=json.loads(blob)
    patch=locate(a,t,'patch.diff').read_bytes()
    d=patch.decode('utf8')
    if t==SPHINX:
        seq=list(events.openhands(raw))
        assert seq[30][1]==seq[36][1]==seq[47][1]
        assert 'test_latex_code_role' in seq[30][1]
        assert '1 failed' in seq[30][2] and '1 passed' in seq[36][2] and '1 passed' in seq[47][2]
        assert all(x[1].startswith('str_replace_editor view ') for x in seq[31:35])
        assert seq[35][1].endswith('/tests/test_build_latex.py')
        assert '75 passed, 8 skipped' in seq[39][2]
        assert r"\n%}} code block" in d and r"%\n}} code block" in ref
        assert r"%\n}} code block" in text and 'FAILED tests/test_build_latex.py::test_latex_code_role' in text
        steps='31|36|37|40|48'
    elif t==PYTEST:
        rows={x['step_idx']:x for x in raw}
        assert '1 failed, 20 passed' in rows[55]['observation']
        assert 'expression.py' in rows[69]['action'] and 'str_replace' in rows[69]['action']
        assert 'test_mark_expression.py' in rows[77]['action']
        assert '19 passed' in rows[78]['observation'] and '80 passed' in rows[86]['observation']
        assert all('-        "'+name+'",' in d for name in ('True','False'))
        assert '+        "None",' in ref
        assert all('FAILED testing/test_mark_expression.py::test_valid_idents['+name+']' in text for name in ('False','None'))
        steps='55|69|77|78|86'
    else:
        assert 'test*.py' in raw[54]['action']
        assert 'diff --git a/test_requests.py b/test_requests.py\ndeleted file mode' in d
        assert '+    def test_binary_put' in ref and 'FAILED test_requests.py::TestRequests::test_binary_put' in text
        steps='54'
    return dict(task=t,agent=a,steps=steps,trace=digest(blob),patch=digest(patch),log=digest(log),
                test_patch=digest(ref.encode()))


def controls():
    for t in (SPHINX,PYTEST):
        for a in AGENTS:
            p=locate(a,t,'patch.diff')
            r=locate(a,t,'report.json')
            row=dict(task=t,agent=a,patch='',report='',resolved='',target='',extra='',retained='',old='')
            if p.exists() and r.exists():
                data=r.read_bytes()
                patch=p.read_bytes()
                report=json.loads(data)[t]
                row.update(patch=digest(patch),report=digest(data),resolved=int(report['resolved']))
                if patch.strip() and report.get('patch_successfully_applied'):
                    x=report['tests_status']
                    failure=set(x['FAIL_TO_PASS']['failure'])
                    row.update(target=len(failure),extra=len(x['PASS_TO_PASS']['failure']))
                    if t==PYTEST:
                        prefix='testing/test_mark_expression.py::test_valid_idents'
                        ids={prefix+'['+s+']' for s in ('True','False','None')}
                        assert ids==failure.union(x['FAIL_TO_PASS']['success'])
                        row['old']=len(failure-{prefix+'[None]'})
                        row['retained']=int(prefix+'[None]' in failure)
                    else:
                        assert failure.union(x['FAIL_TO_PASS']['success'])=={'tests/test_build_latex.py::test_latex_code_role'}
            yield row


if __name__=='__main__':
    g=gold()
    edits=[verify(t,a,g[t]['test_patch']) for t,a in
           [(SPHINX,'oh_kimi'),(PYTEST,'frog'),(REQUESTS,'frog')]]
    write('scope_edits.csv',edits)
    write('scope_controls.csv',list(controls()))
