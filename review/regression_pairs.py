"""Run from repository root with the 120 cached official reports."""
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
groups = ('FAIL_TO_PASS', 'PASS_TO_PASS')


def collect():
    pairs = defaultdict(dict)
    counts = Counter()
    with (ROOT / 'review/run_checks.csv').open(encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            agent, task = row['agent'], row['instance_id']
            path = ROOT / 'data/oracle' / agent / task / 'report.json'
            report = json.loads(path.read_bytes())[task]
            tests = report['tests_status']
            failed = tuple(bool(tests[g]['failure']) for g in groups)
            expected = tuple(row[k] == 'True' for k in ('target_failure', 'regression_failure'))
            if (failed != expected or report['resolved'] != (not any(failed))
                    or report['resolved'] != (row['resolved'] == 'True') or agent in pairs[task]):
                raise ValueError((agent, task))
            counts[failed] += 1
            pairs[task][agent] = tests
    if len(pairs) != 60 or sum(counts.values()) != 120:
        raise ValueError('Incomplete main sample')
    print(counts)
    return pairs


def inventory(tests):
    return [Counter(tests[g]['success'] + tests[g]['failure']) for g in groups]


def compare(pairs):
    for task, pair in sorted(pairs.items()):
        left, right = pair['sweagent'], pair['openhands']
        if inventory(left) != inventory(right) or not inventory(left)[0]:
            raise ValueError(f'Check test lists for {task}')
        if not inventory(left)[1]:
            print(task, "no regression tests listed")
        for agent, other in [('sweagent', 'openhands'), ('openhands', 'sweagent')]:
            target, regression = (pair[agent][g] for g in groups)
            if target['failure'] or not regression['failure']:
                continue
            failures = sorted(regression['failure'])
            peer = pair[other]
            yield [task, agent, len(target['success']), len(regression['success']),
                   len(failures), len(peer[groups[0]]['failure']),
                   len(peer[groups[1]]['failure']),
                   len(set(failures).intersection(peer[groups[1]]['failure'])),
                   ' | '.join(failures)]


if __name__ == '__main__':
    rows = list(compare(collect()))
    print(len(rows), 'runs;', len({r[0] for r in rows}), 'tasks')
    with Path(__file__).with_suffix('.csv').open('w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['task', 'agent', 'target_pass', 'regression_pass', 'regression_fail',
                         'peer_target_fail', 'peer_regression_fail', 'shared_fail', 'failed_tests'])
        writer.writerows(rows)
