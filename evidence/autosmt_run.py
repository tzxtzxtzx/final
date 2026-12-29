"""Offline frozen evaluation. No application, execution, or publication of downloaded patches."""
from collections import Counter
import json
from autosmt_sources import population,sample,DATA,AGENTS,DIR,digest
from transfer_inputs import fragments
from constraint_run import gold,MODELS,CACHE,predictions as archived
from context_ast import changes
from autosmt import compare_unit
from benchmark import load,write


def signature(p):
    return digest(p.replace('\r\n','\n').strip().encode())


def predictions(path):
    if path.suffix=='.jsonl':
        rows=[json.loads(line) for line in path.read_text(encoding='utf8').splitlines() if line.strip()]
    else:
        rows=json.loads(path.read_bytes())
    if isinstance(rows,dict):
        return {k:(v if type(v)==str else v['model_patch']) for k,v in rows.items()}
    return {r['instance_id']:r['model_patch'] for r in rows}


def evaluate(key,f,k,x,y,units,results):
    lines=changes(x,y)
    removed=any(i in lines[0] and s.strip() for i,s in enumerate(x.splitlines(),1))
    added=any(i in lines[1] and s.strip() for i,s in enumerate(y.splitlines(),1))
    counts,paired=compare_unit(x,y)
    uid=len(units)+1
    for (scope,target),left,right,answer in paired:
        results.append(dict(unit=uid,**key,group=digest(repr((scope,target)).encode()),left=left,right=right,**answer))
    units.append(dict(unit=uid,**key,file=digest(f.encode()),hunk=k,removed=int(removed),added=int(added),
                      old=counts[0][0],new=counts[1][0],old_ir=counts[0][1],new_ir=counts[1][1],
                      paired=len(paired),solved=sum(r['status'] in ('equal','both','narrower','wider') for *_,r in paired),
                      joint=sum(max(l,h)>1 and r['status'] in ('equal','both','narrower','wider')
                                for _,l,h,r in paired)))


def main():
    pool=population()
    candidates=sample(pool)
    prior=gold()
    exclude={signature(r['test_patch']) for r in prior.values()}
    exclude.update(r['sha'] for r in load('transfer_manifest')+load('constraint_manifest')
                   if r['source']!='trace' and r['sha'])
    for model in MODELS:
        for patches in archived(CACHE/model["id"]/model["artifact"]).values():
            exclude.update(signature(p) for p in patches if p)
    layers={'reference':[(t,'gold',pool[t]) for t in sorted(pool)],'agent':[]}
    for t in candidates:
        for a in AGENTS:
            path=DIR/a/(t+'.diff')
            layers['agent'].append((t,a,path.read_text(encoding='utf8') if path.is_file() else None))
    for a,ext in [('sonar','jsonl'),('sage','json')]:
        file=DATA/('sage_valid.json' if a=='sage' else f'full_{a}.{ext}')
        expected={'sonar':'6621c38ed12f247e56a6281ce21c0dcc834491e3f7f5af96d8c7cc4141ba5e3c',
                  'sage':'0a94c4f09b8a4b0314bde5345bac3e964490b25d9c6eb5afad52cf44e87f5718'}
        if digest(file.read_bytes())!=expected[a]:
            raise ValueError('check prediction archive '+a)
        d=predictions(file)
        for t in sorted(set(pool)-set(candidates)):
            layers['agent'].append((t,a,d.get(t)))
    inventory,units,results=[],[],[]
    for layer,rows in layers.items():
        seen=set()
        for t,a,p in rows:
            sig=signature(p) if p else ''
            name='reference' if a=='gold' else 'panel' if t in candidates else 'supplement'
            status=('missing' if p is None else 'empty' if not p.strip() else
                    'prior' if sig in exclude or digest(p.encode()) in exclude else
                    'duplicate' if sig in seen else 'included')
            key=dict(layer=name,task=t,agent=a)
            n=len(units)
            if status=='included':
                seen.add(sig)
                for f,k,x,y in fragments(p):
                    evaluate(key,f,k,x,y,units,results)
            inventory.append(dict(**key,sha=sig,status=status,units=len(units)-n))
    write('autosmt_inventory.csv',inventory)
    write('autosmt_units.csv',units)
    write('autosmt_results.csv',results)
    print(len(inventory),len(units),len(results))


if __name__=='__main__':
    main()
