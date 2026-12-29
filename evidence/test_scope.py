"""Offline checks, no archive downloads or external test execution."""
import json
import unittest
from collections import Counter
from benchmark import load
from contrast import OUT
from scope_view import build


class ScopeEvidence(unittest.TestCase):
    def test_offline_data(self):
        raw=(OUT/'scope-data.js').read_text(encoding='utf8')
        self.assertEqual(json.loads(raw.splitlines()[0].split('=',1)[1].strip().rstrip(';')),build())

    def test_fixed_trace_set(self):
        tasks=load('scope_cohort')
        self.assertEqual(len({r['task'] for r in tasks}),130)
        self.assertEqual(sum(int(r['stable']) for r in tasks),481)
        rows=load('scope_pairs')
        self.assertEqual(Counter(r['transition'] for r in rows),{'fail_pass':24,'pass_fail':27})
        panel=[r for r in rows if r['single']]
        self.assertEqual(len(panel),5)
        self.assertEqual({r['task'] for r in panel},{r['task'] for r in load('scope_field')})
        self.assertTrue(all(r['same_tests']=='1' and r['transition']=='fail_pass' for r in panel))

    def test_panel_counts(self):
        rows=build()
        self.assertEqual(Counter(r['status'] for r in rows),
                         {'lost':11,'retained':4,'clean':37,'unknown':13})
        self.assertEqual(len(set(r['patch'] for r in rows if r['status']!='unknown')),52)
        self.assertTrue(all(int(r['wide'])>int(r['narrow'])==1
                            for r in rows if r['status']!='unknown'))

    def test_budget_and_projection_are_distinct(self):
        rows=[r for r in build() if 'target' in r]
        for k,n in [('day182',7),('ordinary',3),('projected',9)]:
            self.assertEqual(sum(r['target'] or r[k] for r in rows),n)
        self.assertEqual(sum(r['day182'] for r in rows),6)
        self.assertTrue(all(r['day182']!=r['projected'] for r in rows))
        self.assertEqual(sum(r['day182'] and not r['target'] for r in rows),4)

    def test_pytest_official_addition(self):
        rows=[r for r in load('scope_controls') if r['task'].endswith('7324')]
        self.assertEqual(len(rows),13)
        self.assertEqual(sum(int(r['retained']) for r in rows),5)
        for r in rows:
            self.assertEqual(int(r['target']),int(r['old'])+int(r['retained']))
            self.assertEqual(int(r['old'])>0,int(r['retained'])>0)

    def test_pruned_command(self):
        from scope_loss import single, pairs
        f='python -m pytest tests/a.py'
        c=f+'::test_small'
        self.assertTrue(single(f,c+' -v'))
        for cmd in (c+'::test_other',c+' tests/b.py',c+' | head',c.replace('a.py','b.py')):
            self.assertFalse(single(f,cmd))
        events=[(1,'fail',('a',1,0),f,''),(2,'pass',('b',1,0),c,'')]
        self.assertEqual(list(pairs(events)),[])

    def test_missing_label(self):
        from scope_field import classify
        t=('a.py','test_a','')
        report={'FAIL_TO_PASS':{'failure':['a.py::test_ab']}}
        self.assertEqual(classify({'tests_status':report},t)['status'],'unknown')
        report['PASS_TO_PASS']={'success':['a.py::test_a']}
        self.assertEqual(classify({'tests_status':report},t)['status'],'lost')
        report['FAIL_TO_PASS']['failure'].append('a.py::test_a')
        self.assertEqual(classify({'tests_status':report},t)['status'],'unknown')

    def test_removal_summary(self):
        from scope_summary import summarize
        data=load('scope_distribution')
        rows=list(summarize(data,'aligned'))
        self.assertEqual(len(rows),66)
        self.assertEqual([sum(r[k] for r in rows) for k in
                          ('records','conflict','patches','failed','regression_only','sole')],
                         [831,1,800,375,29,21])
        sites=load('scope_sites')
        direct={(r['task'],r['patch']) for r in sites if r['tier']=='direct' and r['conflict']=='0'}
        self.assertEqual(len(direct),10)
        self.assertEqual(len({t for t,_ in direct}),5)
        self.assertEqual(len({t.split('__')[0] for t,_ in direct}),4)
        raw=(OUT/'scope-data.js').read_text(encoding='utf8').splitlines()[1]
        display=json.loads(raw.split('=',1)[1].rstrip(';'))
        self.assertEqual(sum(r['direct'] for r in display),10)
        for a,b in zip(rows,display,strict=True):
            self.assertEqual({k:str(v) for k,v in a.items()},{k:v for k,v in b.items() if k!='direct'})
            self.assertEqual(sum(t==b['task'] for t,_ in direct),b['direct'])

    def test_selection_ablation(self):
        self.assertEqual(Counter(r['detected'] for r in load('scope_choices')),{'3':17,'7':1})
        self.assertEqual(sum(int(r['no_182']) for r in load('scope_drop')),3)

    def test_shortlist(self):
        rows=load('scope_more')
        self.assertEqual(len(rows),67*13)
        hits={(r['task'],r['agent']) for r in rows if r['resolved']=='0'}
        evidence={(r['task'],r['agent']) for k in ('scope_edits','scope_exclusions') for r in load(k)}
        self.assertEqual(hits-evidence,{('matplotlib__matplotlib-22871','oh_kimi')})
        self.assertEqual(len(hits),7)

    def test_comment_filter(self):
        from scope_oracle import code
        self.assertEqual(code('a=1 # x'),code('# y\na=1'))
        self.assertNotEqual(code('a=1'),code('a=2'))
