import unittest
import importlib.util
from fractions import Fraction as F
from benchmark import load


@unittest.skipUnless(importlib.util.find_spec('z3'),'requires requirements-auto.txt')
class Signal(unittest.TestCase):
    def test_pressure(self):
        from signal_priority import pressure
        self.assertEqual(pressure(10,1),F(9,10))
        self.assertEqual(pressure(37,4),F(9,10))
        for k in (1,2,4,8,16):
            self.assertGreater(pressure(10*k+1,k),F(9,10))

    def test_alias_integer(self):
        from signal_equiv import partition
        x=('x',)
        self.assertEqual(partition([[(x,'gt',0,False)],[(x,'ge',1,False)],[(x,'gt',1,False)]]),
                         [[0,1],[2]])

    def test_equal_contribution_not_equivalence(self):
        from signal_equiv import quotient
        x=('x',)
        cls,before,after=quotient([[(x,'eq',4,False)]],
                                  [[(x,'ge',4,False)],[(x,'le',4,False)]])
        self.assertEqual(len(cls),2)
        self.assertEqual(before['parts'][0],before['parts'][1])

    def test_substrings(self):
        from signal_equiv import partition
        def q(s):
            return (('msg',),'has',s,False)
        self.assertEqual(partition([[q('abc')],[q('abc'),q('bc')],[q('bc')]]),[[0,1],[2]])

    def test_status(self):
        from signal_scan import classify
        x=classify('AssertionError: bad\nAll tests completed!')
        self.assertEqual((x['code'],x['after']),('',1))
        self.assertEqual(classify('assert x\n[Command finished with exit code 0]')['error'],0)
        self.assertEqual(classify('AssertionError\n[Command finished with exit code 1]')['code'],'1')
        self.assertEqual(classify('[Command finished with exit code 1]\n[Command finished with exit code 0]')['code'],'')

    def test_handler(self):
        from signal_review import mechanism
        s='try:\n    assert x\nexcept Exception:\n    print(1)'
        self.assertEqual(mechanism(s),'handler')
        self.assertNotEqual(mechanism(s+'\n    raise'),'handler')
        self.assertEqual(mechanism('os.system("sample")'),'ignored_system')
        self.assertNotEqual(mechanism('sys.exit(os.system("sample"))'),'ignored_system')


class Ledger(unittest.TestCase):
    def test_invariant(self):
        rows=load('signal_stress')
        for v in rows:
            base=next(w for w in rows if w['kind']==v['kind'] and w['repeats']=='0' and w['group']==v['group'])
            self.assertEqual(base['merged'],v['merged'])
            self.assertEqual(F(v['share'])*int(v['count']),F(v['merged']))

    def test_negative_controls(self):
        self.assertEqual(len(load('signal_context')),5)
        self.assertEqual(sum(x['verdict']=='adjacent_duplicate' for x in load('signal_context')),2)
        self.assertEqual(sum(x['escape']=='1' for x in load('signal_probes')),8)

    def test_reconciliation(self):
        runs={v['observation'] for v in load('signal_runs') if v['code']=='0' and v['error']=='1'}
        reviewed=load('signal_review')
        self.assertEqual(runs,{v['observation'] for v in reviewed})
        self.assertTrue(all(v['source'] and v['dual_marker']=='1' for v in reviewed))
