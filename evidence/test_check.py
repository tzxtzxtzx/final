import unittest
from collections import Counter
from statistics import mean
from benchmark import load
from control import experiment


class Validation(unittest.TestCase):
    def test_control(self):
        rows = list(experiment())
        self.assertEqual(rows,load('control'))
        self.assertEqual(Counter(x['outcomes'] for x in rows),dict(PPP=2,FFF=24,FPF=7,PFP=7))

    def test_manifest(self):
        ids = load('check_inputs')
        self.assertEqual(len(set(x['task'] for x in ids)),90)
        self.assertEqual(Counter(x['sample'] for x in ids),dict(fresh=50,prior=40))
        self.assertFalse({x['task'] for x in ids} & {r['task'] for r in load('snapshots')})
        for x in ids:
            if x['status']=='ok':
                for f in ('trace_sha256','patch_sha256'):
                    self.assertRegex(x[f],r'^[a-f0-9]{64}$')

    def test_counts(self):
        calls = load('check_calls')
        self.assertEqual(len(calls),len({(r['task'],r['step']) for r in calls}))
        for r in calls:
            self.assertLessEqual(r['strict'],r['simple'])
            if r['stable']=='1':
                self.assertEqual(r['same_both']=='1',r['source_equal']==r['test_equal']=='1')
            else:
                self.assertEqual(r['same_both'],'')
        for x in load('check_inputs'):
            passes = [r for r in calls if r['task']==x['task'] and r['summary']=='pass']
            self.assertEqual(len(passes),int(x['passes']))
            self.assertEqual(sum(int(r['stable']) for r in passes),int(x['eligible']))

    def test_macro(self):
        for m in load('check_metrics'):
            calls = [r for r in load('check_calls') if r['sample']==m['sample']
                     and r['summary']=='pass' and r['stable']=='1']
            ids = {r['task'] for r in calls}
            self.assertEqual(len(ids),int(m['n']))
            for key in ('simple','strict'):
                errors = [mean(int(r[key]!=r['same_both']) for r in calls if r['task']==t) for t in ids]
                self.assertAlmostEqual(mean(errors),float(m[key]))
                for name, pair in [('fp','10'),('fn','01')]:
                    self.assertEqual(sum(r[key]+r['same_both']==pair for r in calls),int(m[key+'_'+name]))
            self.assertAlmostEqual(float(m['simple'])-float(m['strict']),float(m['gain']))


if __name__=='__main__':
    unittest.main()
