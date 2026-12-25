"""Acquire immutable base text and additional archived traces, never run their code."""
from collections import defaultdict
import csv
import json
from pathlib import Path
import re
import sys
import tomllib

HOME = Path(__file__).resolve().parent
ROOT = HOME.parent
sys.path.insert(0, str(ROOT / 'boundaries'))
from sources import CACHE, MODELS, OUT, S3, digest, fetch, gold, positions, read, candidates
from validate import predictions
from selection import IDS
from behavior import source_edit, role, summaries, state_of

DATA = ROOT / 'data'
LEGACY = read(ROOT / 'explore/patches.csv')
CFG = tomllib.loads((ROOT/'experiment.toml').read_text(encoding='utf8'))


def save(name, rows):
    with (HOME/(name+'.csv')).open('w', encoding='utf8', newline='') as out:
        w = csv.DictWriter(out, fieldnames=rows[0].keys(), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def legacy_patch(r):
    a, t = r['agent'], r['instance_id']
    folder = DATA/'extension'/t/a if r['sample'] == 'extension' else DATA/'oracle'/a/t
    return (folder/'patch.diff').read_text(encoding='utf8')


def panel():
    panel = defaultdict(dict)
    eligible = {(r['instance_id'], r['submission']) for r in read(OUT/'eligibility.csv')
                if r['new'] == '1' and r['status'] == 'ok'}
    for m in MODELS:
        name = m['id']
        for t, ps in predictions(CACHE/name/m['artifact']).items():
            if (t, name) in eligible:
                p, = ps
                panel[t][name] = p.lstrip()
    complete = {t: panel[t] for t in sorted(panel) if len(panel[t]) == len(IDS)}
    assert len(complete) == 359
    return complete


def extra_trace(t, agent):
    return f'deep/{agent}/{t}.json'


def extra_jobs():
    for row in LEGACY:
        if row['sample'] == 'extension':
            a, t = row['agent'], row['instance_id']
            assert re.fullmatch(r'[\w.-]+__[\w.-]+-\d+', t)
            sub = CFG['submissions'][a]
            assert re.fullmatch(r'[\w.-]+', sub)
            tail = f'{t}/{t}.traj' if a == 'sweagent' else f'{t}.json'
            yield extra_trace(t, a), S3+sub+'/trajs/'+tail


def base_key(t, f):
    return f'base/{t}/{digest(f.encode())}.txt'


def file_index(g, panels):
    all_files = defaultdict(set)
    reuse = {(t, f): k for t, f, k, _ in candidates(g)}
    def include(t, p):
        files, new, _ = positions(p)
        all_files[t].update(f for f in files-new if f.endswith('.py'))
    for t, ps in panels.items():
        for p in ps.values():
            include(t, p)
    for r in LEGACY:
        include(r['instance_id'], legacy_patch(r))
    assert len(all_files) == 450
    for t in sorted(all_files):
        include(t, g[t]['patch'])
        repo, sha = g[t]['repo'], g[t]['base_commit']
        assert re.fullmatch(r'[\w.-]+/[\w.-]+', repo) and re.fullmatch('[0-9a-f]{40}', sha)
        assert t.startswith(repo.replace('/', '__')+'-')
        for f in sorted(all_files[t]):
            assert re.fullmatch(r'[\w./-]+\.py', f) and '..' not in f and not f.startswith('/')
            key = reuse.get((t, f), base_key(t, f))
            yield t, f, key, f'https://raw.githubusercontent.com/{repo}/{sha}/{f}'


def jobs():
    yield from extra_jobs()
    for _, _, key, url in file_index(gold(), panel()):
        yield key, url


def verify(items, init=False):
    rows = []
    for k, _ in items:
        b = (CACHE/k).read_bytes()
        rows.append(dict(key=k, size=str(len(b)), sha256=digest(b)))
    if init and not (HOME/'inputs.csv').exists():
        save('inputs', rows)
    if read(HOME/'inputs.csv') != rows:
        raise ValueError('Input drift')


if __name__ == '__main__':
    items = list(jobs())
    print('expected', len(items), flush=True)
    fetch(items)
    missing = [k for k, _ in items if not (CACHE/k).exists()]
    print('missing', missing[:10], len(missing))
    verify(items, True)
