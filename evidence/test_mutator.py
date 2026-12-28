import ast,unittest
from mutator import generate,apply_diff
from ast_build import select


class Mutation(unittest.TestCase):
    def test_context(self):
        patch='diff --git a/x b/x\n@@ -1,2 +1,3 @@\n a\n-b\n+c\n+d\n'
        self.assertEqual(apply_diff('a\nb\ne\n',patch),('a\nc\nd\ne\n',{2,3}))
        with self.assertRaises(AssertionError):
            apply_diff('a\nz\n',patch)

    def test_unicode(self):
        text="def f(x):\n    return '值' if x == 1 else min(x, 2)\n"
        pool=generate(text,{2},'task')
        self.assertEqual(pool,generate(text,{2},'task'))
        self.assertEqual(sum(bool(m['selected']) for m,_ in pool),4)
        self.assertEqual(len({ast.dump(ast.parse(s)) for m,s in pool}),len(pool))
        self.assertTrue(all("'值'" in s for m,s in pool if m['operator']!='return_none'))

    def test_distance(self):
        s='if a:\n    pass\n\n\nif b:\n    pass\n\n\nif c:\n    pass\n'
        self.assertEqual(generate(s,set(),'t'),[])
        self.assertCountEqual([r['line'] for r,_ in generate(s,{6},'t')],[5,9])

    def test_operators(self):
        s='def f(a,b):\n    if a or b:\n        return True\n    return a + max(2,b)\n'
        ops={r['operator'] for r,_ in generate(s,{2,3,4},'t')}
        self.assertTrue({'negate','logic','boolean','return_none','boundary','arithmetic','extreme','call_none'}<=ops)

    def test_labels(self):
        a='class X:\n'+''.join(f'    def test_{i}(self): pass\n' for i in range(15))
        v=select(dict(A=a,B=a+'    def test_extra(self): pass\n',G=a),'t')
        self.assertEqual(len(v['D']),8)
        self.assertEqual(set(v['B'])-set(v['A']),{'X.test_extra'})


if __name__=='__main__':
    unittest.main()
