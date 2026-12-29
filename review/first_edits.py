"""Reconstruct the descriptive, system-to-system comparison in thesis Table 5-3."""
import csv
from fractions import Fraction
from pathlib import Path


DATA = Path(__file__).resolve().parents[1] / 'results' / 'paired_60'


def rows(name):
    with (DATA / f'{name}.csv').open(encoding='utf8') as stream:
        yield from csv.DictReader(stream)


def main():
    steps, first = {}, {}
    for row in rows('actions'):
        key = row['instance_id'], row['agent']
        step = int(row['step'])
        if step != steps.get(key, 0) + 1:
            raise ValueError(f'Nonconsecutive steps: {key}')
        steps[key] = step
        if row['event'] == 'edit':
            first.setdefault(key, step)

    relative, won = {}, {}
    for row in rows('features'):
        key = row['instance_id'], row['agent']
        if key in won or steps[key] != int(row['n_steps']):
            raise ValueError(f'Duplicate or inconsistent run: {key}')
        if row['resolved'] not in ('True', 'False'):
            raise ValueError(f'Invalid result: {key}')
        won[key] = row['resolved'] == 'True'
        relative[key] = Fraction(first[key], steps[key])
        if abs(float(relative[key]) - float(row['first_edit'])) > 1e-12:
            raise ValueError(f'Inconsistent first edit: {key}')

    tasks = sorted({task for task, agent in won})
    pairs = [((task, 'sweagent'), (task, 'openhands')) for task in tasks]
    if len(tasks) != 60 or set(won) != set(steps) or set(won) != {k for pair in pairs for k in pair}:
        raise ValueError('Expected 60 complete pairs')
    # Keep the system order fixed even where only OpenHands succeeded.
    subset = [(a, b) for a, b in pairs if not won[a] and won[b]]
    print('sample,measure,tasks,sweagent_earlier,tied,openhands_earlier')
    for name, group, measure, values in [
        ('all', pairs, 'relative', relative),
        ('all', pairs, 'step', first),
        ('openhands_only_success', subset, 'relative', relative),
    ]:
        d = [values[a] - values[b] for a, b in group]
        print(name, measure, len(d), sum(x < 0 for x in d), d.count(0),
              sum(x > 0 for x in d), sep=',')


if __name__ == '__main__':
    main()
