"""Resume missing immutable public inputs. Run after replicate_fetch."""
from concurrent.futures import ThreadPoolExecutor
from retry_check import get
from replicate_fetch import files,load


if __name__=='__main__':
    jobs=[j for r in load('replicate_ids') for j in files(r['task'])]
    with ThreadPoolExecutor(12) as pool:
        list(pool.map(get,jobs))
    print('missing',sum(not p.exists() for p,_ in jobs))
