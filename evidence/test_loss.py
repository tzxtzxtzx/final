import unittest
from benchmark import load
from loss_contract import verify
from loss_trace import index_trace
from loss_audit import audit,pairs


class LossTests(unittest.TestCase):
    def test_outcomes(self):
        rows=list(pairs())
        self.assertEqual(len(rows),23)
        self.assertEqual(sum('submission_signal_lost' in r['flags'] for r in rows),5)
        self.assertEqual([r['task'] for r in rows if r['strict_candidate']],['django__django-15695'])
        self.assertEqual(next(r['lost'] for r in rows if r['pair']=='73-80'),'m2|m3')
        self.assertIn('reference_rejected',next(r['flags'] for r in rows if r['pair']=='52-63'))

    def test_missing(self):
        a=dict(agent='F',ref='P',base='P',tests='1',skipped='0',m1='X')
        self.assertFalse(audit(a,dict(a,agent='P'))['strict_candidate'])
        a['m1']='F'
        self.assertFalse(audit(a,dict(a,agent='P',skipped='1'))['strict_candidate'])

    def test_contract(self):
        rows=[dict(r,outcome='pass') for r in load('loss_plan')]
        self.assertEqual(len(rows),40)
        for bad in [rows[1:],rows+[rows[0]],[dict(rows[0],source_sha256='bad')]+rows[1:],
                    [dict(r,outcome='error') if r['source']=='ref' else r for r in rows]]:
            with self.assertRaises(ValueError):
                verify(bad)

    def test_incomplete_trace(self):
        with self.assertRaises(ValueError):
            index_trace('AssertionError: 2 != 0 : 2 queries executed, 0 expected\nCaptured queries were:\n1. DROP INDEX "new_pony_test_idx"\n----------')
        self.assertEqual(sum(int(r['same_name']) for r in load('loss_index')),1)
