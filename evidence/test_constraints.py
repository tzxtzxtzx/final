import unittest
from collections import Counter
from benchmark import load
from constraint_ast import parse,pairs,compare
from constraint_run import hunks
from constraint_controls import controls,arithmetic


class ConstraintTests(unittest.TestCase):
    def test_controls(self):
        rows=list(controls())
        self.assertEqual(rows,load('constraint_controls'))
        self.assertEqual(len(rows),18)
        for r in rows:
            a,b=parse(r['before']),parse(r['after'])
            _,witnesses=compare(a,b)
            for kind,v in witnesses.items():
                self.assertEqual((a.accept(v),b.accept(v)),(kind=='loss',kind=='gain'))

    def test_operators(self):
        for sign,op in [('>=','ge'),('<=','le'),('!=','ne')]:
            self.assertEqual(parse('assert x '+sign+' 2').op,op)
        self.assertIsNone(parse('assert x == generate()'))
        self.assertIsNone(parse('assert x == f"{arg}"'))
        self.assertIsNone(parse('assert x == 1; side_effect()'))
        self.assertEqual(pairs(['assert x == 1']*2,['assert x == 3']),[])
        self.assertEqual(pairs(['assert x == 1'],['assert y == 1']),[])
        self.assertIsNone(parse('self.assertRaises(Custom, f)'))
        self.assertIsNone(parse('assert x is 123'))

    def test_additions(self):
        patch='diff --git a/tests/test_a.py b/tests/test_a.py\n@@ -0,0 +1 @@\n+assert x == 3\n'
        self.assertEqual(list(hunks(patch)),[('tests/test_a.py',1,[],['assert x == 3'])])

    def test_transfer(self):
        tasks={r['task'] for r in load('probe_pool') if r['values']=='0'}
        manifest=load('constraint_manifest')
        self.assertEqual(tasks,{r['task'] for r in manifest})
        self.assertEqual(len(tasks),203)
        units=load('constraint_units')
        results=load('constraint_results')
        for source,counts in [('trace',(387,289,170,9,17,8)),('patch',(1623,192,45,2,4,1))]:
            m=[r for r in manifest if r['source']==source and r['sha']]
            u=[r for r in units if r['source']==source]
            p=[r for r in results if r['source']==source]
            self.assertEqual((len(m),len(u),sum(int(r['removed'])>0 for r in u),
                             sum(int(r['paired'])>0 for r in u),len(p),
                             sum(r['direction']=='both' for r in p)),counts)
            self.assertEqual(len(u),sum(int(r['units']) for r in m))
            self.assertEqual(len(p),sum(int(r['paired']) for r in u))
        self.assertEqual(Counter(r['reference'] for r in results),{'unknown':17,'same_sample':4})

    def test_projection(self):
        data=list(arithmetic())
        self.assertEqual([r['calculated'] for r in data],[180000,340000,110000,160000])
        self.assertEqual([{k:str(v) for k,v in r.items()} for r in data],load('constraint_arithmetic'))
