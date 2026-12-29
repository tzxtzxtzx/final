"""Bind 15695 test and source identities without importing or executing them."""
import csv
import sys
from benchmark import load,write
from mutator import apply_diff,digest


def plan():
    from real_inputs import DATA,local
    from hashlib import sha256
    root=DATA/'astlab'/'15695'
    def read(name):
        return (root/(name+'.txt')).read_text(encoding='utf8')
    tests={k:read(k) for k in 'ABG'}
    b=tests['B']
    i=b.index('def test_rename_index_unnamed_index(')
    old='with connection.schema_editor() as editor:\n            operation.database_backwards('
    j=b.index(old,i,b.index('def ',i+4))
    tests['C']=b[:j]+b[j:].replace(old,old.replace('editor:', 'editor, self.assertNumQueries(0):'),1)
    sources={k:read(k) for k in ['base','ref','m1','m2','m3','m4']}
    for r in load('decay_queue'):
        if r['signature']!='zero_query':
            continue
        raw=local(r['agent'],r['task'],'patch.diff').read_bytes()
        assert sha256(raw).hexdigest()==r['patch']
        files=[s for s in raw.decode().split('diff --git ') if s.startswith('a/django/')]
        assert len(files)==1 and files[0].startswith('a/django/db/migrations/operations/models.py ')
        sources[r['agent']]=apply_diff(sources['base'],'diff --git '+files[0])[0]
    assert sources['openhands']==read('agent')
    return [dict(source=k,version=v,source_sha256=digest(s),test_sha256=digest(t))
            for k,s in sources.items() for v,t in tests.items()]


def verify(rows):
    expected={(r['source'],r['version']):r for r in load('loss_plan')}
    seen={}
    for r in rows:
        k=r['source'],r['version']
        if k in seen or k not in expected or any(r[n]!=v for n,v in expected[k].items()):
            raise ValueError('duplicate or mismatched identity')
        if r['outcome'] not in {'pass','zero_query','other_failure','error','skip'}:
            raise ValueError('unknown outcome')
        seen[k]=r['outcome']
    if set(seen)!=set(expected):
        raise ValueError('incomplete cross')
    if any(seen['ref',v]!='pass' for v in 'ABCG'):
        raise ValueError('reference rejected')
    masks=[[seen['m'+str(i),v] for i in range(1,5)] for v in 'AB']
    for r in load('loss_index'):
        a=r['agent']
        outcomes=[seen[a,v] for v in 'ABCG']
        print(a,outcomes,'restored',outcomes==['zero_query','pass','zero_query','zero_query'],
              'same_vector',masks[0]==masks[1] and not {'skip','error'}.intersection(masks[0]))


if __name__=='__main__':
    if len(sys.argv)==1:
        write('loss_plan.csv',plan())
    else:
        with open(sys.argv[1],encoding='utf-8-sig') as f:
            verify(csv.DictReader(f))
