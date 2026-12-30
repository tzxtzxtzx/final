"""Check frozen C01-C12 tables offline. No raw traces, human exports or experiment code."""
import csv
from collections import Counter, defaultdict
from math import isclose
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
MAIN = 'results/paired_60/'
STATS = 'results/statistics/'
AGENTS = ('sweagent', 'openhands')
PROCESS = ('n_steps', 'first_edit', 'test_rate', 'repeat_rate')
POSITION = ('file_jaccard', 'hunk_overlap')


def rows(name, **filters):
    with (ROOT / (name + '.csv')).open(encoding='utf-8-sig', newline='') as f:
        return [r for r in csv.DictReader(f) if all(r[k] == v for k, v in filters.items())]


def check(ok, context):
    if not ok:
        raise ValueError(context)


def index(records, *fields):
    result = {}
    for r in records:
        key = tuple(r[k] for k in fields)
        check(key not in result, f'duplicate {fields}: {key}')
        result[key] = r
    return result


def near(actual, expected, context):
    check(isclose(float(actual), expected, abs_tol=1e-10, rel_tol=1e-10),
          f'{context}: {actual} vs {expected}')


def primary():
    keys = ('instance_id', 'agent')
    runs = index(rows(MAIN + 'features'), *keys)
    tasks = {t for t, _ in runs}
    check(len(tasks) == 60 and set(runs) == {(t, a) for t in tasks for a in AGENTS}, 'C01 pairs')
    clean = index(rows(MAIN + 'cleaning'), *keys)
    detail = index(rows('review/run_checks'), *keys)
    align = index(rows(MAIN + 'alignment'), *keys)
    check(runs.keys() == clean.keys() == detail.keys() == align.keys(), 'C01 run IDs')
    actions = defaultdict(list)
    for r in rows(MAIN + 'actions'):
        actions[r['instance_id'], r['agent']].append(r)
    check(actions.keys() == runs.keys(), 'C01 action IDs')
    counts = Counter()
    for key, r in runs.items():
        check(clean[key]['parse_status'] == 'ok' and detail[key]['resolved'] == r['resolved'], key)
        seq = actions[key]
        n = int(r['n_steps'])
        check([int(x['step']) for x in seq] == list(range(1, n + 1)), ('C01 steps', key))
        freq = Counter(x['event'] for x in seq)
        counts.update(freq)
        errors = sum(int(x['has_error']) for x in seq)
        check((freq['other'], errors) == (int(r['other']), int(r['errors'])), ('C02', key))
        edits = [x for x in seq if x['event'] == 'edit']
        check(len(edits) == int(r['edits']) > 0 and r['unknown_edit_paths'] == '0', key)
        seen, repeat = set(), 0
        for edit in edits:
            files = edit['local_file_ids'].split('|')
            check(all(files), ('missing edit path', key))
            repeat += bool(seen.intersection(files))
            seen.update(files)
        near(r['repeat_rate'], repeat / len(edits), key)
        near(r['test_rate'], freq['test'] / n, key)
        near(r['first_edit'], int(edits[0]['step']) / n, key)
    check(counts == dict(test=2751, read=1973, edit=1761, search=1367, aux=325,
                         submit=114, other=27) and sum(counts.values()) == 8318, 'C01 events')
    check(sum(int(x['errors']) for x in runs.values()) == 660, 'C02 error flags')
    print('C01-C02 OK | 60 tasks, 120 runs, 8318 actions, 27 other, 660 error flags')
    groups, earlier = Counter(), Counter()
    discordant = set()
    for t in tasks:
        s, o = [runs[t, a] for a in AGENTS]
        group = s['resolved'], o['resolved']
        groups[group] += 1
        earlier[group] += float(s['first_edit']) < float(o['first_edit'])
        if group[0] != group[1]:
            discordant.add(t)
        check(len({align[t, a]['base_commit'] for a in AGENTS}) == 1, ('C06 base', t))
    check(groups == {(s, o): 15 for s in ('True','False') for o in ('True','False')}, 'C04 strata')
    check(earlier == {('True', 'True'): 14, ('True', 'False'): 15,
                      ('False', 'True'): 13, ('False', 'False'): 14}, 'C04 first edit')
    check(Counter(x['first_edit_type'] for x in detail.values()) == {'create':119,'redirect':1}, 'C05')
    return runs, detail, align, discordant


