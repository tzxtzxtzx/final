from collections import Counter
import json
import unittest
from benchmark import load,OUT


class Review15Test(unittest.TestCase):
    def test_population(self):
        rows=load('review15')
        source=load('oracle_traces')
        self.assertEqual([{k:r[k] for k in source[0]} for r in rows],source)
        self.assertEqual(len({r['task'] for r in rows}),14)
        self.assertEqual(Counter(r['group'] for r in rows),{'同向':8,'冲突':2,'待辨':2,'执行异常':3})
        self.assertEqual({r['task'] for r in rows if r['group']=='冲突'},{'django__django-15695'})
        for r in rows:
            self.assertTrue(all(int(r['first'])<int(i)<int(r['second']) for i in r['edits'].split('|')))

    def test_browser_data(self):
        s=(OUT/'review15.js').read_text(encoding='utf8')
        data=json.loads(s.split('=',1)[1].strip().removesuffix(';'))
        self.assertEqual(data,dict(traces=load('review15'),runs=load('loss_audit')))
