"""Test sequence portability. No snapshot truth assumed for OpenHands."""
import json
from collections import Counter
from snapshots import TREE
from corpus import source_edit, summaries, state_of
from fetch_check import IDS
from archive import trace, OH
from contrast import write
from sensitivity import query_kind
import events


def scan(agent,t):
    raw=json.loads(trace(agent,t)[0].read_bytes())
    seq=[e for e in events.parse('openhands',t,raw) if e['event']!='error']
    seen={}
    counts=Counter()
    pairs=[]
    for i,(e,(_,cmd,obs,_)) in enumerate(zip(seq,events.openhands(raw),strict=True)):
        if e['event']!='test' or query_kind(cmd):
            continue
        label=state_of(summaries(obs))
        if label not in ('pass','fail'):
            continue
        counts[label]+=1
        key=cmd.strip()
        if key in seen:
            j,old=seen[key]
            middle=seq[j+1:i]
            src=any(source_edit(x,t) for x in middle)
            test=any(x['event']=='edit' and not x['has_error'] and any(TREE.search(f) for f in x['files']) for x in middle)
            pairs.append(dict(agent=agent,task=t,first=seq[j]['step'],second=e['step'],before=old,after=label,
                              flip=int(old!=label),src=int(src),test=int(test)))
        seen[key]=i,label
    return dict(agent=agent,task=t,passes=counts['pass'],fails=counts['fail'],pairs=len(pairs)),pairs


if __name__=='__main__':
    runs,pairs=[],[]
    for agent in OH:
        for t in IDS[:200]:
            if trace(agent,t)[0].exists():
                row,p=scan(agent,t)
                runs.append(row)
                pairs.extend(p)
        rows=[r for r in pairs if r['agent']==agent]
        print(agent,sum(r['agent']==agent for r in runs),len(rows),Counter((r['src'],r['test'],r['flip']) for r in rows))
    write('transfer_runs.csv',runs)
    write('transfer_pairs.csv',pairs)
