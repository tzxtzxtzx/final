"""Published-panel invariants and an exhaustive small reference implementation."""
from itertools import combinations,product
from collections import Counter
import json
import unittest

from benchmark import load
from contrast import OUT
from coverage_analysis import minimum, substitutes, aggregate, profile
from coverage_family import run
from coverage_sensitivity import holdout
from coverage_view import build


class CoverageTests(unittest.TestCase):
    def test_exact_minimum_and_ties(self):
        domain=range(3)
        choices=[set(s) for n in range(4) for s in combinations(domain,n)]
        for a,b,c in product(choices[1:],repeat=3):
            valid=[s for s in choices if s&a and s&b]
            best=[s for s in valid if len(s)==len(valid[0])]
            self.assertEqual(minimum([a,b]),len(valid[0]))
            hits=sum(bool(s&c) for s in best)
            self.assertEqual(holdout([a,b,c],2),'none' if not hits else
                             'all' if hits==len(best) else 'some')
        self.assertEqual(minimum([]),0)

    def test_joint_and_unique(self):
        rows={r['label']:r for r in substitutes([{'a','b'},{'a','c'},{'b'}])}
        self.assertEqual(rows['a']['kind'],'joint')
        self.assertEqual(rows['b']['lost'],1)
        self.assertEqual(rows['c']['alternatives'],1)

    def test_group_removal_and_target(self):
        items=[dict(target_fail=t,reg_fail=f) for t,f in
               [('', 'a|b'),('', 'a|c'),('', 'c'),('1','c'),('1',''),('','')]]
        stats,_=profile(items,{'a':1,'b':1,'c':2})
        for k in ['same_family','cross_family','sole','both','target_only','passed']:
            self.assertEqual(stats[k],1)

    def test_dedup_conflict(self):
        a=dict(task='t',agent='a',status='ok',patch='1',labels='x',target_fail='',reg_fail='k')
        b=dict(a,agent='b')
        self.assertEqual(len(list(aggregate([a,b]))[0][1]),1)
        self.assertFalse(list(aggregate([a,dict(b,reg_fail='')])))
        self.assertFalse(list(aggregate([a,dict(b,labels='z')])))

    def test_original_and_extension(self):
        table=load('coverage_sensitivity')
        def row(mode,group,clean):
            return next(r for r in table if (r['panel'],r['cohort'],r['clean'])==(mode,group,clean))
        for key in ('patches','failed','reg_only','sole','direct','tasks'):
            self.assertEqual(int(row('all','all','0')[key]),sum(int(row('all',g,'0')[key])
                              for g in ('prior','extension')))
        self.assertEqual(row('all','prior','0')['sole'],'21')
        self.assertEqual(row('all','extension','0')['direct'],'8')
        self.assertEqual(row('common','extension','0')['direct'],'1')
        self.assertEqual(row('all','all','1')['reg_only'],'46')

    def test_heldout_and_logs(self):
        d=load('coverage_records')
        logs={(r['task'],r['patch']):r['tier'] for r in load('coverage_logs')}
        self.assertEqual(len(logs),58)
        self.assertEqual(set(logs),{(t,r['patch']) for t,rs in aggregate(d) for r in rs
                                    if not r['target_fail'] and r['reg_fail']})
        rows=list(run(d,logs))
        self.assertEqual([{k:str(v) for k,v in r.items()} for r in rows],load('coverage_family'))
        self.assertEqual(Counter(r['outcome'] for r in rows if r['mode']=='checked'),
                         {'all':24,'some':2,'none':1,'no_peer':19})

    def test_view(self):
        data=json.loads((OUT/'coverage-data.js').read_text(encoding='utf8').splitlines()[0].split('=',1)[1].strip()[:-1])
        self.assertEqual(data,build())
        self.assertEqual(len(data),34)
        self.assertEqual(sum(r['minimum'] for r in data),38)
        example=next(x for x in data if x['task'].endswith('6197'))
        self.assertEqual(sum(p['failed']==[0] for p in example['patches']),3)
