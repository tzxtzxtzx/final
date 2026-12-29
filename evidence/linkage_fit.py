"""Exhaustive within-task learning curves. Count tied minimum covers without enumerating them."""
from itertools import combinations
from collections import defaultdict
from fractions import Fraction
from math import comb
from statistics import mean
from benchmark import load,write
from coverage_analysis import aggregate


def count_covers(train,test):
    # DP state = exact training coverage mask and held-out outcome.
    # Each distinct label can be taken once. Only shortest paths to a state matter.
    labels=set().union(*train)
    if not train or not all(train):
        raise ValueError('Training requires nonempty failure sets')
    dp={(0,False):(0,1)}
    for label in sorted(labels):
        bit=sum(1<<i for i,s in enumerate(train) if label in s)
        for (mask,hit),(size,count) in list(dp.items()):
            key=(mask|bit,hit or label in test)
            cost,n=dp.get(key,(len(labels)+1,0))
            if size+1<cost:
                dp[key]=(size+1,count)
            elif size+1==cost:
                dp[key]=(cost,n+count)
    full=(1<<len(train))-1
    costs=[dp.get((full,h),(len(labels)+1,0)) for h in (False,True)]
    k=min(x[0] for x in costs)
    bad,good=[n if c==k else 0 for c,n in costs]
    random=1-Fraction(comb(len(labels-test),k),comb(len(labels),k))
    return k,bad,good,random


def curves():
    logs={(r['task'],r['patch']):r['tier'] for r in load('coverage_logs')}
    for t,items in aggregate(load('coverage_records')):
        group=[r for r in items if logs.get((t,r['patch'])) in ('direct','multiple','nested','exception')]
        for i,r in enumerate(group):
            test=set(r['reg_fail'].split('|'))
            peers=[(j,set(x['reg_fail'].split('|'))) for j,x in enumerate(group) if i!=j]
            for n in range(1,len(group)):
                for subset in combinations(peers,n):
                    train=[s for j,s in subset]
                    k,bad,good,random=count_covers(train,test)
                    counts={k:sum(k in s for s in train) for k in set.union(*train)}
                    top={k for k,v in counts.items() if v==max(counts.values())}
                    yield dict(task=t,agent=r['agent'],patch=r['patch'],available=len(peers),train=n,
                               selected='|'.join(group[j]['agent'] for j,s in subset),
                               size=k,miss_sets=bad,hit_sets=good,unseen=int(not set.union(*train)&test),
                               unique=len({frozenset(s) for s in train}),fixed=len(top & test)/len(top),hit=good/(good+bad),random=float(random))


def summarize(rows):
    # Hold task composition fixed across sizes; weight tasks equally.
    for horizon in sorted({r['available'] for r in rows}):
        for size in range(1,horizon+1):
            grouped=defaultdict(list)
            for r in rows:
                if r['available']>=horizon and r['train']==size:
                    grouped[r['task']].append(r)
            def avg(k):
                return round(mean(mean(r[k] for r in g) for g in grouped.values()),6)
            yield dict(horizon=horizon,train=size,tasks=len(grouped),splits=sum(map(len,grouped.values())),
                       mean_size=avg('size'),fixed=avg('fixed'),hit=avg('hit'),random=avg('random'),unseen=avg('unseen'))


if __name__=='__main__':
    rows=list(curves())
    write('linkage_splits.csv',rows)
    write('linkage_curve.csv',list(summarize(rows)))
