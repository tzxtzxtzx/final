import importlib.util
import unittest
from fractions import Fraction as F
from itertools import permutations,product
from benchmark import load


@unittest.skipUnless(importlib.util.find_spec('z3'),'requires requirements-auto.txt')
class Allocation(unittest.TestCase):
    def test_exhaustive_orders(self):
        from whole_score import credit
        # All 3-player monotone binary functions with v(empty)=0.
        orders=list(permutations(range(3)))
        count=0
        for tail in product((0,1),repeat=7):
            m=(0,)+tail
            if any(m[i]>m[i|j] for i in range(8) for j in (1,2,4)):
                continue
            count+=1
            result=credit(m,3,[1])
            phi=[0]*3
            for order in orders:
                current=0
                for i in order:
                    nxt=current|1<<i
                    phi[i]+=m[nxt]-m[current]
                    current=nxt
            self.assertEqual([p[0] for p in result['parts']],[F(i,6) for i in phi])
        self.assertEqual(count,19)

    def test_permutation_and_granularity(self):
        from whole_score import game
        x=('x',)
        y=('y',)
        old=[[(x,'eq',[1,2],False)],[(y,'eq',4,False)]]
        new=[[(x,'eq',[1,3],False)],[(y,'eq',4,False)]]
        a,b=game(old,new),game(old[::-1],new[::-1])
        for k,value in [('coarse',F(1,2)),('fine',F(3,4)),('balanced',F(5,6))]:
            self.assertEqual(a[k]['score'],value)
            self.assertEqual(a[k]['parts'],b[k]['parts'][::-1])

    def test_substitution(self):
        from whole_score import game
        a=[(('x',),'eq',1,False)]
        g=game([a],[a,a])['fine']
        self.assertEqual(g['sets'],[1,2])
        self.assertEqual(g['parts'],[(F(1,2),0,1)]*2)

    def test_joint(self):
        from whole_score import game,Skip
        x=('x',)
        old=[[(x,'eq',4,False)]]
        checks=[[(x,'ge',4,False)],[(x,'le',4,False)]]
        g=game(old,checks)['fine']
        self.assertEqual(g['synergy'],1)
        self.assertEqual(g['parts'],[(F(1,2),1,0)]*2)
        with self.assertRaises(Skip):
            game(old,checks+[[ (x,'eq',3,False) ]])

    def test_containment(self):
        from whole_score import game
        x=('message',)
        g=game([[(x,'has','ab',False)]],[[(x,'has','abc',False)],[(x,'has','dab',False)]])
        self.assertEqual(g['fine']['parts'][0][0],F(1,2))

    def test_masked_arithmetic(self):
        from whole_astropy import recompute
        a='q = np.array([[1,2,3],[4,5,6]])'
        b='mask = np.array([[True,False,True],[False,True,False]])'
        self.assertEqual(recompute(a+'\n'+b),([1,3,5],3,[1,5,3]))

    def test_paths(self):
        from whole_run import components
        def term(*keys):
            return [(('data',)+keys,'eq',1,False)]
        self.assertEqual(list(components([term('a'),term('b'),term('a',1)])),[[0,2],[1]])
        self.assertEqual(list(components([term('a'),term('b'),term()])),[[0,1,2]])

    def test_changed_definitions(self):
        from whole_binding import fingerprints,compare
        def env(number):
            return fingerprints(f'opt = {number}\nx = get(opt)\nassert x == 1')
        self.assertEqual(compare('x',env(0),env(1),[3],[3]),'changed')
        self.assertEqual(compare('x',env(1),env(1),[3],[3]),'same_local')
        self.assertEqual(compare('y',env(1),env(1),[3],[3]),'unknown')


class Published(unittest.TestCase):
    def test_summary(self):
        from whole_summary import summarize
        self.assertEqual([{k:str(v) for k,v in row.items()} for row in summarize()],load('whole_summary'))

    def test_external(self):
        old={v['task'] for key in ('coverage_records','probe_pool') for v in load(key)}
        from collections import Counter
        new={v['task'] for v in load('whole_external')}
        self.assertFalse(old&new)
        self.assertEqual(len(new),88)
        self.assertEqual(set(Counter(t.split('__')[0] for t in new).values()),{8})
