"""Exploratory paired contrasts for the innovation discussion. Run from repo root."""
from collections import Counter, defaultdict

from scipy.stats import binomtest

from check import METRICS, OUT, STATS, adjust, check, dataset, equal, key, read, save


def discordant_pairs():
    runs = dataset()
    details = read(OUT / 'run_checks.csv')
    lookup = {key(r): r for r in details}
    check(len(details) == len(lookup) == len(runs), 'unmatched or duplicate records')
    tasks = defaultdict(dict)
    for r in runs:
        a, t = r['agent'], r['task']
        x = lookup[a, t]
        check(x['resolved'] == str(r['success']) and a not in tasks[t], (a, t))
        check(int(x['new_ref_files']) == 0, 'new file also in reference')
        r.update(existing=float(x['existing']), strict=int(x['strict']),
                 added=int(x['added_files']))
        check(r['file_jaccard'] <= r['existing'] <= r['file_coverage'], (a, t))
        tasks[t][a] = r
    pairs = []
    for t, agents in sorted(tasks.items()):
        check(set(agents) == {'sweagent', 'openhands'}, t)
        a, b = agents.values()
        check(a['base'] == b['base'], t)
        if a['success'] != b['success']:
            pairs.append((a, b) if a['success'] else (b, a))
    check(Counter(w['agent'] for w, _ in pairs) == {'sweagent': 15, 'openhands': 15},
          'unexpected sample')
    return pairs


def main():
    pairs = discordant_pairs()
    rows = []
    fields = ('added', 'file_jaccard', 'existing', 'file_coverage', 'hunk_overlap', 'strict')
    for w, l in pairs:
        row = dict(instance_id=w['task'], success_agent=w['agent'], failure_agent=l['agent'])
        for field in fields:
            row['success_' + field] = w[field]
            row['failure_' + field] = l[field]
            if field != 'added':
                row['sign_' + field] = (w[field] > l[field]) - (w[field] < l[field])
        rows.append(row)

    baseline = {r['metric']: r for r in read(STATS / 'paired.csv')}
    results = []
    # Each alternative replaces just one of the original six paired metrics.
    for scenario, replace in [('main', {}), ('existing', {'file_jaccard':'existing'}),
                              ('strict', {'hunk_overlap':'strict'})]:
        family = []
        for m in METRICS:
            field = replace.get(m, m)
            pos = sum(w[field] > l[field] for w, l in pairs)
            neg = sum(w[field] < l[field] for w, l in pairs)
            p = binomtest(pos, pos+neg).pvalue if pos+neg else 1.0
            family.append(dict(scenario=scenario, metric=field, positive=pos, negative=neg,
                               ties=len(pairs)-pos-neg, p=p))
        for r, adj in zip(family, adjust([x['p'] for x in family])):
            r['p_holm'] = adj
            if scenario == 'main':
                for col in ('positive', 'negative', 'ties', 'p', 'p_holm'):
                    equal(r[col], baseline[r['metric']][col], col)
        results.extend(family)
    save(OUT / 'paired_changes.csv', rows)
    save(OUT / 'paired_definitions.csv', results)
    print('Original and existing-only signs:',
          Counter((r['sign_file_jaccard'], r['sign_existing']) for r in rows))


if __name__ == '__main__':
    main()
