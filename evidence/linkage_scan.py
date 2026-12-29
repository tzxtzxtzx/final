"""Screen archived edits, separate file proximity from adjudicated matches."""
from hashlib import sha256
import json
import re
from benchmark import load,write
from linkage_fetch import jobs,path
from scope_field_fetch import locate
import events


def actions(a,raw):
    if a=='sweagent':
        for i,x in enumerate(raw['trajectory'],1):
            yield i,x['action'],x['observation']
    elif a=='frog':
        for x in raw:
            yield x['step_idx'],x['action'],x['observation']
    else:
        for k,(i,cmd,obs,_) in enumerate(events.openhands(raw),1):
            yield k,cmd,obs


def file_edits(cmd,file):
    if file not in cmd or cmd.startswith('<function=search>') or '<parameter=command>view</parameter>' in cmd:
        return False
    if ' && ' in cmd:
        return any(file_edits(part,file) for part in cmd.split(' && '))
    return bool(re.search(r'str_replace_editor (?:str_replace|insert|create)|command>(?:str_replace|insert|create)|\bgit (?:restore|checkout)|\bsed\s+(-\S+\s+)*-i|write_text\(|\.write\(|\bpatch\b|apply_patch|(?:^|\s)(?:rm|mv|cp|tee)\s|>\s*\S*\.py',cmd))


def targets():
    out={}
    for r in load('coverage_logs'):
        if r['tier']!='direct':
            continue
        t=r['task']
        rep=json.loads(locate(r['agent'],t,'report.json').read_bytes())[t]
        name,=rep['tests_status']['PASS_TO_PASS']['failure']
        file=name.split('::')[0] if '::' in name else {
            '15976':'sympy/printing/tests/test_mathml.py',
            '18189':'sympy/solvers/tests/test_diophantine.py',
            '24066':'sympy/physics/units/tests/test_quantities.py'}[t.split('-')[-1]]
        assert out.setdefault(t,file)==file
    return out


def main():
    names=targets()
    traces=[]
    for a,t in jobs():
        p=path(a,t)
        row=dict(task=t,agent=a,trace='',actions='',screen='')
        traces.append(row)
        if not p.exists():
            continue
        blob=p.read_bytes()
        steps=list(actions(a,json.loads(blob)))
        hits=[str(i) for i,c,o in steps if file_edits(c,names[t].split('/')[-1])]
        row.update(trace=sha256(blob).hexdigest(),actions=len(steps),screen='|'.join(hits))
        if hits:
            print(t.split('-')[-1],a,row['screen'])
    write('linkage_traces.csv',traces)
    patches=[]
    for r in load('coverage_records'):
        if r['status']!='ok':
            continue
        raw=locate(r['agent'],r['task'],'patch.diff').read_bytes()
        assert sha256(raw).hexdigest()==r['patch']
        for chunk in re.split(r'^diff --git ',raw.decode(errors='replace'),flags=re.M)[1:]:
            f=chunk.partition('\n')[0].partition(' b/')[2]
            if not re.search(r'(^|/)(tests?/|testing/|test_)',f) or not f.endswith('.py'):
                continue
            kind='new' if '\nnew file mode ' in chunk else 'delete' if '\ndeleted file mode ' in chunk else 'edit'
            patches.append(dict(task=r['task'],agent=r['agent'],patch=r['patch'],file=sha256(f.encode()).hexdigest(),
                                kind=kind,same_file=int(f==names.get(r['task']))))
    write('linkage_files.csv',patches)


if __name__=='__main__':
    main()
