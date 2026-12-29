"""Expand paths in cached submissions and confirmed trajectory edits. No project execution."""
import re,json,collections,hashlib
from transfer_inputs import sources,steps,parse,MODELS,CACHE,predictions,write,load,testfile
from autosmt_run import predictions as panel,DATA,signature,DIR
from context_ast import changes


def patches():
    for a,file in [('sonar','full_sonar.jsonl'),('sage','sage_valid.json')]:
        for t,p in panel(DATA/file).items():
            if p:
                yield t,a,p
    for file in sorted(DIR.glob('*/*.diff')):
        yield file.stem,file.parent.name,file.read_text(encoding='utf8')
    for m in MODELS:
        for t,ps in predictions(CACHE/m['id']/m['artifact']).items():
            for p in ps:
                if p:
                    yield t,m['id'],p


def hunks(p):
    for part in re.split('^diff --git ',p,flags=re.M)[1:]:
        f=part.splitlines()[0].partition(' b/')[2]
        if not f.endswith('.py'):
            continue
        for k,h in enumerate(re.split('^@@ ',part,flags=re.M)[1:],1):
            lines=h.splitlines()[1:]
            yield f,k,*([l[1:] for l in lines if l.startswith(sign)] for sign in '-+')


def corpus():
    seen=set()
    for t,a,p in patches():
        sig=signature(p)
        if sig in seen:
            continue
        seen.add(sig)
        yield t,a,'patch',sig,list(hunks(p))
    for t,a,file in sources():
        rows=[]
        for k,c,o,args in steps(a,json.loads(file.read_bytes())):
            f,x,y=parse(c,args)
            if x is None or not f.endswith('.py') or 'has been edited' not in o:
                continue
            y=y or ''
            rows.append((f,k,*([s for j,s in enumerate(z.splitlines(),1) if j in hits]
                               for z,hits in zip((x,y),changes(x,y)))))
        yield t,a,'trace',signature(file.read_text(encoding='utf8')),rows


def scope(f):
    if testfile(f):
        return 'directory'
    if f.endswith('/estimator_checks.py'):
        return 'estimator'
    if re.search(r'(^|/)(test_|repro|check_|verify|debug|demo|.*_test\.py)',f.lower()):
        return 'script'
    return 'other'


def main():
    local=[]
    rows=[]
    totals=collections.Counter()
    prior={v['sha'] for v in load('autosmt_inventory') if v['layer']!='reference' and v['status']=='included'}
    prior.update(v['sha'] for v in load('transfer_manifest') if v['source']!='trace' and v['sha'])
    for m in MODELS:
        for ps in predictions(CACHE/m['id']/m['artifact']).values():
            for p in ps:
                if p and hashlib.sha256(p.encode()).hexdigest() in prior:
                    prior.add(signature(p))
    for t,a,src,sig,edits in corpus():
        totals[src]+=1
        for f,k,x,y in edits:
            def assertions(lines):
                return sum(bool(re.match(r'\s*(?:assert\b|(?:[\w.]+\.)?assert\w*\s*\()',s)) for s in lines)
            old,new=map(assertions,(x,y))
            if old or new:
                if old:
                    local.append([t,a,src,f,k,x,y])
                rows.append(dict(task=t,agent=a,source=src,sha=sig,scope=scope(f),file=signature(f),
                                 step=k,old=old,new=new,delta=signature(json.dumps([x,y])),
                                 prior_archive=int(sig in prior) if src=='patch' else ''))
    (DATA/'semantic_local.json').write_text(json.dumps(local),encoding='utf8')
    write('semantic_agents.csv',rows)
    print(totals,len(rows),collections.Counter((v['source'],v['scope'],bool(v['old'])) for v in rows))


if __name__=='__main__':
    main()
