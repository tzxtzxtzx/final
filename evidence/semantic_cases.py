"""Directed checks of issue text, archived edits and finite semantic projections."""
import ast
import re
import json
from itertools import product
from autosmt_sources import SHA,digest
from semantic_agents import DATA,load,write,patches,signature


def reduce_slice(values,minimum):
    xs=[x for x in values if x is not None]
    return sum(xs) if len(xs)>=minimum else None


def case_inputs():
    import duckdb
    file=DATA/'full_test.parquet'
    if digest(file.read_bytes())!=SHA:
        raise ValueError('source changed')
    return {t:(p,x) for t,p,x in duckdb.connect().execute(
        'select instance_id,problem_statement,test_patch from read_parquet(?)',[str(file)]).fetchall()}


def audit():
    pool=case_inputs()
    agents=load('semantic_agents')
    records=[]
    def record(t,a,ref,phrase,kind,scope,sha):
        issue,_=pool[t]
        if phrase.lower() not in issue.lower():
            raise ValueError(t)
        records.append(dict(task=t,source=a,ref=ref,issue_sha=digest(issue.encode()),
                            edit_sha=sha,basis=kind,projection=scope))
    for unit,phrase,kind,scope,term in [
        (416,'code page 437','requirement','ascii_ellipsis','0001_initial...'),
        (513,'OneToOneField','requirement','unique_relation','people_unique = models.OneToOneField'),
        (480,'foo_bar','requirement','header_alias','user_agent'),
        (1076,'add a newline','requirement','empty_write','stdout.write()'),
        (4806,'same color','negative_control','level_not_color','CRITICAL: message4')]:
        v=load('autosmt_units')[unit-1]
        t=v['task']
        patch=pool[t][1]
        if not any(term in line for line in patch.splitlines() if line.startswith('+')):
            raise ValueError(t)
        record(t,'reference',unit,phrase,kind,scope,signature(patch))
    targets={('psf__requests-1635','sage'):('redirects','session_cookie'),
             ('psf__requests-2931','frog'):('binary payload','binary_body'),
             ('scikit-learn__scikit-learn-13313','sage'):('never run','removed_check'),
             ('scikit-learn__scikit-learn-13313','sonar'):('never run','activated_label_check')}
    for t,a,p in patches():
        if (t,a) not in targets:
            continue
        sha=signature(p)
        matches=[v for v in agents if v['task']==t and v['agent']==a and v['sha']==sha and int(v['old'])]
        if not matches:
            continue
        phrase,scope=targets.pop((t,a))
        if t.startswith('psf'):
            part=p.split('diff --git a/test_requests.py b/test_requests.py\n')[1].split('\ndiff --git ')[0]
            if 'deleted file mode' not in part or '+++ /dev/null' not in part:
                raise ValueError('missing deletion')
            tree=ast.parse('\n'.join(l[1:] for l in part.split('@@ ',1)[1].splitlines()[1:] if l.startswith('-')))
            names=[n.name for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name.startswith('test')]
            if 'test_cookie_sent_on_redirect' not in names or any(
                    line.startswith('+') and 'test_cookie_sent_on_redirect' in line for line in p.splitlines()):
                raise ValueError('check migration')
            if 'b/test_requests.py' not in pool[t][1]:
                raise ValueError('check official target')
            record(t,a,matches[0]['step'],phrase,'issue_and_reference',scope,sha)
            records[-1].update(deleted_defs=len(names),removed_lines=matches[0]['old'])
        else:
            if '-    assert_greater(f1_score' not in p:
                raise ValueError(t)
            record(t,a,matches[0]['step'],phrase,'reachability_only',scope,sha)
    if targets:
        raise ValueError('missing cases')
    edits=json.loads((DATA/'semantic_local.json').read_bytes())
    for number,a,k,phrase,kind,scope in [
        (4356,'sweagent',26,'min_count','arithmetic','changed_input'),
        (18189,'frog',15,'permute=True','out_of_scope','permute_false'),
        (22456,'openhands',77,'expr.func(*expr.args)','partial','rendering_not_reconstruction')]:
        t,_,_,_,_,x,y=next(e for e in edits if e[0].endswith('-'+str(number)) and e[1]==a
                          and e[2]=='trace' and int(e[4])==k)
        if number==4356:
            for side,expected in [(x,None),(y,22)]:
                text=next(l for l in side if 'da_3d_nan =' in l)
                matrix=ast.literal_eval(text.split('DataArray(')[1].split(')')[0].replace('np.nan','None'))
                if reduce_slice([v for plane in matrix for v in plane[1]],4)!=expected:
                    raise ValueError('unexpected input')
        record(t,a,k,phrase,kind,scope,signature(json.dumps([x,y])))
    for row in records:
        row.setdefault('deleted_defs','')
        row.setdefault('removed_lines','')
    write('semantic_cases.csv',records)


def probe():
    # Explicit constructed states. No external program is run.
    rows=[]
    for original,level,color in product([False,True],repeat=3):
        if level and not original:
            continue
        rows.append(dict(case='9982',state=f'messages={original},levels={level},color={color}',
                         old=int(original),new=int(level),requirement=int(color)))
    for sent,body in product([False,True],repeat=2):
        rows.append(dict(case='2931',state=f'no_exception={sent},bytes={body}',
                         old='',new=int(sent),requirement=int(sent and body)))
    for prefix in ('','newline','other'):
        for extra in (False,True):
            rows.append(dict(case='12671',state=f'prefix={prefix},extra={extra}',old=1,
                             new=int(prefix=='newline' and not extra),requirement=int(prefix=='newline')))
    write('semantic_probes.csv',rows)


if __name__=='__main__':
    audit()
    probe()
