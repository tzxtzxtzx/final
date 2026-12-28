"""Run from repository root. Audit frozen failure labels without executing submissions."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.request import urlopen

import numpy as np
import pandas as pd
from check import check, read, save, OUT, ORACLE, STATS, TABLE
sys.path.insert(0, str(Path('src').resolve()))
import study

LOG = Path('data/reglogs')
# Decisions are specific to this sample, supported by the markers below.
SPECIAL = {
    'astropy__astropy-8872': ('collection', 'DeprecationWarning: distutils Version classes'),
    'pylint-dev__pylint-7277': ('resource', 'Need 2 or more cores'),
    'psf__requests-1724': ('http', '502 Server Error'),
    'psf__requests-1766': ('http', '502 Server Error'),
    'sphinx-doc__sphinx-8595': ('patch_collision', 'ERROR: file or directory not found:'),
    'django__django-14434': ('code_abort', "AttributeError: 'str' object has no attribute 'table'"),
}


def evidence(agent, task, fetch):
    url = ('https://swe-bench-submissions.s3.amazonaws.com/verified/' +
           study.CONFIG['submissions'][agent] + '/logs/' + task + '/test_output.txt')
    path = LOG/agent/(task+'.txt')
    if fetch and (not path.exists() or b'>>>>> End Test Output' not in path.read_bytes()):
        with urlopen(url, timeout=240) as req:
            raw = req.read()
        check(b'>>>>> End Test Output' in raw, task)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    raw = path.read_bytes()
    lines = re.sub(r'\x1b\[[\d;]*m', '', raw.decode('utf8', 'replace')).split('\n')
    start = next(i for i, line in enumerate(lines) if '>>>>> Start Test Output' in line)
    end = next(i for i, line in enumerate(lines) if '>>>>> End Test Output' in line)
    check(start < end, task)
    body = [(i+1, lines[i].rstrip()) for i in range(start+1, end)]
    check(body, task)
    folder = ORACLE/agent/task
    patch = (folder/'patch.diff').read_text('utf8')
    kind, marker = SPECIAL.get(task, ('individual', None))
    text = '\n'.join(l for _, l in body)
    if kind == 'collection':
        check('errors during collection' in text and 'setuptools/_distutils/version.py' in text, task)
    if kind == 'patch_collision':
        check('empty_all.py: already exists' in '\n'.join(lines[:start]) and
              '+++ b/tests/roots/test-ext-autodoc/target/empty_all.py' in patch, task)
    if kind == 'code_abort':
        check('+        return Columns(table.table,' in patch and 'return Columns(table.table,' in text, task)
    if kind == 'resource':
        check('SKIPPED [1] tests/test_self.py:927:' in text and 'test_jobs_score' not in text, task)
    report = json.loads((folder/'report.json').read_bytes())[task]
    check(not report['resolved'], task)
    rows = []
    for group in ('FAIL_TO_PASS', 'PASS_TO_PASS'):
        for name in report['tests_status'][group]['failure']:
            flag = kind
            if marker:
                token = '502 Bad Gateway' if 'generic_cookiejar' in name else marker
                line = next(i for i, l in body if token in l)
                if kind == 'http':
                    check('FAILED '+name in text, name)
            else:
                alias = 'test_get_timezone_name (' if name.startswith('The _get_timezone_name()') else name
                hits = [i for i, l in body if l.startswith(('FAIL: '+alias, 'ERROR: '+alias,
                        'FAILED '+alias)) or l in (name+' F', name+' E')]
                if hits:
                    line = hits[0]
                    flag = 'direct' if alias == name else 'description'
                else:
                    line = next(i for i, l in body if ' ... '+name+' ... ok' in l)
                    flag = 'joined_ok'
            rows.append(dict(agent=agent, task=task, group=group, name=name, evidence=flag, line=line))
    counts = Counter(r['evidence'] for r in rows)
    check(rows and (kind != 'individual' or counts['direct'] + counts['description']), task)
    return rows, dict(agent=agent, task=task, kind=kind, n=len(rows), joined_ok=counts['joined_ok'],
                      first_line=rows[0]['line'], sha256=hashlib.sha256(raw).hexdigest(), url=url)


def analyze(d, runs):
    scenarios = dict(main=set(), collection_resource={'collection','resource'},
                     with_http={'collection','resource','http'},
                     with_collision={'collection','resource','http','patch_collision'},
                     http_no_django={'collection','resource','http'})
    results, paired = [], []
    for scenario, kinds in scenarios.items():
        ids = {(r['agent'],r['task']) for r in runs if r['kind'] in kinds}
        tasks = {t for _, t in ids}
        if scenario == 'http_no_django':
            tasks.update(t for t in d.instance_id if t.startswith('django__'))
        complete = d[~d.instance_id.isin(tasks)]
        p = study.paired(complete)
        p['scenario'] = scenario
        paired.append(p)
        for unit in (['task'] if not ids or scenario == 'http_no_django' else ['task','run']):
            sub = complete if unit == 'task' else d.loc[[(a,t) not in ids for a,t in zip(d.agent,d.instance_id)]]
            rng = np.random.default_rng(study.SEED)
            for agent in study.AGENTS:
                group = sub[sub.agent == agent]
                family = []
                for m in study.METRICS:
                    x,y = [group.loc[group.resolved == s, m].to_numpy(float) for s in (True, False)]
                    family.append(dict(scenario=scenario, unit=unit, agent=agent, metric=m,
                        success_mean=x.mean(), failure_mean=y.mean(), success_median=np.median(x),
                        failure_median=np.median(y), **study.compare(x,y,m=='hunk_overlap',rng)))
                for row, adj in zip(family, study.holm([r['p'] for r in family])):
                    results.append(dict(**row,p_holm=adj))
    tests, pairs = pd.DataFrame(results), pd.concat(paired)
    for table, path, keys, cols in [(tests, 'tests.csv', ['agent','metric'], ['p','delta','p_holm']),
                                    (pairs, 'paired.csv', ['metric'], ['n','positive','negative','p','p_holm'])]:
        old = pd.read_csv(STATS/path)
        if 'scenario' in old:
            old = old[old.scenario=='main']
        current = table[table.scenario=='main']
        np.testing.assert_allclose(current.set_index(keys).sort_index()[cols],
                                   old.set_index(keys).sort_index()[cols], atol=1e-10)
    for table, suffix in [(tests,'tests'),(pairs,'paired')]:
        table.to_csv(OUT/f'reliability_{suffix}.csv',index=False,lineterminator='\n',float_format='%.12g')


def behavior(d, runs, items):
    cases = {(r['agent'],r['instance_id']):r for r in read(Path('explore/failure_cases.csv'))}
    queries = {(r['agent'],r['instance_id'],int(r['step'])) for r in read(TABLE/'queries.csv')}
    rows = []
    for r in runs:
        a,t = r['agent'],r['task']
        c = cases[a,t]
        pos = d[(d.agent==a)&(d.instance_id==t)].iloc[0]
        last = int(c['last_source_step'] or 0)
        raw = json.loads((Path('data/raw')/a/(t+'.json')).read_bytes())
        if t == 'django__django-11141' and a == 'sweagent':
            v = raw['trajectory']
            old, new = v[29]['action'].split('--new_str')
            check('loader.unmigrated_apps' in old and 'loader.migrated_apps' in new, t)
            check(v[41]['action'] == v[67]['action'] and 'test_load_empty_dir' in v[41]['action'], t)
            check('... ok' in v[41]['observation'] and 'FAIL: test_load_empty_dir' in v[67]['observation'], t)
            check('git checkout' in v[63]['action'] and 'test_loader.py' not in v[65]['observation'], t)
        replies = {m['tool_call_id']:m['content'] for m in raw if m['role']=='tool'} if a=='openhands' else {}
        names = {v['name'].split(' (')[0].split('::')[-1].split('[')[0] for v in items
                 if (v['agent'],v['task'],v['evidence'])==(a,t,'direct')}
        if t=='django__django-14792':
            names.add('test_get_timezone_name')
        pattern = re.compile(r'\b(?:'+ '|'.join(map(re.escape, sorted(names))) +r')\b') if names else None
        hits, tests = [], []
        path = Path('data/visible')/a/(t+'.jsonl')
        for e in map(json.loads,path.read_text('utf8').splitlines()):
            step = e['step']
            if not last or step<=last or e['event']!='test' or (a,t,step) in queries:
                continue
            tests.append(step)
            out = replies[e['call_id']] if replies else raw['trajectory'][e['source_index']]['observation']
            if isinstance(out,list):
                out = '\n'.join(v.get('text','') for v in out)
            if pattern and pattern.search(out or ''):
                hits.append(step)
        if last:
            check(int(c['after_last_test'])==int(bool(tests)),(a,t))
        rows.append(dict(agent=a,task=t,kind=r['kind'],status=c['status'],
                         coverage=pos.file_coverage,overlap=pos.hunk_overlap,
                         last_source=last or '',later_tests=len(tests) if last else '',
                         later_suite=c['after_last_suite'],searchable_names=len(names),
                         mention_steps='|'.join(map(str,hits))))
    save(OUT/'reliability_behavior.csv',rows)


def main(fetch):
    d = study.load()
    rows, runs = [], []
    for r in d[~d.resolved].itertuples():
        items, run = evidence(r.agent, r.instance_id, fetch)
        rows.extend(items)
        runs.append(run)
    check(len(runs)==60, len(runs))
    print(Counter(r['kind'] for r in runs), Counter(r['evidence'] for r in rows))
    behavior(d,runs,rows)
    check(len(rows)==450 and sum(r['joined_ok'] for r in runs)==11, 'inspect changed test inventory')
    analyze(d,runs)
    save(OUT/'reliability_items.csv',rows)
    save(OUT/'reliability_runs.csv',runs)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--fetch', action='store_true')
    main(parser.parse_args().fetch)
