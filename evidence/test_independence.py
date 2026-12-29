"""Offline consistency tests, independent of private trace caches."""
from collections import Counter
import unittest
from benchmark import load
from independence_scan import changed, compare, parse
from independence_review import predicate, apply_hunk, review
from independence_controls import experiment


class IndependenceTests(unittest.TestCase):
    def test_trace_accounting(self):
        traces = load('independence_traces')
        actions = load('independence_actions')
        counts = Counter((r['task'],r['agent']) for r in actions)
        self.assertEqual(sum(counts.values()),694)
        self.assertEqual(len(traces),548)
        self.assertEqual(len({r['task'] for r in traces}),219)
        for r in traces:
            self.assertEqual(counts[r['task'],r['agent']],int(r['attempts']))
        self.assertEqual(len({(r['task'],r['agent'],r['step']) for r in actions}),len(actions))
        self.assertEqual(Counter(r['status'] for r in actions),{'confirmed':649,'unconfirmed':45})

    def test_review(self):
        cases = load('independence_cases')
        self.assertEqual([{k:str(v) for k,v in row.items()} for row in review()],cases)
        self.assertEqual(len(cases),66)
        aligned = [r for r in cases if r['exact_lines']=='1']
        self.assertEqual((len(aligned),len({r['task'] for r in aligned})),(14,8))
        self.assertEqual(sum(r['assessment']=='open' for r in cases),44)

    def test_edits(self):
        self.assertEqual(changed('a\nb\nc','a\nc'),(['b'],[]))
        self.assertEqual(parse("str_replace_editor str_replace t.py --old_str 'a b'",{}),
                         ('t.py','a b',''))
        patch = 'diff --git a/t b/t\n@@ -1 +1 @@\n-x\n+y\n@@ -3 +3 @@\n-w\n+z\n'
        self.assertEqual(compare('p/t',['x'],['y'],patch),'aligned')
        self.assertEqual(compare('p/t',['x'],['z'],patch),'same_file')
        self.assertEqual(compare('p/t',['x'],[],patch),'same_file')

    def test_static_only(self):
        self.assertEqual(predicate("assert ('a' + common_content) in content"),('contains','aFIXED_BODY'))
        with self.assertRaises(ValueError):
            predicate("assert f() == context")
        self.assertEqual(apply_hunk("a\nb\nc","file\n@@ -2 +2 @@\n-b\n+d\n"),'a\nd\nc')

    def test_real_pairs(self):
        rows = load('independence_pairs')
        self.assertEqual(len(rows),32)
        for t in {r['task'] for r in rows}:
            for v,pattern in [('original','0001'),('reference','1000'),('openhands','1000'),('oh_kimi','0100')]:
                subset = [r for r in rows if r['task']==t and r['version']==v]
                self.assertEqual(''.join(r['accept'] for r in subset),pattern)
                if v in ('openhands','oh_kimi'):
                    self.assertEqual(subset[0]['report_pass'],pattern[0])

    def test_constructed(self):
        data = list(experiment())
        self.assertEqual([{k:str(v) for k,v in row.items()} for row in data],load('independence_controls'))
        cols = ['dependent','coarse','switch','near_reverse','symmetric']
        self.assertEqual([sum(r[c] for r in data if r['defect']) for c in cols],[1,2,3,5,6])
        self.assertFalse(any(r[c] for r in data if not r['defect'] for c in cols))
