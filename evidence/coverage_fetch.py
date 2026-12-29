"""Only public text. Supplement the archive with four common configurations."""
from concurrent.futures import ThreadPoolExecutor
from scope_field_fetch import get
from corpus import gold
from benchmark import load
import sys

COMMON=('sweagent','openhands','live_gemini','agentless')


def tasks():
    return sorted(t for t in gold() if not t.startswith('django__'))


if __name__=='__main__':
    if '--logs' in sys.argv:
        jobs=[(r['agent'],r['task'],'test_output.txt') for r in load('coverage_records')
              if r['status']=='ok' and not r['target_fail'] and r['reg_fail']]
    else:
        jobs=[(a,t,f) for t in tasks() for a in COMMON for f in ('patch.diff','report.json')]
    with ThreadPoolExecutor(8) as pool:
        print(sum(pool.map(lambda j: get(j,timeout=120),jobs)),len(jobs))
