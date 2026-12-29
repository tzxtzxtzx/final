"""Drop all training patches sharing the held-out patch's agent family."""
from collections import defaultdict,Counter
from benchmark import load,write
from coverage_analysis import aggregate
from coverage_sensitivity import holdout


def family(a):
    if a.startswith('oh_') or a=='openhands':
        return 'openhands'
    if a.startswith('swe'):
        return 'sweagent'
    return a.split('_')[0]


def run(data,logs):
    families=defaultdict(set)
    for r in data:
        if r['status']=='ok':
            families[r['task'],r['patch']].add(family(r['agent']))
    for t,rows in aggregate(data):
        reg=[r for r in rows if not r['target_fail'] and r['reg_fail']]
        for mode in ('raw','checked','restricted'):
            eligible=[r for r in reg if mode=='raw' or logs[t,r['patch']] in
                      (('direct','multiple') if mode=='restricted' else ('direct','multiple','nested','exception'))]
            for item in eligible:
                p=item['patch']
                train=[r for r in eligible if families[t,r['patch']].isdisjoint(families[t,p])]
                sets=[set(r['reg_fail'].split('|')) for r in [item]+train]
                yield dict(mode=mode,task=t,patch=p,agent=item['agent'],train=len(train),
                           outcome=holdout(sets,0) if train else 'no_peer')


if __name__=='__main__':
    logs={(r['task'],r['patch']):r['tier'] for r in load('coverage_logs')}
    rows=list(run(load('coverage_records'),logs))
    write('coverage_family.csv',rows)
    for mode in ('raw','checked','restricted'):
        g=[r for r in rows if r['mode']==mode]
        print(mode,len({r['task'] for r in g if r['train']}),Counter(r['outcome'] for r in g))
        if mode=='checked':
            print([(r['task'],r['agent'],r['outcome']) for r in g if r['outcome'] in ('none','some')])
