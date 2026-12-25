"""Small contracts for parsing, scoring, replay and the frozen experimental samples."""
import unittest
import tempfile
from fractions import Fraction as F
from itertools import permutations
from pathlib import Path
from rank import rank, local_file
from corpus import HOME, read
from structural import apply_text, align_reference, signed, atoms, syntax, shape
from choices import jac, rules, similarity, success, winners
from process import after, features, replacement
from replay import measure, path_metrics, rebuild, replace


def table(name):
    return read(HOME/(name+'.csv'))


class Changes(unittest.TestCase):
    def test_insert_start(self):
        self.assertEqual(apply_text('b\n',['@@ -0,0 +1 @@','+a']),'a\nb')

    def test_deleted(self):
        self.assertEqual(apply_text('a\nb\n',['@@ -1 +0,0 @@','-a']),'b')

    def test_multi_hunk(self):
        diff = ['@@ -1 +1,2 @@',' a','+x','@@ -3 +4 @@','-c','+y']
        self.assertEqual(apply_text('a\nb\nc',diff),'a\nx\nb\ny')

    def test_reject_mismatch(self):
        with self.assertRaises(ValueError):
            apply_text('x',['@@ -1 +1 @@','-a','+b'])

    def test_no_missing_code(self):
        with self.assertRaises(ValueError):
            apply_text('x\ny',['@@ -1,2 +1,2 @@','-x','+z'])

    def test_blank_only(self):
        flags = []
        self.assertEqual(apply_text('x\n\n',['@@ -1,2 +1,2 @@','-x','+z'], flags),'z\n')
        self.assertEqual(flags,['blank_tail'])

    def test_unique(self):
        diff = ['@@ -1 +1 @@','-b','+c']
        aligned, moves = align_reference('a\nb',diff)
        self.assertEqual(moves,[(1,1)])
        self.assertEqual(apply_text('a\nb',aligned),'a\nc')

    def test_ambiguous(self):
        with self.assertRaisesRegex(ValueError,'ambiguous'):
            align_reference('a\nb\nb',['@@ -1 +1 @@','-b','+c'])

    def test_ignore_comment(self):
        self.assertEqual(atoms(syntax('a = 1 # text')),atoms(syntax('a=1')))

    def test_anonymize(self):
        s = signed(atoms(syntax('a = b')),atoms(syntax('a = c')),'x')
        self.assertTrue(s)
        self.assertEqual(shape(s),{})

    def test_operator(self):
        s = signed(atoms(syntax('a > b')),atoms(syntax('a >= b')),'x')
        self.assertTrue(shape(s))

    def test_scoped(self):
        self.assertNotEqual(atoms(syntax('def a(): return 1')),atoms(syntax('def b(): return 1')))


class Choice(unittest.TestCase):
    def test_local_rank(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d)
            (src/'x.py').write_text('a = 1\n')
            paths = [src/f'{i}.diff' for i in range(3)]
            for path,n in zip(paths,(2,3,2)):
                path.write_text(f'diff --git a/x.py b/x.py\n@@ -1 +1 @@\n-a = 1\n+a = {n}\n')
            self.assertEqual(rank(src,paths)['best'],(1,3))
            with self.assertRaises(ValueError):
                local_file(src,'../x.py')

    def test_multiset(self):
        self.assertEqual(jac({'a':2,'b':1},{'a':1,'c':1}), F(1,4))

    def test_no_shared(self):
        self.assertEqual(jac({},{}),0)

    def test_top_k(self):
        ranked = dict(enumerate([1,1,1,0]))
        truth = dict(enumerate([1,0,0,1]))
        self.assertEqual(success(ranked,truth,2), F(2,3))
        self.assertEqual(success(ranked,truth,3),1)

    def test_tie_at_boundary(self):
        self.assertEqual(success({1:2,2:1,3:1},{1:0,2:0,3:1},2),F(1,2))

    def test_candidate_only(self):
        feats = {k:{'one':1} for k in ('position','existing','structure','text','shape')}
        p = {i:dict(feats,structure={'different' if i==1 else 'same':1}) for i in range(3)}
        for perm in permutations(p):
            vote = rules({k:p[k] for k in perm})
            self.assertEqual(set(winners(vote['position'])), {0,1,2})
            self.assertEqual(set(winners(vote['half'])), {0,2})

    def test_pair_fallback(self):
        x = {k:{'x':1} for k in ('position','existing','structure','text','shape')}
        self.assertEqual(similarity(x,dict(x,structure={}))['half'],1)


