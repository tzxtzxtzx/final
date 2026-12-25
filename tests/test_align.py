import unittest
from align import compare


def patch(file,start,count):
    return f'diff --git a/{file} b/{file}\n@@ -{start},{count} +1,3 @@\n'


class TestAlignment(unittest.TestCase):
    def test_overlap(self):
        result=compare(patch('a',10,3)+patch('b',1,2),patch('a',12,7))
        self.assertEqual(result,dict(file_jaccard=0.5,file_coverage=1,hunk_overlap=1))

    def test_adjacent(self):
        self.assertFalse(compare(patch('a',10,2),patch('a',12,7))['hunk_overlap'])

    def test_pure_insertion(self):
        self.assertTrue(compare(patch('a',10,0),patch('a',10,0))['hunk_overlap'])
        self.assertFalse(compare(patch('a',10,0),patch('a',10,1))['hunk_overlap'])

    def test_empty(self):
        self.assertEqual(compare('',patch('a',1,2))['file_jaccard'],0)
        with self.assertRaises(ValueError):
            compare('','')
