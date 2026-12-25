"""Materialize only public text, addressed by the prior validation matrix."""
import csv
import json
import os
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'validation'))
from acquire import CACHE, MODELS, OUT, S3, digest, read
from functions_sample import gold, candidates, positions

UNAVAILABLE = {'frog/sphinx-doc__sphinx-8269/report.json'}


def save(name, rows):
    with (HERE / (name + '.csv')).open('w', encoding='utf8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def matrix():
    tasks = {r['instance_id'] for r in read(OUT / 'task_ranks.csv')}
    rows = [r for r in read(OUT / 'scores.csv') if r['instance_id'] in tasks]
    assert len(tasks) == 245 and len(rows) == 1960
    assert {(r['submission'], r['instance_id']) for r in rows} == {
        (m['id'], t) for t in tasks for m in MODELS}
    return rows


def extreme(r):
    return (r['resolved'], r['line_recall']) in {('1', '0.0'), ('0', '1.0')}


def code(ref, tasks):
    reuse = {(t, f): k for t, f, k, _ in candidates(ref)}
    for t in sorted(tasks):
        g = ref[t]
        repo, sha = g['repo'], g['base_commit']
        assert re.fullmatch(r'[\w.-]+/[\w.-]+', repo) and re.fullmatch('[0-9a-f]{40}', sha)
        assert t.startswith(repo.replace('/', '__') + '-')
        paths, new, _ = positions(g['patch'])
        for f in sorted(paths - new):
            if not re.fullmatch(r'[\w./-]+\.py', f) or '..' in f or f.startswith('/'):
                continue
            key = reuse.get((t, f), f'base/{t}/{digest(f.encode())}.txt')
            yield t, f, key, f'https://raw.githubusercontent.com/{repo}/{sha}/{f}'


def jobs():
    rows = matrix()
    names = {m['id']: m['submission'] for m in MODELS}
    for t, f, key, url in code(gold(), {r['instance_id'] for r in rows}):
        yield key, url
    for r in sorted(rows, key=lambda x: not extreme(x)):
        m, t = r['submission'], r['instance_id']
        assert re.fullmatch(r'[\w.-]+__[\w.-]+-\d+', t)
        assert re.fullmatch(r'[\w-]+', m) and re.fullmatch(r'[\w.-]+', names[m])
        for k in ('report.json', 'patch.diff'):
            yield f'{m}/{t}/{k}', S3 + names[m] + '/logs/' + t + '/' + k


def fetch(items):
    # One process per group to allow connection reuse. Only move completed downloads.
    missing = [(k, url) for k, url in items if not (CACHE / k).is_file()]
    for i in range(0, len(missing), 100):
        block = missing[i:i+100]
        cfg = []
        for k, url in block:
            p = CACHE / k
            p.parent.mkdir(parents=True, exist_ok=True)
            cfg.extend(['url = ' + json.dumps(url), 'output = ' + json.dumps(k + '.part')])
        result = subprocess.run([
            'curl.exe' if os.name == 'nt' else 'curl', '--parallel', '--parallel-max', '6',
            '--fail', '--location', '--silent', '--proto', '=https', '--max-time', '55',
            '--retry', '1', '--write-out', '%{urlnum} %{response_code} %{exitcode}\n',
            '--config', '-'], input='\n'.join(cfg)+'\n', text=True, stdout=subprocess.PIPE, cwd=CACHE)
        for line in result.stdout.splitlines():
            index, status, exitcode = line.split()
            p = CACHE / block[int(index)][0]
            if status == '200' and exitcode == '0':
                Path(str(p) + '.part').replace(p)
        print(i+len(block), '/', len(missing), 'missing in batch',
              sum(not (CACHE / k).exists() for k, _ in block), flush=True)


def verify(items, create=False):
    rows = []
    for k, _ in items:
        if k in UNAVAILABLE and not (CACHE / k).exists():
            rows.append(dict(path=k, size='', sha256=''))
            continue
        b = (CACHE / k).read_bytes()
        rows.append(dict(path=k, size=str(len(b)), sha256=digest(b)))
    if create and not (HERE / 'inputs.csv').exists():
        save('inputs', rows)
    if read(HERE / 'inputs.csv') != rows:
        raise ValueError('Input drift')


if __name__ == '__main__':
    items = list(jobs())
    fetch(items)
    verify(items, create=True)
