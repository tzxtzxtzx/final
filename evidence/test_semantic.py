from itertools import combinations,product
import importlib.util
import unittest
from benchmark import load


@unittest.skipUnless(importlib.util.find_spec('z3'),'requires requirements-auto.txt')
class Semantic(unittest.TestCase):
    def test_guard(self):
        from semantic_guard import inspect_pair,accepted
        old='assert x == 1'
        self.assertTrue(accepted(inspect_pair(old,'assert x >= 1')))
        for new in ('assert y == 1','assert x == 2\nassert y == foo()',
                    'assert x == 2\nmutate(x)','assert x == 2\nif x:\n    assert x > 0'):
            self.assertFalse(accepted(inspect_pair(old,new)))

    def test_partial(self):
        from semantic_recovery import recovery
        rows=list(recovery([('has','a'),('has','b')],[('has','ax'),('has','z')]))
        self.assertEqual([r['recovery'] for r in rows],[0,.5])

    def test_file_deletion(self):
        from semantic_agents import hunks
        patch='diff --git a/test_a.py b/test_a.py\n--- a/test_a.py\n+++ /dev/null\n@@ -1 +0,0 @@\n-assert x'
        self.assertEqual(list(hunks(patch)),[('test_a.py',1,['assert x'],[])])

    def test_input(self):
        from semantic_cases import reduce_slice
        self.assertIsNone(reduce_slice([3,4,None,8],4))
        self.assertEqual(reduce_slice([3,4,7,8],4),22)


class IndependentEnumeration(unittest.TestCase):
    def test_all_published_implications(self):
        rows=load('semantic_recovery')
        self.assertEqual(len(rows),92)
        for v in rows:
            self.assertEqual(int(v['restored'])==int(v['missing']),float(v['rate'])==1)
        self.assertEqual(len({v['unit'] for v in rows}),44)

    @unittest.skipUnless(importlib.util.find_spec('z3'),'requires requirements-auto.txt')
    def test_small_strings(self):
        from semantic_recovery import entails
        # For the vocabulary a,b,ab, all attainable membership profiles
        # have representatives of length at most two, including ba.
        strings=[''.join(s) for n in range(3) for s in product('ab',repeat=n)]
        atoms=list(product(('has','absent'),('a','b','ab')))
        def ok(s,q):
            return (q[1] in s)==(q[0]=='has')
        checked=0
        for n in range(1,4):
            for terms in combinations(atoms,n):
                support=[s for s in strings if all(ok(s,t) for t in terms)]
                if support:
                    for q in atoms:
                        self.assertEqual(any(entails(t,q) for t in terms),all(ok(s,q) for s in support))
                        checked+=1
        self.assertGreater(checked,90)
