import tempfile
import unittest
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np

from audit import tests
from locality import distances, bucket, locate
from placebo import permutation
from rank import rank
from rerank import predict
from selection import jaccard, scores, winners, payoff, cross_repo
from sources import HERE, read
from validate import functions


def table(key):
    return read(HERE / (key + '.csv'))


class Rules(unittest.TestCase):
    def test_half_line(self):
        self.assertEqual(distances({('f', 5)}, [('f', 6), ('f', 3), ('g', 5)]), [1, 2, np.inf])

    def test_bucket(self):
        self.assertEqual(bucket(2, True), 'within_one')
        self.assertEqual(bucket(10, False), 'within_five')
        self.assertEqual(bucket(11, True), 'far_same_function')

    def test_same_lineno_in_two_paths(self):
        scope = {k: functions('def f():\n    pass\n', k) for k in 'ab'}
        self.assertEqual(locate(scope, {('a', 3), ('b', 4)}), {('a', 1), ('b', 1)})
        self.assertEqual(locate(scope, {('a', 5)}), set())

    def test_jaccard(self):
        self.assertEqual(jaccard({1, 2}, {1, 4}), F(1, 3))

    def test_no_self_vote(self):
        panel = {m: ({'x'}, {m}) for m in range(3)}
        self.assertEqual(scores(panel)['position'], {0:0, 1:0, 2:0})

    def test_split(self):
        self.assertEqual(payoff(winners({'a':1,'b':1,'c':0}), {'a':1,'b':0,'c':1}), F(1,2))

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            paths = [Path(d)/str(i) for i in range(3)]
            for p, n in zip(paths, (13, 13, 12)):
                p.write_text(f'diff --git a/x b/x\n@@ -{n} +{n} @@\n-a\n+b\n')
            self.assertEqual(rank(paths)['best'], (1, 2))
            with self.assertRaises(ValueError):
                rank(paths[:2])
            paths[0].write_text('')
            with self.assertRaises(ValueError):
                rank(paths)

    def test_repo_split(self):
        truth = {'a-1':{'x':1}, 'a-2':{'x':1}, 'b-1':{'x':0}}
        self.assertEqual(cross_repo(truth, truth, ('x',)), {'a':{'x':0}, 'b':{'x':2}})

    def test_heldout_labels_ignored(self):
        x = np.ones((4, 1))
        train = np.array([True, True, False, False])
        np.testing.assert_equal(predict(x, np.array([1,0,1,0]), train),
                                predict(x, np.array([1,0,0,0]), train))

    def test_permutation(self):
        a = np.eye(2)
        self.assertEqual(permutation(a, a, np.array([0,1]), n=10)['expected'], 1)
        self.assertEqual(permutation(a, a, np.array([0,0]), n=10)['expected'], .5)

    def test_failure_groups(self):
        for i, j, reason in [(0,0,'pass'),(1,1,'both'),(0,1,'regression'),(1,0,'target')]:
            d = {k: dict(success=[], failure=['a']*n)
                 for k, n in [('FAIL_TO_PASS',i), ('PASS_TO_PASS',j)]}
            self.assertEqual(tests(dict(patch_successfully_applied=True, resolved=not(i+j),
                                        tests_status=d))['reason'], reason)
        self.assertEqual(tests({})['reason'], 'not_applied')


class FrozenOutputs(unittest.TestCase):
    def test_matrix(self):
        self.assertEqual(Counter(Counter(r['instance_id'] for r in table('audit')).values()), {8:245})
        self.assertEqual(len(table('inputs')), 4226)

    def test_log_comparison(self):
        rows = table('audit')
        self.assertEqual(sum(r['reported'] == '' for r in rows), 1)
        self.assertTrue(all(r['reported'] in ('',r['listed']) for r in rows))
        self.assertTrue(all(r['hits'] == r['log_hits'] for r in rows))
        self.assertEqual(sum(r['positions_equal']=='0' for r in rows), 33)
        self.assertEqual(len(table('log_choices')), 244)

    def test_extremes(self):
        rows = table('audit')
        self.assertEqual(sum(r['listed']=='1' and r['hits']=='0' for r in rows), 354)
        self.assertEqual(Counter(r['reason'] for r in rows if r['listed']=='0' and r['hits']==r['gold_positions']),
                         {'target':29,'both':9,'regression':10})

    def test_relaxation(self):
        for r in table('locality'):
            self.assertGreaterEqual(int(r['file_count']), max(1, int(r['shared_files'])))
            self.assertTrue(0 <= float(r['files']) <= 1)
        rows = table('radii')[:6]
        for a, b in zip(rows, rows[1:]):
            self.assertLessEqual(int(b['zero_success']), int(a['zero_success']))
            self.assertGreaterEqual(int(b['full_failure']), int(a['full_failure']))

    def test_collisions(self):
        self.assertEqual(len(table('collisions')), 31)
        self.assertEqual(len({r['instance_id'] for r in table('collisions')}), 14)

    def test_selection(self):
        rows = table('choices')
        self.assertEqual(len(rows), 359)
        self.assertEqual(len(table('subsets')), 219)
        for r in rows:
            pick = r['selected'].split('|')
            self.assertAlmostEqual(float(r['position']), sum(int(r[m]) for m in pick)/len(pick))
        self.assertAlmostEqual(float(table('placebo')[0]['observed']),
                               np.mean([float(r['position']) for r in rows]))

    def test_transfer(self):
        tasks = {r['instance_id'] for r in table('transfer_tasks')}
        self.assertEqual(len(tasks), 61)
        self.assertTrue(tasks.isdisjoint({r['instance_id'] for r in table('choices')}))

    def test_figure(self):
        self.assertEqual(ET.parse(HERE/'findings.svg').getroot().get('width'), '1140')


if __name__ == '__main__':
    unittest.main()
