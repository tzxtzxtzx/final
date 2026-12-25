"""Compare all official reports and logged patches to the earlier bulk matrix."""
from collections import Counter, defaultdict
from fractions import Fraction as F
import json
import numpy as np

from sources import CACHE, HERE, MODELS, gold, matrix, positions, read, save
from selection import interval, jaccard, scores, winners, payoff
from validate import parse, predictions


def tests(report):
    if not report.get('patch_successfully_applied'):
        return dict(reason='not_applied', target_ok=None, target_fail=None, regression_ok=None,
                    regression_fail=None)
    status = report['tests_status']
    a, b = (status[k] for k in ('FAIL_TO_PASS', 'PASS_TO_PASS'))
    i, j = len(a['failure']), len(b['failure'])
    reason = 'both' if i and j else 'target' if i else 'regression' if j else 'pass'
    if (reason == 'pass') != report['resolved']:
        reason = 'inconsistent'
    return dict(reason=reason, target_ok=len(a['success']), target_fail=i,
                regression_ok=len(b['success']), regression_fail=j)


def collect():
    sample = matrix()
    ref = gold()
    rows, logged = [], defaultdict(dict)
    for model in MODELS:
        m = model['id']
        pred = predictions(CACHE / m / model['artifact'])
        for r in sample:
            if r['submission'] != m:
                continue
            t = r['instance_id']
            p = CACHE / m / t / 'report.json'
            report = json.loads(p.read_bytes())[t] if p.is_file() else {}
            if report:
                assert isinstance(report['resolved'], bool)
            text = (CACHE / m / t / 'patch.diff').read_text(encoding='utf8')
            status, parsed = parse(text)
            bulk, = pred[t]
            _, batch = parse(bulk)
            files, _, target = positions(ref[t]['patch'])
            if parsed:
                logged[t][m] = parsed
            outcome = tests(report)
            if not report:
                outcome['reason'] = 'missing'
            rows.append(dict(instance_id=t, submission=m, listed=int(r['resolved']),
                             reported=int(report['resolved']) if report else None, **outcome,
                             status=status, text_equal=int(text.strip() == bulk.strip()),
                             files_equal=int(parsed[0] == batch[0]) if parsed else None,
                             positions_equal=int(parsed[1] == batch[1]) if parsed else None,
                             gold_positions=len(target), hits=int(r['hits']),
                             log_hits=len(parsed[1] & target) if parsed else None,
                             batch_file=float(jaccard(batch[0], files)),
                             log_file=float(jaccard(parsed[0], files)) if parsed else None))
    save('audit', rows)
    return rows, logged


def compare(rows, logged):
    tasks = defaultdict(list)
    for r in rows:
        tasks[r['instance_id']].append(r)
    table = []
    for source, label, hit, file in [('batch', 'listed', 'hits', 'batch_file'),
                                     ('relabel', 'reported', 'hits', 'batch_file'),
                                     ('log', 'reported', 'log_hits', 'log_file')]:
        for metric in ('location', 'file'):
            diff = []
            for t, group in tasks.items():
                if len(logged[t]) != len(MODELS) or any(r['reported'] is None for r in group):
                    continue
                def score(r):
                    return F(r[hit], r['gold_positions']) if metric == 'location' else r[file]
                a, b = [[score(r) for r in group if r[label] == i] for i in (1, 0)]
                if a and b:
                    diff.append(float(sum(a)/len(a)-sum(b)/len(b)))
            d = np.array(diff)
            table.append(dict(source=source, metric=metric, n=len(d), delta=d.mean(), **interval(d)))
    save('log_check', table)
    choices = {r['instance_id']: r for r in read(HERE / 'choices.csv')}
    decision = []
    for t, group in sorted(tasks.items()):
        if len(logged[t]) != len(MODELS) or any(r['reported'] is None for r in group):
            continue
        rule = scores(logged[t])['position']
        pick = winners(rule)
        truth = {r['submission']: r['reported'] for r in group}
        decision.append(dict(instance_id=t, same=int(set(pick) == set(choices[t]['selected'].split('|'))),
                             batch=choices[t]['position'], log=float(payoff(pick, truth))))
    save('log_choices', decision)


def main():
    rows, logged = collect()
    print('Label changes', sum(r['reported'] is not None and r['listed'] != r['reported'] for r in rows),
          'logged', Counter(r['status'] for r in rows))
    compare(rows, logged)


if __name__ == '__main__':
    main()
