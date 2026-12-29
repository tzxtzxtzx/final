import unittest
from panel_analysis import holdout, judge, load


class PanelTest(unittest.TestCase):
    def test_no_leakage(self):
        def run(a,b):
            return list(holdout([dict(role='r',vector=v,count=1) for v in (a,b)]))
        self.assertEqual(run('FP','PP'),[(1,'r',1,0,0,1)])
        self.assertEqual(run('F?','PF'),[])
        self.assertEqual([x[-2] for x in run('FP','PF')],[-1,-1])
        self.assertEqual([x[-2] for x in run('FF','PP')],[1,1])

    def test_reference_gate(self):
        a,b=dict(ref='P',agent='F'),dict(ref='P',agent='P')
        self.assertEqual(judge(a,b,'failure'),'lost')
        self.assertEqual(judge(b,a,'failure'),'gained')
        self.assertEqual(judge(a,dict(b,ref='F'),'failure'),'reference_review')

    def test_denominators(self):
        rows=load('panel_audit')
        self.assertEqual(len(rows),12)
        self.assertTrue(all(r['B_rate']=='' for r in rows if r['B_eligible']=='0'))
        self.assertEqual({r['decision'] for r in rows if r['status']=='failure'},
                         {'lost','gained','both_pass'})
        baseline=load('panel_checks')[0]
        self.assertEqual(baseline['gap'],next(x['gap'] for x in load('real_summary') if x['scope']=='same_role'))
        for r in load('panel_summary'):
            self.assertEqual(sum(int(r[k]) for k in ('positive','ties','negative')),int(r['comparable']))
            self.assertLessEqual(int(r['held']),int(r['failures']))
