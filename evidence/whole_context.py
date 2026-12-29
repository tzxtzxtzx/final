"""Preserve scope and changed inputs in the text provided to editor tools."""
import json
from whole_inputs import steps,parse,changes,signature,assertions,scope,load,write,DATA
from semantic_agents import sources
from whole_fetch import CACHE,digest


def archive():
    for t,a,path in sources():
        yield t,a,'trace',path.read_bytes()
    for v in load('whole_external'):
        if v['status']=='ok':
            blob=(CACHE/(v['task']+'.json')).read_bytes()
            if digest(blob)!=v['sha']:
                raise ValueError('archive changed')
            yield v['task'],'sweagent37','external',blob


def main():
    edits=[]
    for t,a,layer,blob in archive():
        for k,c,o,args in steps('sweagent' if layer=='external' else a,json.loads(blob)):
            file,x,y=parse(c,args)
            if x is None or not file.endswith('.py') or 'has been edited' not in o:
                continue
            y=y or ''
            lines=[[s for j,s in enumerate(src.splitlines(),1) if j in touched]
                   for src,touched in zip((x,y),changes(x,y))]
            old,new=map(assertions,lines)
            if old:
                meta=dict(task=t,agent=a,source=layer,step=k,scope=scope(file),file=signature(file),
                          old=old,new=new,delta=signature(json.dumps(lines)))
                edits.append((meta,x,y))
    (DATA/'whole_context.json').write_text(json.dumps(edits),encoding='utf8')
    write('whole_context.csv',[v for v,x,y in edits])


if __name__=='__main__':
    main()
