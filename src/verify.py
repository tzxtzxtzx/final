"""Check pair completeness and export a command-free event table."""
import csv
import json
from collections import Counter
from pathlib import Path

from collect import sample
from download import SUB, DATA

ROOT = Path('results/paired_60')


def load(name):
    with (ROOT / f'{name}.csv').open(encoding='utf8', newline='') as f:
        rows = list(csv.DictReader(f))
    keyed = {(r['agent'], r['instance_id']): r for r in rows}
    if len(rows) != 120 or len(keyed) != len(rows):
        raise ValueError(f'{name}: expected 120 unique trajectories')
    return keyed


def verify():
    tasks = sample()[:60]
    expected = {(a,t) for a in SUB for t in tasks}
    features, alignment, cleaning = map(load, ['features','alignment','cleaning'])
    if not expected == features.keys() == alignment.keys() == cleaning.keys():
        raise ValueError('mismatched samples')
    strata = Counter(tuple(features[a,t]['resolved'] for a in SUB) for t in tasks)
    if len(strata)!=4 or set(strata.values())!={15}:
        raise ValueError(strata)
    counts = {a:Counter() for a in SUB}
    events = []
    for (a,t), r in features.items():
        if cleaning[a,t]['parse_status'] != 'ok':
            raise ValueError((a,t,'parse'))
        aligned = alignment[a,t]
        for col in ['file_jaccard','file_coverage','hunk_overlap']:
            if not 0 <= float(aligned[col]) <= 1:
                raise ValueError((a,t,col))
        if aligned['hunk_overlap'] not in ('0','1'):
            raise ValueError((a,t,'overlap'))
        file_ids = {}
        sequence = []
        errors = 0
        with (DATA/'visible'/a/(t+'.jsonl')).open(encoding='utf8') as f:
            for line in f:
                row = json.loads(line)
                if (row['agent'],row['instance_id']) != (a,t):
                    raise ValueError('incorrect trajectory')
                if row['event']=='error':
                    errors += 1
                    if not sequence or not sequence[-1]['has_error'] or row['step']!=len(sequence):
                        raise ValueError('orphan error')
                    continue
                sequence.append(row)
                if row['step']!=len(sequence):
                    raise ValueError('step numbering')
                kind = row['event']
                counts[a][kind]+=1
                paths = [str(file_ids.setdefault(p,len(file_ids)+1)) for p in row['files']]
                events.append((a,t,row['step'],row['source_index'],kind,
                               row['subtype'] if kind=='aux' else '',
                               int(row['has_error']),'|'.join(paths)))
        freq=Counter(x['event'] for x in sequence)
        if (len(sequence), errors, freq['other'], freq['aux'],freq['edit']) != tuple(
                int(r[k]) for k in ['n_steps','errors','other','auxiliary','edits']):
            raise ValueError((a,t,'action counts'))
        if errors != sum(i['has_error'] for i in sequence):
            raise ValueError('error count')
        if float(r['test_rate']) != freq['test']/len(sequence):
            raise ValueError('test rate')
    with (ROOT/'actions.csv').open('w',encoding='utf8',newline='') as f:
        writer = csv.writer(f,lineterminator='\n')
        writer.writerow(['agent','instance_id','step','source_index','event','aux_type','has_error','local_file_ids'])
        writer.writerows(events)
    print('Pairs:',strata)
    for a,c in counts.items():
        print(a,c, 'unmapped', c['other']/c.total(),
              'including auxiliary', (c['other']+c['aux'])/c.total())


if __name__=='__main__':
    verify()
