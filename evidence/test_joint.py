import json
import unittest
from collections import Counter
from benchmark import load
from joint_core import Rule,controls,examine,candidates,accepts
from joint_scan import analyze,record,ablate
from joint_basis import placeholders,diagnostic,reference_literals
from joint_summary import summary


class JointTests(unittest.TestCase):
    def test_exhaustive(self):
        rows=list(controls())
        self.assertEqual([r['escapes'] for r in rows],[5,2,0,5,0])
        self.assertEqual([r['status'] for r in rows],['escape','partial','complete','escape','unknown'])
        self.assertEqual([{k:str(v) for k,v in r.items()} for r in rows],load('joint_controls'))

    def test_shape(self):
        a=[Rule((),'eq',{'field':['ok']})]
        b=[Rule((),'length',1),Rule(('field',),'length',1),Rule(('field',0),'eq','ok')]
        xs=[{'field':['ok']},{'field':['wrong']}]
        self.assertEqual(examine(a,b,xs,typed=True)[0],'complete')
        self.assertEqual(examine(a,b,xs)[0],'unknown')
        self.assertEqual(examine(a,b[1:],xs,typed=True)[0],'unknown')
        result=examine(a,b[1:],candidates(a,b[1:]),typed=True)
        self.assertIn('escape',result[2])

    def test_group_and_omissions(self):
        x="self.assertEqual(report['item'], ['abc'])"
        y="""self.assertEqual(len(report['item']),1)
self.assertIn('a',report['item'][0])
self.assertIn('c',report['item'][0])"""
        spec,=analyze(x,y,7)
        old,new=spec[3:5]
        row=record(1,dict(task='demo',source='trace'),spec,7)
        self.assertEqual(row['status'],'partial')
        for field in ['blocked','escape']:
            value=json.loads(row[field])
            self.assertFalse(accepts(old,value))
            self.assertTrue(new[0].accepts(value))
            self.assertEqual(accepts(new,value),field=='escape')
        for test in ablate(1,dict(source='trace'),spec,7):
            i=test['rule']-1
            value=json.loads(test['witness'])
            self.assertTrue(accepts(new[:i]+new[i+1:],value))
            self.assertFalse(accepts(new,value))

    def test_guard_unknown(self):
        x='self.assertEqual(out, ["ab"])'
        y='self.assertEqual(len(out),1)\nself.assertIn(unknown(),out[0])'
        self.assertFalse(list(analyze(x,y,7)))
        y='self.assertEqual(len(out),1)\nout=other()\nself.assertIn("a",out[0])'
        self.assertFalse(list(analyze(x,y,7)))

    def test_phase(self):
        x="""def test_obj(self):
    obj=Entity()
    self.assertIsNone(obj.id)
    obj.save()
    self.assertIsNotNone(obj.id)"""
        y=x.replace('assertIsNone','assertIsNotNone')
        spec,=analyze(x,y,7)
        self.assertEqual(spec[2],'pre_save_nullness')
        self.assertEqual(spec[3][0].value,True)
        self.assertEqual(spec[4][0].value,False)

    def test_basis(self):
        patch="""@@ -0,0 +1,3 @@
+def test_msg():
+    f=Field(error_messages={'invalid_choice':'wrong %(value)s'})
+    self.assertFormErrors(['wrong foo'],f.clean,'foo')"""
        self.assertEqual(len(list(placeholders(patch))),1)
        self.assertEqual(list(placeholders(patch.replace('wrong foo','bar'))),[])
        self.assertEqual(diagnostic("'items[2]' refers to 'missing'"),('items',2,'missing'))

    def test_search(self):
        from joint_strings import search,replay
        from joint_grid import grid
        for row,result in zip(grid(),replay(),strict=True):
            wanted='escape' if row['escapes'] else 'complete' if row['accepted'] else 'empty'
            self.assertEqual(result['bounded'],wanted)
            if row['escapes']:
                self.assertEqual(result['shortest'],row['first'])
        old=[Rule((),'eq',['ab'])]
        new=[Rule((),'length',1),Rule((0,),'has','ab'),Rule((0,),'has','bc')]
        self.assertEqual(search(old,new)[:2],('escape','abc'))
        self.assertEqual(search(old,new,budget=1)[0],'unknown')
        self.assertEqual(search(old,new+[Rule((0,),'absent','ab')])[0],'empty')
        self.assertEqual(search(old,new[:2]+[Rule((0,),'length',2)])[0],'complete')
        self.assertEqual(search(old,[Rule((0,),'has','abc')])[0],'unsupported')

    def test_real_shortest(self):
        shortest=load('joint_shortest')
        self.assertEqual([r['unit'] for r in shortest],['256','262'])
        for r in shortest:
            msg=json.loads(r['shortest'])
            self.assertIn('Select a valid choice',msg)
            self.assertIn('is not one of the available choices',msg)
            self.assertEqual(len(msg),56)

    def test_published(self):
        counts=list(summary())
        self.assertEqual([r['union'] for r in counts],[40,10])
        self.assertEqual([r['static_union'] for r in counts],[38,9])
        rows=load('joint_results')
        self.assertEqual(Counter(r['status'] for r in rows),{'partial':12,'retained':1,'group_difference':4})
        self.assertEqual(len({(r['target'],r['unit']) for r in rows}),13)
        self.assertEqual(len({r['unit'] for r in rows if r['status']=='partial'}),7)
        self.assertEqual(sum(bool(r['witness']) for r in load('joint_remove')),35)
        self.assertEqual(sum(r['exact']=='1' for r in load('joint_basis')),4)
