"""Published-table checks are offline. SMT tests require requirements-smt.txt."""
import unittest
import importlib.util
from collections import Counter
from benchmark import load
from transfer_layers import ledger,implication


class TransferTables(unittest.TestCase):
    def test_population(self):
        manifest=load('transfer_manifest')
        self.assertEqual(len({r['task'] for r in manifest}),269)
        self.assertEqual(Counter(r['source'] for r in manifest if r['sha']),
                         {'patch':2127,'log_patch':212,'trace':548})
        units=load('transfer_units')
        self.assertEqual(len(units),265)
        scan=load('transfer_scan')
        self.assertEqual([r['unit'] for r in scan],[r['unit'] for r in units if int(r['removed'])])
        self.assertEqual(len(scan),145)
        self.assertEqual(len(load('transfer_script_pool')),533)
        self.assertEqual(sum(int(r['assert_delta']) for r in load('transfer_script_pool')),55)

    def test_splits(self):
        rows=load('transfer_folds')
        self.assertEqual(len(rows),100)
        self.assertEqual(Counter((r['old'],r['new']) for r in rows),
                         {('1','1'):1,('0','1'):35,('0','0'):64})

    def test_levels(self):
        rows=list(ledger())
        self.assertEqual(rows,load('transfer_layers'))
        self.assertEqual((len(rows),len({r['task'] for r in rows}),len({r['task'].split('__')[0] for r in rows})),
                         (13,10,6))
        self.assertEqual(sum(r['level']=='E5' for r in rows),1)

    def test_grid(self):
        results=load('transfer_grid')
        self.assertEqual(len(results),299)
        for r,prior in zip(results,load('joint_search'),strict=True):
            self.assertEqual(r['extras'],prior['extras'])
            for scope in ('bounded','unrestricted'):
                if r[scope]=='unknown':
                    self.assertTrue(implication(r['extras']))
                    self.assertEqual(prior[scope],'empty')
                else:
                    self.assertEqual(r[scope],prior[scope])


@unittest.skipUnless(importlib.util.find_spec('z3'),'optional SMT dependency')
class TransferSolver(unittest.TestCase):
    def test_models(self):
        from transfer_solver import controls
        data=list(controls())
        self.assertEqual(data,load('transfer_controls'))
        self.assertEqual([r['status'] for r in data],['complete','partial','complete','escape',
                          'complete','partial','complete','empty','changed'])

    def test_exact_oracle_can_block_a_stratified_alternative(self):
        from transfer_real import accepts_extra
        labels=[1,1,1,0,0]
        expected=[[1,4],[2,3]]
        other=[[0,4],[1,3]]
        self.assertTrue(accepts_extra(labels,other,expected,False))
        self.assertFalse(accepts_extra(labels,other,expected,True))

    def test_projected(self):
        from transfer_real import pattern_model,split_model
        self.assertEqual(pattern_model(['abc','xyz'])['status'],'complete')
        self.assertEqual(pattern_model(['abc','xyz'],omit=1)['escape'],'sat')
        self.assertEqual(pattern_model(['abc'],flags=True)['escape'],'sat')
        labels=[1,1,1,0,0]
        expected=[[1,4],[2,3]]
        self.assertEqual(split_model(labels,expected)[0]['status'],'partial')
        self.assertEqual(split_model(labels,expected,True)[0]['status'],'complete')
