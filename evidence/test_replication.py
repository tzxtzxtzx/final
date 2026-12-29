from statistics import mean
import unittest
from benchmark import load
from paired_review import budget,terminal
from control_eval import cases
from blind_spots import experiment,summarize


class Replication(unittest.TestCase):
    def test_budget(self):
        self.assertEqual(len(list(terminal())),14)
        self.assertTrue(all(r['both']=='1' for r in terminal()))
        self.assertAlmostEqual(budget()['change'],-5.792663446)

    def test_controls(self):
        rows=list(cases())
        self.assertEqual({r['case'] for r in rows if r['original']!=int(r['expected'])},{'C08','C09'})
        self.assertTrue(all(r['guarded']==int(r['expected']) for r in rows))

    def test_finite_domain(self):
        rows=list(experiment())
        self.assertEqual(len(rows),630)
        for r in rows:
            # A lost input exists exactly when the first suite includes an omitted point.
            self.assertEqual(bool(r['lost']),bool(set(r['A'])-set(r['B'])))
            self.assertLessEqual(r['mutation'],r['combined'])
            if r['k']==12:
                self.assertEqual(bool(r['combined']),bool(r['lost']))
        self.assertEqual(list(summarize(rows))[2]['hits'],1296)

    def test_new_sample(self):
        ids={r['task'] for r in load('replicate_ids')}
        self.assertEqual(len(ids),60)
        for name in ['check_inputs','snapshots','loss_audit','real_ledger','review15']:
            self.assertFalse(ids & {r['task'] for r in load(name)})
        self.assertEqual(ids,{r['task'] for r in load('replicate_inputs')})
        manifest={(r['task'],r['artifact']):r for r in load('replicate_integrity')}
        self.assertEqual(len(manifest),120)
        for r in load('replicate_inputs'):
            for field in ('trace','patch'):
                m=manifest[r['task'],field]
                self.assertEqual(m['status'],'ok')
                self.assertEqual(m['actual'],m['expected'])
                self.assertEqual(m['sha256'],r[field+'_sha256'])
        calls=[r for r in load('replicate_calls') if r['stable']=='1' and r['summary']=='pass']
        m=load('replicate_metrics')[0]
        self.assertEqual(len(calls),int(m['calls']))
        observed={r['task'] for r in calls}
        self.assertEqual(len(observed),int(m['n']))
        for k in ('simple','strict'):
            errors=[mean(int(r[k]!=r['same_both']) for r in calls if r['task']==t) for t in observed]
            self.assertAlmostEqual(mean(errors),float(m[k]))
            for label,pair in [('fp','10'),('fn','01')]:
                self.assertEqual(sum(r[k]+r['same_both']==pair for r in calls),int(m[k+'_'+label]))
