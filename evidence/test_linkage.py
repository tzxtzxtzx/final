"""Check the counted-optimum estimator against explicit enumeration."""
import unittest
from itertools import combinations,product
from fractions import Fraction
from collections import Counter
from benchmark import load
from linkage_fit import count_covers,curves,summarize


class LinkageTests(unittest.TestCase):
    def test_count_tied_sets(self):
        choices=[set(c) for i in range(1,4) for c in combinations(range(3),i)]
        for a,b,test in product(choices,repeat=3):
            valid=[s for s in choices if s <= a|b and s&a and s&b]
            k=len(valid[0])
            opt=[s for s in valid if len(s)==k]
            any_k=[s for s in choices if s<=a|b and len(s)==k]
            hits=sum(bool(s&test) for s in opt)
            baseline=Fraction(sum(bool(s&test) for s in any_k),len(any_k))
            self.assertEqual(count_covers([a,b],test),(k,len(opt)-hits,hits,baseline))

    def test_live_estimates(self):
        rows=list(curves())
        self.assertEqual([{k:str(v) for k,v in r.items()} for r in rows],load('linkage_splits'))
        self.assertEqual([{k:str(v) for k,v in r.items()} for r in summarize(rows)],load('linkage_curve'))
        g=[r for r in summarize(rows) if r['horizon']==2]
        self.assertEqual([r['tasks'] for r in g],[5,5])
        self.assertEqual([r['hit'] for r in g],[0.788,0.893333])
        self.assertEqual(g[-1]['fixed'],0.832381)

    def test_link_to_exact_label(self):
        data=load('coverage_records')
        for m in load('linkage_matches'):
            k=m['task']
            hits={r['patch'] for r in data if r['task']==k and r['status']=='ok'
                  and r['reg_fail']==m['label'] and not r['target_fail']}
            self.assertEqual(len(hits),int(m['sole']))
            self.assertEqual(int(m['own']),int(m['patch'] in hits))
            self.assertEqual(int(m['other']),len(hits-{m['patch']}))

    def test_multi_failure_partition(self):
        rows=load('linkage_mechanisms')
        self.assertEqual(Counter(r['category'] for r in rows),
                         {'same_assertion':3,'shared_error':4,'unproven':12})
        self.assertEqual({(r['task'],r['patch']) for r in rows},
                         {(r['task'],r['patch']) for r in load('coverage_logs') if r['tier']=='multiple'})

    def test_screen_is_not_confirmation(self):
        from linkage_scan import file_edits
        self.assertFalse(file_edits('rm other.py && pytest test_a.py','test_a.py'))
        self.assertFalse(file_edits('<function=search> <parameter=path>test_a.py','test_a.py'))
        self.assertTrue(file_edits('git checkout HEAD -- test_a.py','test_a.py'))
