"""Screen exact and indentation/comment-normalized changes for cross-layer repeats."""
import json
from whole_inputs import DATA,LOCAL,signature,load,write,changes


def key(x,y):
    # Screening only. Never use this normalization to prove semantic equivalence.
    return signature(json.dumps([[s.strip() for s in side if s.strip() and not s.strip().startswith('#')]
                                 for side in (x,y)]))


def main():
    previous=json.loads((DATA/'semantic_local.json').read_bytes())
    seen={(t,a,key(x,y)) for t,a,src,f,k,x,y in previous}
    same=set()
    older={v['sha'] for v in load('constraint_manifest') if v['sha']}
    known={(v['task'],v['agent']) for v in load('whole_manifest') if v['sha'] in older}
    rows=[]
    for v,x,y in json.loads(LOCAL.read_bytes())+json.loads((DATA/'whole_context.json').read_bytes()):
        if v.get('source')=='trace':
            continue
        t,a=v['task'],v['agent']
        change=key(*[[s for j,s in enumerate(src.splitlines(),1) if j in hits]
                     for src,hits in zip((x,y),changes(x,y))])
        rows.append(dict(task=t,agent=a,step=v['step'],delta=v['delta'],normalized=change,
                         previous_archive=int((t,a) in known),prior_edit=int((t,a,change) in seen),
                         repeat_in_layer=int((t,a,change) in same)))
        same.add((t,a,change))
    write('whole_overlap.csv',rows)


if __name__=='__main__':
    main()
