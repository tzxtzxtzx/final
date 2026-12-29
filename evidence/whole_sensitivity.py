"""Post-hoc scoring stress tests. Bounds do not describe sampling uncertainty."""
from fractions import Fraction as F
from whole_score import game
from benchmark import load,write


def bounds(p,k):
    if k<1 or p<0 or p>1:
        raise ValueError('range')
    return p/(p+k*(1-p)), k*p/(k*p+1-p)


def main():
    rows=[]
    for i,v in enumerate(load('whole_groups'),1):
        if v['status']!='ok' or v['mode']!='root':
            continue
        p=F(v['fine'])
        if not 0<p<1:
            continue
        lo,hi=bounds(p,4)
        rows.append(dict(row=i,source=v['source'],task=v['task'],unit=v['unit'],view=v['view'],
                         coarse=v['coarse'],fine=v['fine'],balanced=v['balanced'],
                         weight4_low=str(lo),weight4_high=str(hi)))
    write('whole_sensitivity.csv',rows)
    stress=[]
    for extra in range(5):
        # y is an independent duty, x is checked repeatedly or by two bounds.
        x,y=('x',),('y',)
        first=(x,'eq',1,False)
        second=(y,'eq',2,False)
        for case in ('copy','joint'):
            checks=[[first]] if case=='copy' else [[(x,'ge',1,False)],[(x,'le',1,False)]]
            checks+=checks[:1]*extra+[[second]]
            g=game([[first],[second]],checks)['fine']
            stress.append(dict(case=case,extra=extra,score=str(g['score']),size=g['size'],
                               first=str(g['parts'][0][0]),second_duty=str(g['parts'][-1][0]),
                               first_loss=str(g['parts'][0][1]),
                               first_with_copies=str(g['parts'][0][0]*(extra+1))))
    write('whole_duplicates.csv',stress)


if __name__=='__main__':
    main()
