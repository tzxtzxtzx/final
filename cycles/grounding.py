"""Compare frozen detector with independent per-step Git diffs or checked text reconstructions."""
from collections import Counter
import json
import re
import sys
from pathlib import PurePosixPath
from archive import IDS,OH,artifacts,save,signals,trace
from material import bases,cohort,inputs,labels,patches
from corpus import role
from structural import apply_text,sections
from variants import versions


def source(t,f):
    return role(t,f)=='source' and f.endswith('.py')


def snapshot(t,raw,xs):
    seen={():0}
    states={}
    for x,record in zip(xs,raw['trajectory'],strict=True):
        if x['phase']!='S':
            continue
        patch=record['state'].get('diff')
        if not isinstance(patch,str) or (patch and not patch.startswith('diff --git ')):
            return 'no_snapshot',{}
        parts=sections(patch)
        if len(parts)!=patch.count('diff --git a/') or any('GIT binary patch' in v for v in parts.values()):
            return 'snapshot_format',{}
        state=tuple(sorted((f,tuple(lines)) for f,lines in parts.items() if source(t,f)))
        states[x['step']]=(seen.get(state),'snapshot')
        seen[state]=x['step']
    return 'snapshot',states


def snippet(text,reply):
    rows=re.findall(r'^[ ]*(\d+)\t([^\n]*)',reply,re.M)
    # OpenHands numbers the empty fragment after the final newline of a snippet.
    if rows and rows[-1][1]=='':
        rows.pop()
    if 'has been edited' not in reply or len(rows)<2:
        return 'absent'
    if [int(n) for n,_ in rows]!=list(range(int(rows[0][0]),int(rows[0][0])+len(rows))):
        return 'conflict'
    lines=text.split('\n')
    return ('match' if all(1<=int(n)<=len(lines) and lines[int(n)-1]==line for n,line in rows)
            else 'conflict')


def rebuild(t,raw,xs,patch,files):
    parts=sections(patch)
    scopes={f for f in parts if source(t,f)}
    touched={f for x in xs if x['phase']=='S' for f in x['files']}
    if not scopes or scopes!=touched:
        return 'scope',{}
    if any('--- /dev/null' in parts[f] for f in scopes):
        return 'created_source',{}
    if any((t,f) not in files or not files[t,f][0].exists() for f in scopes):
        return 'missing_base',{}
    current={f:files[t,f][0].read_text(encoding='utf-8-sig') for f in sorted(scopes)}
    end={f:apply_text(v,parts[f]) for f,v in current.items()}
    params={c['id']:json.loads(c['function']['arguments']) for m in raw for c in m.get('tool_calls') or []}
    seen={tuple(current.values()):0}
    states={}
    for x,(_,_,obs,cid) in zip(xs,signals.events.openhands(raw),strict=True):
        if x['phase']!='S':
            continue
        if len(x['files'])!=1:
            return 'unsupported',{}
        f=x['files'][0]
        if x['change']:
            old,new=x['change']
            if current[f].count(old)!=1:
                return 'nonunique',{}
            current[f]=current[f].replace(old,new,1)
        elif x['subtype']=='insert':
            pos=params[cid]['insert_line']
            lines=current[f].split('\n')
            if not 0<=pos<=len(lines):
                return 'unsupported',{}
            lines.insert(pos,params[cid]['new_str'])
            current[f]='\n'.join(lines)
        else:
            return 'unsupported',{}
        check=snippet(current[f],obs)
        if check=='conflict':
            return 'snippet_conflict',{}
        state=tuple(current.values())
        states[x['step']]=(seen.get(state),check)
        seen[state]=x['step']
    if any(v.removesuffix('\n')!=end[f] for f,v in current.items()):
        return 'endpoint_conflict',{}
    return 'replay',states


