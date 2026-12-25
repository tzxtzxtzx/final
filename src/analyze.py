"""Build a paired pilot dataset. Labels are joined after feature computation."""
import argparse
import csv
import json
import hashlib
from pathlib import Path
from jsonschema import Draft202012Validator
from collect import sample
from events import parse, features
from download import DATA, SUB

fields = dict(traj_id='string',agent='string',instance_id='string',step='integer',
              source_index='integer',call_id=['null','string'],subtype='string',
              command='string',exit_code=['null','integer'],has_error='boolean',
              internal_check_failed='boolean')
properties = {k:{'type':v} for k,v in fields.items()}
properties.update(files={'type':'array','items':{'type':'string'}},
                  event={'enum':['read','search','edit','test','submit','error','other','aux']})
validator = Draft202012Validator({'type':'object','required':list(properties),
                                  'properties':properties,'additionalProperties':False})


def process(agent, task):
    body=(DATA/'raw'/agent/(task+'.json')).read_bytes()
    if not body.strip():
        raise ValueError('empty trajectory file')
    raw=json.loads(body)
    rows=list(parse(agent,task,raw))
    for row in rows:
        validator.validate(row)
    metrics=features(rows)
    visible=DATA/'visible'/agent
    visible.mkdir(exist_ok=True,parents=True)
    with (visible/(task+'.jsonl')).open('w',encoding='utf8') as out:
        for row in rows:
            print(json.dumps(row,ensure_ascii=False),file=out)
    status=raw.get('info',{}).get('exit_status') if agent=='sweagent' else None
    oracle=DATA/'oracle'/agent
    report=json.loads((oracle/task/'report.json').read_bytes())[task]
    resolved=report['resolved']
    if resolved != (task in json.loads((oracle/'results.json').read_bytes())['resolved']):
        raise ValueError('inconsistent labels')
    return dict(agent=agent,instance_id=task,resolved=resolved,**metrics,
                exit_status=status,truncated=truncation(status),
                patch_bytes=(oracle/task/'patch.diff').stat().st_size,
                sha256=hashlib.sha256(body).hexdigest())


def truncation(status):
    if status and any(k in status.lower() for k in ('cost','steps','limit')):
        return True
    if status=='submitted':
        return False
    return 'unknown'


def main(n):
    tasks=sample()[:n]
    if n<=0 or len(tasks)!=n or n%4:
        raise ValueError('invalid sample size')
    results=[]
    logs=[]
    for task in tasks:
        for a in SUB:
            try:
                results.append(process(a,task))
                status='ok'
            except Exception as exc:
                status=type(exc).__name__
                print(a,task,str(exc)[:160])
            logs.append(dict(agent=a,instance_id=task,parse_status=status))
    folder=Path('results')/f'paired_{n}'
    folder.mkdir(exist_ok=True,parents=True)
    for name,records in [('cleaning',logs),('features',results)]:
        with (folder/(name+'.csv')).open('w',newline='',encoding='utf8') as f:
            if records:
                writer=csv.DictWriter(f,fieldnames=records[0],lineterminator='\n')
                writer.writeheader()
                writer.writerows(records)
    if len(results)!=2*n:
        raise SystemExit('Incomplete pairs. Check cleaning.csv.')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--n',type=int,default=4)
    main(parser.parse_args().n)
