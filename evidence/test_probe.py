import unittest
from collections import Counter
from benchmark import load
from probe_holdout import literals,evaluate,probes
from probe_followup import extra
from probe_summary import summary


class ProbeTests(unittest.TestCase):
    def test_syntax(self):
        patch = """+assert x == 'ab'
+self.assertEqual(call(), 'bc')
+self.assertNotEqual(y, 'de')
+assert x == 'ef' == z
+assert x == f'{g}'
+assert x == ' '
+assert x == 'a'
-assert x == 'cd'
+self.assertEqual(y, 'zz') or x()
"""
        self.assertEqual(list(literals(patch)),['ab'])
        self.assertEqual(list(literals(patch,True)),['ab','bc'])

    def test_coverage(self):
        pool=load('probe_pool')
        tasks={r['task'] for r in pool}
        self.assertEqual(len(tasks),231)
        self.assertFalse(tasks & {r['task'] for r in load('coverage_records')})
        self.assertFalse(any(int(r['v1']) for r in pool))
        counts=Counter(r['task'] for r in load('probe_results') if r['rule']=='equal')
        self.assertEqual(len(counts),28)
        for r in pool:
            self.assertEqual(counts[r['task']],int(r['values']))

    def test_measurement(self):
        original=load('probe_results')
        self.assertEqual([{k:str(v) for k,v in r.items()} for r in summary(original)],load('probe_summary'))
        self.assertEqual(len(original),414)
        weak=[r for r in original if r['kind']=='weak']
        self.assertEqual(len(weak),318)
        self.assertEqual([sum(int(r[c])>0 for r in weak) for c in ('base','extended','dense')],[0,234,289])
        self.assertEqual({r['rule'] for r in weak if r['dense']=='0'},{'case'})
        for r in original:
            if r['kind']=='control':
                self.assertEqual([r[s] for s in ('base','extended','dense')],['0']*3)
            if int(r['extended']):
                self.assertEqual(r['dense'],r['extended'])

    def test_followup(self):
        original=load('probe_results')
        revised=load('probe_posthoc')
        for r,s in zip(original,revised,strict=True):
            for key in ('task','value','rule','kind'):
                self.assertEqual(r[key],s[key])
            self.assertLessEqual(int(s['cost']),int(r['extended_cost'])+3)
            self.assertEqual(bool(int(s['first'])),r['kind']=='weak')
        for s in ('aa','Aba','22','abc','123abc',' a '):
            p=dict(probes(s))
            self.assertTrue(set(p['extended'])<=set(extra(s)))
            self.assertEqual(len(extra(s)),len(set(extra(s))))
            self.assertEqual(len(list(evaluate('example',s))),9)

    def test_open(self):
        before=[r for r in load('independence_cases') if r['assessment']=='open']
        after=load('probe_review')
        self.assertEqual(len(after),44)
        for r,s in zip(before,after,strict=True):
            for key in ('task','agent','step','delta'):
                self.assertEqual(r[key],s[key])
        for symbol in ('oo','mm'):
            grid=[r for r in load('probe_attributes') if r['symbol']==symbol]
            self.assertEqual(len(grid),9)
            for col,pair in [('old',('None','None')),('new',('True','True')),('reference',('True','False'))]:
                self.assertEqual([(r['noninteger'],r['irrational']) for r in grid if int(r[col])],[pair])
