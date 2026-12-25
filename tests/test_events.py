import unittest
from events import classify, features, parse
from analyze import truncation, validator
from jsonschema import ValidationError


class TestEvents(unittest.TestCase):
    def test_mapping(self):
        cases = [
            ('cd /testbed && PYTHONDONTWRITEBYTECODE=1 python check.py','test'),
            ('for n in 1 2; do python demo.py; done','test'),
            ('grep -n python a.py','search'),
            ('str_replace_editor view /testbed/a.py --view_range 2 4','read'),
            ('str_replace_editor create /tmp/a.py --file_text "pytest"','edit'),
            ('submit','submit'), ('think','other')]
        for cmd, expected in cases:
            with self.subTest(cmd=cmd):
                self.assertEqual(classify(cmd)[0],expected)

    def test_error_does_not_inflate_length(self):
        raw={'trajectory':[{'action':'pytest','observation':'exit code: 2'},
                           {'action':'str_replace_editor create /a.py'},
                           {'action':'str_replace_editor insert /a.py --insert_line 1'}]}
        rows=list(parse('sweagent','a',raw))
        for r in rows:
            validator.validate(r)
        self.assertEqual([r['step'] for r in rows],[1,1,2,3])
        m=features(rows)
        self.assertEqual(m['n_steps'],3)
        self.assertEqual(m['repeat_rate'],0.5)
        self.assertEqual(m['first_edit'],2/3)
        self.assertEqual(m['test_rate'],1/3)

    def test_match_by_id(self):
        raw=[{'role':'assistant','tool_calls':[
            {'id':k,'function':{'name':'execute_bash','arguments':'{"command":"ls"}'}}
            for k in ('a','b')]},
            {'role':'tool','tool_call_id':'b','content':'exit code: 1'},
            {'role':'tool','tool_call_id':'a','content':'ok'}]
        rows=list(parse('openhands','b',raw))
        self.assertEqual([r['call_id'] for r in rows],['a','b','b'])
        self.assertIsNone(features(rows)['first_edit'])
        self.assertIsNone(features(rows)['repeat_rate'])

    def test_schema(self):
        with self.assertRaises(ValidationError):
            validator.validate({'event':'edit'})

    def test_oracle_independence(self):
        raw={'trajectory':[{'action':'cat x'}]}
        clean=list(parse('sweagent','t',raw))
        raw.update(resolved=True,patch='secret',test_patch='hidden')
        self.assertEqual(clean,list(parse('sweagent','t',raw)))

    def test_empty(self):
        with self.assertRaises(ValueError):
            features([])

    def test_unknown_is_not_failure(self):
        self.assertEqual(truncation(None),'unknown')
        self.assertTrue(truncation('exit_cost'))
        self.assertFalse(truncation('submitted'))
