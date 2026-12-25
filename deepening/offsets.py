"""Check declared reference coordinates against exact pre-fix text, as a sensitivity only."""
from collections import Counter, defaultdict
from fractions import Fraction as F
import numpy as np

from corpus import CACHE, ROOT, gold, panel, positions, read, save
from structural import align_reference, sections
from sources import code, matrix
from selection import interval


def main():
    ref, candidates = gold(), panel()
    rows = matrix()
    files = defaultdict(dict)
    for t,f,k,_ in code(ref, {r['instance_id'] for r in rows}):
        files[t][f] = k
    offsets, targets, flags = [], {}, {}
    for t, paths in files.items():
        original = ref[t]['patch']
        parts = sections(original)
        state = 'exact'
        proposed = []
        try:
            for f,key in paths.items():
                base = (CACHE/key).read_text(encoding='utf-8-sig')
                parts[f], shifts = align_reference(base, parts[f])
                for old, shift in shifts:
                    proposed.append(dict(instance_id=t,file=f,old=old,shift=shift))
            if proposed:
                state = 'shifted'
                offsets.extend(proposed)
        except ValueError:
            state = 'unresolved'
        fixed = '\n'.join(f'diff --git a/{f} b/{f}\n'+'\n'.join(seq) for f,seq in parts.items())
        target = positions(original)[2]
        corrected = positions(fixed)[2] if state=='shifted' else target
        assert len(target)==len(corrected)
        targets[t] = target,corrected
        flags[t] = state
    save('offsets', offsets)
    groups = defaultdict(list)
    for r in rows:
        t, m = r['instance_id'], r['submission']
        before, after = targets[t]
        loc = positions(candidates[t][m])[2]
        assert len(before & loc)==int(r['hits'])
        groups[t].append((int(r['resolved']), F(len(before & loc),len(before)),F(len(after & loc),len(after))))
    result = []
    for t,g in sorted(groups.items()):
        item = dict(instance_id=t,status=flags[t],changed=sum(x!=y for _,x,y in g))
        for index,tag in [(1,'old'),(2,'new')]:
            a, b = [[v[index] for v in g if v[0]==ok] for ok in (1,0)]
            item.update({tag+'_diff':float(sum(a)/len(a)-sum(b)/len(b)),
                         tag+'_zero':a.count(0),tag+'_full':b.count(1)})
        result.append(item)
    save('offset_tasks', result)
    print('Reference checks', Counter(flags.values()),'changed',sum(r['changed'] for r in result))
    table = []
    for name, tags in [('all',{'exact','shifted','unresolved'}),('verified',{'exact','shifted'}),('strict',{'exact'})]:
        group = [r for r in result if r['status'] in tags]
        for key in ('old','new'):
            dif = np.array([r[key+'_diff'] for r in group])
            table.append(dict(sample=name,coords=key,n=len(group),delta=dif.mean(),**interval(dif),
                              zero=sum(r[key+'_zero'] for r in group), full=sum(r[key+'_full'] for r in group)))
    save('offset_summary', table)


if __name__=='__main__':
    main()
