"""Check all published links against the actual offline page datasets."""
from collections import Counter
import json
import unittest

from build_index import OUT, index


def payload(name):
    source = (OUT / name).read_text(encoding='utf8')
    return json.JSONDecoder().raw_decode(source.split('=', 1)[1].strip())[0]


class TestIndex(unittest.TestCase):
    def test_index_is_current(self):
        self.assertEqual(index(), payload('index-data.js'))

    def test_pages_match_each_task(self):
        review = payload('review15.js')
        pages = {k: Counter(r['task'] for r in review[k]) for k in ('traces', 'runs')}
        pages['field'] = Counter(r['task'] for r in payload('field-data.js')['patches'])
        pages['audit'] = {t: len(d['rows']) for t, d in payload('audit-data.js').items()}
        pages['scope'] = Counter(r['task'] for r in payload('scope-data.js'))
        pages['coverage'] = {r['task']:len(r['patches']) for r in payload('coverage-data.js')}
        links = payload('index-data.js')
        for key, counts in pages.items():
            with self.subTest(page=key):
                self.assertEqual(dict(counts), {t: d[key] for t, d in links.items() if key in d})
        self.assertEqual(set(links), set().union(*pages.values()))
