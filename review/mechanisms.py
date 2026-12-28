"""Audit historical evidence. No execution of downloaded code or patches."""
import argparse
import csv
import hashlib
import json
import re
import tomllib
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / 'review'
DATA = ROOT / 'data'
LOG = DATA / 'reglogs'
SUB = tomllib.loads((ROOT / 'experiment.toml').read_text('utf8'))['submissions']
FILES = {
    '11149': 'tests/admin_inlines/tests.py',
    '13343': 'tests/file_storage/tests.py',
    '13568': 'tests/auth_tests/test_checks.py',
    '13964': 'tests/many_to_one/tests.py',
    '1724': 'test_requests.py', '1766': 'test_requests.py', '7277': 'tests/test_self.py',
}
# Manually coded explanations with required raw output markers, in report order by name.
MARKERS = {
    '11149': ['Response should not contain', 'Response should not contain', 'False is not True'],
    '13343': ['TypeError not raised', '... test_callable_class_storage_file_field'],
    '13568': ['auth.E003'],
    '13964': ['True is not false'] * 2 + ["KeyError: 'parent'"] * 3,
    '1724': ['502 Server Error'],
    '1766': ['502 Server Error', '502 Bad Gateway'],
    '7277': ['Need 2 or more cores'],
}


def read(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def save(name, rows):
    with (HERE / name).open('w', encoding='utf8', newline='') as f:
        out = csv.DictWriter(f, rows[0], lineterminator='\n')
        out.writeheader()
        out.writerows(rows)


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def audit(fetch):
    sources, failures, pairs = [], [], []
    align = {(r['instance_id'], r['agent']): r for r in read(ROOT/'results/paired_60/alignment.csv')}
    actions = read(ROOT/'results/paired_60/actions.csv')

    def record(path, url=''):
        if fetch and url and not path.exists():
            path.parent.mkdir(exist_ok=True, parents=True)
            with urlopen(url, timeout=45) as response:
                data = response.read()
            path.write_bytes(data)
        data = path.read_bytes()
        sources.append(dict(path=path.relative_to(ROOT).as_posix(),
                            sha256=hashlib.sha256(data).hexdigest(), url=url))
        return data.decode('utf8')

    for pair in read(HERE/'regression_pairs.csv'):
        if int(pair['peer_regression_fail']) or int(pair['peer_target_fail']):
            continue
        task, loser = pair['task'], pair['agent']
        repo, n = task.rsplit('-', 1)
        ref = json.loads(record(DATA/'oracle/references'/f'{task}.json'))['rows'][0]['row']
        check(ref['instance_id'] == task, task)
        url = f"https://raw.githubusercontent.com/{repo.replace('__', '/')}/{ref['base_commit']}/{FILES[n]}"
        base = record(LOG/f'{task}.txt', url)
        if n == '7277':
            check('@pytest.mark.needs_two_cores\n    def test_jobs_score' in base, task)
        patches = [ref['patch']]
        for agent, sub in SUB.items():
            remote = f'https://swe-bench-submissions.s3.amazonaws.com/verified/{sub}/logs/{task}/'
            log = record(LOG/agent/f'{task}.txt', remote+'test_output.txt')
            folder = DATA/'oracle'/agent/task
            patches.append(record(folder/'patch.diff', remote+'patch.diff'))
            report = json.loads(record(folder/'report.json', remote+'report.json'))[task]
            check(report['resolved'] == (agent != loser), task)
            stats = report['tests_status']
            names = sorted(stats['PASS_TO_PASS']['failure'])
            check(not stats['FAIL_TO_PASS']['failure'], task)
            al = align[task, agent]
            check(al['base_commit'] == ref['base_commit'], task)
            tests = [x for x in actions if x['agent'] == agent and x['instance_id'] == task
                     and x['event'] == 'test']
            pairs.append(dict(task=task, agent=agent, resolved=report['resolved'],
                              test_actions=len(tests), file_jaccard=al['file_jaccard'],
                              file_coverage=al['file_coverage'], hunk_overlap=al['hunk_overlap']))
            if agent != loser:
                check(not names, task)
                continue
            check(names == pair['failed_tests'].split(' | '), task)
            for name, marker in zip(names, MARKERS[n], strict=True):
                fn = name.split(' ')[0].split('::')[-1]
                pattern = 'def '+fn+'('
                check(pattern in base or pattern in ref['test_patch'], fn)
                offset = 0
                if n in ('11149', '13343', '13568', '13964') and not marker.startswith('...'):
                    hit = re.search(r'^(?:FAIL|ERROR): '+re.escape(name), log, re.M)
                    check(hit, name)
                    offset = hit.start()
                pos = log.index(marker, offset)
                check(not re.search(r'^(FAIL|ERROR): ', log[offset+1:pos], re.M), name)
                failures.append(dict(task=task, agent=agent, test=name,
                    origin='base' if pattern in base else 'test_patch',
                    marker=marker, log_line=log.count('\n', 0, pos)+1))
        if n == '1766':
            def auth_delta(diff):
                part = diff.split('diff --git a/requests/auth.py ')[1].split('diff --git ')[0]
                return tuple(x for x in part.splitlines() if x.startswith(('+ ', '- ')) and x[1:].strip())
            changes = set(map(auth_delta, patches))
            check(len(changes) == 1 and len(next(iter(changes))) == 2, task)
    check(len(pairs) == 14 and len(failures) == 15, 'sample changed')
    save('mechanism_sources.csv', sources)
    save('mechanism_tests.csv', failures)
    save('mechanism_pairs.csv', pairs)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--fetch', action='store_true', help='download missing public logs and tests')
    audit(parser.parse_args().fetch)
