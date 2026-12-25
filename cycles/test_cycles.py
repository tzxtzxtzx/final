"""Detector contracts and independent accounting of exported results."""
import json
import unittest
from archive import HERE,IDS,OH,read
from episodes import cues,future
from evidence import pairs,tier
from grounding import snippet
from paths import walk
from periods import scan
from pressure import experiment
from recall import remind
from retries import transitions
from variants import plain_commit,allowed


def row(k,phase='S',a=None,test='',req=1):
    return dict(step=k,phase=phase,anchor=a,request=req,tracked=1,
                test=test,error=int(test=='fail'),script=0,negative=0)


def probe(k,state,req=2):
    return row(k,'T',test=state,req=req)


class Algorithms(unittest.TestCase):
    def test_periods(self):
        g=[dict(row(1),nonempty=1,reply=1),dict(probe(2,'fail'),nonempty=1,reply=2)]*3
        self.assertEqual([r['step'] for r in scan(g) if r['scope']=='exact'],[4,5,6])
        changed=g[:3]+[dict(g[3],reply=3)]
        self.assertEqual([r['scope'] for r in scan(changed)],['request'])

    def test_empty_reply(self):
        g=[dict(row(1),nonempty=1,reply=0)]*2
        self.assertFalse(any(r['scope']=='exact' for r in scan(g)))

    def test_single_file(self):
        self.assertFalse(allowed([(1,'a','xy','yx')],0))

    def test_multifile(self):
        self.assertFalse(allowed([(1,'a','xy','yx'),(2,'b','yx','xy')],0))

    def test_previous_collision(self):
        self.assertEqual(experiment('earlier_anchor',[(0,'xy','yx'),(0,'yx','xy')]),(0,1,0,0))

    def test_known_failure(self):
        a,b='aaXaaYaa','aaYaaXaa'
        self.assertEqual(experiment('two_moves',[(0,a,'z'),(0,'z',b)]),(None,0,0,0))

    def test_insert(self):
        self.assertEqual(experiment('insertion',[(0,'','x\n'),(0,'x\n','')]),(0,None,None,0))

    def test_commit(self):
        self.assertTrue(plain_commit('git commit -a -m "save"'))
        self.assertFalse(plain_commit('git commit -a && git restore .'))
        self.assertFalse(plain_commit('git reset --hard'))

    def test_fragment(self):
        msg='file has been edited.\n  1\tfoo\n  2\tbar\n  3\t\nReview'
        self.assertEqual(snippet('foo\nbar\nbaz',msg),'match')
        self.assertEqual(snippet('foo\nbar \nbaz',msg),'conflict')

    def test_prefix(self):
        g=[row(1),probe(2,'fail'),row(3,a=0),row(4),probe(5,'pass')]
        self.assertEqual(list(cues(g)),list(cues(g[:3])))
        self.assertEqual(list(remind(g)),list(remind(g[:3])))
        self.assertEqual(list(remind(g))[0]['failed_step'],2)

    def test_clear_memory(self):
        g=[row(1),probe(2,'fail'),probe(3,'pass'),row(4,a=0)]
        self.assertIsNone(list(remind(g))[0]['request'])

    def test_closed(self):
        g=[row(1),row(2,a=0),row(3,a=1),row(4,a=2)]
        p=list(cues(g))
        self.assertEqual(future(g,p[0],10)['loop'],1)
        self.assertEqual(p[2]['same_again'],1)

    def test_chain(self):
        g=[row(1),row(2),row(3,a=1),row(4,a=0)]
        p=list(walk({1:None,2:None,3:1,4:0},g))
        self.assertEqual(p[0]['branch'],'other_old')
        self.assertFalse(p[0]['closed'])

    def test_state_branch(self):
        g=[row(1),row(2,a=0),row(3,a=1)]
        p=list(walk({1:None,2:0,3:1},g))[0]
        self.assertEqual(p['branch'],'same_edge')
        self.assertEqual(p['closed'],1)

    def test_retry(self):
        g=[probe(1,'fail'),row(2),probe(3,'unobserved'),probe(4,'pass')]
        t=list(transitions(g))
        self.assertEqual(len(t),1)
        self.assertEqual(t[0]['unknown'],1)

    def test_script_change(self):
        g=[probe(1,'fail'),row(2,'E'),dict(probe(3,'pass'),script=2)]
        self.assertEqual(list(pairs(g))[0]['script'],1)

    def test_tiers(self):
        g=[row(1),row(2,a=0),probe(3,'fail'),row(4),probe(5,'pass')]
        x=dict(step='2',anchor='0',closed='0',recovery='0',new_endpoint='1')
        self.assertTrue(tier(x,g)['clean'])
        g[3]['phase']='E'
        self.assertFalse(tier(x,g)['clean'])


class Release(unittest.TestCase):
    def test_disjoint(self):
        old={r['instance_id'] for r in read(HERE.parent/'diagnostics/runs.csv')}
        self.assertFalse(set(IDS)&old)
        runs=read(HERE/'runs.csv')
        self.assertEqual(len(runs),640)
        self.assertEqual(len({(r['agent'],r['instance_id']) for r in runs}),640)
        self.assertFalse(any(r['status'] in ('missing','no_events','format') for r in runs))
        for agent in OH:
            self.assertEqual([r['instance_id'] for r in runs if r['agent']==agent],IDS[:200])

    def test_counts(self):
        rows=read(HERE/'accuracy.csv')
        for r in rows:
            self.assertEqual(sum(int(r[k]) for k in ('tp','fp','fn','tn')),int(r['checked']))
            self.assertEqual(sum(int(r[k]) for k in ('tp','fp','uncertain')),int(r['alerts']))
        q=next(r for r in rows if (r['agent'],r['batch'],r['rule'])==('all','second','v3'))
        self.assertEqual(tuple(int(q[k]) for k in ('checked','tp','fp','fn')),(663,47,2,1))

    def test_outcomes(self):
        for name in ('outcomes','revised_outcomes'):
            for r in read(HERE/(name+'.csv')):
                self.assertEqual(int(r['n']),sum(int(r[k]) for k in ('progress','loop','other')))

    def test_reminder_scope(self):
        for r in read(HERE/'reminders.csv'):
            if r['failed_step']:
                self.assertLess(int(r['failed_step']),int(r['step']))

    def test_browser(self):
        data=json.loads((HERE/'lab.html').read_text(encoding='utf8').split('/*START*/')[1].split('/*END*/')[0])
        self.assertEqual(len(data),len(read(HERE/'evidence.csv')))
        for r in data:
            first=next(x for x in r['steps'] if x[5] is not None)
            self.assertEqual(first[0],r['step'])

    def test_pressure(self):
        rows=read(HERE/'stress.csv')
        self.assertEqual(len(rows),33)
        for r in rows:
            self.assertEqual(int(r['n']),sum(int(r[k]) for k in ('correct','false','missed','wrong_anchor')))

    def test_period_example(self):
        hits=[x for x in read(HERE/'blocks.csv') if x['scope']=='exact' and x['start']=='80'
              and x['agent']=='oh_kimi' and x['instance_id']=='scikit-learn__scikit-learn-14087']
        # Four rounds also contain two adjacent blocks of twice the length.
        self.assertEqual([(int(x['step']),int(x['rounds'])) for x in hits if x['period']=='8'],[(95,2)])
        self.assertEqual([(int(x['step']),int(x['rounds'])) for x in hits if x['period']=='4'],
                         [(87,2),(91,3),(95,4),(99,5)])


if __name__=='__main__':
    unittest.main()
