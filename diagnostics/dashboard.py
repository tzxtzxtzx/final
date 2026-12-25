"""Pack only anonymous numeric/categorical evidence. CLI does not need official results."""
import argparse
from collections import defaultdict
import json
from itertools import islice
from pathlib import Path
import re
from signals import HERE, read, actions, monitor, grouped
from analyze_more import PREFIX


def compact(seq):
    return [[int(x['step']),x['phase'],int(x['error']),x['test'],int(x['request']),x['event'],
             nullable(x['link']),nullable(x['revisit']),x['trigram'],int(x['tracked'])] for x in seq]


def nullable(x):
    return None if x in ('',None) else int(x)


def render(rows, destination, archive=False):
    p=HERE/'console.html'
    before,after=p.read_text(encoding='utf8').split('/*BEGIN*/')
    payload=json.dumps(rows,separators=(',',':')).replace('<',r'\u003c')
    if not archive and destination.exists():
        raise FileExistsError('Choose an unused output filename')
    with destination.open('w' if archive else 'x',encoding='utf8',newline='\n') as f:
        f.write(before+'/*BEGIN*/'+payload+'/*END*/'+after.split('/*END*/')[1])


def archived():
    truth={(r['instance_id'],r['agent']):int(r['resolved']) for r in read(HERE/'runs.csv')}
    states=defaultdict(dict)
    for r in read(HERE/'revisits.csv'):
        states[r['instance_id'],r['agent']][r['step']]=[int(r['text']),r['snapshot']]
    rows=[]
    for (t,a),seq in sorted(grouped().items()):
        rows.append(dict(task=t,agent=a,events=compact(seq),truth=truth[t,a],checks=states[t,a]))
    render(rows,HERE/'console.html',True)


def single(path,agent,task,out,steps=None):
    if not re.fullmatch(r'[\w.-]+__[\w.-]+-\d+',task) or task.split('__')[-1].rsplit('-',1)[0] not in PREFIX:
        raise ValueError('Select a supported benchmark repository and task ID')
    if out.suffix.lower()!='.html' or (steps is not None and steps<1):
        raise ValueError('Expected a new HTML path and a positive step count')
    raw=json.loads(path.read_bytes())
    seq=list(islice(monitor(actions(raw,agent,task)),steps))
    if not seq:
        raise ValueError('No completed steps')
    render([dict(task=task,agent=agent,events=compact(seq))],out)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('agent',choices=('sweagent','openhands'))
    parser.add_argument('task')
    parser.add_argument('input',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--steps',type=int)
    a=parser.parse_args()
    single(a.input,a.agent,a.task,a.output,a.steps)
