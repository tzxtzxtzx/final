"""Group-level summaries only, never treat groups as independent tasks."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from benchmark import load,write


def summarize():
    groups=load('whole_groups')
    contributions=defaultdict(list)
    for v in load('whole_credit'):
        contributions[int(v['row'])].append(v)
    sets=defaultdict(list)
    for i,v in enumerate(groups,1):
        if v['status']=='ok':
            assert len(contributions[i])==int(v['new'])
            for label in ('fine','coarse','balanced'):
                if sum(F(r[label]) for r in contributions[i])!=F(v[label]):
                    raise ValueError('allocation mismatch')
            if F(v['coarse'])>F(v['balanced']):
                raise ValueError('coarse property not preserved')
        if v['mode']=='root':
            sets[v['source'],v['view'],'root'].append(v)
        if v['mode']=='path' or v['components']=='1':
            sets[v['source'],v['view'],'path'].append(v)
    for (layer,view,mode),vs in sorted(sets.items()):
        valid=[v for v in vs if v['status']=='ok']
        local=[v for v in valid if v['binding']=='same_local' and v['full_parse']=='1'
               and v['unconverted']=='0']
        yield dict(source=layer,view=view,mode=mode,groups=len(vs),
                   ok=len(valid),unpaired=sum(v['status']=='unpaired' for v in vs),
                   tasks=len({v['task'] for v in valid}),
                   multi=sum(int(v['new'])>1 for v in valid),
                   changed_binding=sum(v['binding']=='changed' for v in valid),
                   local=len(local),local_sensitive=sum(v['coarse']!=v['fine'] for v in local),
                   sensitive=sum(v['coarse']!=v['fine'] for v in valid),
                   weighting=sum(v['balanced']!=v['fine'] for v in valid),
                   joint=sum(int(v['joint'])>0 for v in valid),
                   alternate=sum('|' in v['sets'] for v in valid))


if __name__=='__main__':
    write('whole_summary.csv',list(summarize()))
