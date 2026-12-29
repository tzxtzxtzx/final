import importlib.util
import unittest
from benchmark import load
from compensation import score,fold_cases,bounds
from autosmt_summary import summarize


@unittest.skipUnless(importlib.util.find_spec('z3'),'requires requirements-auto.txt')
class Conversion(unittest.TestCase):
    def status(self,x,y):
        from autosmt import compare_unit
        rows=compare_unit(x,y)[1]
        self.assertEqual(len(rows),1)
        return rows[0][-1]['status']

    def test_numeric(self):
        self.assertEqual(self.status('assert x == 4','assert x >= 4'),'wider')
        self.assertEqual(self.status('assert x == 4','assert x >= 4 and x <= 4'),'equal')
        self.assertEqual(self.status('assert x == 4','assert x > 4 and x < 4'),'empty')

    def test_nested(self):
        self.assertEqual(self.status("assert x == {'a':[2]}","assert x['a'][0] == 2"),'wider')

    def test_loop(self):
        from autosmt import compare_unit
        loop="for i in [0,1]:\n    assert x[i] "
        pairs=compare_unit(loop+"== 2",loop+">= 2")[1]
        self.assertEqual([row[-1]['status'] for row in pairs],['wider','wider'])
        self.assertFalse(compare_unit(loop+"== 2","assert x[0] == 2\nassert x[1] == 2")[1])

    def test_no_execution(self):
        from autosmt import compare_unit
        self.assertFalse(compare_unit('assert x == 1','assert x == missing()')[1])

    def test_token_profiles(self):
        from compensation_tokens import profiles
        old=[('has',s) for s in 'abc']
        new=[('has','!'+s) for s in 'abc']
        rows=list(profiles(old,new))
        self.assertEqual(len(rows),3)
        for row in rows:
            self.assertEqual((row['rate'],row['old_accept_loss']),(1,.75))

    def test_alias(self):
        from autosmt_alias import alias_probe
        self.assertTrue(alias_probe("data=get()\nassert data[0]['a'] == 3",
                                    "data=get()\nitem=data[0]\nassert item['a'] == 3")['shared_old_retained'])

    def test_token_overlap(self):
        from autosmt_text import solve_tokens
        kind,_,proofs=solve_tokens([('has','ab')],[('has','a'),('has','b')])
        self.assertEqual(kind,'wider')
        self.assertNotIn('ab',proofs['escape'])
        self.assertEqual(solve_tokens([('has','abc')],[('has','abc'),('absent','b')])[0],'empty')


class Measures(unittest.TestCase):
    def test_no_denominator(self):
        self.assertEqual(score('x','p',['a'],[(True,[True],1)])[0]['compensation'],'')

    def test_attribution(self):
        row,parts=next(fold_cases())
        self.assertAlmostEqual(row['compensation'],64/99)
        self.assertAlmostEqual(sum(x['shapley'] for x in parts),64/99)
        self.assertEqual(row['min_sets'],'fold1+fold2')
        self.assertAlmostEqual(parts[1]['unique'],24/99)

    def test_bounds(self):
        self.assertEqual(bounds(12,3,4),(.5,round(48/51,8)))
        self.assertEqual(bounds(0,0,4),('',''))

    def test_disjoint(self):
        old={v['task'] for k in ('coverage_records','probe_pool') for v in load(k)}
        tasks={v['task'] for v in load('autosmt_inventory')}
        self.assertEqual((len(old),len(tasks),len(old&tasks)),(500,1794,0))

    def test_tables(self):
        self.assertEqual([{k:str(v) for k,v in row.items()} for row in summarize()],load('autosmt_summary'))
        self.assertFalse(any(row['conflicts'] for row in load('autosmt_text')))
