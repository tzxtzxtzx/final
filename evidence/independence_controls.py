"""Constructed oracle checks inspired by 21596. No repository or submitted code runs."""
from itertools import product
import json
from benchmark import write, OUT

A = (-1, 1)
B = (-1, 2)
BASES = (A, B)
PROBES = {'roots':A, 'empty':(), 'near':B, 'reverse':(1,-1), 'symmetric':(-2,2)}
# Contract: both roots once, either order. Labels follow the predicate definitions.
RULES = [
    ('literal','列举两种合法顺序',0,lambda b,y: y in (A,A[::-1])),
    ('normalize','排序后与数学答案比较',0,lambda b,y: tuple(sorted(y)) == A),
    ('property','两个不同整数且平方都等于 1',0,
     lambda b,y: len(y)==len(set(y))==2 and all(n*n==1 for n in y)),
    ('fallback','优先使用校验过的基线，否则用数学答案',0,
     lambda b,y: sorted(y)==sorted(b if tuple(sorted(b))==A else A)),
    ('wrong','固化一次错误输出',1,lambda b,y: sorted(y)==sorted(B)),
    ('recompute','基线直接作预期',1,lambda b,y: sorted(y)==sorted(b)),
    ('repeat','只看重复运行是否一致（确定性）',1,lambda b,y: y==y),
    ('size','只检查长度',1,lambda b,y: len(y)==2),
    ('ordered','只允许一种顺序',1,lambda b,y: y==A),
    ('sum','只检查长度和零和',1,lambda b,y: len(y)==2 and sum(y)==0),
]


def valid(y):
    return y in (A, A[::-1])


def experiment():
    domain = [y for k in range(4) for y in product(range(-2,3),repeat=k)]
    for key,label,bad,rule in RULES:
        def mismatch(outputs,bases):
            return any(rule(b,y)!=valid(y) for b in bases for y in outputs)
        if bad != mismatch(domain,domain):
            raise ValueError(key)
        row = dict(rule=key,label=label,defect=bad)
        for i,b in enumerate(BASES):
            for name,y in PROBES.items():
                row[f'b{i}_{name}'] = int(rule(b,y))
        probes = list(PROBES.values())
        row.update(dependent=int(any(rule(A,y)!=rule(B,y) for y in probes)),
                   coarse=int(mismatch(probes[:2],[A])),
                   switch=int(mismatch(probes[:2],BASES)),
                   near_reverse=int(mismatch(probes[:4],BASES)),
                   symmetric=int(mismatch(probes,BASES)))
        yield row


if __name__=='__main__':
    rows = list(experiment())
    write('independence_controls.csv',rows)
    (OUT/'independence_data.js').write_text(
        'window.controls = '+json.dumps(rows,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
