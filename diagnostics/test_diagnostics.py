import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import signals
from dashboard import single
from relevance import local, match, identifiers


def row(n, req='a', reply='b', change=None, path='a.py', phase='R', error=0):
    edit=phase=='S' or change is not None
    return dict(step=n,req=req,obs=reply,phase='S' if edit else phase,
                op='edit' if edit else 'test' if phase=='T' else 'read',
                files=[path],subtype='str_replace' if edit else 'view',error=error,
                test='',nonempty=True,change=change)


def run(*events):
    return list(signals.monitor(events))


class MonitorTests(unittest.TestCase):
    def test_request_and_reply(self):
        out=run(row(1),row(2,reply='c'),row(3),row(4,req='z'))
        self.assertEqual([x['link'] for x in out],[None,None,1,None])
        self.assertEqual(out[2]['event'],'read_repeat')

    def test_empty_response(self):
        self.assertFalse(run(row(1,reply=''),row(2,reply=''))[-1]['event'])

    def test_test_epoch(self):
        out=run(row(1,phase='T'),row(2,change=('a','b')),row(3,phase='T'),row(4,phase='T'))
        self.assertEqual(out[2]['repeat'],1)
        self.assertEqual(out[2]['same_epoch'],0)
        self.assertEqual(out[3]['event'],'test_repeat')

    def test_failure(self):
        out=run(row(1,error=1),row(2,error=1))
        self.assertEqual(out[1]['event'],'failed_repeat')

    def test_reversal(self):
        out=run(row(1,change=('a','b')),row(2,change=('b','a')))
        self.assertEqual((out[1]['event'],out[1]['revisit'],out[1]['trigram']),('inverse',0,'unknown'))

    def test_multi_edit(self):
        out=run(*(row(n+1,change=pair) for n,pair in enumerate([('a','b'),('b','c'),('c','a')])))
        self.assertEqual(out[-1]['revisit'],0)
        self.assertFalse(out[-1]['event'])

    def test_different_files(self):
        out=run(row(1,change=('a','b')),row(2,change=('b','a'),path='b.py'))
        self.assertIsNone(out[-1]['revisit'])

    def test_abstain(self):
        out=run(row(1,phase='S'),row(2,change=('a','b')),row(3,change=('b','a')))
        self.assertEqual(out[-1]['tracked'],0)
        self.assertIsNone(out[-1]['revisit'])

    def test_order(self):
        self.assertEqual(run(row(1,change=('aaXYaa','aaYXaa')))[0]['trigram'],'different')

    def test_non_unique_grams(self):
        self.assertEqual(run(row(1,change=('aaXaaYaa','aaYaaXaa')))[0]['trigram'],'same')

    def test_prefix(self):
        seq=[row(1),row(2),row(3,change=('a','b')),row(4,change=('b','a'))]
        for i in range(1,len(seq)):
            self.assertEqual(run(*seq[:i]),run(*seq)[:i])

    def test_unpaired_call(self):
        with self.assertRaises(ValueError):
            list(signals.actions([{'role':'tool','tool_call_id':'x'}],'openhands','sympy__sympy-13757'))

    def test_view_range(self):
        raw=[dict(role='assistant',tool_calls=None)]
        for i,end in enumerate([10,20,10]):
            args=dict(command='view',path='/testbed/sympy/example.py',view_range=[1,end])
            tool=dict(name='str_replace_editor',arguments=json.dumps(args))
            raw.append(dict(role='assistant',tool_calls=[dict(id=str(i),function=tool)]))
            raw.append(dict(role='tool',tool_call_id=str(i),content='unchanged'))
        out=list(signals.monitor(signals.actions(raw,'openhands','sympy__sympy-13757')))
        self.assertEqual([r['request'] for r in out],[1,2,1])
        self.assertEqual(out[-1]['link'],1)

    def test_posthoc_tables(self):
        bands=signals.read(signals.HERE/'bands.csv')
        self.assertEqual(int(bands[0]['mixed']),0)
        self.assertEqual(int(bands[-1]['ceiling']),312)
        for earlier,later in zip(bands,bands[1:]):
            for key in ('options','mixed','ceiling'):
                self.assertLessEqual(float(earlier[key]),float(later[key]))
        rows=signals.read(signals.HERE/'first_returns.csv')
        self.assertEqual(len({(r['instance_id'],r['agent']) for r in rows}),len(rows))

    def test_private_page(self):
        with TemporaryDirectory() as d:
            src,out=Path(d)/'raw.json',Path(d)/'out.html'
            src.write_text(json.dumps({'trajectory':[dict(action='ls',observation='private_marker')]*2}))
            args=src,'sweagent','sympy__sympy-13757',out,1
            single(*args)
            html=out.read_text(encoding='utf8')
            payload=json.loads(html.split('/*BEGIN*/')[1].split('/*END*/')[0])
            self.assertEqual(set(payload[0]),{'task','agent','events'})
            self.assertEqual(len(payload[0]['events']),1)
            self.assertNotIn('private_marker',html)
            with self.assertRaises(FileExistsError):
                single(*args)

    def test_local(self):
        seq=[row(1,phase='T'),row(2,phase='S'),row(3,phase='T')]
        seq[0]['test']='pass'
        seq[2]['test']='fail'
        self.assertEqual(local(seq)['last_fail'],1)
        self.assertEqual(local(seq)['passed'],0)
        self.assertEqual(local(seq[:1])['after'],0)

    def test_overlap(self):
        self.assertEqual(match(identifiers('Foo bar and Foo'),{'foo','baz'}),.25)
        self.assertEqual(match(set(),{'foo'}),0)

    def test_archive(self):
        g=signals.grouped()
        self.assertEqual((len(g),sum(map(len,g.values()))),(182,13139))
        logs=signals.read(signals.HERE/'revisits.csv')
        self.assertEqual(len(logs),535)
        self.assertEqual(sum(int(r['text']) for r in logs),43)
        self.assertEqual(sum(int(r['balance']) for r in logs),44)
        self.assertEqual(sum(int(r['refined']) for r in logs),43)
        self.assertTrue(all(r['prior_text_step']==r['prior_balance'] for r in logs if r['text']=='1'))


if __name__=='__main__':
    unittest.main()