def evaluate(a,t,raw,ps,files):
    agent='sweagent' if a=='sweagent' else 'openhands'
    try:
        actions=list(signals.actions(raw,agent,t))
    except (KeyError,TypeError,ValueError,AttributeError):
        return 'format',[],{}
    if not actions:
        return 'no_events',[],{}
    seq=list(signals.monitor(actions))
    calls=(signals.events.sweagent if agent=='sweagent' else signals.events.openhands)(raw)
    edits={}
    replies={}
    for x,event,(_,cmd,obs,_) in zip(seq,actions,calls,strict=True):
        x['reply']=replies.setdefault(event['obs'],len(replies)+1) if event['obs'] else 0
        x['nonempty']=int(event['nonempty'])
        if x['phase']=='E' and not x['error']:
            for f in event['files']:
                if f.endswith('.py'):
                    edits[PurePosixPath(f).name]=x['step']
        names=set(re.findall(r'(?<![\w.-])([\w.-]+\.py)(?![\w.-])',cmd)) if x['phase']=='T' else set()
        x['script']=max((edits.get(f,0) for f in names),default=0)
        x['negative']=int(x['phase']=='T' and bool(re.search(
            r'^[ \t]*[✗✘❌][ \t]+(?:expected|failed|failure|error)\b',obs,re.I|re.M)))
    for x,vs in zip(seq,versions(agent,raw,actions),strict=True):
        for i,(anchor,tracked) in enumerate(vs,2):
            x['v'+str(i)]=anchor
            x['track'+str(i)]=tracked
    if not any(x['phase']=='S' for x in seq):
        return 'no_edits',seq,{}
    try:
        if a=='sweagent':
            method,states=snapshot(t,raw,actions)
        else:
            method,states=rebuild(t,raw,actions,ps[a,t],files)
    except (ValueError,IndexError,KeyError):
        return 'format_patch',seq,{}
    return method,seq,states


def kept(x):
    return x['trigram'] in ('same','unknown')


def collect(init=False,preview=False):
    ps=patches()
    files=bases(ps)
    if not preview:
        inputs(files,init)
    outcomes={a:json.loads(labels(a).read_bytes()) for a in (*OH,'sweagent')}
    runs,edits,streams=[],[],[]
    for a,t in cohort():
        data=outcomes[a]
        truth=int(t in data['resolved']) if t not in data['no_logs']+data['no_generation'] else None
        label='summary' if truth is not None else 'missing'
        if a=='openhands':
            report=list(artifacts(a,t))[1][0]
            if report.exists():
                check=json.loads(report.read_bytes()).get(t,{}).get('resolved')
                if check is not None:
                    if int(check)!=truth:
                        truth,label=None,'conflict'
                    else:
                        label='verified'
        meta=dict(agent=a,instance_id=t,batch='snapshot' if a=='sweagent' else
                  'first' if IDS.index(t)<100 else 'second')
        p=trace(a,t)[0]
        if p.is_file():
            status,seq,states=evaluate(a,t,json.loads(p.read_bytes()),ps,files)
        else:
            status,seq,states='missing',[],{}
        group=[x for x in seq if x['phase']=='S']
        runs.append(dict(**meta,status=status,steps=len(seq),edits=len(group),checked=len(states),
                         tracked=sum(x['tracked'] for x in group),alerts=sum(kept(x) for x in group),
                         resolved=truth,label=label))
        for x in group:
            k=x['step']
            step,kind=states.get(k,(None,''))
            edits.append(dict(**meta,step=k,tracked=x['tracked'],check=kind,
                              reference=int(step is not None) if kind else None,prior=step,
                              inverse=int(x['event']=='inverse'),balance=int(x['revisit'] is not None),
                              refined=int(kept(x)),anchor=x['revisit'],order=x['trigram'],
                              **{key:x[key] for key in ('v2','v3','v4','track2','track3','track4')}))
        for x in seq:
            streams.append(dict(**meta,**{k:x[k] for k in ('step','phase','error','test','request',
                                 'revisit','trigram','tracked','v3','track3','script','negative','reply','nonempty')}))
    save('runs',runs)
    save('edits',edits)
    save('steps',streams)
    print(Counter((r['agent'],r['status']) for r in runs))
    results=[]
    for batch,a in [(b,a) for b in ('first','second','snapshot','all')
                    for a in (*OH,'sweagent','all')]:
        group=[e for e in edits if a in (e['agent'],'all') and batch in (e['batch'],'all')]
        if not group:
            continue
        valid=[e for e in group if e['check']]
        for rule in ('inverse','balance','refined','v2','v3','v4'):
            variant=rule.startswith('v')
            key='track'+rule[1] if variant else 'tracked'
            def fired(r):
                return int(r[rule] is not None) if variant else r[rule]
            c=Counter((fired(r),r['reference']) for r in valid)
            results.append(dict(batch=batch,agent=a,rule=rule,total=len(group),tracked=sum(e[key] for e in group),
                                checked=len(valid),alerts=sum(fired(e) for e in group),tp=c[1,1],fp=c[1,0],
                                fn=c[0,1],tn=c[0,0],uncertain=sum(fired(e) for e in group if not e['check']),
                                right_anchor=sum(fired(e) and e['reference'] and e['prior']==e[rule if variant else 'anchor']
                                                 for e in valid) if rule!='inverse' else None))
    save('accuracy',results)


if __name__=='__main__':
    collect('--freeze' in sys.argv,'--preview' in sys.argv)