class Sequence(unittest.TestCase):
    def test_quoted(self):
        self.assertEqual(replacement('sweagent',"str_replace_editor str_replace a --old_str 'x + y' --new_str ''",None),
                         ('x + y',''))

    def test_reject_ambiguous(self):
        with self.assertRaises(ValueError):
            replace('aa','a','x')

    def test_check_endpoint(self):
        status,_ = rebuild('x', ['@@ -1 +1 @@','-x','+y'],'file',[dict(step=1,replace=('x','z'))])
        self.assertEqual(status,'wrong_endpoint')

    def test_snapshot_conflict(self):
        snap = 'diff --git a/file b/file\n@@ -1 +1 @@\n-x\n+z'
        status,_ = rebuild('x',['@@ -1 +1 @@','-x','+y'],'file',[dict(step=1,replace=('x','y'),snapshot=snap)])
        self.assertEqual(status,'snapshot_conflict')

    def test_roundtrip(self):
        path = measure({'x':'a=1'},[(1,'x','a=2','none'),(3,'x','a=1','none')])
        self.assertEqual(path_metrics(path)['cancel'],1)
        self.assertEqual(path[-1]['remaining'],0)

    def test_order(self):
        seq = [dict(phase=p, files=['x'],test='') for p in 'TSSRTST']
        self.assertEqual(features(seq)['loops'],1)
        self.assertEqual(features(seq)['before_first'],1)
        self.assertEqual(after(seq,0,1),'S')
        self.assertEqual(after(seq,2,1),'-')


class Outputs(unittest.TestCase):
    def test_samples(self):
        self.assertEqual(len(table('coverage')),359*9+91*3)
        self.assertEqual(len(table('votes')),359*8)
        self.assertEqual(len(table('transfer')),61)

    def test_counts(self):
        rows = table('runs')
        self.assertEqual(len(rows),182)
        self.assertEqual(sum(int(r['steps']) for r in rows if r['sample']=='original'),8318)
        self.assertEqual(len(table('quarters')),182*4)
        self.assertEqual(len(table('replay_runs')),182)

    def test_coordinates(self):
        rows = table('offset_tasks')
        self.assertEqual(len(rows),245)
        self.assertEqual(sum(r['status']=='shifted' for r in rows),7)
        self.assertEqual(sum(int(r['new_zero']) for r in rows),342)

    def test_top_monotonicity(self):
        for r in table('choices'):
            self.assertTrue(0<=float(r['top1'])<=float(r['top2'])<=float(r['top3'])<=1)

    def test_collisions(self):
        self.assertEqual(sum(r['sample']=='panel' for r in table('same_sites')),31)

    def test_endpoint(self):
        for r in table('progress'):
            if r['decile']=='10':
                self.assertEqual(float(r['progress']),1)
                self.assertEqual(float(r['distance']),0)

    def test_model_reference(self):
        base = next(r for r in table('selection') if r['sample']=='all' and
                    r['target']=='top1' and r['method']=='position')
        self.assertAlmostEqual(float(base['mean']),0.7898991908741213)

    def test_diversity(self):
        for r in table('held_diversity'):
            self.assertTrue(0<=float(r['top2'])<=1)
        self.assertEqual(len(table('held_diversity')),3*359)

    def test_view(self):
        import json
        text = (HOME/'view.html').read_text(encoding='utf8')
        data = json.loads(text.split('/*BEGIN*/')[1].split('/*END*/')[0])
        self.assertEqual(len(data['traces']),91)
        self.assertEqual(len(data['candidates']),359)

    def test_retained(self):
        for r in table('replay_runs'):
            if r['status']=='ok':
                self.assertLessEqual(int(r['net']),int(r['path']))
                self.assertEqual(int(r['submitted']),int(r['touched']))


if __name__ == '__main__':
    unittest.main()
