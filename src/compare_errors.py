"""Compare the corrected public action table with the pre-correction Git snapshot."""
from collections import Counter
import csv
from pathlib import Path
import subprocess

from audit import read, TABLE, OUT

BASE = '5dcc25b10c51e2a3a0a5b5c782280060a9a5cb8c'


def baseline(name):
    path = (TABLE/name).as_posix()
    text = subprocess.check_output(['git', 'show', f'{BASE}:{path}']).decode('utf8')
    return list(csv.DictReader(text.splitlines()))


def compare(before, after, field):
    for old, new in zip(before, after, strict=True):
        if {k:v for k,v in old.items() if k != field} != {k:v for k,v in new.items() if k != field}:
            raise ValueError(f'Unexpected change outside {field}')
        yield new, int(old[field]), int(new[field])


def main():
    sample = {(r['agent'], r['instance_id']):r['audit_id'] for r in read(OUT/'summary.csv')}
    def key(r):
        return r['agent'], r['instance_id']
    features = list(compare(baseline('features.csv'), read(TABLE/'features.csv'), 'errors'))
    changes, counts = [], Counter()
    for r, old, new in compare(baseline('actions.csv'), read(TABLE/'actions.csv'), 'has_error'):
        pair = key(r)
        counts[pair,'before'] += old
        counts[pair,'after'] += new
        counts[pair,'steps'] += 1
        if old != new:
            changes.append(dict(agent=r['agent'], instance_id=r['instance_id'],
                                audit_id=sample.get(pair,''), step=r['step'],
                                source_index=r['source_index'], event=r['event'],
                                before=old, after=new))
    totals = Counter()
    for r, old, new in features:
        pair = key(r)
        if (old, new, int(r['n_steps'])) != tuple(counts[pair,k] for k in ('before','after','steps')):
            raise ValueError(f'Inconsistent error or step totals for {pair}')
        for k in ('before','after','steps'):
            totals[pair[0],r['resolved'],k] += counts[pair,k]
    for a, g in sorted({(a, g) for a, g, _ in totals}):
        print(a, g, *(totals[a,g,k] for k in ('steps','before','after')))
    print('Changed flags by agent and direction:',
          Counter((r['agent'],r['before'],r['after']) for r in changes))
    print('Changed trajectories:', len({key(r) for r in changes}))
    out = Path('results/reproduction/error_changes.csv')
    with out.open('w', encoding='utf8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=['agent','instance_id','audit_id','step',
                                              'source_index','event','before','after'], lineterminator='\n')
        writer.writeheader()
        writer.writerows(changes)


if __name__ == '__main__':
    main()
