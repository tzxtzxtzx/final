"""Unit checks and independent consistency checks on published, anonymized tables."""
import csv
import unittest
from collections import Counter
from pathlib import Path
from contrast import partition
from reconstruct import changes, classify
from snapshots import scopes

HERE = Path(__file__).resolve().parent


def data(name):
    with (HERE/(name+'.csv')).open(encoding='utf8') as f:
        return list(csv.DictReader(f))


class Evidence(unittest.TestCase):
    def test_offsets(self):
        for rev in (False,True):
            for after,expected in [('x\na\nb',{1}),('a\nx\nb',{3}),('a\nb\nx',{5}),
                                   ('a\nx',{4}),('b',{2}),('a\nb\n',set())]:
                self.assertEqual(changes('a\nb',after,rev),expected)

    def test_ambiguous(self):
        self.assertNotEqual(changes('a\na','a'),changes('a\na','a',True))

    def test_history(self):
        self.assertEqual([classify(x) for x in ([],[0],[0,1],[1,0],[1,0,1])],
                         ['unknown','never','sustained','lost','interrupted'])

    def test_whitespace(self):
        d = 'diff --git a/django/x.py b/django/x.py\n@@ -1 +1 @@\n-x\n+y\n'
        def s(x):
            return scopes(x,'django__django-1')
        self.assertIsNone(s(None))
        self.assertEqual(s(d),s(d+' \n'))
        self.assertNotEqual(s(d),s(d+'+\n'))
        self.assertNotEqual(s(d),s(d+'-\n'))
        self.assertNotEqual(s(d),s(''))

    def test_weights(self):
        result = partition([({'recall':x},{'recall':y}) for x,y in [(1,0),(0,.5),(.25,.5),(0,0)]])
        self.assertEqual(result['hit_gap'],0)
        self.assertEqual(result['one_side'],.125)
        self.assertEqual(result['both'],-.0625)
        self.assertEqual(result['gap'],.0625)

    def test_partition(self):
        for r in data('task_differences'):
            self.assertAlmostEqual(float(r['gap']),float(r['one_side'])+float(r['both']))
            if r['gold']=='1':
                self.assertEqual(float(r['both']),0)

    def test_snapshots(self):
        calls = data('snapshots')
        self.assertEqual(len(calls),445)
        self.assertTrue(all(x['stable']=='1' for x in calls))
        by_key = {(x['task'],x['step']):x for x in calls}
        for r in data('switches'):
            a,b = [by_key[r['task'],r[j]] for j in ('prior','step')]
            self.assertNotEqual(a['summary'],b['summary'])
            for id_key,flag in [('src_id','source_changed'),('test_id','tests_changed'),('other_id','other_changed')]:
                self.assertEqual(a[id_key]!=b[id_key],r[flag]=='1')
        passed = [x for x in calls if x['summary']=='pass']
        self.assertEqual(Counter(x['same_both'] for x in passed),{'1':263,'0':109})
        self.assertEqual(len({x['task'] for x in passed}),71)
        self.assertEqual(len({x['task'] for x in passed if x['same_both']=='1'}),65)

    def test_benchmark(self):
        for r in data('benchmark'):
            tp,fp,fn,tn = [int(r[k]) for k in ('tp','fp','fn','tn')]
            self.assertEqual(tp+fp+fn+tn,int(r['calls']))
            self.assertAlmostEqual(tp/(tp+fp),float(r['precision']))
            self.assertAlmostEqual(tp/(tp+fn),float(r['recall']))
            if r['sample']=='all':
                self.assertEqual((tp+fn,fp+tn),(245,93))

    def test_two_sources(self):
        paths = {x['task']:x for x in data('paths')}
        lost = set()
        for r in data('runs'):
            if r['agent']!='sweagent' or r['path']=='uncertain':
                continue
            p = paths[r['task']]
            self.assertEqual(p['final_hit'],r['final_hit'])
            if r['path']=='lost':
                self.assertEqual((p['first'],p['complete'],p['end_agrees']),(r['first_hit'],'1','1'))
                lost.add(p['task'])
        self.assertEqual(lost,{'django__django-13964','sympy__sympy-15976'})


if __name__=='__main__':
    unittest.main()
