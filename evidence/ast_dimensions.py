"""Measure distinct validity, detection and cost dimensions. No composite weights."""
from statistics import median
from benchmark import load
from contrast import write


def dimensions(profiles,runs):
    official={r['task']:r for r in profiles if r['version']=='G'}
    for v in 'ABGD':
        rows=[r for r in profiles if r['version']==v]
        trials=[r for r in runs if r['version']==v and r['repeat']=='0']
        valid=[r for r in rows if r['reject_base']!='']
        shared=[r for r in rows if r['agent']!='X' and official[r['task']]['agent']!='X'
                and r['ref']==official[r['task']]['ref']=='P']
        yield dict(version=v,tasks=len(rows),reference_pass=sum(r['ref']=='P' for r in rows),
                   base_comparable=len(valid),base_reject=sum(int(r['reject_base']) for r in valid),
                   agent_pass=sum(r['agent']=='P' for r in rows),G_comparable=len(shared),
                   accept_G_reject=sum(r['agent']=='P' and official[r['task']]['agent']!='P' for r in shared),
                   reject_G_accept=sum(r['agent']!='P' and official[r['task']]['agent']=='P' for r in shared),
                   stable=sum(int(r['stable']) for r in rows),ref_ran=sum(int(r['ran']) for r in rows),
                   ref_skipped=sum(int(r['skipped']) for r in rows),primary=len(trials),
                   invalid=sum(r['status']=='X' for r in trials),
                   median_ref_seconds=median(float(r['ref_seconds']) for r in rows))


if __name__=='__main__':
    write('ast_dimensions.csv',list(dimensions(load('ast_profiles'),load('ast_runs'))))
