"""Download public artifacts only. Never execute trajectory commands."""
from pathlib import Path
import subprocess
import os

from settings import SUB
S3 = 'https://swe-bench-submissions.s3.amazonaws.com/verified/'
RAW = 'https://raw.githubusercontent.com/SWE-bench/experiments/main/evaluation/verified/'
DATA = Path('data')

def get(url, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        if os.environ.get('STUDY_OFFLINE') == '1':
            raise FileNotFoundError(path)
        tmp = path.with_suffix(path.suffix+'.part')
        subprocess.run(['curl','-fsSL','--retry','2','--max-time','75' if 'trajs/' not in url or 'openhands' in url else '600',url,'-o',str(tmp)], check=True)
        tmp.replace(path)
    return path

def fetch(agent, task, kind):
    base = S3+SUB[agent]+'/'
    if kind == 'traj':
        tail = f'{task}/{task}.traj' if agent=='sweagent' else task+'.json'
        return get(base+'trajs/'+tail, DATA/'raw'/agent/(task+'.json'))
    return get(base+f'logs/{task}/{kind}',DATA/'oracle'/agent/task/kind)
