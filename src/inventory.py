"""Inventory and validate cached inputs without executing any logged command."""
from pathlib import Path
from hashlib import sha256
import csv
import json
from xml.etree import ElementTree
from collect import sample
from settings import SUB, N

DATA = Path('data')
OUT = Path('results/paired_60/inputs.csv')


def inspect(path, kind, task):
    if not path.is_file():
        return 0, '', 'missing'
    body = path.read_bytes()
    size, checksum = len(body), sha256(body).hexdigest()
    status = 'ok'
    try:
        if not body.strip():
            status = 'empty'
        elif kind == 'tasks':
            ElementTree.fromstring(body)
        elif kind != 'patch.diff':
            doc = json.loads(body)
            if kind == 'report.json' and type(doc[task]['resolved']) is not bool:
                status = 'invalid_label'
            if kind == 'reference':
                row = doc['rows'][0]['row']
                if row['instance_id'] != task or not row['base_commit'] or not row['patch']:
                    status = 'invalid_reference'
            if kind == 'raw' and not (doc if isinstance(doc,list) else doc['trajectory']):
                status = 'empty_trajectory'
    except (ValueError, KeyError, IndexError, TypeError, ElementTree.ParseError) as error:
        status = type(error).__name__
    return size, checksum, status


def files():
    yield 'all','','tasks',DATA/'tasks.xml'
    for agent in SUB:
        yield agent,'','results',DATA/'oracle'/agent/'results.json'
    tasks = sample()[:N]
    if len(tasks) != N:
        raise ValueError('incomplete sample')
    for task in tasks:
        yield 'all',task,'reference',DATA/'oracle/references'/(task+'.json')
        for agent in SUB:
            yield agent,task,'raw',DATA/'raw'/agent/(task+'.json')
            for kind in ('report.json','patch.diff'):
                yield agent,task,kind,DATA/'oracle'/agent/task/kind


def main():
    OUT.parent.mkdir(exist_ok=True,parents=True)
    failed = []
    with OUT.open('w',encoding='utf8',newline='') as f:
        writer = csv.writer(f,lineterminator='\n')
        writer.writerow(['agent','instance_id','artifact','bytes','sha256','status','decision'])
        for i,(agent,task,kind,path) in enumerate(files(),1):
            size,checksum,status = inspect(path,kind,task)
            # A legitimate empty final diff represents no modified files.
            valid = status=='ok' or (kind=='patch.diff' and status=='empty')
            writer.writerow([agent,task,kind,size,checksum,status,'retain' if valid else 'stop'])
            if not valid:
                failed.append((agent,task,kind,status))
    print('Checked', i, 'files. Invalid inputs:',len(failed))
    if failed:
        raise SystemExit(str(failed))


if __name__ == '__main__':
    main()
