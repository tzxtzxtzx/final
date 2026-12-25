import unittest
import tempfile
from pathlib import Path
from collections import Counter
from audit import feedback_contains, read, OUT, TABLE
from inventory import inspect
from sensitivity import query_kind
from study import OUT as STATS


class RobustnessTests(unittest.TestCase):
    def test_help(self):
        self.assertEqual(query_kind('cd /repo && python runtests.py --help | head -20'),'help')
        self.assertEqual(query_kind('python -m pytest --version'),'tool_version')
        self.assertEqual(query_kind('python -c "import x as y; print(y.__version__)"'),'library_version')
        self.assertEqual(query_kind('python -c "import django; print(django.get_version())"'),'library_version')

    def test_mixed_commands_retained(self):
        for cmd in ['python run.py --help && pytest','python -m pytest --version; pytest',
                    'python -c "import x; print(x.__version__); x.test()"',
                    'python -c "import x; print(y.VERSION)"','pytest -k version',
                    'python check.py --help','python -m pytest --help | sh','python -c "']:
            self.assertEqual(query_kind(cmd),'',cmd)

    def test_case_quotes(self):
        self.assertFalse(feedback_contains('10 passed','0 passed'))
        self.assertFalse(feedback_contains("print('Drawing successful')",'Drawing successful'))
        self.assertTrue(feedback_contains('Ran 10 tests in 1s','Ran 10 tests'))

    def test_bad_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'raw.json'
            for val,status in [(None,'missing'),('','empty'),('{','JSONDecodeError'),('[]','empty_trajectory')]:
                if val is not None:
                    path.write_text(val)
                self.assertEqual(inspect(path,'raw','x')[2],status)

    def test_queries_are_traceable(self):
        ids = ('agent','instance_id','step','source_index')
        def key(row):
            return tuple(row[k] for k in ids)
        actions = {key(r) for r in read(TABLE/'actions.csv') if r['event']=='test'}
        queries = read(TABLE/'queries.csv')
        keys = {key(r) for r in queries}
        self.assertTrue(keys <= actions)
        self.assertEqual(len(keys),len(queries))
        sample = {(r['agent'],r['instance_id']):r['audit_id'] for r in read(OUT/'summary.csv')}
        self.assertEqual({(sample[k[:2]],k[2]) for k in keys if k[:2] in sample},
                         {(r['audit_id'],r['step']) for r in read(OUT/'steps.csv') if r['env_query']=='True'})
        counts = Counter(k[:2] for k in keys)
        for r in read(TABLE/'test_rates.csv'):
            n = counts[r['agent'],r['instance_id']]
            self.assertEqual(int(r['queries']),n)
            self.assertAlmostEqual((int(r['tests'])-n)/int(r['n_steps']),float(r['narrow']))

    def test_calibration_family(self):
        main = read(STATS/'tests.csv')
        narrow = read(STATS/'narrow_tests.csv')
        self.assertEqual(len(main),len(narrow))
        for x,y in zip(main,narrow):
            self.assertEqual((x['agent'],x['metric']),(y['agent'],y['metric']))
            if x['metric']!='test_rate':
                self.assertEqual(x['p'],y['p'])
            self.assertGreaterEqual(float(y['p_holm']),float(y['p']))
