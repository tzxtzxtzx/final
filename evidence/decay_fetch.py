"""Download inert public console text only for the assertion audit."""
from concurrent.futures import ThreadPoolExecutor
from real_inputs import DATA,S3,SUB,load,get

TASK='django__django-15695'


def jobs():
    for r in load('real_ledger'):
        if r['task']==TASK and r['status']=='failure':
            a=r['agent']
            yield DATA/'decay'/(a+'.txt'),S3+SUB[a]+'/logs/'+TASK+'/test_output.txt'


if __name__=='__main__':
    with ThreadPoolExecutor(5) as pool:
        list(pool.map(get,jobs()))
