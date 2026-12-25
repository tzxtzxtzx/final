"""Offline positional consensus demo. Read diffs only, never apply them."""
import argparse
import json
from pathlib import Path

from selection import parse, scores, winners


def rank(paths):
    if len(paths) < 3 or len(set(p.resolve() for p in paths)) != len(paths):
        raise ValueError('Supply at least three distinct patch paths for the same task and base.')
    panel = {}
    for i, p in enumerate(paths, 1):
        status, data = parse(p.read_text(encoding='utf8'))
        if status != 'ok':
            raise ValueError(f'Patch {i}: {status}')
        panel[i] = data
    rule = scores(panel)['position']
    return dict(best=winners(rule), all_disjoint=max(rule.values()) == 0,
                ranking=[dict(index=i, name=paths[i-1].name, score=float(rule[i]),
                              files=len(panel[i][0]), positions=len(panel[i][1]))
                         for i in sorted(panel, key=rule.get, reverse=True)])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('patches', type=Path, nargs='+')
    try:
        print(json.dumps(rank(parser.parse_args().patches), indent=2))
    except (ValueError, OSError) as e:
        parser.error(str(e))
