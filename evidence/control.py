"""Self-authored counterexample. No archive execution or third-party code."""
from itertools import combinations
from collections import Counter
from contrast import write


def experiment():
    labels = (0,0,1,1,2,2)
    target = (0,2,4)
    def balanced(indices):
        return Counter(labels[i] for i in indices)==Counter([0,1,2])

    for selection in combinations(range(len(labels)), 3):
        def split():
            return selection
        def fixed():
            return split()==target
        def repeatable():
            expected = split()
            return split()==expected and balanced(expected)
        for order in ('ABA','BAB'):
            checks = dict(A=fixed, B=repeatable)
            yield dict(selection='-'.join(map(str,selection)), order=order,
                       outcomes=''.join('P' if checks[x]() else 'F' for x in order))


if __name__=='__main__':
    rows = list(experiment())
    assert Counter(r['outcomes'] for r in rows)==dict(PPP=2,FFF=24,FPF=7,PFP=7)
    write('control.csv',rows)
