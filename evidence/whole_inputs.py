"""Additional cached Verified trajectories outside the previous task pool."""
import json,re
from collections import Counter
from linkage_fetch import path,AGENTS
from independence_scan import steps,parse
from semantic_agents import DATA,scope,signature,load,write
from context_ast import changes
from autosmt_sources import digest

LOCAL=DATA/'whole_edits.json'


def assertions(lines):
    return sum(bool(re.match(r'\s*(?:assert\b|(?:[\w.]+\.)?assert\w*\s*\()',s)) for s in lines)


def main():
    prior={v['task'] for v in load('coverage_records')}
    pool={v['task'] for v in load('probe_pool')}-prior
    edits=[]
    manifest=[]
    for t in sorted(pool):
        for agent in AGENTS:
            f=path(agent,t)
            if not f.is_file():
                continue
            raw=f.read_bytes()
            key=dict(task=t,agent=agent)
            hits=0
            for k,c,o,args in steps(agent,json.loads(raw)):
                file,x,y=parse(c,args)
                if x is None or not file.endswith('.py') or 'has been edited' not in o:
                    continue
                y=y or ''
                lines=[[s for j,s in enumerate(src.splitlines(),1) if j in touched]
                       for src,touched in zip((x,y),changes(x,y))]
                old,new=map(assertions,lines)
                if not old:
                    continue
                hits+=1
                meta=dict(**key,step=k,scope=scope(file),file=signature(file),old=old,new=new,
                          delta=signature(json.dumps(lines)))
                edits.append((meta,x,y))
            manifest.append(dict(**key,sha=digest(raw),hits=hits))
    LOCAL.write_text(json.dumps(edits),encoding='utf8')
    write('whole_manifest.csv',manifest)
    write('whole_edits.csv',[v for v,x,y in edits])
    print(len(pool),len(manifest),len(edits),Counter(v['scope'] for v,x,y in edits))


if __name__=='__main__':
    main()
