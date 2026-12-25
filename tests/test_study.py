import unittest
import numpy as np
from scipy.stats import rankdata
from study import holm, compare, load, paired, AGENTS, METRICS


class StudyTests(unittest.TestCase):
    def test_holm(self):
        np.testing.assert_allclose(holm([.04,.01,.03,.8]),[.09,.04,.09,.8])
        np.testing.assert_allclose(holm([.6,.8,.7]),[1,1,1])

    def test_direction_and_ties(self):
        r=compare(np.array([2,3]),np.array([1,2]),False,np.random.default_rng(1))
        self.assertAlmostEqual(r['delta'],.75)
        self.assertEqual(r['U'],3.5)

    def test_fisher(self):
        r=compare(np.array([1,1,1]),np.array([0,0,0]),True,np.random.default_rng(2))
        self.assertAlmostEqual(r['p'],.1)
        self.assertEqual(r['delta'],1)

    def test_pairs(self):
        d=load()
        table=paired(d).set_index('metric')
        self.assertTrue((table.positive+table.negative+table.ties==30).all())
        self.assertEqual(table.loc['file_jaccard','positive'],18)
        self.assertEqual(table.loc['hunk_overlap','ties'],23)

    def test_rank_identity(self):
        d=load()
        for agent in AGENTS:
            a=d[d.agent==agent]
            for metric in METRICS:
                ranks=rankdata(a[metric])
                x=a.loc[a.resolved,metric].to_numpy()
                y=a.loc[~a.resolved,metric].to_numpy()
                u=ranks[a.resolved.to_numpy()].sum()-len(x)*(len(x)+1)/2
                self.assertAlmostEqual(2*u/(len(x)*len(y))-1,np.sign(x[:,None]-y).mean())
