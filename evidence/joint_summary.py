"""Recompute same-denominator union counts from committed metadata."""
from benchmark import load,write


def summary():
    baseline=load('context_units')
    groups=load('joint_results')
    for source in ('trace','patch'):
        units={r['unit'] for r in baseline if r['source']==source and int(r['removed'])}
        prior={r['unit'] for r in baseline if r['unit'] in units and int(r['comparable'])}
        new={r['unit'] for r in groups if r['source']==source}
        dynamic={r['unit'] for r in groups if r['parameter'] and r['source']==source}
        static={r['unit'] for r in groups if not r['parameter'] and r['source']==source}
        both=prior|new
        if not both<=units:
            raise ValueError('population drift')
        yield dict(source=source,denominator=len(units),prior=len(prior),projected=len(new),
                   overlap=len(new&prior),added=len(new-prior),union=len(both),
                   static_union=len(prior|static),parameter_only=len(dynamic-static-prior))


if __name__=='__main__':
    write('joint_summary.csv',list(summary()))
