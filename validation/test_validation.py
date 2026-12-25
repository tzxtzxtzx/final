import unittest
from collections import Counter
from fractions import Fraction
import json
import numpy as np
from acquire import OUT, CACHE, read, population, audit_ids, MODELS
from validate import parse, measure, functions, matched
from controls import concordance, fixed
from behavior import summaries, state_of, auc, train, prefix_features


def table(n):
    return read(OUT/(n+'.csv'))


class Measurement(unittest.TestCase):
    def test_insertion(self):
        base='diff --git a/a.py b/a.py\n@@ -2,0 +3 @@\n+x\n'
        gold=parse(base)[1]
        self.assertEqual(measure(parse(base+'+y\n')[1],gold,None)['line_recall'],1)
        shifted=parse(base.replace('-2,0','-3,0'))[1]
        self.assertEqual(measure(shifted,gold,None)['line_recall'],0)

    def test_unsupported(self):
        for text in ('','garbage','diff --git a/a.py b/z.py\n'):
            self.assertNotEqual(parse(text)[0],'ok')

    def test_ast_scope(self):
        loc=functions('@deco\nasync def a():\n    def b():\n        return 2\n    return b()\n','x')
        self.assertEqual(loc({('x',2),('x',6)}),{1,3})
        self.assertEqual(loc({('x',11),('z',2)}),set())

    def test_unit_of_analysis(self):
        r=[dict(instance_id='t',repo='r',resolved=s,x=Fraction(v,10)) for s,v in [(1,2),(1,8),(0,5)]]
        self.assertEqual(next(matched(r,'x',3))['delta'],0)
        self.assertFalse(list(matched(r,'x',4)))
        self.assertFalse(list(matched(r[:2],'x',2)))

    def test_concordance(self):
        self.assertEqual(concordance([1,1],[0,1]),.75)
        self.assertEqual(concordance([0],[0]),.5)

    def test_two_way(self):
        y=np.array([[0.,1,1],[1,0,0],[0,0,1]])
        x=2*y+np.array([1,2,6])+np.arange(3)[:,None]
        self.assertAlmostEqual(fixed(x,y),2.)

    def test_padded_pytest(self):
        state=lambda text:state_of(summaries(text))
        self.assertEqual(state(' 2 passed, 1 skipped in 0.25s '.center(1000,'=')),'pass')
        self.assertEqual(state('6 failed, 57 passed, 6 skipped in 2.83s'),'fail')
        self.assertEqual(state('= 1 error in 0.1s ='),'error_only')
        self.assertEqual(state('0 passed in 0.1s'),'none_run')
        self.assertEqual(state('collected 100 items'),'unobserved')

    def test_unittest(self):
        self.assertEqual(state_of(summaries('Ran 2 tests in 1.2s\r\n\r\nFAILED (failures=1)')),'fail')
        self.assertEqual(state_of(summaries('Ran 1 test in 0.01s\nOK (skipped=1)')),'none_run')
        self.assertEqual(state_of(summaries('OK')),'unobserved')

    def test_prefix(self):
        events=[dict(event='read',has_error=False,source=False,probe=False,state='unobserved')]*20
        self.assertEqual(prefix_features(events),prefix_features((events+[{'resolved':True}])[:20]))
        self.assertEqual(set(prefix_features(events)),set('read search edit test errors src ran passed'.split()))

    def test_model(self):
        x=np.ones((4,3))
        self.assertTrue(np.allclose(train(x,np.array([1,0,1,0]),x),.5))
        self.assertEqual(auc(np.array([1,0]),np.array([.5,.5])),.5)


class Results(unittest.TestCase):
    def test_cohort(self):
        full,new=population()
        self.assertEqual((len(full),len(new)),(500,397))
        self.assertEqual(len(table('eligibility')),4000)
        self.assertEqual(len(table('inputs')),226)
        self.assertEqual(len(table('code_inputs')),80)
        self.assertEqual(set((x['submission'],x['instance_id']) for x in table('audit')),
                         {(x['id'],t) for x in MODELS for t in audit_ids(x['id'])})

    def test_blind_overlap(self):
        old={r['instance_id'] for r in read(OUT.parent/'explore/patches.csv')}
        self.assertFalse(old.intersection(population()[1]))
        for r in table('audit'):
            self.assertEqual(r['reported'],r['listed'])
            self.assertEqual(r['log_line_recall'],r['batch_line_recall'])

    def test_paired_scores(self):
        by_task={}
        for r in table('scores'):
            if r['new']=='1':
                by_task.setdefault(r['instance_id'],[]).append(r)
        signs=Counter()
        for group in by_task.values():
            if len(group)<8 or len({r['resolved'] for r in group})<2:continue
            vals=[[Fraction(int(r['hits']),int(r['gold_positions'])) for r in group if r['resolved']==k]
                  for k in ('1','0')]
            d=sum(vals[0])/len(vals[0])-sum(vals[1])/len(vals[1])
            signs[(d>0)-(d<0)]+=1
        self.assertEqual(signs,{1:192,-1:20,0:33})
        self.assertEqual(len(table('task_ranks')),sum(signs.values()))

    def test_prefix_denominators(self):
        self.assertEqual(len(table('test_calls')),2600)
        self.assertEqual(len(table('verification')),120)
        self.assertEqual(Counter(x['k'] for x in table('prefix_features')),{'10':120,'20':120,'30':118})
        self.assertEqual(len(table('early')),12)


if __name__=='__main__':
    unittest.main()
