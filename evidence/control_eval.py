"""Constructed diagnostic cases. Not estimates of real-world prevalence."""
from benchmark import load,write
from loss_audit import audit,support_checks


def grade(a,b):
    return dict(original=audit(a,b,legacy=True)['strict_candidate'],
                guarded=audit(a,b)['strict_candidate'],checks='|'.join(support_checks(a,b)))


def cases():
    for r in load('control_cases'):
        def side(i,v):
            return dict(ref=r['ref'][i],base=r['base'][i],agent=r['submission'][i],skipped=r['skips'][i],
                        tests='1',**{'m'+str(j):x for j,x in enumerate(r[v])})
        yield dict(case=r['case'],expected=r['strict'],**grade(side(0,'A'),side(1,'B')))


if __name__=='__main__':
    write('control_results.csv',list(cases()))
