"""Index cached public text only. Retain provenance and absent cases."""
import re,json
from hashlib import sha256
from difflib import SequenceMatcher
from constraint_run import MODELS,CACHE,predictions,steps,parse,write,load,digest
from independence_scan import DATA,sources
from real_inputs import AGENTS,local

LOCAL=DATA/'transfer_index.json'


def testfile(f):
    return bool(f.endswith('.py') and re.search(r'(^|/)(tests?|testing)/',f))


def fragments(text):
    for part in re.split('^diff --git ',text,flags=re.M)[1:]:
        f=part.splitlines()[0].partition(' b/')[2]
        if not testfile(f):
            continue
        for i,h in enumerate(re.split('^@@ ',part,flags=re.M)[1:],1):
            lines=h.splitlines()[1:]
            yield f,i,*('\n'.join(l[1:] for l in lines if l.startswith((' ',sign))) for sign in '-+')


def edits(agent,raw):
    for k,c,o,args in steps(agent,raw):
        f,x,y=parse(c,args)
        if testfile(f) and x is not None and 'has been edited' in o:
            yield f,k,x,y or ''


def main():
    tasks=sorted({r['task'] for r in load('coverage_records')})
    archive={m['id']:predictions(CACHE/m['id']/m['artifact']) for m in MODELS}
    manifest,units=[],[]
    def collect(t,a,source,index,key,records):
        meta=dict(task=t,agent=a,source=source,index=index,sha=key)
        start=len(units)
        for f,i,x,y in records:
            before,after=x.splitlines(),y.splitlines()
            ops=SequenceMatcher(None,before,after,autojunk=False).get_opcodes()
            old=[s for op,p,q,_,_ in ops if op!='equal' for s in before[p:q] if s.strip()]
            new=[s for op,_,_,p,q in ops if op!='equal' for s in after[p:q] if s.strip()]
            row=dict(unit=len(units)+1,**meta,step=i,file_hash=digest(f),removed=len(old),added=len(new),
                     delta=digest(json.dumps([old,new])))
            units.append((row,x,y))
        manifest.append(dict(**meta,units=len(units)-start))
    for t in tasks:
        for a,panel in archive.items():
            for i,p in enumerate(panel.get(t) or [None]):
                collect(t,a,'patch',i,digest(p) if p else '',fragments(p or ''))
    for t,a,p in sources():
        raw=p.read_bytes()
        collect(t,a,'trace',0,sha256(raw).hexdigest(),edits(a,json.loads(raw)))
    for t in tasks:
        for a in sorted(set(AGENTS)-set(archive)):
            p=local(a,t,'patch.diff')
            blob=p.read_bytes() if p.is_file() else b''
            collect(t,a,'log_patch',0,sha256(blob).hexdigest() if blob else '',
                    fragments(blob.decode('utf8',errors='replace')))
    LOCAL.write_text(json.dumps(units),encoding='utf8')
    write('transfer_manifest.csv',manifest)
    write('transfer_units.csv',[r for r,_,_ in units])
    print(len(manifest),len(units))


if __name__=='__main__':
    main()
