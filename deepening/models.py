"""Leave-one-repository-out candidate models and transfer to earlier agents."""
from collections import defaultdict
from fractions import Fraction as F
from itertools import product
import numpy as np

from corpus import IDS, LEGACY, ROOT, read, save
from choices import KEYS, compare, direction, similarity, success
from rerank import predict
from structural import load


def models():
    rows = read(ROOT/'deepening/votes.csv')
    groups = defaultdict(list)
    for i, r in enumerate(rows):
        groups[r['instance_id']].append(i)
    y = np.array([int(r['resolved']) for r in rows])
    repo = np.array([r['instance_id'].rsplit('-',1)[0] for r in rows])
    identity = np.array([[float(r['submission']==m) for m in IDS] for r in rows])
    columns = {k:np.array([float(r[k]) for r in rows]) for k in KEYS}
    configs = dict(history=(), location=('position',), lexical=('text',), syntax=('structure',),
                   both=('position','structure'), all_three=('position','structure','text'))
    scores, summary = [], []
    for model, extra in configs.items():
        x = np.column_stack([identity] + [columns[k] for k in extra])
        predictions = np.full(len(x), np.nan)
        for name in sorted(set(repo)):
            out = repo==name
            predictions[out] = predict(x,y,~out)
        assert np.isfinite(predictions).all()
        for t,ix in groups.items():
            rule = {i:round(float(predictions[i]), 9) for i in ix}
            outcomes = {i:int(y[i]) for i in ix}
            scores.append(dict(instance_id=t,model=model,top1=float(success(rule,outcomes)),
                               top2=float(success(rule,outcomes,2)),brier=np.mean((predictions[ix]-y[ix])**2)))
    save('model_tasks',scores)
    for key in ('brier','top1','top2'):
        for model in configs:
            vals = [r[key] for r in scores if r['model']==model]
            for ref in ('history','location'):
                base = [r[key] for r in scores if r['model']==ref]
                summary.append(dict(target=key,model=model,control=ref,**compare(vals,base)))
    save('models',summary)


def legacy_transfer(data):
    """Use the other historical agent only as a competitor, later submissions only as voters."""
    # Rebuild later voters on disjoint tasks using position/text alone. No additional source needed.
    from corpus import CACHE, MODELS, positions
    from structural import pack, tokens, positions_for
    from validate import predictions, parse
    from choices import jac
    pair = defaultdict(dict)
    for r in LEGACY:
        pair[r['instance_id']][int(r['status']=='success')] = r['agent']
    pair = {t:g for t,g in pair.items() if len(g)==2}
    assert len(pair)==61
    people = defaultdict(dict)
    for model in MODELS:
        m = model['id']
        pred = predictions(CACHE/m/model['artifact'])
        for t in pair:
            if len(pred[t])==1:
                p = pred[t][0]
                status,parsed = parse(p)
                if status=='ok':
                    people[t][m] = dict(position=positions_for(parsed[1]),text=pack(tokens(p.lstrip())))
    tasks = []
    old = {r['instance_id']:r for r in read(ROOT/'boundaries/transfer_tasks.csv') if r['panel']=='all'}
    for t,g in pair.items():
        assert len(people[t])==int(old[t]['witnesses'])
        votes = []
        for outcome in (1,0):
            patch = data[t][g[outcome]]
            votes.append({k:sum(jac(patch[k],q[k]) for q in people[t].values())/len(people[t])
                          for k in ('position','text')})
        w,l = votes
        row = dict(instance_id=t,sample=old[t]['sample'],position=float(direction(w['position'],l['position'])),
                   text=float(direction(w['text'],l['text'])),blend=float(direction(sum(w.values()),sum(l.values()))))
        assert row['position']==float(old[t]['position'])
        tasks.append(row)
    save('transfer',tasks)


def main():
    models()
    legacy_transfer(load())


if __name__=='__main__':
    main()
