"""Embed numeric research data only, with no CDN or runtime dependencies."""
from collections import defaultdict
import json
from corpus import HOME, IDS, read


def table(name):
    return read(HOME/(name+'.csv'))


def number(x):
    return round(float(x),6) if x else None


def main():
    ref = {(r['instance_id'],r['submission']):r for r in table('coverage')}
    choices = defaultdict(dict)
    for r in table('choices'):
        if r['method'] in ('position','structure','half','text'):
            choices[r['instance_id']][r['method']] = [IDS.index(m) for m in r['chosen'].split('|')]
    candidates = defaultdict(list)
    for r in table('votes'):
        t, m = r['instance_id'],r['submission']
        g = ref[t,m]
        candidates[t].append([IDS.index(m), int(r['resolved']), *[number(r[k]) for k in
                               ('position','structure','half','text')], int(int(g['structure'])>0)])
    paths = defaultdict(list)
    for r in table('replay_steps'):
        paths[r['instance_id'],r['agent']].append([int(r['step']),number(r['progress']),
                                                   int(r['remaining']),r['snapshot']])
    replay = {(r['instance_id'],r['agent']):r for r in table('replay_runs')}
    traces = defaultdict(dict)
    for r in table('runs'):
        t, a = r['instance_id'],r['agent']
        q = replay[t,a]
        traces[t][a] = dict(s=r['phases'], win=int(r['resolved']), cohort=r['sample'],
                            state=q['status'],cancel=number(q['cancel']), edits=paths[t,a])
    assert len(traces)==91 and len(candidates)==len(choices)==359
    data = json.dumps(dict(choices=choices,candidates=candidates,traces=traces),
                      ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    p = HOME/'view.html'
    before, after = p.read_text(encoding='utf8').split('/*BEGIN*/')
    p.write_text(before+'/*BEGIN*/'+data+'/*END*/'+after.split('/*END*/')[1],encoding='utf8',newline='\n')


if __name__=='__main__':
    main()
