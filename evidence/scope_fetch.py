"""Fetch inert trace text. Default to the published samples only."""
import sys
from fetch_check import IDS
from archive import trace, fetch, CACHE, DATA
from benchmark import load
from contrast import OUT


def jobs():
    tasks={r['task'] for r in load('scope_cohort')}
    if (OUT/'scope_extra_cohort.csv').exists():
        tasks.update(r['task'] for r in load('scope_extra_cohort'))
    if '--expand' in sys.argv:
        tasks.update(t for t in IDS if not t.startswith('django__'))
    for t in sorted(tasks):
        if not any((root/(t+'.json')).exists() for root in
                   (DATA/'raw/sweagent',CACHE/'deep/sweagent',DATA/'replicate_clean'/t)):
            yield trace('sweagent',t)


if __name__=='__main__':
    items=list(jobs())
    # Full trajectories can be large. Ignore interrupted files when reading.
    fetch(items,workers=6,timeout=90 if '--expand' in sys.argv else 1500)
    print('Missing',sum(not p.exists() for p,_ in items))
