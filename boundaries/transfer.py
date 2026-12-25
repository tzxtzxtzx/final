"""How often does a crowd of later submissions prefer the successful legacy patch?"""
from collections import defaultdict
import numpy as np

from sources import CACHE, HERE, MODELS, read, save, digest
from selection import interval, jaccard
from validate import parse, predictions

ROOT = HERE.parent


def main():
    pairs = defaultdict(list)
    for r in read(ROOT / 'explore/patches.csv'):
        pairs[r['instance_id']].append(r)
    sample = {t: sorted(g, key=lambda r: r['status'] != 'success') for t, g in pairs.items()
              if sum(r['status'] == 'success' for r in g) == 1}
    assert len(sample) == 61
    witnesses = defaultdict(dict)
    for model in MODELS:
        m = model['id']
        pred = predictions(CACHE / m / model['artifact'])
        for t in sample:
            if len(pred[t]) == 1:
                _, patch = parse(pred[t][0])
                if patch:
                    witnesses[t][m] = patch
    frozen = {(r['instance_id'], r['source']): r['sha256']
              for r in read(ROOT / 'explore/manifest.csv') if r['artifact'] == 'patch.diff'}
    frozen.update({(r['instance_id'], r['agent']): r['sha256']
                   for r in read(ROOT / 'results/paired_60/inputs.csv') if r['artifact'] == 'patch.diff'})
    details = []
    for t, pair in sorted(sample.items()):
        patches = []
        for r in pair:
            a = r['agent']
            path = ROOT / 'data' / ('extension' if r['sample'] == 'extension' else 'oracle')
            path = path / t / a if r['sample'] == 'extension' else path / a / t
            data = (path / 'patch.diff').read_bytes()
            assert digest(data) == frozen[t, a]
            _, patch = parse(data.decode())
            assert len(patch[1]) == int(r['patch_positions'])
            patches.append(patch)
        for condition in ('all', 'without_oh'):
            other = [p for m, p in witnesses[t].items() if condition == 'all' or not m.startswith('oh_')]
            assert other
            entry = dict(sample=pair[0]['sample'], instance_id=t, success=pair[0]['agent'],
                         panel=condition, witnesses=len(other))
            for index, k in enumerate(('file', 'position')):
                win, loss = [sum(jaccard(x[index], p[index]) for p in other)/len(other) for x in patches]
                entry[k+'_success'] = float(win)
                entry[k+'_failure'] = float(loss)
                entry[k] = (win > loss) + .5 * (win == loss)
            details.append(entry)
    save('transfer_tasks', details)
    rows = []
    for cond in ('all', 'without_oh'):
        for sample_name in ('original', 'extension', 'combined'):
            part = [r for r in details if r['panel'] == cond and sample_name in ('combined', r['sample'])]
            p = np.array([r['position'] for r in part])
            f = np.array([r['file'] for r in part])
            rows.append(dict(panel=cond, sample=sample_name, n=len(p), win=sum(p==1), loss=sum(p==0),
                             tie=sum(p==.5), position=p.mean(), file=f.mean(), diff=(p-f).mean(),
                             **interval(p-f)))
    save('transfer', rows)


if __name__ == '__main__':
    main()
