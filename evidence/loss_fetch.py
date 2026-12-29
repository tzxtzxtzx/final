"""Read public evaluation console text, one copy per submission."""
from concurrent.futures import ThreadPoolExecutor
from real_inputs import DATA,S3,SUB,load,get


def jobs():
    for t,a in sorted({(r['task'],r['agent']) for r in load('loss_candidates')}):
        if t.startswith('django__'):
            continue  # Already acquired by decay_fetch.
        yield DATA/'loss'/t/(a+'.txt'),S3+SUB[a]+'/logs/'+t+'/test_output.txt'


if __name__=='__main__':
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(get,jobs()))
