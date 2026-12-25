import unittest
from collections import Counter
from audit import OUT, original, read


class AuditTests(unittest.TestCase):
    def test_sample(self):
        steps=read(OUT/'steps.csv')
        counts=Counter(r['audit_id'] for r in steps)
        summary=read(OUT/'summary.csv')
        self.assertEqual(len(summary),10)
        self.assertEqual(Counter(r['agent'] for r in summary),{'sweagent':5,'openhands':5})
        self.assertEqual(counts,{r['audit_id']:int(r['raw_steps']) for r in summary})
        self.assertEqual(len(steps),648)
        self.assertEqual(sum(r['env_query']=='True' for r in steps),16)
        self.assertEqual(sum(r['error_flag']=='True' for r in steps),50)
        self.assertTrue(all(r['match']=='True' for r in steps))

    def test_reviewed_error_flags(self):
        flags = {(r['audit_id'],int(r['step'])):r['error_flag']=='True'
                 for r in read(OUT/'steps.csv')}
        for key in [('A01',45), ('A01',48), ('A02',20), ('A03',55), ('A05',50), ('A05',51)]:
            self.assertTrue(flags[key],key)
        self.assertFalse(flags['A04',14])

    def test_cases(self):
        cases=read(OUT/'outcomes.csv')
        evidence=read(OUT/'evidence.csv')
        self.assertEqual(Counter(r['resolved'] for r in cases),{'True':10,'False':10})
        self.assertEqual(len({r['instance_id'] for r in cases}),10)
        self.assertEqual(len(read(OUT/'sources.csv')),25)
        self.assertEqual(Counter((r['case_id'],r['event']) for r in evidence),
                         Counter((r['case_id'],e) for r in cases for e in ('edit','test')))
        for r in cases:
            failed=int(r['FAIL_TO_PASS_failure'])+int(r['PASS_TO_PASS_failure'])
            self.assertEqual(r['resolved']=='True',failed==0)

    def test_out_of_order(self):
        calls=[{'id':k,'function':{'name':'think','arguments':'{}'}} for k in ['x','y']]
        raw=[{'role':'assistant','tool_calls':calls},
             {'role':'tool','tool_call_id':'y','content':'second'},
             {'role':'tool','tool_call_id':'x','content':'first'}]
        self.assertEqual([r[-1] for r in original('openhands',raw)],['first','second'])
        with self.assertRaises(ValueError):
            list(original('openhands',raw+[raw[-1]]))
