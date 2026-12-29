"""Matplotlib 22871. Only parse public text and compare literal expectations."""
import io
import json
import re
import tokenize
from hashlib import sha256
from benchmark import load, write
from scope_field_fetch import ROOT, locate
import events
from corpus import gold

TASK='matplotlib__matplotlib-22871'
NODE='lib/matplotlib/tests/test_dates.py::test_concise_formatter_show_offset[t_delta5-]'


def code(s):
    return [(t.type,t.string) for t in tokenize.generate_tokens(io.StringIO(s).readline)
            if t.type not in (tokenize.COMMENT,tokenize.NL)]


def check_trace():
    blob=(ROOT/'kimi22871.json').read_bytes()
    raw=json.loads(blob)
    seq=list(events.openhands(raw))

    def edit(k):
        f=raw[seq[k-1][0]]['tool_calls']
        assert len(f)==1 and f[0]['function']['name']=='str_replace_editor'
        return json.loads(f[0]['function']['arguments'])

    a,b=edit(56),edit(57)
    assert a['path'].endswith('/lib/matplotlib/dates.py')
    assert a['old_str']!=a['new_str'] and code(a['old_str'])==code(a['new_str'])
    assert b['path'].endswith('/lib/matplotlib/tests/test_dates.py')
    assert b['old_str']=="(datetime.timedelta(weeks=26), '')"
    assert b['new_str']=="(datetime.timedelta(weeks=26), '1997')"
    _,cmd,x,_=seq[52]
    _,cmd2,y,_=seq[57]
    assert cmd==cmd2 and 'test_dates.py -v -k "concise"' in cmd
    assert NODE+' FAILED' in x and "assert '1997' == ''" in x
    assert '1 failed, 17 passed, 71 deselected' in x and 'exit code 1' in x
    assert NODE[:-1]+'1997] PASSED' in y and '18 passed, 71 deselected' in y and 'exit code 0' in y
    assert '89 passed' in seq[59][2] and 'test_dates.py -x' in seq[59][1]
    ref=gold()[TASK]
    assert 'level < 2 and np.any(unique == 1)' in ref['patch']
    assert 'weeks=26' not in ref['test_patch'] and 'test_offset_changes' in ref['test_patch']
    text=locate('oh_kimi',TASK,'test_output.txt').read_text(encoding='utf8')
    assert 'git checkout '+ref['base_commit']+' lib/matplotlib/tests/test_dates.py' in text
    return dict(trace_sha=sha256(blob).hexdigest(),command_sha=sha256(cmd.encode()).hexdigest(),
                reference_sha=sha256(ref['patch'].encode()).hexdigest(),
                test_sha=sha256(ref['test_patch'].encode()).hexdigest(),first=53,source_comments=56,
                expectation=57,second=58,file_run=60)


def project(observed):
    # PASS of exact equality implies the old value under ordinary string semantics.
    return int(observed!=''),int(observed!='1997')


def main():
    write('scope_kimi.csv',[check_trace()])
    rows=[]
    for r in load('scope_budget'):
        a=r['agent']
        blob=locate(a,TASK,'test_output.txt').read_bytes()
        text=blob.decode('utf8',errors='replace')
        status=re.findall(r'^(PASSED|FAILED) '+re.escape(NODE)+r'(?=\s|$)',text,re.M)
        assert len(status)==1
        if status==['FAILED']:
            assert "assert '1997' == ''" in text and 'days=182' in text
            value='1997'
        else:
            value=''
        old,new=project(value)
        assert old==int(r['day182'])
        rows.append(dict(agent=a,log=sha256(blob).hexdigest(),evidence='literal' if old else 'inferred',
                         actual_fail=old,projected_fail=new,target_fail=r['target']))
    write('scope_oracle.csv',rows)


if __name__=='__main__':
    main()
