import random
import json
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from download import DATA, SUB, S3, RAW, get, fetch
import argparse


def sample():
    url = S3.split('/verified/')[0]+'/?list-type=2&prefix=verified/'+SUB['openhands']+'/trajs/'
    root = ET.parse(get(url, DATA/'tasks.xml'))
    tasks = {i.text.split('/')[-1][:-5] for i in root.findall('.//{*}Key') if i.text.endswith('.json')}
    if len(tasks)!=500:
        raise ValueError('Expected 500 Verified tasks in the OpenHands inventory')
    labels = []
    for a,d in SUB.items():
        p = get(RAW+d+'/results/results.json',DATA/'oracle'/a/'results.json')
        result = json.loads(p.read_bytes())
        tasks.difference_update(result['no_logs'],result['no_generation'])
        labels.append(set(result['resolved']))
    rng = random.Random(2026)
    groups = []
    for pair in [(1,1),(0,0),(1,0),(0,1)]:
        group = sorted(i for i in tasks if tuple(i in g for g in labels)==pair)
        rng.shuffle(group)
        groups.append(group)
    return [t for row in zip(*groups) for t in row]


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--n',type=int,default=4)
    args=parser.parse_args()
    tasks=sample()[:args.n]
    if len(tasks)!=args.n or args.n%4 or args.n<=0:
        parser.error('Choose a positive multiple of four within available strata')
    with ThreadPoolExecutor(10) as pool:
        jobs={pool.submit(fetch,a,t,k):(a,t,k) for t in tasks for a in SUB for k in ['traj','patch.diff','report.json']}
        failed=[]
        for job in as_completed(jobs):
            print(*jobs[job],job.exception() or 'OK',flush=True)
            if job.exception():
                failed.append(jobs[job])
        if failed:
            raise SystemExit(f'Downloads failed: {failed}')
