"""Evidence-constrained matching. Assertions protect hand-reviewed decisions from stale inputs."""
from hashlib import sha256
import json
from linkage_scan import path,locate,load,write,events
from snapshots import scopes

M='matplotlib__matplotlib-22871'
S='scikit-learn__scikit-learn-13124'
R='psf__requests-2931'


def evidence():
    logs=load('coverage_logs')
    traces={(r['task'],r['agent']):r for r in load('linkage_traces')}
    for t,a,expected,tag in [(M,'oh_kimi',4,'changed_expected'),(S,'sweagent',2,'self_reference'),
                             (R,'frog',4,'deleted_file')]:
        hits=[r for r in logs if r['task']==t and r['failures']=='1']
        assert len(hits)==expected
        assert all(r['tier']==('exception' if t==R else 'direct') for r in hits)
        names=set()
        for r in hits:
            report=json.loads(locate(r['agent'],t,'report.json').read_bytes())[t]
            names.update(report['tests_status']['PASS_TO_PASS']['failure'])
        label,=names
        patch=locate(a,t,'patch.diff').read_bytes()
        diff=patch.decode()
        if t==R:
            assert label.endswith('::test_params_bytes_are_encoded')
            assert '-    def test_params_bytes_are_encoded(self):' in diff
            assert 'deleted file mode' in diff
            assert a not in {r['agent'] for r in hits}
            assert json.loads(locate(a,t,'report.json').read_bytes())[t]['tests_status']['FAIL_TO_PASS']['failure']
            trace=next(r['trace'] for r in load('scope_edits') if r['task']==R)
            steps='54'
        else:
            raw=path(a,t).read_bytes()
            trace=sha256(raw).hexdigest()
            assert traces[t,a]['trace']==trace
            if t==S:
                assert label.endswith('::test_repeated_stratified_kfold_determinstic_split')
                traj=json.loads(raw)['trajectory']
                delta=traj[35]['state']['diff']
                assert '-        assert_array_equal(train, [1, 4])' in delta
                assert '+    expected_splits = list(rskf.split(X, y))' in delta
                assert 'test_split.py' not in diff
                assert traj[45]['action']==traj[55]['action'] and label in traj[45]['action']
                assert '1 passed' in traj[45]['observation'] and '1 failed' in traj[55]['observation']
                assert 'checkout HEAD' in traj[53]['action']
                versions=[scopes(traj[k-1]['state']['diff'],t) for k in (45,46,55,56)]
                assert len({v[0] for v in versions})==1 and versions[1][1]!=versions[3][1]
                assert versions[1][0]==scopes(diff,t)[0]
                assert any(r['task']==t and r['pair']=='46-56' and r['submission']=='PF'
                           and r['ref']=='PP' for r in load('loss_audit'))
                steps='26|36|37|46|54|56'
            else:
                assert label.endswith('test_concise_formatter_show_offset[t_delta5-]')
                assert trace==load('scope_kimi')[0]['trace_sha']
                assert "-    (datetime.timedelta(weeks=26), '')," in diff
                assert "+    (datetime.timedelta(weeks=26), '1997')," in diff
                seq=list(events.openhands(json.loads(raw)))
                assert seq[52][1]==seq[57][1] and label in seq[52][2]
                steps='53|56|57|58|60'
        yield dict(task=t,editor=a,trace=trace,patch=sha256(patch).hexdigest(),steps=steps,change=tag,
                   label=sha256(label.encode()).hexdigest()[:20],sole=len(hits),
                   own=int(a in {r['agent'] for r in hits}),other=sum(r['agent']!=a for r in hits))


if __name__=='__main__':
    write('linkage_matches.csv',list(evidence()))
