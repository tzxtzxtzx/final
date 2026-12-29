import unittest
from decay import classify,project,historical,simulate,validate,summary,load
from decay_trace import trace
from decay_external import evaluate,summarize,family


class TestDecay(unittest.TestCase):
    def test_gate(self):
        def check(a,b):
            return classify(('P','P'),a,b,('F','P'),(0,0))
        self.assertEqual(check({},{}),'insufficient')
        self.assertEqual(check({'1':'P'},{'2':'P'}),'insufficient')
        self.assertEqual(check({'1':'X'},{'1':'P'}),'review')
        self.assertEqual(check({'1':'F'},{'1':'E'}),'same_score_loss')
        self.assertEqual(check({'1':'F'},{'1':'F'}),'same_vector_loss')
        self.assertEqual(check({'1':'F'},{'1':'P'}),'loss')

    def test_deletion(self):
        self.assertEqual(list(project({'a':({'x'},1),'b':({'x','y'},0)})),
                         [('a',2,0,1),('b',2,1,0)])
        self.assertTrue(all(not r[-1] for r in project({'a':(set(),1),'b':(set(),1)})))

    def test_case(self):
        self.assertEqual([r['flag'] for r in historical() if r['task'].endswith('15695')],['same_vector_loss'])
        text='FAIL: test_rename_index_unnamed_index (migrations.test_operations.OperationTests)\n'
        text+='tests/migrations/test_operations.py", line 2989, in test_rename_index_unnamed_index\n operation.database_backwards(\n'
        message='AssertionError: 2 != 0 : 2 queries executed, 0 expected'
        self.assertEqual(trace(text+message),('zero_query','2989','2'))
        self.assertEqual(trace(text+'FAIL: unrelated\n'+message)[0],'unknown')
        self.assertEqual(trace(text.replace('FAIL:', 'ERROR:')+message)[0],'exception')

    def test_counts(self):
        rows=simulate()
        validate(rows)
        s=next(summary(rows))
        self.assertEqual((s['tasks'],s['patches'],s['tp'],s['fp']),(5,10,7,14))
        self.assertEqual(family('oh_codeact'),family('openhands'))
        self.assertEqual([r['tp'] for r in summarize(list(evaluate())) if r['repo']=='ALL'],[7,10])
