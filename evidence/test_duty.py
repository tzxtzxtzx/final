import importlib.util
import unittest
from benchmark import load


@unittest.skipUnless(importlib.util.find_spec('z3'),'requires requirements-auto.txt')
class Structure(unittest.TestCase):
    def test_partial_and_anchor(self):
        from duty_struct import measure
        old=[(('x',),'eq',['abc'],False)]
        new=[[(('x',),'eq',1,True)],[(('x',0),'has','a',False)]]
        rows=measure(old,new)
        self.assertEqual([(r['restored'],r['gap']) for r in rows],[(0,1),(1,2)])

    def test_retention_without_compensation(self):
        from duty_struct import measure
        rows=measure([(('x',),'eq',[1,2],False)],[[ (('x',),'eq',[1,3],False) ]])
        self.assertEqual((rows[0]['atoms'],rows[0]['retained'],rows[0]['restored']),(3,2,0))

    def test_nested_and_conflict(self):
        from duty_struct import measure,Skip
        old=[(('x',),'eq',{'f':[1]},False)]
        rows=measure(old,[old])
        self.assertEqual((rows[0]['atoms'],rows[0]['remaining']),(3,0))
        with self.assertRaises(Skip):
            measure(old,[old,[(('x',),'eq',0,True)]])

    def test_rename(self):
        from duty_files import extract
        counts,rows=extract('t','a','diff --git a/test_a.py b/test_b.py\nrename from test_a.py\nrename to test_b.py')
        self.assertEqual((counts['renamed_python'],rows),(1,[]))

    def test_copy(self):
        from duty_files import extract
        p=('diff --git a/test_a.py b/test_a.py\ndeleted file mode 100644\n+++ /dev/null\n'
           '@@ -1 +0,0 @@\n-def test_x(): assert x\n'
           'diff --git a/b.py b/b.py\nnew file mode 100644\n@@ -0,0 +1 @@\n+def test_x(): assert x')
        _,rows=extract('t','a',p)
        self.assertEqual((rows[0]['same_ast'],rows[0]['name_added']),(1,1))


class Records(unittest.TestCase):
    def test_concrete_counterexample(self):
        v=load('duty_forms')
        self.assertTrue(any(r['field']=='writer' and r['new']=='1' and r['exact_value_token']=='0'
                            and r['extra_field']=='1' for r in v))
        self.assertTrue(all(r['count']=='1' for r in v if int(r['new'])))

    def test_ledger(self):
        keys={(r['task'],r['body']) for r in load('duty_files')}
        self.assertTrue(all((r['task'],r['body']) in keys for r in load('duty_deleted_probes')))