def comparisons(runs, detail, align, discordant):
    tests = index(rows(STATS + 'tests', scenario='main'), 'agent', 'metric')
    check(set(tests) == {(a, m) for a in AGENTS for m in PROCESS + POSITION}, 'C03 tests')
    for (a, m), r in tests.items():
        check(r['n_success'] == r['n_failure'] == '30', (a, m))
        check((float(r['p_holm']) < .05) == (a == 'sweagent' and m in POSITION), ('C03/C06', a, m))
        if m in POSITION:
            check(float(r['delta']) > 0, ('C06 direction', a, m))
        if m == 'hunk_overlap':
            for label, field in [('True','success_hits'), ('False','failure_hits')]:
                hits = sum(int(align[k][m]) for k in runs if k[1] == a and runs[k]['resolved'] == label)
                check(hits == int(r[field]), (a, field))
    check(len(rows(MAIN + 'queries')) == 151, 'C03 queries')
    for a in AGENTS:
        narrow, = rows(STATS + 'narrow_tests', scenario='narrow', agent=a, metric='test_rate')
        check(float(narrow['p_holm']) >= .05, ('C03 narrow', a))
    check(Counter((a, r['truncated']) for (_, a), r in runs.items()) ==
          {('openhands', 'unknown'): 60, ('sweagent', 'True'): 3, ('sweagent', 'False'): 57},
          'C03 truncation')
    print('C03-C06 OK | 8 process tests, earlier 56/60 and 13/15, 119 create, 4 position tests')
    paired = index(rows('review/paired_changes'), 'instance_id')
    check(set(paired) == {(t,) for t in discordant}, 'C07 pairs')
    changes = Counter()
    for (t,), r in paired.items():
        win, lose = r['success_agent'], r['failure_agent']
        check(runs[t, win]['resolved'] == 'True' and runs[t, lose]['resolved'] == 'False', t)
        signs = []
        for m, data in [('file_jaccard', align), ('existing', detail)]:
            x, y = float(data[t, win][m]), float(data[t, lose][m])
            sign = (x > y) - (x < y)
            check(sign == int(r['sign_' + m]), ('C07 sign', t, m))
            signs.append(sign)
        changes[tuple(signs)] += 1
    order = (1, 0, -1)
    matrix = [[changes[i,j] for j in order] for i in order]
    check(matrix == [[8,6,4],[0,7,1],[0,2,2]], 'C07 transitions')
    for scenario, m, expected in [('main','file_jaccard',(18,4,8)), ('existing','existing',(8,7,15))]:
        r, = rows('review/paired_definitions', scenario=scenario, metric=m)
        check(tuple(int(r[k]) for k in ('positive','negative','ties')) == expected, 'C07 totals')
    omit = index(rows('review/by_repository', scenario='omit:django__django'), 'agent', 'metric')
    for a in AGENTS:
        for m in POSITION:
            r = omit[a, m]
            check(int(r['n_success']) + int(r['n_failure']) == 37 and float(r['p_holm']) >= .05, (a,m))
    joint = index(rows('review/joint_holm'), 'agent', 'metric')
    check(joint.keys() == tests.keys() and
          {k for k, r in joint.items() if float(r['p_holm_12']) < .05} ==
          {('sweagent', 'file_jaccard')}, 'C08 combined Holm')
    print('C07-C08 OK | rows/columns higher,tied,lower:', matrix, '| omit Django: 37 tasks')


def scale():
    sizes = index(rows('review/robust_sizes'), 'task', 'agent')
    tasks = {t for t, _ in sizes}
    check((len(sizes), len(tasks), len({a for _, a in sizes})) == (2537,184,14), 'C09 sample')
    panel = {}
    for name, n, points in [('all', 184, (27.28, 22.86, 31.88)),
                            ('same_loc', 63, (26.33, 16.34, 36.53)),
                            ('same_budget', 122, (16.72, 11.46, 22.32)),
                            ('same_budget_hit', 65, (4.11, 0.52, 7.79)),
                            ('same_budget_loc', 24, (7.81, -6.46, 22.29))]:
        data = index(rows('review/robust_tasks', sample=name), 'task')
        panel[name] = {t: float(r['recall']) for (t,), r in data.items()}
        summary, = rows('review/robust_match', sample=name, metric='recall')
        check(len(data) == int(summary['tasks']) == n, ('C09 n', name))
        near(summary['mean'], mean(panel[name].values()), name)
        check(tuple(round(float(summary[k]) * 100, 2) for k in ('mean','lo','hi')) == points, name)
    fixed = panel['same_budget_loc'].keys()
    check(fixed <= panel['same_budget'].keys() <= panel['all'].keys() == tasks, 'C09 nesting')
    check(fixed <= panel['same_loc'].keys() <= tasks and
          panel['same_budget_hit'].keys() <= panel['same_budget'].keys(), 'C09 matching')
    for name, pairs in [('all', 884), ('same_budget', 306), ('same_budget_loc', 54)]:
        joint = index(rows('evidence/task_differences', joint='1', condition=name), 'task')
        check({t for t, in joint} == fixed and sum(int(r['pairs']) for r in joint.values()) == pairs,
              ('C09 fixed pairs', name))
        for (t,), r in joint.items():
            near(r['gap'], panel[name][t], (name, t))
    gap, = rows('evidence/paired_budget')
    near(gap['change'], 100 * mean(panel['same_budget_loc'][t] - panel['same_budget'][t]
                                   for t in fixed), 'C09 fixed 24')
    print('C09 OK | 2537 patches, 184 tasks, 122 matched, 24 jointly matched')
    return tasks


