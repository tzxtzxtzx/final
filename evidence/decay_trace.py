"""Match the exact removed check in the 15695 probe to public failure traces."""
from hashlib import sha256
import re
from benchmark import load,write


def trace(text):
    chunks=re.split(r'^(?=(?:FAIL|ERROR): )',text,flags=re.M)
    blocks=[b for b in chunks if re.match(
        r'^(FAIL|ERROR): test_rename_index_unnamed_index \(migrations\.test_operations\.OperationTests\)',b)]
    if len(blocks)!=1:
        return 'unknown','',''
    b=blocks[0]
    frame=re.search(r'tests/migrations/test_operations\.py", line (\d+), in test_rename_index_unnamed_index\n\s+operation\.database_(backwards|forwards)\(',b)
    if not frame:
        return 'unknown','',''
    hit=re.search(r'^AssertionError: ([1-9]\d*) != 0 : \1 queries executed, 0 expected\s*$',b,re.M)
    if b.startswith('FAIL:') and frame[2]=='backwards' and hit:
        return 'zero_query',frame[1],hit[1]
    return ('exception' if b.startswith('ERROR:') else 'unknown'),frame[1],''


def main():
    from decay_fetch import TASK,jobs
    from real_inputs import local
    s=next(r for r in load('ast_sample') if r['task']==TASK)
    raw=local('openhands',TASK,'patch.diff').read_bytes()
    assert sha256(raw).hexdigest()==s['agent']
    diff=raw.decode().split('+++ b/'+s['test'])[-1]
    assert '-        with connection.schema_editor() as editor, self.assertNumQueries(0):' in diff
    entries=[]
    for path,url in jobs():
        p=next(r for r in load('real_ledger') if r['task']==TASK and r['agent']==path.stem)
        kind,line,count=trace(path.read_text(encoding='utf8',errors='replace'))
        state='prior_probe' if p['patch']==s['agent'] else 'pending'
        entries.append(dict(task=TASK,agent=path.stem,patch=p['patch'],commit=s['commit'],
                            test_patch=s['agent'],signature=kind,line=line,queries=count,
                            state=state,log_sha256=sha256(path.read_bytes()).hexdigest(),url=url))
    write('decay_queue.csv',entries)


if __name__=='__main__':
    main()
