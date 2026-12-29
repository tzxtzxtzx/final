"""Check persistence in archived submission, not on an assumed runtime filesystem."""
import json
from whole_fetch import CACHE,digest
from whole_inputs import load,write,steps,parse
from semantic_cases import case_inputs


def main():
    rows=[]
    pool=case_inputs()
    for v in load('whole_context'):
        if v['source']!='external':
            continue
        t=v['task']
        data=(CACHE/(t+'.json')).read_bytes()
        if digest(data)!=next(r['sha'] for r in load('whole_external') if r['task']==t):
            raise ValueError('archive mismatch')
        tr=json.loads(data)
        actions={k:(cmd,o,args) for k,cmd,o,args in steps('sweagent',tr)}
        k=int(v['step'])
        c,_,args=actions[k]
        f,x,y=parse(c,args)
        filename=f.removeprefix('/testbed/')
        issued=[j for j,(cmd,_,_) in actions.items() if j>k and 'git checkout -- '+filename in cmd]
        submission=tr['info'].get('submission') or ''
        tail=next((o for j,(cmd,o,_) in reversed(list(actions.items())) if cmd.strip()=='submit'),'')
        issue,reference=pool[t]
        if t.startswith('sympy'):
            term=r'\ln'
            evidence='ln_notation=True' in reference and r'assert latex(log(x)) == r"\log' in reference
        elif t.startswith('sphinx'):
            term="'man1'"
            evidence="'man_make_section_directory': True" in reference and "/ '1' /" in reference
        elif t.startswith('astropy'):
            term='np.allclose'
            evidence='where' in issue
        else:
            raise ValueError('unreviewed target')
        changed=[l.strip() for l in y.splitlines() if 'assert' in l and term in l]
        if not changed or not evidence:
            raise ValueError('check projection')
        def additions(p):
            part=p.partition('diff --git a/'+filename+' b/'+filename)[2].split('\ndiff --git ')[0]
            return {l[1:].strip() for l in part.splitlines() if l.startswith('+')}
        rows.append(dict(task=t,step=k,checkout='|'.join(map(str,issued)),assertions=len(changed),
                         submission_hits=sum(l in additions(submission) for l in changed),
                         feedback_hits=sum(l in additions(tail) for l in changed),
                         issue=digest(issue.encode()),reference=digest(reference.encode()),
                         submission=digest(submission.encode())))
    write('whole_final.csv',rows)


if __name__=='__main__':
    main()
