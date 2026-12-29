"""Freeze task identities before collecting public text."""
from validate_holdout import LEGACY, files
from fetch_check import IDS
from concurrent.futures import ThreadPoolExecutor
from retry_check import get
from benchmark import load,write,OUT
import sys


def excluded():
    return {r['instance_id'] for r in LEGACY}.union(*(
        {r['task'] for r in load(n)} for n in ('check_inputs','review15','loss_audit','real_ledger')))


if __name__=='__main__':
    if '--freeze' in sys.argv:
        assert not (OUT/'replicate_ids.csv').exists()
        used=excluded()
        ids=[dict(rank=i,task=t) for i,t in enumerate(IDS,1)
             if i>250 and t not in used and not files(t)[0][0].exists()][:60]
        assert len(ids)==60
        write('replicate_ids.csv',ids)
    else:
        jobs=[j for r in load('replicate_ids') for j in files(r['task'])]
        with ThreadPoolExecutor(6) as pool:
            list(pool.map(get,jobs))
        print('missing',sum(not p.exists() for p,_ in jobs))
