import unittest
from collections import Counter
from real_stats import compare,estimate,load


class ArchiveTest(unittest.TestCase):
    def test_population(self):
        ledger=load('real_ledger')
        self.assertEqual(len(set((r['task'],r['agent']) for r in ledger)),351)
        self.assertEqual(Counter(r['status'] for r in ledger),dict(success=233,failure=116,missing=2))
        patches={(r['task'],r['patch']):r['status'] for r in load('real_patches')}
        self.assertEqual(len(patches),320)
        observed=set()
        for r in load('real_matched'):
            key=r['task'],r['patch']
            if patches[key]=='success':
                self.assertEqual(r['failed'],'0')
            else:
                observed.add(key)
        self.assertEqual(len(observed),73)

    def test_same_role(self):
        rows=[r for r in compare() if r['low_kind']==r['high_kind']]
        comparable=[r for r in rows if r['low_hits']<r['high_hits']]
        self.assertEqual(len({(r['task'],r['patch']) for r in comparable}),36)
        self.assertTrue(all(r['task'].startswith('django__') and r['high_hits']<=r['mutants'] for r in comparable))
        result,_=estimate(rows,'same_role')
        self.assertEqual([result[k] for k in ('tasks','pairs','observations','better','tie','worse')],[8,170,750,5,2,1])
        self.assertAlmostEqual(result['gap'],.32375992)
        self.assertEqual(len(rows)-len(comparable),3334)
        self.assertTrue(any(r['patch'].startswith('b6a8c8ca') and r['low'].endswith('test_large_batch')
                            and r['low_failed']>r['high_failed'] for r in comparable))

    def test_averaging(self):
        row=dict(task='x',low='a',high='b',low_hits=0,high_hits=1,low_failed=0,high_failed=1)
        rows=[row]*10+[dict(row,low='c',high_failed=0),dict(row,task='y',low_failed=1,high_failed=0)]
        self.assertEqual(estimate(rows,'test')[0]['gap'],-.25)
        self.assertEqual(estimate([dict(row,high_hits=0)],'test')[0]['gap'],'')
