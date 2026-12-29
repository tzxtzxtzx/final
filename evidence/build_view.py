"""Bundle public summary fields only. Optional local export for a single SWE-agent run."""
import argparse
import json
from pathlib import Path
from benchmark import load, OUT


def compact(rows):
    keys = 'step summary stable src_id test_id other_id source_equal test_equal other_equal simple strict command'.split()
    groups = {}
    for r in rows:
        g = groups.setdefault(r['task'],dict(sample=r['sample'],rows=[],pairs=[]))
        g['rows'].append([str(r.get(k,'')) for k in keys])
    return groups


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--local',nargs=4,metavar=('TASK','TRACE','PATCH','OUTPUT'))
    args = p.parse_args()
    if args.local:
        from validate_holdout import extract
        t,raw,patch,out = args.local
        data = compact(extract('local',t,json.loads(Path(raw).read_bytes()),Path(patch).read_text(encoding='utf8')))
        with open(out,'x',encoding='utf8') as f:
            json.dump(data,f)
    else:
        data = compact(load('snapshots')+load('check_calls')+load('replicate_calls'))
        for r in load('switches'):
            data[r['task']]['pairs'].append([r['prior'],r['step']])
        (OUT/'audit-data.js').write_text('const archive='+json.dumps(data,separators=(',',':'))+';\n',encoding='utf8')
