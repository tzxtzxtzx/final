"""Offline, paired investigation of verification after the last observed source edit."""
import sys
import re
import json
from collections import defaultdict, Counter
from pathlib import Path
from scipy.stats import binomtest
from check import OUT, read, save, adjust, check

sys.path.insert(0, 'validation')
from behavior import source_edit, summaries, state_of, ANSI
from analyze_more import outcome
import events
from sensitivity import query_kind

D = Path('data')
METRICS = ['called', 'visible', 'observed_pass', 'terminal_pass', 'pass_then_edit',
           'unrepeated_pass', 'last_failure']


def classify(probes, anchor):
    after = [x for x in probes if x[0] > anchor]
    seen = [x for x in after if x[1] in ('pass', 'fail')]
    prior = {cmd for step, state, cmd, err in probes if step < anchor and state == 'pass'}
    terminal = after[-1][1] if after else 'no_call'
    last = seen[-1][1] if seen else ''
    return dict(called=int(bool(after)), visible=int(bool(seen)), observed_pass=int(last == 'pass'),
                terminal_pass=int(terminal == 'pass'), pass_then_edit=int(bool(prior)),
                unrepeated_pass=int(bool(prior - {x[2] for x in after})),
                last_failure=int(last == 'fail'), terminal=terminal,
                terminal_error=int(after[-1][3]) if after else '',
                terminal_step=after[-1][0] if after else '', observed_step=seen[-1][0] if seen else '',
                after=len(after), observed=last)


def verdict(text, case):
    pattern = r'^\s*' + re.escape(case) + r'\s+(?:\.\.\.\s+)?(ok|PASSED|FAILED|FAIL|ERROR|SKIPPED|skipped)\b'
    marks = set(re.findall(pattern, text, re.M))
    return '|'.join(sorted(marks))


def collect():
    old = {(x['agent'], x['instance_id']): x for x in read(Path('validation/verification.csv'))}
    groups = defaultdict(list)
    for r in read(Path('explore/patches.csv')):
        groups[r['instance_id']].append(r)
    rows, evidence = [], []
    for t, pair in groups.items():
        check(len(pair) == 2 and len({x['agent'] for x in pair}) == 2, t)
        main = pair[0]['sample'] == 'original'
        failed = set()
        for r in pair:
            a = r['agent']
            folder = D/'oracle'/a/t if main else D/'extension'/t/a
            report = json.loads((folder/'report.json').read_bytes())
            check(outcome(t, report, r['status'] == 'success') == r['status'], t)
            if r['status'] == 'regression_only':
                failed.update(report[t]['tests_status']['PASS_TO_PASS']['failure'])
        for r in pair:
            a = r['agent']
            raw = json.loads((D/('raw' if main else 'validation/deep')/a/(t+'.json')).read_bytes())
            actions = [x for x in events.parse(a, t, raw) if x['event'] != 'error']
            edits = [x['step'] for x in actions if source_edit(x, t)]
            anchor = max(edits, default=0)
            stream = (events.sweagent if a == 'sweagent' else events.openhands)(raw)
            probes = []
            info = dict(sample=r['sample'], agent=a, task=t, status=r['status'])
            for x, (_, cmd, obs, _) in zip(actions, stream, strict=True):
                if x['event'] != 'test' or query_kind(cmd):
                    continue
                step = x['step']
                state = state_of(summaries(obs))
                probes.append((step, state, cmd.strip(), x['has_error']))
                if failed and anchor and step > anchor:
                    text = ANSI.sub('', obs)
                    for case in sorted(failed):
                        name = re.search(r'\btest_\w+', case.split('::')[-1])
                        if not name:
                            continue
                        token = name.group()
                        hits = [line for line in text.splitlines() if re.search(r'\b'+token+r'\b', line)]
                        if hits:
                            evidence.append(dict(**info, step=step, summary=state, case=case,
                                                 lines=len(hits), exact=int(case in text),
                                                 verdict=verdict(text, case)))
            fields = classify(probes, anchor)
            fields['python_file'] = int(bool(fields['after'] and re.search(
                r'(?:^|&&\s*)python[23]?\s+[^\s]+\.py(?:\s|$)', probes[-1][2])))
            if main:
                v = old[a, t]
                check((int(v['last_source']), int(v['after']), v['last_observed']) ==
                      (anchor, fields['after'], fields['observed']), (a,t))
            rows.append(dict(**info, anchor=anchor, **{k:v if anchor else '' for k,v in fields.items()},
                             recall=r['line_recall'], precision=r['line_precision']))
    check(len(rows) == 182 and len(old) == 120, 'inventory')
    save(OUT/'final_runs.csv', rows)
    save(OUT/'final_mentions.csv', evidence)
    return rows


def compare(rows):
    env = {x['task'] for x in read(OUT/'reliability_runs.csv')
           if x['kind'] in ('collection','resource','http')}
    check(len(env) == 4, 'exclusions')
    results = []
    for sample in ('original','filtered','extension'):
        groups = defaultdict(list)
        for r in rows:
            if (r['sample'] == sample or
                    (sample == 'filtered' and r['sample'] == 'original' and r['task'] not in env)):
                groups[r['task']].append(r)
        pairs = [sorted(g, key=lambda x:x['status'] != 'success') for g in groups.values()
                 if sum(r['status']=='success' for r in g)==1]
        block = []
        for m in METRICS + ['recall','precision']:
            diff = [float(x[m])-float(y[m]) for x,y in pairs if x[m]!='' and y[m]!='']
            c = Counter((v>0)-(v<0) for v in diff)
            p = binomtest(c[1],c[1]+c[-1]).pvalue if c[1]+c[-1] else 1
            block.append(dict(sample=sample, metric=m, n=len(diff), success_higher=c[1],
                              failure_higher=c[-1], tied=c[0], p=p))
        ps = [r['p'] for r in block]
        for r, p in zip(block, adjust(ps[:7])+adjust(ps[7:])):
            results.append(dict(**r, holm=p))
    save(OUT/'final_pairs.csv', results)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify', action='store_true', help='compare regenerated rows without overwriting results')
    if parser.parse_args().verify:
        import io
        import csv

        def verify_rows(path, rows):
            buffer = io.StringIO()
            writer = csv.DictWriter(buffer, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
            buffer.seek(0)
            actual = list(csv.DictReader(buffer))
            expected = read(path)
            check(len(actual) == len(expected), f'{path}: row count mismatch')
            for line, (a, b) in enumerate(zip(actual, expected), 2):
                check(a == b, f'{path}: mismatch at row {line}')
            print(f'{path.name}: {len(rows)} rows verified')

        save = verify_rows
    compare(collect())
