"""Audit the published matrix without executing any archived code."""
import unittest
from benchmark import load
from matrix_summary import summarize
from matrix_analysis import compare,totals


class Matrix(unittest.TestCase):
    def setUp(self):
        self.rows=load('matrix_runs')
        self.scores=load('matrix_scores')

    def test_rebuild(self):
        self.assertEqual([{k:str(v) for k,v in r.items()} for r in summarize(self.rows)],self.scores)
        self.assertEqual(len({r['task'] for r in self.rows}),10)
        self.assertEqual(len({(r['task'],r['source_blob']) for r in self.rows if r['mode'].startswith('m')}),30)

    def test_history(self):
        hist=load('matrix_inputs')
        self.assertEqual(len(hist),12)
        self.assertEqual(sum(r['A']==r['B'] for r in hist),6)
        for h in hist:
            for key,col in [('A','pair'),('B','second')]:
                row,=[r for r in self.scores if r['task']==h['task'].split('-')[-1] and r['step']==h[col]]
                self.assertEqual(row['agent'],h[key][0].upper())

    def test_exclusions(self):
        for r in self.rows:
            if r['result']=='X':
                self.assertEqual((r['tests'],r['mode']),('0','m3'))
                self.assertIn(r['task'],('11749','13568'))
            else:
                self.assertGreater(int(r['tests']),int(r['skipped']))
                self.assertEqual(r['result']=='F',bool(r['failures']))
        for r in self.scores:
            if r['ref']=='F':
                self.assertEqual(r['detected'],'')
            else:
                self.assertEqual(int(r['detected']),sum(r[m]=='F' for m in ('m1','m2','m3')))

    def test_pairs(self):
        data=compare(self.scores)
        self.assertEqual(len(data),36)
        self.assertEqual(totals(data)['exposures'],19)
        for r in data:
            if r['delta']!='':
                self.assertEqual(r['delta'],r['B']-r['A'])


if __name__=='__main__':
    unittest.main()
