import unittest
from check_review import summary


class ReviewValidation(unittest.TestCase):
    def setUp(self):
        self.data = dict(runs=[dict(id='sample',checks=[['test','0']])],cases=[dict(id='case')])
        self.state = dict(version='example',who='unit-test',verdicts={'sample':'synthetic'},
                          answers={'sample-1':dict(label='read',error='0',time='test'),
                                   'case-1':dict(label='ok',time='test')})

    def test_anonymous_summary(self):
        result = summary(self.state,self.data,'example')
        self.assertEqual(result['runs'][0]['label_differences'],[1])
        self.assertNotIn('unit-test',str(result))
        self.assertNotIn('synthetic',str(result))

    def test_incomplete_or_wrong_version(self):
        with self.assertRaises(ValueError):
            summary(self.state,self.data,'other')
        del self.state['answers']['sample-1']
        with self.assertRaises(ValueError):
            summary(self.state,self.data,'example')

    def test_uncertainty_requires_basis(self):
        a = self.state['answers']['sample-1']
        a['label'] = '?'
        with self.assertRaises(ValueError):
            summary(self.state,self.data,'example')
        a['note'] = 'ambiguous'
        row = summary(self.state,self.data,'example')['runs'][0]
        self.assertEqual(row['uncertain'],[1])
        self.assertEqual(row['label_differences'],[])
