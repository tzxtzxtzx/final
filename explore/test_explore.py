"""Tests of the exploratory module. See README for fresh rebuild and test commands."""
from collections import Counter
import json
import unittest
from analyze_more import OUT, read, role, one_patch, process, contrast
from run import clues

TASK='django__django-1'
DIFF='diff --git a/x b/x\n@@ -2 +2 @@\n-old\n+replacement\n'


class Methods(unittest.TestCase):
    def test_roles(self):
        for f,expected in [('django/x.py','source'),('django/tests/mod.py','test_tree'),
                           ('/workspace/foo.py','outside'),('test_repro.py','probe_name'),
                           ('demo_test.py','probe_name'),('setup.py','config')]:
            self.assertEqual(role(TASK,f),expected)
        self.assertEqual(role('pytest-dev__pytest-1','src/_pytest/main.py'),'source')

    def test_internal_output(self):
        self.assertEqual(clues('def test_ok():\n    assert ok\n    print(1)'),
                         dict(framework=1,assertion=1,output=1,guard=0))

    def test_position_vs_context(self):
        reference='diff --git a/x b/x\n@@ -1,2 +1,2 @@\n-a\n+b\n old\n'
        x,_=one_patch(TASK,DIFF,reference)
        self.assertEqual((x['context_overlap'],x['actual_overlap'],x['line_recall']),(1,0,0))
        x,_=one_patch(TASK,DIFF,DIFF)
        self.assertEqual((x['line_recall'],x['line_jaccard']),(1,1))

    def test_insertion_and_deletion(self):
        diff='diff --git a/x b/x\n@@ -1,0 +2,2 @@\n+foo\n+bar\n'
        y,_=one_patch(TASK,diff,diff)
        self.assertEqual((y['hit_positions'],y['line_recall']),(1,1))
        self.assertEqual(one_patch(TASK,diff,DIFF)[0]['actual_overlap'],0)

    def test_new_file(self):
        new='diff --git a/debug.py b/debug.py\nnew file mode 100644\n--- /dev/null\n+++ b/debug.py\n@@ -0,0 +1 @@\n+print(1)\n'
        y,_=one_patch(TASK,DIFF+new,DIFF)
        self.assertEqual((y['full'],y['drop_probe'],y['existing'],y['coverage']),(.5,1,1,1))

    def test_no_source_or_test(self):
        e=dict(step=1,event='edit',subtype='create',has_error=False,files=['repro.py'])
        x=process(TASK,'sweagent',[e],set())
        self.assertIsNone(x['source_step'])
        self.assertIsNone(x['after_last_test'])

    def test_query_filter_and_error(self):
        events=[dict(step=i+1,event='edit',subtype='str_replace',has_error=(i==0),
                     files=['django/a.py']) for i in range(2)]
        events.append(dict(step=3,event='test',subtype='script',has_error=False,command='python --version'))
        x=process(TASK,'sweagent',events,{3})
        self.assertEqual((x['source_step'],x['after_last_test'],x['test_count']),(2,0,0))

    def test_skip_ties(self):
        self.assertEqual(contrast([0,1,1])['p'],.5)
        self.assertEqual(contrast([0])['p'],1)


class Results(unittest.TestCase):
    def table(self,name):return read(OUT/(name+'.csv'))

    def test_partition(self):
        original={r['instance_id'] for r in self.table('process')}
        added={r['instance_id'] for r in self.table('patches') if r['sample']=='extension'}
        excluded={r['instance_id'] for r in self.table('omissions')}
        self.assertEqual((len(original),len(added),len(excluded)),(60,31,9))
        self.assertEqual(len(original|added|excluded),100)
        self.assertEqual(len(self.table('manifest')),200)
        self.assertEqual(len(self.table('screen')),66)
        self.assertEqual(len(self.table('file_clues')),418)
        self.assertEqual(len(self.table('label_audit')),18)

    def test_original_frozen(self):
        ref={r['instance_id']:r for r in read(OUT.parent/'review/paired_changes.csv')}
        original=[r for r in self.table('pair_deltas') if r['sample']=='original']
        self.assertEqual(len(original),len(ref))
        for r in original:
            for m,col in [('full','file_jaccard'),('existing','existing'),('coverage','file_coverage')]:
                other=ref[r['instance_id']]
                self.assertAlmostEqual(float(r[m]),float(other['success_'+col])-float(other['failure_'+col]))

    def test_endpoints(self):
        tables={(r['sample'],r['winner'],r['metric']):r for r in self.table('comparisons')}
        for r in self.table('weights'):
            if r['weight'] not in ('0.0','1.0'):continue
            t=tables[r['sample'],r['winner'],'existing' if r['weight']=='0.0' else 'full']
            for k in ('high','low','tie'):self.assertEqual(r[k],t[k])
            self.assertAlmostEqual(float(r['mean']),float(t['mean']))

    def test_line_coverage(self):
        for r in self.table('patches'):
            self.assertLessEqual(int(r['hit_positions']),min(int(r['patch_positions']),int(r['ref_positions'])))
            self.assertEqual(int(r['actual_overlap']),int(float(r['line_recall'])>0))
            self.assertLessEqual(float(r['line_jaccard']),float(r['line_recall']))

    def test_lab(self):
        data=json.loads((OUT/'lab.html').read_text(encoding='utf8').split('/*START*/')[1].split('/*END*/')[0])
        self.assertEqual(data['rows'],self.table('dashboard_data'))
        self.assertEqual(len(data['controls']),6)
        self.assertEqual(Counter(x['sample'] for x in data['rows']),{'extension':31,'original':30})


if __name__=='__main__':
    unittest.main()
