"""Acquire only selected public archives and submission logs."""
from snapshots import DATA,CACHE
from prepare_ab import get
from fetch_check import IDS
from archive import S3,SUB,MODELS,BASE
from concurrent.futures import ThreadPoolExecutor
from benchmark import load


ROOT=DATA/'field'
CASES=[r['task'] for r in load('ast_sample') if r['selected']=='1']+[
    'sympy__sympy-'+k for k in '15017 15809 19346 19495 21596 24443'.split()]+[
    'scikit-learn__scikit-learn-'+k for k in ('13124','13328')]
EXTRA=sorted({r['task'] for r in load('matrix_inputs') if r['task'].startswith('django')})
LEGACY={'swe_35':'20240620_sweagent_claude3.5sonnet',
        'agentless_15':'20241028_agentless-1.5_gpt4o','oh_codeact':'20241029_OpenHands-CodeAct-2.1-sonnet-20241022'}
SUB.update(LEGACY)
AGENTS=list(LEGACY)+[m['id'] for m in MODELS]+['sweagent','openhands']


def local(agent,t,file):
    for base in (CACHE,BASE,ROOT/'logs'):
        path=base/agent/t/file
        if path.is_file():
            return path
    return ROOT/'logs'/agent/t/file


def jobs():
    for t in CASES+EXTRA:
        for a in AGENTS:
            for f in ('report.json','patch.diff'):
                yield local(a,t,f),S3+SUB[a]+'/logs/'+t+'/'+f


def download(job):
    try:
        get(job)
    except Exception:
        print('unavailable',job[0].parts[-3:],flush=True)


if __name__=='__main__':
    with ThreadPoolExecutor(12) as pool:
        list(pool.map(download,jobs()))