def cases(detail):
    fail = [x for x in detail.values() if x['resolved'] == 'False']
    reg = {(x['instance_id'], x['agent']) for x in fail
           if x['target_failure'] == 'False' and x['regression_failure'] == 'True'}
    check(len(fail) == 60 and len(reg) == 9 and len({t for t, _ in reg}) == 8, 'C10 regression')
    check(reg == index(rows('review/regression_pairs'), 'task', 'agent').keys(), 'C10 run IDs')
    trace = rows('review/trace26')
    check(len(trace) == 26 and sum(int(r['strict_hit']) for r in trace) == 19, 'C10 overlaps')
    out = index(rows('audit/outcomes'), 'case_id')
    check(Counter(r['resolved'] for r in out.values()) == {'True':10,'False':10}, 'case selection')
    excerpts = Counter(r['case_id'] for r in rows('audit/evidence'))
    check(excerpts == {k:2 for k, in out}, 'case excerpts')
    sample = index(rows('audit/summary'), 'instance_id', 'agent')
    selected = index(out.values(), 'instance_id', 'agent')
    check(len(sample) == 10 and len(sample.keys() & selected.keys()) == 5 and
          sample.keys() | selected.keys() <= detail.keys(), 'audit sample overlap')
    check(sum(int(r['parsed_steps']) for r in sample.values()) == 648, 'audit sample steps')
    check(out['P02-O',]['PASS_TO_PASS_failure'] == '5', 'C10 P02-O')
    print('C10 OK | 9 runs on 8 tasks, 20 archived cases (not human review)')


def attribution(panel):
    ids = index(rows('evidence/replicate_ids'), 'task')
    check(len(ids) == 60 and len({t for t, in ids} & panel) == 20, 'C11 overlap')
    calls = index(rows('evidence/replicate_calls', stable='1', summary='pass'), 'task', 'step')
    grouped = defaultdict(list)
    for (t, _), r in calls.items():
        check(r['same_both'] == str(int(r['source_equal'] == r['test_equal'] == '1')), t)
        grouped[t].append(r)
    tasks = index(rows('evidence/replicate_tasks'), 'task')
    check({(t,) for t in grouped} == tasks.keys() <= ids.keys(), 'C11 task IDs')
    total, = rows('evidence/replicate_metrics')
    check(len(calls) == int(total['calls']) == 278 and len(tasks) == int(total['n']) == 49, 'C11 n')
    for rule, expected in [('simple',(28,5)), ('strict',(2,27))]:
        errors = Counter()
        rates = []
        for t, records in grouped.items():
            counts = Counter(int(x[rule]) - int(x['same_both']) for x in records)
            errors.update(counts)
            r = tasks[t,]
            check(len(records) == int(r['calls']), t)
            check((counts[1], counts[-1]) == (int(r[rule+'_fp']), int(r[rule+'_fn'])), (rule,t))
            rates.append((counts[1] + counts[-1]) / len(records))
            near(r[rule+'_error'], rates[-1], t)
        check((errors[1], errors[-1]) == expected == (int(total[rule+'_fp']), int(total[rule+'_fn'])), rule)
        near(total[rule], mean(rates), rule)
    near(total['gain'], float(total['simple']) - float(total['strict']), 'C11 macro gain')
    check(tuple(round(float(total[k]) * 100, 2) for k in ('gain','low','high')) ==
          (0.38, -2.88, 3.41), 'C11 gain and interval')
    terminal = rows('review/final_runs', sample='original', terminal='pass')
    check(Counter(r['agent'] for r in terminal) == {'sweagent':14, 'openhands':17}, 'C11 terminal')
    snapshots = rows('evidence/paired_terminal')
    check(index(snapshots, 'task', 'step').keys() ==
          {(r['task'], r['terminal_step']) for r in terminal if r['agent'] == 'sweagent'},
          'C11 snapshot IDs')
    check(len(snapshots) == 14 and all(x['both'] == '1' for x in snapshots)
          and sum(x['status'] != 'success' for x in snapshots) == 5, 'C11 snapshots')
    print('C11 OK | 49 tasks, 278 passes, FP/FN 28/5 -> 2/27')


def assertion_case():
    pair, = rows('evidence/matrix_inputs', task='scikit-learn__scikit-learn-13124')
    check([pair[k] for k in ('pair','second','A','B')] == ['46','56','pass','fail'], '13124')
    audit = rows('evidence/loss_audit')
    check(len(audit) == 23 and [x['task'] for x in audit if x['strict_candidate'] == '1']
          == ['django__django-15695'], 'C12 scope')
    probe = index(rows('evidence/ast_probe', task='15695'), 'version','mode')
    check(len(probe) == 6, 'C12 probe')
    for v in ('B','C'):
        for m in ('base','agent','ref'):
            r = probe[v,m]
            expected = 'F' if (v,m) == ('C','agent') else 'P'
            check((r['status'],r['count'],r['skipped']) == (expected,'1','0'), (v,m))
    print('C12 OK | 15695 probe: only C/agent fails')


if __name__ == '__main__':
    runs, detail, align, discordant = primary()
    comparisons(runs, detail, align, discordant)
    panel = scale()
    cases(detail)
    attribution(panel)
    assertion_case()
