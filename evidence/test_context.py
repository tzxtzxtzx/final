import unittest
from collections import Counter
from context_ast import align
from context_semantics import verdict,message_checks
from constraint_run import load,digest


class ContextTests(unittest.TestCase):
    def pair(self,x,y):
        row,=align(x,y)[2]
        return row

    def test_nested(self):
        code="def test_f(self):\n    self.assertEqual(\n        f(),\n        (['a', 'b'], None),\n    )"
        a,b,s,d=self.pair(code,code.replace("'a', 'b'","'b', 'a'"))
        self.assertTrue(a.multiline)
        self.assertEqual(d,'both')

    def test_dependency(self):
        code='x=fetch(1)\ny=x.values()\nassert y.size == 2'
        self.assertEqual(self.pair(code,code.replace('fetch(1)','fetch(3)'))[2:],
                         ('binding','same_sample'))
        code='X.objects.create(a=1)\nassert X.objects.count()==2'
        self.assertEqual(self.pair(code,code.replace('a=1','a=2'))[2],'setup')
        code='expected=1+2\nself.assertEqual(x, expected)'
        self.assertEqual(self.pair(code,code.replace('1+2','1+3'))[3],'both')
        code='expected=unknown(2)\nself.assertEqual(x, expected)'
        self.assertEqual(self.pair(code,code.replace('unknown(2)','unknown(3)'))[3],'structural')

    def test_exceptions(self):
        code='with self.assertRaises(KeyError):\n    lookup(key)'
        self.assertEqual(self.pair(code,code.replace('KeyError','LookupError'))[3],'gain')
        self.assertEqual(self.pair(code,code.replace('KeyError','Custom'))[3],'structural')

    def test_noise(self):
        self.assertFalse(align('x=1\nassert a==3','x=2\nassert a==3')[2])
        self.assertFalse(align('assert a==1\nassert a==2','assert a==3\nassert a==4')[2])
        self.assertFalse(align('def test_a():\n assert a==1','def test_b():\n assert a==2')[2])

    def test_group(self):
        x="""self.assertEqual(form.errors['author'], ['valid'])"""
        y="""self.assertEqual(len(form.errors['author']), 1)
self.assertIn('val', form.errors['author'][0])
self.assertIn('id', form.errors['author'][0])"""
        a,b,_=align(x,y)
        self.assertTrue(message_checks(b)[0](['valid!']))
        self.assertFalse(message_checks(a)[0](['valid!']))
        self.assertFalse(message_checks(b)[0](['other']))

    def test_semantics(self):
        old={'good':(True,True),'bad':(False,True)}
        new={'good':(True,False),'bad':(False,False)}
        self.assertEqual(verdict(old,new),'mixed')
        self.assertEqual(verdict(old,old),'persistent')
        self.assertEqual(verdict(old,{}),'insufficient')
        self.assertEqual(verdict(old,{'good':(False,True),'bad':(False,False)}),'insufficient')
        self.assertEqual(Counter(r['decision'] for r in load('context_semantics')),
                         {'repair':10,'persistent':1,'new_error':1,'insufficient':2})

    def test_same_units(self):
        units=load('context_units')
        pairs=load('context_pairs')
        self.assertEqual(len(units),481)
        for r,z in zip(units,load('constraint_units'),strict=True):
            for k in ('source','task','agent','step','removed'):
                self.assertEqual(r[k],z[k])
        for s,n,m,p in [('trace',50,32,52),('patch',10,8,10)]:
            us=[u for u in units if u['source']==s]
            self.assertEqual(sum(int(u['pairs'])>0 for u in us),n)
            self.assertEqual(sum(int(u['comparable'])>0 for u in us),m)
            self.assertEqual(sum(int(u['comparable']) for u in us),p)
        for r in load('constraint_results'):
            self.assertTrue(any(all(r[k]==e[k] for k in ('task','agent','source','step','direction'))
                                and digest(r['target'])==e['target'] for e in pairs))
