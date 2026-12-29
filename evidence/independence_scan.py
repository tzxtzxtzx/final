"""Action-first scan of local archives. Do not execute agent code."""
import json
import re
import shlex
from difflib import SequenceMatcher
from hashlib import sha256
from benchmark import load,write
from scope_field_fetch import DATA
from linkage_fetch import path,AGENTS
from scope_field_fetch import ROOT
from corpus import gold
import events

EXTRA={'sphinx-doc__sphinx-10435':'oh_kimi','pytest-dev__pytest-7324':'frog','psf__requests-2931':'frog'}


def sources():
    for t in sorted({r['task'] for r in load('coverage_records')}):
        for a in AGENTS:
            p=path(a,t)
            if not p.exists() and EXTRA.get(t)==a:
                p=ROOT/(t+'.json')
            if p.is_file():
                yield t,a,p


def steps(a,raw):
    if a=='sweagent':
        for k,x in enumerate(raw['trajectory'],1):
            yield k,x['action'],x['observation'],{}
    elif a=='frog':
        for x in raw:
            cmd=x['action']
            args=dict(re.findall(r'<parameter=(\w+)>(.*?)</parameter>',cmd,re.S))
            yield x['step_idx'],cmd,x['observation'],args
    else:
        for k,(i,cmd,obs,_) in enumerate(events.openhands(raw),1):
            args={}
            for call in raw[i].get('tool_calls',[]) or []:
                if call['function']['name']=='str_replace_editor':
                    candidate=json.loads(call['function']['arguments'])
                    if candidate.get('path','') in cmd:
                        args=candidate
                        break
            yield k,cmd,obs,args


def changed(before,after):
    a,b=before.splitlines(),after.splitlines()
    old,new=[],[]
    for op,i,j,k,l in SequenceMatcher(None,a,b,autojunk=False).get_opcodes():
        if op!='equal':
            old.extend(x.strip() for x in a[i:j] if x.strip())
            new.extend(x.strip() for x in b[k:l] if x.strip())
    return old,new


def parse(cmd,args):
    if cmd.startswith('str_replace_editor str_replace ') and not args:
        try:
            parts=shlex.split(cmd)
            return parts[2],parts[parts.index('--old_str')+1],parts[parts.index('--new_str')+1] if '--new_str' in parts else ''
        except (ValueError,IndexError):
            return cmd.split()[2],None,None
    if args.get('command')=='str_replace':
        return args.get('path',''),args.get('old_str'),args.get('new_str','')
    return '',None,None


def scan(a,raw):
    for k,cmd,obs,args in steps(a,raw):
        f,before,after=parse(cmd,args)
        if not re.search(r'(^|/)(tests?/|testing/|test_)',f) or not f.endswith('.py'):
            continue
        old,new=changed(before or '',after or '')
        status='unparsed' if before is None else 'confirmed' if 'has been edited' in obs else 'unconfirmed'
        yield k,f,old,new,status


def compare(f,old,new,ref):
    for chunk in re.split(r'^diff --git ',ref,flags=re.M)[1:]:
        name=chunk.splitlines()[0].partition(' b/')[2]
        if not name or not (f==name or f.endswith('/'+name)):
            continue
        for h in re.split(r'^@@ ',chunk,flags=re.M)[1:]:
            deleted={l[1:].strip() for l in h.splitlines() if l.startswith('-')}
            added={l[1:].strip() for l in h.splitlines() if l.startswith('+')}
            if old and new and set(old)<=deleted and set(new)<=added and set(old)!=set(new):
                return 'aligned'
        return 'same_file'
    return 'other'


def main():
    refs=gold()
    review={}
    records=[]
    edits=[]
    for t,a,p in sources():
        blob=p.read_bytes()
        raw=json.loads(blob)
        items=list(scan(a,raw))
        records.append(dict(task=t,agent=a,trace=sha256(blob).hexdigest(),attempts=len(items)))
        for k,f,old,new,status in items:
            digest=sha256(json.dumps([old,new]).encode()).hexdigest()
            ref=refs[t]['test_patch']
            key=f'{t}/{a}/{k}'
            review[key]=[f,old,new]
            edits.append(dict(task=t,agent=a,step=k,file=sha256(f.split('/')[-1].encode()).hexdigest(),
                              status=status,reference=compare(f,old,new,ref),ref_sha=sha256(ref.encode()).hexdigest(),tree=int(bool(re.search(r'(^|/)(?:tests?|testing)/',f))),removed=len(old),added=len(new),delta=digest))
    (DATA/'ind-review.json').write_text(json.dumps(review),encoding='utf8')
    write('independence_traces.csv',records)
    write('independence_actions.csv',edits)


if __name__=='__main__':
    main()
