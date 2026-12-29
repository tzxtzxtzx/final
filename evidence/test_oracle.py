import unittest
from oracle_check import classify,load,model,sweep


class OracleTest(unittest.TestCase):
    def test_input(self):
        self.assertEqual(model('x'),[1,1,1,0])
        self.assertEqual(model('xy'),[1,1,1,1])
        self.assertEqual(model('xx'),[1,1,1,0])
        for r in sweep():
            self.assertEqual(r['m3'],int(r['args']!=r['args'][::-1]))

    def test_reference(self):
        rows=load('loss_audit')
        self.assertEqual({r['pair'] for r in rows if classify(r)=='invalid_rise'},{'48-82','52-63'})
        r=next(x for x in rows if x['pair']=='52-63')
        self.assertEqual((r['ref'],r['base'],r['A'],r['B']),('PF','FP','FFP','FFF'))
        self.assertEqual(classify(dict(r,ref='PP',B='FFE')),'error_review')
        self.assertEqual(classify(dict(r,ref='PP',skips='1>2')),'review')
