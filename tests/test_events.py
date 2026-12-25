import unittest
from events import classify, features, parse, feedback_status
from analyze import truncation, validator
from jsonschema import ValidationError


class TestEvents(unittest.TestCase):
    def test_rejected_editor_calls_keep_one_step(self):
        for op, text in [('str_replace', 'No replacement was performed, old_str not found'),
                         ('str_replace', 'No replacement was performed. Multiple occurrences'),
                         ('create', 'The parent directory /a b does not exist. Please create it first.')]:
            with self.subTest(op=op, text=text):
                rows = list(parse('sweagent','sample',{'trajectory':[
                    {'action':f'str_replace_editor {op} /x.py','observation':text}]}))
                self.assertEqual([(x['event'], x['step']) for x in rows], [('edit',1),('error',1)])
                self.assertEqual(features(rows)['n_steps'],1)

    def test_editor_diagnostic_context(self):
        for op, text in [('create', 'The parent directory /p does not exist.'),
                         ('str_replace', 'No replacement was performed.')]:
            for prefix in ['  2\t', 'Updated x.py\n+', 'Usage:\n']:
                self.assertEqual(feedback_status('edit', prefix+text, op), (None,False))
            self.assertEqual(feedback_status('read', text, 'view'), (None,False))
            self.assertEqual(feedback_status('edit', text, 'insert'), (None,False))

    def test_outer_status_and_failed_script_check(self):
        text = ('Exit code: 16\r\n✓ expected\r\nExit code: 1\r\n✗ invalid output\r\n'
                '[The command completed with exit code 0.]\r\n[Command finished with exit code 0]\r\n')
        rows = list(parse('sweagent','sample',{'trajectory':[
            {'action':'python check.py','observation':text}]}))
        self.assertEqual(len(rows), 2)
        self.assertTrue(rows[0]['internal_check_failed'])
        self.assertTrue(rows[0]['has_error'])
        self.assertEqual(rows[0]['exit_code'], 0)

    def test_expected_inner_nonzero_is_not_failure(self):
        text = 'Exit code: 16\n✓ expected\n[Command finished with exit code 0]'
        self.assertEqual(feedback_status('test', text), (0,False))
        self.assertEqual(feedback_status('test', 'Exit code: 0\n[The command completed with exit code -1.]'),
                         (-1,True))

    def test_interpreter_startup(self):
        for text in ('/env/bin/python: No module named pytest',
                     "python3.11: Error while finding module specification for 'pkg.runner'"):
            with self.subTest(text=text):
                self.assertEqual(feedback_status('test', text), (None, True))
                self.assertEqual(feedback_status('read', text), (None, False))

    def test_argument_error_is_terminal(self):
        text = 'usage: suite.py [-h]\r\nsuite.py: error: unrecognized arguments: -k foo\r\n'
        self.assertEqual(feedback_status('test', text), (None, True))
        self.assertEqual(feedback_status('test', text + 'XFAIL\n1 passed, 1 xfailed'), (None, False))

    def test_collection_error(self):
        for total in ('1 error', '2 errors'):
            obs = f'!!! Interrupted: {total} during collection !!!\r\n=== stopped ==='
            self.assertEqual(feedback_status('test', obs), (None, True))
        self.assertEqual(feedback_status('test', 'collected 0 items'), (None, False))

    def test_numbered_example_and_live_traceback(self):
        trace = 'Traceback (most recent call last):'
        sample = f'  274\t>>> example()\r\n  275\t    {trace}\r\n  276\t...'
        self.assertEqual(feedback_status('read', sample), (None, False))
        self.assertEqual(feedback_status('read', sample + '\nexit code: 2'), (2, True))
        self.assertEqual(feedback_status('read', sample + '\n' + trace), (None, True))

    def test_pipeline_preserves_status_and_counts_one_error(self):
        obs = ('python: No module named pytest\n[The command completed with exit code 0.]\n'
               '[Command finished with exit code 0]')
        raw = {'trajectory':[{'action':'python -m pytest --help | head', 'observation':obs}]}
        rows = list(parse('sweagent','sample',raw))
        self.assertEqual([(r['event'],r['exit_code']) for r in rows], [('test',0),('error',0)])
        self.assertEqual(features(rows)['errors'],1)

    def test_mapping(self):
        cases = [
            ('cd /testbed && PYTHONDONTWRITEBYTECODE=1 python check.py','test'),
            ('for n in 1 2; do python demo.py; done','test'),
            ('grep -n python a.py','search'),
            ('str_replace_editor view /testbed/a.py --view_range 2 4','read'),
            ('str_replace_editor create /tmp/a.py --file_text "pytest"','edit'),
            ('submit','submit'), ('think','aux'), ('git reset HEAD','aux'),
            ('rm tmp.py','aux'), ('git restore a.py','edit'),
            ('git restore --staged a.py','aux'), ('git diff','read'),
            ('pip install pytest','aux'), ('cat > a.py','edit'),
            ('tool_unknown','other'), ('','other')]
        cases.extend([('cd /workspace/d/tests && ./runtests.py i18n','test'),
                      ('./bin/test module','test'),('./bin/test --help','read'),
                      ('git tag | grep 5.1','search'),('pylint example.py','test'),
                      ('readlink -f /testbed','read'),('echo "$PYTHONPATH"','read')])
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

    def test_auxiliary_is_retained(self):
        raw={'trajectory':[{'action':c} for c in
                           ['git add a.py','git reset HEAD','rm test.py','pytest','']]}
        m=features(list(parse('sweagent','t',raw)))
        self.assertEqual((m['n_steps'],m['auxiliary'],m['other']),(5,3,1))
        self.assertEqual(m['test_rate'],0.2)
        self.assertIsNone(m['first_edit'])

    def test_restore_many_files_counts_once(self):
        raw={'trajectory':[{'action':'str_replace_editor insert /testbed/a.py'},
                           {'action':'git checkout -- a.py b.py'},
                           {'action':'git restore --staged a.py b.py'}]}
        rows=list(parse('sweagent','t',raw))
        self.assertEqual(rows[1]['files'],['a.py','b.py'])
        self.assertEqual(features(rows)['repeat_rate'],0.5)

    def test_copy_paths(self):
        self.assertEqual(classify('cp /a/x.py /b/ && cp /a/y.py /b/')[2],
                         ['/b/x.py','/b/y.py'])
        self.assertEqual(classify('cp src.py dst.py')[2],['dst.py'])
        self.assertEqual(classify('cp *.py /b/')[2],[])
        self.assertEqual(classify('cd /testbed/demo && cp ../a.py . && python -m sphinx')[2],
                         ['/testbed/demo/a.py'])
        self.assertEqual(classify('mkdir trial')[:2],('aux','directory'))

    def test_unknown_is_not_failure(self):
        self.assertEqual(truncation(None),'unknown')
        self.assertTrue(truncation('exit_cost'))
        self.assertTrue(truncation('submitted (exit_cost)'))
        self.assertFalse(truncation('submitted'))
