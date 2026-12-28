"""Integrity checks on offline outputs and synthetic parser controls."""
import unittest
from collections import Counter
from benchmark import load
from ast_results import parse,summarize


class Results(unittest.TestCase):
    def test_reject_startup(self):
        rows=list(parse('RUN t A m1 0 1 0.3\nRuntimeError\nRUN t A m2 0 0 0.1\nRan 1 test in 0s\nOK (skipped=1)\n'))
        self.assertEqual([r['status'] for r in rows],['X','X'])

    def test_error_vs_fail(self):
        lines='RUN t A m1 0 1 1.1\n{}: test_x (a.X)\nRan 1 test in 0s\nFAILED (errors=1)\n'
        self.assertEqual([r['status'] for r in parse(lines.format('FAIL')+lines.format('ERROR'))],['F','E'])

    def test_task_weight(self):
        s=summarize([('a',0,1),('a',0,1),('b',1,0)])
        self.assertEqual(s['macro'],0)
        self.assertEqual((s['omit_min'],s['omit_max']),(-1,1))

    def test_disjoint(self):
        tasks={r['task'] for r in load('ast_sample') if r['selected']=='1'}
        self.assertEqual(len(tasks),11)
        self.assertFalse(tasks & {r['task'] for r in load('matrix_inputs')})
        self.assertEqual({t[-5:] for t in tasks},{r['task'] for r in load('ast_profiles')})

    def test_mutants(self):
        candidates=load('ast_candidates')
        self.assertTrue(all(0<=int(c['distance'])<=3 for c in candidates))
        picked=[c for c in candidates if int(c['selected'])]
        self.assertEqual(len(picked),len(load('ast_pairs')))
        self.assertTrue(all(n<=4 for n in Counter(c['task'] for c in picked).values()))
        self.assertEqual(len(picked),len({(c['task'],c['sha256']) for c in picked}))

    def test_budget(self):
        from ast_budget import probability
        self.assertEqual(probability(4,2,1),0.5)
        self.assertEqual(probability(3,2,2),1)
        self.assertEqual(probability(3,1,0),0)
        self.assertEqual(len(load('ast_resample_runs')),89)
        self.assertEqual(sum(int(r['equal']) for r in load('ast_resample_pairs')),25)

    def test_class_identity(self):
        log='RUN t A m1 0 1 1.2\nFAIL: test_x (a.One)\nFAIL: test_x (a.Two.test_x)\nRan 2 tests in 0s\nFAILED (failures=2)\n'
        self.assertEqual(next(parse(log))['fail'],'One.test_x|Two.test_x')

    def test_pairs(self):
        main=[r for r in load('ast_pairs') if r['main']=='1']
        row=next(r for r in load('ast_sensitivity') if r['scope']=='main')
        self.assertEqual(int(row['pairs']),len(main))
        for v in 'AB':
            self.assertEqual(int(row[v]),sum(p[v] in ('E','F') for p in main))
        self.assertEqual(int(row['B'])-int(row['A']),int(row['gained'])-int(row['lost']))


if __name__=='__main__':
    unittest.main()
