"""Read local Python base files and candidate diffs only. Never apply to the checkout."""
import argparse
import json
from pathlib import Path, PurePosixPath
import re

from choices import rules, winners
from corpus import positions
from structural import task
from validate import parse


def local_file(root, path):
    if not re.fullmatch(r'[\w./-]+\.py',path) or path.startswith('/') or '..' in path.split('/'):
        raise ValueError('Invalid relative Python path')
    p = root.joinpath(*PurePosixPath(path).parts).resolve()
    if not p.is_relative_to(root) or not p.is_file():
        raise ValueError('Missing or out-of-tree base file')
    return p


def rank(root, paths):
    root = root.resolve(strict=True)
    if not root.is_dir() or len(paths)<3 or len(set(p.resolve() for p in paths))!=len(paths):
        raise ValueError('Provide a base directory and at least three separate git diffs')
    files, patches = {}, {}
    for i, p in enumerate(paths,1):
        text = p.read_text(encoding='utf-8-sig').lstrip()
        status, _ = parse(text)
        if status!='ok':
            raise ValueError(f'Candidate {i}: {status}')
        patches[i] = text
        changed, new, _ = positions(text)
        for f in changed-new:
            if f.endswith('.py'):
                files[f] = local_file(root, f)
    _, features = task(('local',files,patches))
    scores = rules(features)
    return dict(best=winners(scores['half']), ranking=[
        dict(index=i,name=paths[i-1].name,ast_status=features[i]['status'],
             ast_available=bool(features[i]['structure']), blank_tail=features[i]['blank_tail'],
             **{k:float(scores[k][i]) for k in ('position','structure','half','text')})
        for i in sorted(patches,key=scores['half'].get,reverse=True)])


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('base',type=Path)
    parser.add_argument('diffs',type=Path,nargs='+')
    args = parser.parse_args()
    try:
        print(json.dumps(rank(args.base,args.diffs),indent=2))
    except (OSError, ValueError) as e:
        parser.error(str(e))
