"""Counter-based extensions, kept separate from the original monitor."""
from collections import Counter,defaultdict
import json
import shlex
from archive import signals


def plain_commit(command):
    try:
        tokens=shlex.split(command)
    except ValueError:
        return False
    return tokens[:2]==['git','commit'] and not any(ch in command for ch in ';&|><\n\r' + chr(96)+'$')


def allowed(history,anchor):
    touched=Counter(f for k,f,old,new in history if k>anchor and old!=new)
    return 1 not in touched.values() and signals.refine(history,anchor)!='different'


def revise(stream):
    states=defaultdict(list)
    states[()].append(0)
    balance=Counter()
    history=[]
    valid=True
    for x in stream:
        anchor=None
        k=x['step']
        if x['reset'] or (x['op']=='edit' and not x['error'] and x['subtype'] in ('restore','undo_edit')):
            valid=False
        if valid and x['phase']=='S':
            if not x['change'] or len(x['files'])!=1:
                valid=False
            else:
                old,new=x['change']
                f=x['files'][0]
                history.append((k,f,old,new))
                balance.subtract((f,c) for c in old)
                balance.update((f,c) for c in new)
                sig=tuple(sorted((key,v) for key,v in balance.items() if v))
                anchor=next((v for v in reversed(states[sig]) if allowed(history,v)),None)
                states[sig].append(k)
        yield anchor,int(valid)


def versions(agent,raw,xs):
    calls=(signals.events.sweagent if agent=='sweagent' else signals.events.openhands)(raw)
    params={} if agent=='sweagent' else {c['id']:json.loads(c['function']['arguments'])
                 for m in raw for c in m.get('tool_calls') or []}
    augmented,loose=[],[]
    for x,(_,cmd,_,cid) in zip(xs,calls,strict=True):
        y=x.copy()
        if (agent=='openhands' and x['phase']=='S' and x['subtype']=='insert'
                and isinstance(params[cid].get('new_str'),str)
                and isinstance(params[cid].get('insert_line'),int)):
            y['change']=('',params[cid]['new_str']+'\n')
        augmented.append(y)
        loose.append(dict(y,reset=False) if y['reset'] and plain_commit(cmd) else y)
    return zip(revise(xs),revise(augmented),revise(loose),strict=True)
